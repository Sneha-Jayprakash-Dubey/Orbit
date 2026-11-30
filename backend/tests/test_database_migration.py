from __future__ import annotations

import pytest
from sqlalchemy import select

from app.database import build_engine, initialize_database
from app.models import Base, Business
from scripts.migrate_sqlite_to_postgres import _copy_rows


def test_sqlite_copy_preserves_source_rows_and_refuses_nonempty_target(tmp_path):
    source = build_engine(f"sqlite:///{tmp_path / 'source.db'}")
    target = build_engine(f"sqlite:///{tmp_path / 'target.db'}")
    try:
        initialize_database(source)
        with source.begin() as connection:
            connection.execute(Business.__table__.insert().values(
                id="migration-business",
                name="Migration fixture",
                business_type="RETAIL",
                interface_language="en",
                spoken_languages=["en"],
                preferences={},
            ))
        # Fresh source and target schemas contain no synthetic business rows.
        Base.metadata.create_all(target)
        copied = _copy_rows(source, target)
        assert copied["businesses"] == 1
        with target.connect() as connection:
            assert connection.scalar(select(Business.id).where(Business.id == "migration-business"))
            assert connection.scalar(select(Business.id).where(Business.id == "demo-business")) is None
        with source.connect() as connection:
            assert connection.scalar(select(Business.id).where(Business.id == "migration-business"))
        with pytest.raises(RuntimeError, match="not empty"):
            _copy_rows(source, target)
    finally:
        source.dispose()
        target.dispose()
