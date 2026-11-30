"""Opt-in connectivity and write test for a dedicated PostgreSQL test database."""
from __future__ import annotations

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.main import create_app
from app.models import AuditEvent, Customer, Draft, Payment, Transaction


POSTGRES_TEST_URL = os.getenv("ORBIT_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(
    not POSTGRES_TEST_URL,
    reason="Set ORBIT_TEST_POSTGRES_URL to a dedicated PostgreSQL test database.",
)


def test_postgresql_connectivity_migration_auth_and_transaction_flow():
    app = create_app(POSTGRES_TEST_URL)
    assert app.state.engine.dialect.name == "postgresql"
    email = f"pg-{uuid4()}@example.test"
    password = "postgres-integration-password"
    with TestClient(app, raise_server_exceptions=False) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["database"] == "ok"
        assert inspect(app.state.engine).has_table("alembic_version")

        registration = client.post("/api/auth/register", json={
            "email": email,
            "password": password,
            "business_name": "PostgreSQL integration",
            "business_type": "RETAIL",
            "interface_language": "en",
            "spoken_languages": ["en"],
            "preferences": {},
        })
        assert registration.status_code == 201, registration.text
        client.headers["X-CSRF-Token"] = client.cookies.get("orbit_csrf")
        assert client.get("/api/auth/me").status_code == 200

        business_id = registration.json()["business"]["id"]
        customer_id = str(uuid4())
        with app.state.session_factory.begin() as session:
            session.add(Customer(id=customer_id, business_id=business_id, name="Asha Stores"))

        receipt_transcript = (
            "\u0906\u091c \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 "
            "\u0939\u092e\u0947\u0902 1020 \u0930\u0941\u092a\u090f \u092e\u093f\u0932\u0947 \u0939\u0948\u0902"
        )
        interpretation = client.post("/api/voice/interpret", json={
            "transcript": receipt_transcript, "language": "hi", "locale": "hi-IN",
        })
        assert interpretation.status_code == 200, interpretation.text
        receipt_fields = interpretation.json()["fields"]
        assert interpretation.json()["intent"] == "CUSTOMER_RECEIPT"
        assert receipt_fields["customer_id"] == customer_id
        assert receipt_fields["amount_paise"] == 102_000
        assert receipt_fields["business_date"]
        assert interpretation.json()["source_transcript"] == receipt_transcript
        assert receipt_fields["unallocated_classification"] is None
        with app.state.session_factory() as session:
            assert session.scalar(select(Payment.id).where(Payment.business_id == business_id)) is None

        receipt_draft_response = client.post("/api/drafts", json={
            "intent": "CUSTOMER_RECEIPT",
            "fields": {
                **receipt_fields,
                "source_transcript": receipt_transcript,
                "source_language": "hi",
                "recognition_locale": "hi-IN",
                "unallocated_classification": "UNALLOCATED",
            },
        })
        assert receipt_draft_response.status_code == 201, receipt_draft_response.text
        receipt_draft = receipt_draft_response.json()
        assert receipt_draft["status"] == "READY"
        receipt_confirmed = client.post(f"/api/drafts/{receipt_draft['id']}/confirm", json={
            "expected_version": receipt_draft["version"],
            "payload_hash": receipt_draft["payload_hash"],
        })
        assert receipt_confirmed.status_code == 201, receipt_confirmed.text
        saved_receipt = receipt_confirmed.json()["record"]
        assert saved_receipt["customer_id"] == customer_id
        assert saved_receipt["amount_paise"] == 102_000
        with app.state.session_factory() as session:
            saved_row = session.get(Payment, saved_receipt["id"])
            assert saved_row is not None
            assert saved_row.business_id == business_id
            assert saved_row.unallocated_classification == "UNALLOCATED"
            saved_draft = session.get(Draft, receipt_draft["id"])
            assert saved_draft.fields["source_transcript"] == receipt_transcript

        draft_response = client.post("/api/drafts", json={
            "intent": "EXPENSE",
            "fields": {
                "amount_paise": 5_500,
                "description": "PostgreSQL integration expense",
                "business_date": "2026-11-29",
            },
        })
        assert draft_response.status_code == 201, draft_response.text
        draft = draft_response.json()
        confirmed = client.post(f"/api/drafts/{draft['id']}/confirm", json={
            "expected_version": draft["version"],
            "payload_hash": draft["payload_hash"],
        })
        assert confirmed.status_code == 201, confirmed.text
        assert confirmed.json()["record"]["total_paise"] == 5_500
        retry = client.post(f"/api/drafts/{draft['id']}/confirm", json={
            "expected_version": draft["version"],
            "payload_hash": draft["payload_hash"],
        })
        assert retry.status_code == 201
        assert retry.json()["record"]["id"] == confirmed.json()["record"]["id"]
        assert client.get("/api/dashboard/summary").json()["expense_total_paise"] == 5_500
        assert len(client.get("/api/transactions?type=EXPENSE").json()["items"]) == 1

        with app.state.session_factory() as session:
            event = session.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc())).first()
            assert event is not None
            event.action = "TAMPER_ATTEMPT"
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

        suffix = uuid4().hex
        trigger_name = f"orbit_test_fail_{suffix}"
        function_name = f"orbit_test_fn_{suffix}"
        with app.state.engine.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE FUNCTION {function_name}() RETURNS trigger LANGUAGE plpgsql AS $$ "
                "BEGIN IF NEW.description = 'ROLLBACK_CHECK' THEN "
                "RAISE EXCEPTION 'integration rollback probe'; END IF; RETURN NEW; END; $$"
            )
            connection.exec_driver_sql(
                f"CREATE TRIGGER {trigger_name} BEFORE INSERT ON transactions "
                f"FOR EACH ROW EXECUTE FUNCTION {function_name}()"
            )
        try:
            failed_draft_response = client.post("/api/drafts", json={
                "intent": "EXPENSE",
                "fields": {
                    "amount_paise": 7_700,
                    "description": "ROLLBACK_CHECK",
                    "business_date": "2026-11-29",
                },
            })
            assert failed_draft_response.status_code == 201
            failed_draft = failed_draft_response.json()
            failed_write = client.post(f"/api/drafts/{failed_draft['id']}/confirm", json={
                "expected_version": failed_draft["version"],
                "payload_hash": failed_draft["payload_hash"],
            })
            assert failed_write.status_code == 500
            with app.state.session_factory() as session:
                assert session.get(Draft, failed_draft["id"]).status == "READY"
                assert session.scalar(select(Transaction.id).where(
                    Transaction.description == "ROLLBACK_CHECK"
                )) is None
        finally:
            with app.state.engine.begin() as connection:
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger_name} ON transactions")
                connection.exec_driver_sql(f"DROP FUNCTION IF EXISTS {function_name}()")

    # New engine and session prove committed data and credentials survive app restart.
    restarted_app = create_app(POSTGRES_TEST_URL)
    with TestClient(restarted_app) as restarted:
        login = restarted.post("/api/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200
        restarted.headers["X-CSRF-Token"] = restarted.cookies.get("orbit_csrf")
        assert restarted.get("/api/dashboard/summary").json()["expense_total_paise"] == 5_500
        assert len(restarted.get("/api/transactions?type=EXPENSE").json()["items"]) == 1
