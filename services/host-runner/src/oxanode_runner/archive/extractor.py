
from __future__ import annotations

import os
import shutil
import stat
import tempfile
import zipfile

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from uuid import uuid4

from .validator import (
    ArchiveValidationError,
    ArchiveValidationResult,
    ArchiveValidator,
)


class ArchiveExtractionError(Exception):
    """Raised when ZIP extraction fails."""


@dataclass(frozen=True, slots=True)
class ArchiveExtractionResult:
    destination: str
    file_count: int
    directory_count: int
    extracted_size: int
    validation: ArchiveValidationResult


class ArchiveExtractor:
    """
    Safely extracts validated ZIP archives into isolated directories.

    The destination must not already exist.
    Extracted files receive conservative permissions.
    """

    CHUNK_SIZE = 1024 * 1024  # 1 MiB

    def __init__(
        self,
        validator: ArchiveValidator | None = None,
    ) -> None:
        self.validator = validator or ArchiveValidator()

    def extract(
        self,
        archive_path: str | Path,
        destination: str | Path,
    ) -> ArchiveExtractionResult:
        """
        Validate and extract an archive into a new destination.

        Extraction is staged in a temporary directory and renamed
        into place after successful completion.
        """

        source = Path(archive_path).expanduser()
        destination_path = Path(destination).expanduser()

        if not source.is_file():
            raise ArchiveExtractionError(
                "Source archive does not exist or is not a regular file."
            )

        if source.is_symlink():
            raise ArchiveExtractionError(
                "Symbolic-link archive sources are not allowed."
            )

        if destination_path.name in ("", ".", ".."):
            raise ArchiveExtractionError(
                "Invalid extraction destination."
            )

        parent = destination_path.parent.resolve()
        parent.mkdir(parents=True, exist_ok=True)

        final_destination = parent / destination_path.name

        if final_destination.exists() or final_destination.is_symlink():
            raise ArchiveExtractionError(
                f"Destination already exists: {final_destination}"
            )

        temporary_archive: Path | None = None
        staging_directory: Path | None = None

        try:
            # Snapshot the source archive so validation and extraction
            # operate on exactly the same bytes.
            with tempfile.NamedTemporaryFile(
                prefix="oxanode-archive-",
                suffix=".zip",
                dir=parent,
                delete=False,
            ) as snapshot:
                temporary_archive = Path(snapshot.name)

                with source.open("rb") as source_file:
                    shutil.copyfileobj(
                        source_file,
                        snapshot,
                        length=self.CHUNK_SIZE,
                    )

            # Validate the private snapshot, not the original upload.
            validation = self.validator.validate(
                str(temporary_archive)
            )

            # Create a private staging directory beside the destination.
            staging_directory = Path(
                tempfile.mkdtemp(
                    prefix=f".{final_destination.name}.extract-",
                    dir=parent,
                )
            )

            extracted_size = self._extract_validated(
                temporary_archive,
                staging_directory,
                validation,
            )

            # Do not overwrite an existing destination.
            if final_destination.exists() or final_destination.is_symlink():
                raise ArchiveExtractionError(
                    f"Destination appeared during extraction: "
                    f"{final_destination}"
                )

            # Commit the completed extraction.
            os.rename(staging_directory, final_destination)
            staging_directory = None

            return ArchiveExtractionResult(
                destination=str(final_destination),
                file_count=validation.file_count,
                directory_count=validation.directory_count,
                extracted_size=extracted_size,
                validation=validation,
            )

        except ArchiveExtractionError:
            raise

        except (
            ArchiveValidationError,
            zipfile.BadZipFile,
            OSError,
            RuntimeError,
            ValueError,
        ) as exc:
            raise ArchiveExtractionError(
                f"Archive extraction failed: {exc}"
            ) from exc

        finally:
            if temporary_archive is not None:
                temporary_archive.unlink(missing_ok=True)

            if staging_directory is not None:
                shutil.rmtree(
                    staging_directory,
                    ignore_errors=True,
                )

    def _extract_validated(
        self,
        archive_path: Path,
        staging_directory: Path,
        validation: ArchiveValidationResult,
    ) -> int:
        """
        Extract entries while enforcing destination containment
        and the validator's size limits.
        """

        root = staging_directory.resolve()
        extracted_size = 0

        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                infos = archive.infolist()

                if len(infos) != len(validation.entries):
                    raise ArchiveExtractionError(
                        "Archive contents changed after validation."
                    )

                for info, validated_name in zip(
                    infos,
                    validation.entries,
                    strict=True,
                ):
                    normalized_name = info.orig_filename.replace(
                        "\\", "/"
                    )

                    relative_path = PurePosixPath(normalized_name)

                    if str(relative_path) != validated_name:
                        raise ArchiveExtractionError(
                            f"Archive entry changed after validation: "
                            f"{info.filename}"
                        )

                    target = root.joinpath(*relative_path.parts)

                    # Resolve the target and ensure it stays inside
                    # the staging directory.
                    resolved_target = target.resolve(strict=False)

                    try:
                        resolved_target.relative_to(root)
                    except ValueError as exc:
                        raise ArchiveExtractionError(
                            f"Entry escapes extraction directory: "
                            f"{info.filename}"
                        ) from exc

                    if info.is_dir():
                        target.mkdir(
                            parents=True,
                            exist_ok=True,
                        )

                        os.chmod(target, 0o755)
                        continue

                    target.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )

                    # Exclusive creation prevents overwriting entries.
                    with archive.open(info, "r") as source:
                        with target.open("xb") as output:
                            while True:
                                chunk = source.read(self.CHUNK_SIZE)

                                if not chunk:
                                    break

                                extracted_size += len(chunk)

                                if (
                                    extracted_size
                                    > self.validator.limits.max_total_uncompressed
                                ):
                                    raise ArchiveExtractionError(
                                        "Extracted data exceeded the "
                                        "configured size limit."
                                    )

                                output.write(chunk)

                    # Applications are launched through their runtime,
                    # not by trusting executable bits in uploaded ZIPs.
                    os.chmod(target, stat.S_IRUSR | stat.S_IWUSR |
                             stat.S_IRGRP | stat.S_IROTH)

            # Verify the actual extracted byte count.
            if extracted_size != validation.uncompressed_size:
                raise ArchiveExtractionError(
                    "Extracted size does not match the validated size."
                )

            return extracted_size

        except ArchiveExtractionError:
            raise

        except (
            zipfile.BadZipFile,
            OSError,
            RuntimeError,
            ValueError,
        ) as exc:
            raise ArchiveExtractionError(
                f"Unable to extract archive contents: {exc}"
            ) from exc