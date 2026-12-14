
import os
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from .enums import ApplicationStatus, RuntimeType
from .models import ApplicationRecord


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def serialize_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None

    return value.isoformat()


def deserialize_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None

    return datetime.fromisoformat(value)


class ApplicationRegistry:
    """
    Persistent SQLite registry for Oxanode applications.
    """

    ALLOWED_UPDATE_FIELDS = {
        "name",
        "runtime",
        "status",
        "root_path",
        "environment_path",
        "entrypoint",
        "startup_command",
        "port",
        "pid",
        "last_started_at",
        "error_message",
        "process_created_at",
        "process_executable",
        "process_working_directory",
    }

    def __init__(self, db_path: str | Path | None = None):
        if db_path is None:
            data_dir = os.environ.get("OXANODE_DATA_DIR")

            if data_dir:
                db_path = Path(data_dir) / "oxanode.db"
            else:
                project_root = Path(__file__).resolve().parents[5]
                db_path = project_root / "data" / "oxanode.db"

        self.db_path = Path(db_path).expanduser().resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.initialize()
        self._migrate_process_identity()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            self.db_path,
            timeout=10.0,
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """
        Create the application registry table if it does not exist.
        """

        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    runtime TEXT NOT NULL,
                    status TEXT NOT NULL,

                    root_path TEXT,
                    environment_path TEXT,
                    entrypoint TEXT,
                    startup_command TEXT,

                    port INTEGER,
                    pid INTEGER,

                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_started_at TEXT,

                    error_message TEXT,
                    
                    process_created_at REAL,
                    process_executable TEXT,
                    process_working_directory TEXT,

                    CHECK (port IS NULL OR port BETWEEN 1 AND 65535),
                    CHECK (pid IS NULL OR pid > 0)
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_applications_status
                ON applications(status)
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_applications_runtime
                ON applications(runtime)
                """
            )
            
    def _migrate_process_identity(self) -> None:
        """Add persistent process identity columns to existing databases."""

        required_columns = {
            "process_created_at": "REAL",
            "process_executable": "TEXT",
            "process_working_directory": "TEXT",
        }

        with self._connect() as connection:
            existing_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(applications)"
                ).fetchall()
            }

            for column, column_type in required_columns.items():
                if column not in existing_columns:
                    connection.execute(
                        f"ALTER TABLE applications "
                        f"ADD COLUMN {column} {column_type}"
                    )

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> ApplicationRecord:
        return ApplicationRecord(
            id=row["id"],
            name=row["name"],
            runtime=RuntimeType(row["runtime"]),
            status=ApplicationStatus(row["status"]),
            root_path=row["root_path"],
            environment_path=row["environment_path"],
            entrypoint=row["entrypoint"],
            startup_command=row["startup_command"],
            port=row["port"],
            pid=row["pid"],
            created_at=deserialize_datetime(row["created_at"]),
            updated_at=deserialize_datetime(row["updated_at"]),
            last_started_at=deserialize_datetime(
                row["last_started_at"]
            ),
            error_message=row["error_message"],
            process_created_at=row["process_created_at"],
            process_executable=row["process_executable"],
            process_working_directory=row["process_working_directory"],
        )

    @staticmethod
    def _validate_name(name: str) -> str:
        name = name.strip()

        if not name:
            raise ValueError("Application name cannot be empty.")

        if len(name) > 128:
            raise ValueError(
                "Application name cannot exceed 128 characters."
            )

        return name

    @staticmethod
    def _validate_port(port: int | None) -> None:
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("Port must be between 1 and 65535.")

    @staticmethod
    def _validate_pid(pid: int | None) -> None:
        if pid is not None and pid <= 0:
            raise ValueError("PID must be a positive integer.")

    def create(
        self,
        name: str,
        runtime: RuntimeType = RuntimeType.UNKNOWN,
        status: ApplicationStatus = ApplicationStatus.PENDING,
    ) -> ApplicationRecord:
        """
        Register a new application.
        """

        name = self._validate_name(name)

        if not isinstance(runtime, RuntimeType):
            runtime = RuntimeType(runtime)

        if not isinstance(status, ApplicationStatus):
            status = ApplicationStatus(status)

        application_id = str(uuid4())
        timestamp = utc_now()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO applications (
                    id,
                    name,
                    runtime,
                    status,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    application_id,
                    name,
                    runtime.value,
                    status.value,
                    serialize_datetime(timestamp),
                    serialize_datetime(timestamp),
                ),
            )

        return self.get(application_id)

    def get(self, application_id: str) -> ApplicationRecord | None:
        """
        Retrieve an application by its ID.
        """

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM applications
                WHERE id = ?
                """,
                (application_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_record(row)

    def list_applications(
        self,
        status: ApplicationStatus | None = None,
        runtime: RuntimeType | None = None,
    ) -> list[ApplicationRecord]:
        """
        List applications with optional status and runtime filters.
        """

        query = "SELECT * FROM applications"
        conditions = []
        parameters = []

        if status is not None:
            if not isinstance(status, ApplicationStatus):
                status = ApplicationStatus(status)

            conditions.append("status = ?")
            parameters.append(status.value)

        if runtime is not None:
            if not isinstance(runtime, RuntimeType):
                runtime = RuntimeType(runtime)

            conditions.append("runtime = ?")
            parameters.append(runtime.value)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY created_at DESC"

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [self._row_to_record(row) for row in rows]

    def update(
        self,
        application_id: str,
        **changes,
    ) -> ApplicationRecord:
        """
        Update an existing application record.

        Optional fields can be explicitly cleared by passing None.
        """

        if not changes:
            raise ValueError("No update fields provided.")

        invalid_fields = set(changes) - self.ALLOWED_UPDATE_FIELDS

        if invalid_fields:
            raise ValueError(
                f"Unsupported update fields: {', '.join(sorted(invalid_fields))}"
            )

        if "name" in changes:
            if changes["name"] is None:
                raise ValueError("Application name cannot be None.")

            changes["name"] = self._validate_name(changes["name"])

        if "runtime" in changes:
            changes["runtime"] = RuntimeType(
                changes["runtime"]
            ).value

        if "status" in changes:
            changes["status"] = ApplicationStatus(
                changes["status"]
            ).value

        if "port" in changes:
            self._validate_port(changes["port"])

        if "pid" in changes:
            self._validate_pid(changes["pid"])

        if "last_started_at" in changes:
            changes["last_started_at"] = serialize_datetime(
                changes["last_started_at"]
            )
            
        if "process_created_at" in changes:
            value = changes["process_created_at"]

            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value <= 0
            ):
                raise ValueError(
                    "Process creation time must be a positive number."
                )

        changes["updated_at"] = serialize_datetime(utc_now())

        assignments = ", ".join(
            f"{field} = ?" for field in changes
        )

        values = list(changes.values())
        values.append(application_id)

        with self._connect() as connection:
            cursor = connection.execute(
                f"""
                UPDATE applications
                SET {assignments}
                WHERE id = ?
                """,
                values,
            )

            if cursor.rowcount == 0:
                raise LookupError(
                    f"Application not found: {application_id}"
                )

        return self.get(application_id)

    def delete(self, application_id: str) -> bool:
        """
        Delete an application registry record.

        This does NOT delete the application's files.
        """

        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM applications
                WHERE id = ?
                """,
                (application_id,),
            )

        return cursor.rowcount > 0

    def count(self) -> int:
        """
        Return the total number of registered applications.
        """

        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM applications"
            ).fetchone()

        return row["total"]
