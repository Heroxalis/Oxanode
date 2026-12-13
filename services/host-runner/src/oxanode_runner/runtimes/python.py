from __future__ import annotations
import tomllib

from pathlib import Path

from ..applications.enums import RuntimeType
from .base import RuntimeAdapter, RuntimeDetection


class PythonRuntime(RuntimeAdapter):
    runtime_type = RuntimeType.PYTHON

    COMMON_ENTRYPOINTS = (
        "main.py",
        "app.py",
        "run.py",
        "server.py",
        "bot.py",
        "__main__.py",
    )

    MANIFESTS = (
        "pyproject.toml",
        "requirements.txt",
        "setup.py",
    )

    def detect(self, application_path: Path) -> RuntimeDetection:
        present_manifests = [
            name
            for name in self.MANIFESTS
            if (application_path / name).is_file()
        ]

        if not present_manifests:
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                reason="No Python project manifest was found.",
            )

        pyproject_path = application_path / "pyproject.toml"

        if pyproject_path.is_file():
            try:
                with pyproject_path.open("rb") as file:
                    pyproject = tomllib.load(file)

            except (OSError, tomllib.TOMLDecodeError) as exc:
                return RuntimeDetection(
                    runtime=self.runtime_type,
                    detected=False,
                    confidence=0.0,
                    manifest="pyproject.toml",
                    reason=f"Invalid pyproject.toml: {exc}",
                )

            if not isinstance(pyproject, dict):
                return RuntimeDetection(
                    runtime=self.runtime_type,
                    detected=False,
                    confidence=0.0,
                    manifest="pyproject.toml",
                    reason="pyproject.toml must contain a TOML table.",
                )

        entrypoint = self._find_entrypoint(application_path)

        if pyproject_path.is_file():
            manifest = "pyproject.toml"
            install_command = "python -m pip install ."

        elif (application_path / "requirements.txt").is_file():
            manifest = "requirements.txt"
            install_command = (
                "python -m pip install -r requirements.txt"
            )

        else:
            manifest = "setup.py"
            install_command = "python -m pip install ."

        startup_command = (
            f"python {entrypoint}"
            if entrypoint
            else None
        )

        reason = (
            "Python project detected using supported project metadata."
        )

        if startup_command is None:
            reason += (
                " No recognized Python entrypoint was found."
            )

        return RuntimeDetection(
            runtime=self.runtime_type,
            detected=True,
            confidence=1.0 if entrypoint else 0.85,
            manifest=manifest,
            entrypoint=entrypoint,
            startup_command=startup_command,
            install_command=install_command,
            reason=reason,
        )

    @classmethod
    def _find_entrypoint(
        cls,
        application_path: Path,
    ) -> str | None:
        for name in cls.COMMON_ENTRYPOINTS:
            candidate = application_path / name

            if candidate.is_file() and not candidate.is_symlink():
                return name

        return None