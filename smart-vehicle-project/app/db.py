import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def database_path():
    return Path(os.getenv('DATABASE_PATH', 'data/vehicles.sqlite3'))


@contextmanager
def connect(write=False):
    db = sqlite3.connect(database_path(), timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        if write:
            db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def migrate():
    database_path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version TEXT PRIMARY KEY)')
        for file in sorted((Path(__file__).resolve().parent.parent / 'migrations').glob('*.sql')):
            if not db.execute('SELECT 1 FROM schema_migrations WHERE version=?', (file.name,)).fetchone():
                # One atomic script: schema and version are committed together.
                version = file.name.replace("'", "''")
                db.executescript('BEGIN IMMEDIATE;\n' + file.read_text() +
                                 f"\nINSERT INTO schema_migrations VALUES ('{version}');\nCOMMIT;")
