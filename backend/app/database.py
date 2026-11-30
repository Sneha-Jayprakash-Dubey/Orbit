from __future__ import annotations

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from collections.abc import Generator

from sqlalchemy import Engine, URL, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request

from .models import (
    Base,
    Business,
    BusinessMembership,
    Customer,
    Product,
    Supplier,
)
from .schema_migrations import run_postgres_migrations

def default_database_url() -> str:
    """Build a PostgreSQL URL from PG* settings without URL-escaping mistakes."""
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("PGUSER", "orbit"),
        password=os.getenv("PGPASSWORD"),
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "orbit"),
    ).render_as_string(hide_password=False)


def normalize_database_url(url: str) -> str:
    """Use the installed psycopg 3 driver for provider-supplied PostgreSQL URLs."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL") or default_database_url())


def build_engine(url: str) -> Engine:
    options: dict = {"future": True}
    url = normalize_database_url(url)
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False, "timeout": 30}
    elif os.getenv("VERCEL"):
        # Each serverless instance should reuse at most one database connection.
        options.update({"pool_size": 1, "max_overflow": 0, "pool_pre_ping": True})
    engine = create_engine(url, **options)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def initialize_database(engine: Engine) -> None:
    if engine.dialect.name not in ("sqlite", "postgresql"):
        raise RuntimeError(f"Unsupported database dialect: {engine.dialect.name}")
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
        _migrate_existing_demo_records(engine)
        _migrate_nullable_item_prices(engine)
    else:
        run_postgres_migrations(engine)
    immutable_tables = (
        "audit_events",
        "payment_allocations",
        "transaction_reversals",
        "payment_reversals",
        "stock_movements",
    )
    if engine.dialect.name == "sqlite":
        with engine.begin() as connection:
            for table in immutable_tables:
                connection.execute(text(
                    f"CREATE TRIGGER IF NOT EXISTS prevent_{table}_update "
                    f"BEFORE UPDATE ON {table} BEGIN "
                    "SELECT RAISE(ABORT, 'append-only record'); END"
                ))
                connection.execute(text(
                    f"CREATE TRIGGER IF NOT EXISTS prevent_{table}_delete "
                    f"BEFORE DELETE ON {table} BEGIN "
                    "SELECT RAISE(ABORT, 'append-only record'); END"
                ))
    else:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE OR REPLACE FUNCTION orbit_prevent_immutable_change() "
                "RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
                "RAISE EXCEPTION 'append-only record' USING ERRCODE = 'integrity_constraint_violation'; "
                "END; $$"
            )
            for table in immutable_tables:
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS prevent_{table}_change ON {table}")
                connection.exec_driver_sql(
                    f"CREATE TRIGGER prevent_{table}_change BEFORE UPDATE OR DELETE ON {table} "
                    "FOR EACH ROW EXECUTE FUNCTION orbit_prevent_immutable_change()"
                )
    seed_demo_data(engine)


def _sqlite_file(engine: Engine) -> Path | None:
    if not engine.url.database or engine.url.database == ":memory:":
        return None
    path = Path(str(engine.url.database))
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _migrate_nullable_item_prices(engine: Engine) -> None:
    """Allow an explicitly stated line total and quantity without inventing a rate."""
    if engine.dialect.name != "sqlite":
        return

    with engine.connect() as connection:
        columns = list(connection.execute(text("PRAGMA table_info(transaction_items)")))
        price_column = next((row for row in columns if row[1] == "unit_price_paise"), None)
        if price_column is None or not price_column[3]:
            return

    sqlite_path = _sqlite_file(engine)
    if sqlite_path is not None and sqlite_path.exists():
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = sqlite_path.with_name(
            f"{sqlite_path.name}.pre-nullable-item-price-{timestamp}.bak"
        )
        source = sqlite3.connect(str(sqlite_path))
        destination = sqlite3.connect(str(backup_path))
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        try:
            with connection.begin():
                connection.exec_driver_sql(
                    "CREATE TABLE transaction_items_new ("
                    "id VARCHAR(36) NOT NULL PRIMARY KEY, "
                    "business_id VARCHAR(36) NOT NULL REFERENCES businesses(id), "
                    "transaction_id VARCHAR(36) NOT NULL REFERENCES transactions(id), "
                    "product_id VARCHAR(36) NOT NULL REFERENCES products(id), "
                    "quantity_milli INTEGER NOT NULL CHECK (quantity_milli > 0), "
                    "unit_price_paise INTEGER CHECK "
                    "(unit_price_paise IS NULL OR unit_price_paise > 0), "
                    "line_total_paise INTEGER NOT NULL CHECK (line_total_paise > 0))"
                )
                connection.exec_driver_sql(
                    "INSERT INTO transaction_items_new "
                    "(id,business_id,transaction_id,product_id,quantity_milli,unit_price_paise,line_total_paise) "
                    "SELECT id,business_id,transaction_id,product_id,quantity_milli,unit_price_paise,line_total_paise "
                    "FROM transaction_items"
                )
                connection.exec_driver_sql("DROP TABLE transaction_items")
                connection.exec_driver_sql(
                    "ALTER TABLE transaction_items_new RENAME TO transaction_items"
                )
                connection.exec_driver_sql(
                    "CREATE INDEX ix_transaction_items_business_id ON transaction_items (business_id)"
                )
                connection.exec_driver_sql(
                    "CREATE INDEX ix_transaction_items_transaction_id ON transaction_items (transaction_id)"
                )
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
        violations = list(connection.exec_driver_sql("PRAGMA foreign_key_check"))
        if violations:
            raise RuntimeError(f"Nullable item-price migration left foreign-key violations: {violations}")



def _migrate_existing_demo_records(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return
    owned_tables = (
        "customers", "suppliers", "products", "transactions", "transaction_items",
        "payments", "payment_allocations", "stock_movements", "transaction_reversals",
        "payment_reversals", "drafts", "actions", "audit_events", "idempotency_results",
    )
    with engine.begin() as connection:
        missing_columns: dict[str, list[str]] = {}
        for table in owned_tables:
            columns = {row[1] for row in connection.execute(text(f"PRAGMA table_info({table})"))}
            if "business_id" not in columns:
                missing_columns[table] = ["business_id"]

        if not missing_columns:
            # A current schema needs no legacy backfill. In particular, a new
            # registration database must remain empty until a real user creates
            # a business; never manufacture an unowned demo business.
            return

        sqlite_path = _sqlite_file(engine)
        if sqlite_path is not None and sqlite_path.exists():
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup_path = sqlite_path.with_name(f"{sqlite_path.name}.pre-business-migration-{timestamp}.bak")
            source = sqlite3.connect(str(sqlite_path))
            destination = sqlite3.connect(str(backup_path))
            try:
                source.backup(destination)
            finally:
                destination.close()
                source.close()

        demo = connection.execute(
            text("SELECT id FROM businesses WHERE id='demo-business' LIMIT 1")
        ).first()
        if demo is None:
            connection.execute(text(
                "INSERT INTO businesses "
                "(id,name,business_type,interface_language,spoken_languages,preferences,created_at) "
                "VALUES ('demo-business','Migrated ORBIT Business','UNSPECIFIED','en','[]','{}',:now)"
            ), {"now": datetime.now(timezone.utc).isoformat()})

        before_counts = {}
        for table in owned_tables:
            before_counts[table] = connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()

        immutable_tables = (
            "audit_events", "payment_allocations", "transaction_reversals",
            "payment_reversals", "stock_movements",
        )
        for table in immutable_tables:
            connection.execute(text(f"DROP TRIGGER IF EXISTS prevent_{table}_update"))
            connection.execute(text(f"DROP TRIGGER IF EXISTS prevent_{table}_delete"))

        for table in owned_tables:
            columns = {row[1] for row in connection.execute(text(f"PRAGMA table_info({table})"))}
            if "business_id" not in columns:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN business_id VARCHAR(36)"))
            connection.execute(text(f"UPDATE {table} SET business_id='demo-business' WHERE business_id IS NULL"))

        for table in owned_tables:
            after = connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
            if after != before_counts[table]:
                raise RuntimeError(f"Business migration changed row count for {table}")


def seed_demo_data(engine: Engine) -> None:
    return


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session(request: Request) -> Generator[Session, None, None]:
    factory = request.app.state.session_factory
    with factory() as session:
        yield session
