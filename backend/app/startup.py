from alembic import command
from alembic.config import Config
from sqlalchemy import text

from .config import BACKEND_DIR
from .database import engine

MIGRATION_LOCK_NAME = "ych_arch_schema_migration"
MIGRATION_LOCK_TIMEOUT_SECONDS = 300


def upgrade_database() -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("prepend_sys_path", str(BACKEND_DIR))

    with engine.connect() as lock_connection:
        acquired = lock_connection.scalar(
            text("SELECT GET_LOCK(:lock_name, :timeout)"),
            {
                "lock_name": MIGRATION_LOCK_NAME,
                "timeout": MIGRATION_LOCK_TIMEOUT_SECONDS,
            },
        )
        if acquired != 1:
            raise RuntimeError(
                "Could not acquire the database migration lock within "
                f"{MIGRATION_LOCK_TIMEOUT_SECONDS} seconds"
            )

        try:
            command.upgrade(config, "head")
        finally:
            lock_connection.execute(
                text("SELECT RELEASE_LOCK(:lock_name)"),
                {"lock_name": MIGRATION_LOCK_NAME},
            )
