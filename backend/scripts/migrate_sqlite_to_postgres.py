"""Copy an existing ORBIT SQLite database into an empty PostgreSQL database.

The SQLite source is backed up first and is never deleted. PostgreSQL writes
are one transaction; existing PostgreSQL records cause a safe refusal.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys

from sqlalchemy import MetaData, create_engine, func, insert, select
from sqlalchemy.engine import Engine

# Support both `python scripts/migrate_sqlite_to_postgres.py` and module execution.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import DATABASE_URL, build_engine, initialize_database
from app.models import Base


def _backup_sqlite(engine: Engine) -> Path:
    if not engine.url.database or engine.url.database == ":memory:":
        raise ValueError("The source must be a file-backed SQLite database.")
    source_path = Path(engine.url.database)
    if not source_path.is_absolute():
        source_path = Path.cwd() / source_path
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {source_path}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = source_path.with_name(f"{source_path.name}.pre-postgresql-{stamp}.bak")
    with sqlite3.connect(source_path) as source, sqlite3.connect(backup_path) as backup:
        source.backup(backup)
    return backup_path


def _copy_rows(source_engine: Engine, target_engine: Engine) -> dict[str, int]:
    source_metadata = MetaData()
    source_metadata.reflect(bind=source_engine)
    counts: dict[str, int] = {}
    target_tables = Base.metadata.sorted_tables

    with source_engine.connect() as source, target_engine.begin() as target:
        existing = {
            table.name: target.scalar(select(func.count()).select_from(table))
            for table in target_tables
        }
        populated = {name: count for name, count in existing.items() if count}
        if populated:
            raise RuntimeError(
                "PostgreSQL is not empty; refusing to merge or overwrite data: "
                + ", ".join(sorted(populated))
            )

        for target_table in target_tables:
            source_table = source_metadata.tables.get(target_table.name)
            if source_table is None:
                continue
            rows = source.execute(select(source_table)).mappings()
            copied = 0
            for source_row in rows:
                row = {
                    column.name: source_row[column.name]
                    for column in target_table.columns
                    if column.name in source_row
                }
                for column in target_table.columns:
                    if column.name in row:
                        continue
                    if column.name == "business_id":
                        row[column.name] = "demo-business"
                    elif column.default is not None and column.default.is_scalar:
                        row[column.name] = column.default.arg
                    elif column.default is not None and column.default.is_callable:
                        row[column.name] = column.default.arg()
                    elif not column.nullable and column.server_default is None:
                        raise RuntimeError(
                            f"Cannot migrate {target_table.name}: required column "
                            f"{column.name} is absent from SQLite."
                        )
                target.execute(insert(target_table).values(row))
                copied += 1
            counts[target_table.name] = copied
    return counts


def migrate(source_url: str, target_url: str = DATABASE_URL) -> tuple[Path, dict[str, int]]:
    source_engine = create_engine(source_url, connect_args={"check_same_thread": False})
    target_engine = build_engine(target_url)
    try:
        if source_engine.dialect.name != "sqlite":
            raise ValueError("The source URL must use SQLite.")
        if target_engine.dialect.name != "postgresql":
            raise ValueError("The target URL must use PostgreSQL.")
        backup_path = _backup_sqlite(source_engine)
        # Apply the existing data-preserving SQLite repairs only after the backup.
        initialize_database(source_engine)
        initialize_database(target_engine)
        return backup_path, _copy_rows(source_engine, target_engine)
    finally:
        source_engine.dispose()
        target_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="SQLite SQLAlchemy URL, for example sqlite:////legacy/orbit.db")
    parser.add_argument("--target", default=DATABASE_URL, help="PostgreSQL SQLAlchemy URL; defaults to PG* environment settings")
    args = parser.parse_args()
    try:
        backup_path, counts = migrate(args.source, args.target)
    except Exception as exc:
        print(f"Migration stopped safely: {exc}", file=sys.stderr)
        return 1
    print(f"SQLite backup retained at: {backup_path}")
    print("Rows copied to PostgreSQL:")
    for table, count in counts.items():
        print(f"  {table}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
