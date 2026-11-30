"""Safe Alembic entry point for PostgreSQL schema initialization/upgrades."""
from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, UniqueConstraint, inspect

from .models import Base


def run_postgres_migrations(engine: Engine) -> None:
    if engine.dialect.name != "postgresql":
        raise RuntimeError("Versioned runtime migrations require PostgreSQL.")

    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "migrations"))

    # Legacy PostgreSQL installs predate Alembic. Stamp only when the existing
    # schema matches the current baseline; never create missing objects or
    # silently bless a partial/out-of-date schema.
    with engine.begin() as connection:
        inspector = inspect(connection)
        tables = set(inspector.get_table_names())
        if "alembic_version" in tables:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            return

        preexisting_tables = tables - {"alembic_version"}
        config.attributes["connection"] = connection
        if preexisting_tables:
            allocation_uniques = (
                inspector.get_unique_constraints("payment_allocations")
                if "payment_allocations" in tables else []
            )
            has_release_once_guard = any(
                tuple(item.get("column_names") or ()) == ("reverses_allocation_event_id",)
                for item in allocation_uniques
            )
            migration_context = MigrationContext.configure(
                connection,
                opts={"compare_type": True, "compare_server_default": False},
            )
            differences = compare_metadata(migration_context, Base.metadata)
            if has_release_once_guard:
                # The former model declared the same single-column unique rule
                # twice (an unnamed column constraint and this named constraint).
                # Some dialect inspectors expose only one copy. Accept only that
                # known duplicate when the live schema already enforces the rule.
                differences = [
                    difference for difference in differences
                    if not (
                        difference[0] in ("add_constraint", "remove_constraint")
                        and isinstance(difference[1], UniqueConstraint)
                        and tuple(column.name for column in difference[1].columns)
                        == ("reverses_allocation_event_id",)
                    )
                ]
            if differences:
                details = "; ".join(str(difference[0]) for difference in differences[:8])
                raise RuntimeError(
                    "Existing PostgreSQL schema does not match the initial Alembic "
                    f"revision; no changes were applied ({details}). Back up and "
                    "prepare a data-preserving migration before upgrading."
                )
            command.stamp(config, "head")
        else:
            command.upgrade(config, "head")
