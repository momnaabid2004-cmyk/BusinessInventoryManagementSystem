"""Create or upgrade the database schema with Alembic.  Usage: python scripts/init_db.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.core.config import BACKEND_DIR  # noqa: E402


def upgrade() -> None:
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


if __name__ == "__main__":
    upgrade()
    print("Database schema is up to date")
