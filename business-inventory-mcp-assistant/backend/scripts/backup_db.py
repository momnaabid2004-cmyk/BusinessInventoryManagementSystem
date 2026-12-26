"""Consistent online backup of the SQLite databases.  Usage: python scripts/backup_db.py [folder]"""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402

settings = get_settings()
target = Path(sys.argv[1] if len(sys.argv) > 1 else "backups")
target.mkdir(parents=True, exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
sources = [Path(settings.sqlalchemy_url.removeprefix("sqlite:///")),
           settings.resolve_path(settings.checkpoint_db_path)]
for source in sources:
    if not source.exists():
        continue
    destination = target / f"{source.stem}-{stamp}.db"
    with sqlite3.connect(source) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)  # safe while the application is running
    check = sqlite3.connect(destination).execute("PRAGMA integrity_check").fetchone()[0]
    print(f"{destination}  integrity: {check}")
