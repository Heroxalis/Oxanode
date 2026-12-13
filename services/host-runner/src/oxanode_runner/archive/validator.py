
from __future__ import annotations

import re
import stat
import zipfile

from dataclasses import dataclass
from pathlib import PurePosixPath


class ArchiveValidationError(Exception):
    """Raised when an archive fails security or integrity validation."""


@dataclass(frozen=True, slots=True)
class ArchiveLimits:
    max_archive_size: int = 512 * 1024 * 1024       # 512 MiB
    max_total_uncompressed: int = 2 * 1024**3       # 2 GiB
    max_file_size: int = 512 * 1024 * 1024          # 512 MiB
    max_files: int = 10_000
    max_compression_ratio: float = 100.0


@dataclass(frozen=True, slots=True)
class ArchiveValidationResult:
    archive_path: str
    file_count: int
    directory_count: int
    compressed_size: int
    uncompressed_size: int
    entries: tuple[str, ...]


class ArchiveValidator:
    """
    Validates ZIP archives before they are passed to the extractor.

    This class does not extract files or execute application code.
    """

    def __init__(
        self,
        limits: ArchiveLimits | None = None,
    ) -> None:
        self.limits = limits or ArchiveLimits()

    def validate(
        self,
        archive_path: str,
    ) -> ArchiveValidationResult:
        """
        Validate archive structure, paths, sizes, and CRC integrity.
        """

        try:
            return self._validate(archive_path)
        except ArchiveValidationError:
            raise
        except (
            zipfile.BadZipFile,
            zipfile.LargeZipFile,
            NotImplementedError,
            OSError,
            RuntimeError,
            ValueError,
        ) as exc:
            raise ArchiveValidationError(
                f"Unable to validate ZIP archive: {exc}"
            ) from exc

    def _validate(
        self,
        archive_path: str,
    ) -> ArchiveValidationResult:

        import os

        if not os.path.isfile(archive_path):
            raise ArchiveValidationError(
                "Archive does not exist or is not a regular file."
            )

        actual_archive_size = os.path.getsize(archive_path)

        if actual_archive_size > self.limits.max_archive_size:
            raise ArchiveValidationError(
                "Archive exceeds the maximum allowed compressed size."
            )

        file_count = 0
        directory_count = 0
        total_compressed = 0
        total_uncompressed = 0

        normalized_paths: set[str] = set()
        file_paths: set[str] = set()
        entries: list[str] = []

        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()

            if len(infos) > self.limits.max_files:
                raise ArchiveValidationError(
                    "Archive contains too many entries."
                )

            for info in infos:
                original_name = info.orig_filename

                if not original_name:
                    raise ArchiveValidationError(
                        "Archive contains an empty filename."
                    )

                if "\x00" in original_name:
                    raise ArchiveValidationError(
                        "Archive contains a filename with a null byte."
                    )

                normalized_name = self._validate_path(original_name)

                is_directory = info.is_dir()

                if normalized_name in normalized_paths:
                    raise ArchiveValidationError(
                        f"Duplicate archive path: {original_name}"
                    )

                # Reject paths that collide on case-insensitive filesystems.
                collision_key = normalized_name.casefold()

                if collision_key in {
                    path.casefold() for path in normalized_paths
                }:
                    raise ArchiveValidationError(
                        f"Case-insensitive path collision: {original_name}"
                    )

                # A file cannot also be a parent directory.
                parts = PurePosixPath(normalized_name).parts

                for index in range(1, len(parts)):
                    parent = "/".join(parts[:index])

                    if parent in file_paths:
                        raise ArchiveValidationError(
                            f"File is used as a directory: {parent}"
                        )

                if not is_directory:
                    prefix = normalized_name.rstrip("/") + "/"

                    if any(
                        existing.startswith(prefix)
                        for existing in file_paths
                    ):
                        raise ArchiveValidationError(
                            f"File conflicts with an existing child path: "
                            f"{original_name}"
                        )

                self._validate_entry_type(info, is_directory)

                if info.flag_bits & 0x1:
                    raise ArchiveValidationError(
                        f"Encrypted ZIP entries are not supported: "
                        f"{original_name}"
                    )

                if info.file_size < 0 or info.compress_size < 0:
                    raise ArchiveValidationError(
                        f"Invalid file size: {original_name}"
                    )

                if info.file_size > self.limits.max_file_size:
                    raise ArchiveValidationError(
                        f"File exceeds the maximum allowed size: "
                        f"{original_name}"
                    )

                if not is_directory:
                    file_count += 1

                    if (
                        info.file_size > 0
                        and info.compress_size == 0
                    ):
                        raise ArchiveValidationError(
                            f"Invalid compression size: {original_name}"
                        )

                    if info.compress_size > 0:
                        ratio = (
                            info.file_size / info.compress_size
                        )

                        if ratio > self.limits.max_compression_ratio:
                            raise ArchiveValidationError(
                                f"Compression ratio exceeds the limit: "
                                f"{original_name}"
                            )

                    file_paths.add(normalized_name)

                else:
                    directory_count += 1

                normalized_paths.add(normalized_name)

                total_compressed += info.compress_size
                total_uncompressed += info.file_size

                if (
                    total_uncompressed
                    > self.limits.max_total_uncompressed
                ):
                    raise ArchiveValidationError(
                        "Archive exceeds the maximum total extracted size."
                    )

                entries.append(normalized_name)

            # Check CRC integrity after structural and size checks.
            corrupted_entry = archive.testzip()

            if corrupted_entry is not None:
                raise ArchiveValidationError(
                    f"Archive integrity check failed: {corrupted_entry}"
                )

        return ArchiveValidationResult(
            archive_path=os.path.abspath(archive_path),
            file_count=file_count,
            directory_count=directory_count,
            compressed_size=total_compressed,
            uncompressed_size=total_uncompressed,
            entries=tuple(entries),
        )

    @staticmethod
    def _validate_path(name: str) -> str:
        """
        Validate a ZIP entry path using cross-platform path rules.
        """

        # Treat backslashes as separators to prevent Windows traversal.
        name = name.replace("\\", "/")

        if name.startswith("/"):
            raise ArchiveValidationError(
                f"Absolute paths are not allowed: {name}"
            )

        if name.startswith("//"):
            raise ArchiveValidationError(
                f"UNC paths are not allowed: {name}"
            )

        if re.match(r"^[a-zA-Z]:", name):
            raise ArchiveValidationError(
                f"Windows drive paths are not allowed: {name}"
            )

        path = PurePosixPath(name)

        if not path.parts:
            raise ArchiveValidationError(
                "Archive contains an invalid path."
            )

        if any(part in ("", ".", "..") for part in name.split("/")):
            # A trailing slash is allowed for directory entries.
            parts = name.rstrip("/").split("/")

            if any(part in ("", ".", "..") for part in parts):
                raise ArchiveValidationError(
                    f"Unsafe archive path: {name}"
                )

        if path.is_absolute():
            raise ArchiveValidationError(
                f"Absolute paths are not allowed: {name}"
            )

        return str(path)

    @staticmethod
    def _validate_entry_type(
        info: zipfile.ZipInfo,
        is_directory: bool,
    ) -> None:
        """
        Reject symbolic links, devices, sockets, and other special entries.
        """

        unix_mode = info.external_attr >> 16
        file_type = stat.S_IFMT(unix_mode)

        allowed_types = {
            0,
            stat.S_IFREG,
            stat.S_IFDIR,
        }

        if file_type not in allowed_types:
            raise ArchiveValidationError(
                f"Unsupported filesystem entry type: {info.filename}"
            )

        if file_type == stat.S_IFDIR and not is_directory:
            raise ArchiveValidationError(
                f"Invalid directory entry: {info.filename}"
            )

        if file_type == stat.S_IFREG and is_directory:
            raise ArchiveValidationError(
                f"Invalid regular file entry: {info.filename}"
            )
