from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select

from app.models import Business


def test_initial_migration_upgrades_and_refuses_to_drop_existing_data(tmp_path):
    database_path = tmp_path / "migration.db"
    engine = create_engine(f"sqlite:///{database_path}")
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path}")
    try:
        command.upgrade(config, "head")
        command.check(config)
        with engine.begin() as connection:
            connection.execute(Business.__table__.insert().values(
                id="preserve-this-business",
                name="Migration safety fixture",
                business_type="RETAIL",
                interface_language="en",
                spoken_languages=["en"],
                preferences={},
            ))

        with pytest.raises(RuntimeError, match="Refusing to downgrade"):
            command.downgrade(config, "base")

        with engine.connect() as connection:
            assert connection.scalar(select(Business.id)) == "preserve-this-business"
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
    finally:
        engine.dispose()
