from __future__ import annotations

import json

from pathlib import Path

from ..applications.enums import RuntimeType
from .base import RuntimeAdapter, RuntimeDetection


class NodeJSRuntime(RuntimeAdapter):
    runtime_type = RuntimeType.NODEJS

    COMMON_ENTRYPOINTS = (
        "index.js",
        "server.js",
        "app.js",
        "main.js",
        "index.mjs",
        "server.mjs",
        "index.cjs",
        "server.cjs",
    )

    def detect(self, application_path: Path) -> RuntimeDetection:
        manifest_path = application_path / "package.json"

        if not manifest_path.is_file():
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                reason="package.json was not found.",
            )

        try:
            with manifest_path.open("r", encoding="utf-8") as file:
                manifest = json.load(file)

        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                manifest="package.json",
                reason=f"Invalid package.json: {exc}",
            )

        if not isinstance(manifest, dict):
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                manifest="package.json",
                reason="package.json must contain a JSON object.",
            )

        package_type = manifest.get("type")

        if package_type not in (None, "commonjs", "module"):
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                manifest="package.json",
                reason="Unsupported package.json module type.",
            )

        scripts = manifest.get("scripts", {})

        if not isinstance(scripts, dict):
            scripts = {}

        start_script = scripts.get("start")

        if start_script is not None and (
            not isinstance(start_script, str) or not start_script.strip()
        ):
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                manifest="package.json",
                reason="The start script must be a non-empty string.",
            )

        main = manifest.get("main")

        if main is not None and (
            not isinstance(main, str) or not main.strip()
        ):
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=False,
                confidence=0.0,
                manifest="package.json",
                reason="The main entry must be a non-empty string.",
            )

        entrypoint = None

        if isinstance(main, str) and main.strip():
            candidate = self._resolve_entrypoint(
                application_path,
                main,
            )

            if candidate is not None:
                entrypoint = candidate

        if entrypoint is None:
            for candidate_name in self.COMMON_ENTRYPOINTS:
                if (application_path / candidate_name).is_file():
                    entrypoint = candidate_name
                    break

        if isinstance(start_script, str) and start_script.strip():
            startup_command = "npm start"
        elif entrypoint:
            startup_command = f"node {entrypoint}"
        else:
            startup_command = None

        if startup_command is None:
            return RuntimeDetection(
                runtime=self.runtime_type,
                detected=True,
                confidence=0.85,
                manifest="package.json",
                reason=(
                    "Node.js project detected, but no startup script "
                    "or recognized entrypoint was found."
                ),
            )

        return RuntimeDetection(
            runtime=self.runtime_type,
            detected=True,
            confidence=1.0,
            manifest="package.json",
            entrypoint=entrypoint,
            startup_command=startup_command,
            install_command="npm install",
            reason="Valid Node.js project manifest found.",
        )

    @staticmethod
    def _resolve_entrypoint(
        application_path: Path,
        entrypoint: str,
    ) -> str | None:
        """
        Resolve a declared entrypoint without allowing paths outside
        the application directory.
        """

        candidate_path = (application_path / entrypoint).resolve()
        root_path = application_path.resolve()

        try:
            candidate_path.relative_to(root_path)
        except ValueError:
            return None

        if candidate_path.is_file():
            return candidate_path.relative_to(root_path).as_posix()

        return None