from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.main import create_app
from app.database import _migrate_nullable_item_prices, build_engine, default_database_url, initialize_database
from app.models import (
    Action,
    AuditEvent,
    AuthSession,
    Business,
    Customer,
    Draft,
    Payment,
    PaymentAllocation,
    Product,
    StockMovement,
    Transaction,
    TransactionReversal,
    Supplier,
)
from app.services import line_total_paise, parse_amount_paise, parse_quantity_milli, resolve_business_date


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}")
    with TestClient(app) as test_client:
        registered = test_client.post("/api/auth/register", json={
            "email": "owner@example.test",
            "password": "test-password-123",
            "business_name": "Test Business",
            "business_type": "RETAIL",
            "interface_language": "en",
            "spoken_languages": ["en"],
            "preferences": {},
        })
        assert registered.status_code == 201, registered.text
        test_client.headers.update({
            "X-CSRF-Token": test_client.cookies.get("orbit_csrf"),
        })
        business_id = registered.json()["business"]["id"]
        factory = test_client.app.state.session_factory
        with factory.begin() as session:
            session.add_all([
                Customer(id="cust_asha", business_id=business_id, name="Asha Stores"),
                Customer(id="cust_kiran", business_id=business_id, name="Kiran Mart"),
                Supplier(id="supp_north", business_id=business_id, name="North Supply"),
                Supplier(id="supp_city", business_id=business_id, name="City Wholesale"),
                Product(id="prod_rice", business_id=business_id, name="rice", unit_label="kg", sku="DEMO-RICE"),
                Product(id="prod_tea", business_id=business_id, name="tea", unit_label="box", sku="DEMO-TEA"),
            ])
        yield test_client


def create_record(client: TestClient, intent: str, fields: dict) -> dict:
    response = client.post("/api/drafts", json={"intent": intent, "fields": fields})
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["status"] == "READY", draft
    result = client.post(
        f"/api/drafts/{draft['id']}/confirm",
        json={"expected_version": draft["version"], "payload_hash": draft["payload_hash"]},
    )
    assert result.status_code == 201, result.text
    return result.json()["record"]


def target_versions(client: TestClient, *ids: str) -> dict[str, int]:
    factory = client.app.state.session_factory
    with factory() as session:
        result = {}
        for record_id in ids:
            row = session.get(Transaction, record_id) or session.get(Payment, record_id)
            result[record_id] = row.version
        return result


def test_legacy_business_backfill_creates_backup_and_preserves_rows(tmp_path):
    database_path = tmp_path / "legacy.db"
    with sqlite3.connect(database_path) as legacy:
        legacy.execute(
            "CREATE TABLE customers (id VARCHAR(36) PRIMARY KEY, name VARCHAR(120) NOT NULL)"
        )
        legacy.executemany(
            "INSERT INTO customers (id, name) VALUES (?, ?)",
            [("legacy-1", "Old Customer"), ("legacy-2", "Second Old Customer")],
        )

    engine = build_engine(f"sqlite:///{database_path}")
    try:
        initialize_database(engine)
        with engine.connect() as connection:
            customers = connection.execute(
                text("SELECT id, name, business_id FROM customers ORDER BY id")
            ).all()
            business_id = connection.execute(
                text("SELECT id FROM businesses WHERE id='demo-business'")
            ).scalar_one()
        backups = list(tmp_path.glob("legacy.db.pre-business-migration-*.bak"))
        assert len(backups) == 1
        assert [(row.id, row.name) for row in customers] == [
            ("legacy-1", "Old Customer"),
            ("legacy-2", "Second Old Customer"),
        ]
        assert {row.business_id for row in customers} == {business_id}
        with sqlite3.connect(backups[0]) as backup:
            assert backup.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 2
            assert "business_id" not in {
                row[1] for row in backup.execute("PRAGMA table_info(customers)")
            }

        initialize_database(engine)
        with engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM customers")).scalar_one() == 2
        assert len(list(tmp_path.glob("legacy.db.pre-business-migration-*.bak"))) == 1
    finally:
        engine.dispose()


def test_unified_ledger_includes_saved_sales_and_receipts_with_server_filters(client):
    sale = create_record(client, "SALE", {"customer_id": "cust_asha", "total_paise": 125000,
        "business_date": "2026-11-15", "items": []})
    receipt = create_record(client, "CUSTOMER_RECEIPT", {"customer_id": "cust_asha",
        "amount_paise": 50000, "business_date": "2026-11-16",
        "unallocated_classification": "UNALLOCATED"})
    response = client.get("/api/ledger", params={"customer_id": "cust_asha", "from_date": "2026-11-01",
        "to_date": "2026-11-30"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 2
    assert {row["type"] for row in data["items"]} == {"SALE", "CUSTOMER_RECEIPT"}
    unpaid = client.get("/api/ledger", params={"type": "SALE", "status": "UNPAID",
        "customer_id": "cust_asha"}).json()["items"]
    assert [row["id"] for row in unpaid] == [sale["id"]]
    assert unpaid[0]["outstanding_paise"] == 125000
    assert all(row["id"] != receipt["id"] for row in unpaid)


def test_business_assistant_uses_scoped_persisted_data_and_separates_receipt_from_sale(client):
    sale = create_record(client, "SALE", {"customer_id": "cust_asha", "total_paise": 250000,
        "business_date": "2026-11-05", "items": []})
    create_record(client, "CUSTOMER_RECEIPT", {"customer_id": "cust_asha",
        "amount_paise": 50000, "business_date": "2026-11-06",
        "unallocated_classification": "UNALLOCATED"})
    sales = client.post("/api/business-assistant/query", json={"question": "How much did I sell this month?"})
    assert sales.status_code == 200
    assert sales.json()["answer"]["total_paise"] == 250000
    assert sales.json()["transaction_types"] == ["SALE"]
    receipts = client.post("/api/business-assistant/query", json={"question": "How much did I receive today?"})
    assert receipts.status_code == 200
    assert receipts.json()["transaction_types"] == ["CUSTOMER_RECEIPT"]
    customer_balance = client.post("/api/business-assistant/query", json={
        "question": "How much does Asha Stores owe me?",
    })
    assert customer_balance.status_code == 200
    assert customer_balance.json()["answer"]["total_paise"] == 250000
    assert customer_balance.json()["records"][0]["id"] == sale["id"]
    purchase = create_record(client, "PURCHASE", {"supplier_id": "supp_north", "total_paise": 125000,
        "business_date": "2026-11-05", "items": []})
    supplier_balance = client.post("/api/business-assistant/query", json={
        "question": "How much do I owe suppliers?",
    })
    assert supplier_balance.status_code == 200
    assert supplier_balance.json()["answer"]["total_paise"] == 125000
    assert supplier_balance.json()["records"][0]["id"] == purchase["id"]
    named_supplier_balance = client.post("/api/business-assistant/query", json={
        "question": "How much do I owe North Supply?",
    }).json()
    assert named_supplier_balance["answer"]["total_paise"] == 125000
    ambiguous = client.post("/api/business-assistant/query", json={"question": "Tell me something"})
    assert ambiguous.json()["status"] == "NEEDS_CLARIFICATION"
    unpaid_expenses = client.post("/api/business-assistant/query", json={
        "question": "What are my total unpaid expenses?",
    })
    assert unpaid_expenses.status_code == 200
    assert unpaid_expenses.json()["status"] == "NEEDS_CLARIFICATION"


def test_business_assistant_understands_common_hindi_questions(client):
    today = date.today().isoformat()
    create_record(client, "SALE", {"customer_id": "cust_asha", "total_paise": 125000,
        "business_date": today, "items": []})
    create_record(client, "EXPENSE", {"amount_paise": 35000, "business_date": today,
        "description": "Electricity"})
    create_record(client, "PURCHASE", {"supplier_id": "supp_north", "total_paise": 400000,
        "business_date": (date.today().replace(day=1) - timedelta(days=1)).replace(day=15).isoformat(),
        "items": []})
    create_record(client, "CUSTOMER_RECEIPT", {"customer_id": "cust_asha", "amount_paise": 50000,
        "business_date": today, "unallocated_classification": "UNALLOCATED"})

    cases = [
        ("\u0907\u0938 \u092e\u0939\u0940\u0928\u0947 \u092e\u0948\u0902\u0928\u0947 \u0915\u093f\u0924\u0928\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0915\u0940?", "SALE", 125000),
        ("\u0906\u091c \u092e\u0948\u0902\u0928\u0947 \u0915\u093f\u0924\u0928\u093e \u0916\u0930\u094d\u091a \u0915\u093f\u092f\u093e?", "EXPENSE", 35000),
        ("\u092a\u093f\u091b\u0932\u0947 \u092e\u0939\u0940\u0928\u0947 \u0915\u0940 \u0938\u092d\u0940 \u0916\u0930\u0940\u0926 \u0926\u093f\u0916\u093e\u090f\u0901", "PURCHASE", 400000),
        ("\u0906\u091c \u092e\u0941\u091d\u0947 \u0915\u093f\u0924\u0928\u093e \u092a\u0948\u0938\u093e \u092e\u093f\u0932\u093e?", "CUSTOMER_RECEIPT", 50000),
    ]
    for question, expected_type, expected_total in cases:
        response = client.post("/api/business-assistant/query", json={"question": question})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["status"] == "ANSWERED"
        assert result["transaction_types"] == [expected_type]
        assert result["answer"]["total_paise"] == expected_total
        assert len(result["records"]) == 1


def test_ledger_rejects_invalid_ranges(client):
    response = client.get("/api/ledger", params={"min_paise": 500, "max_paise": 100})
    assert response.status_code == 422


def test_default_database_configuration_uses_postgresql(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PGHOST", "db.example.test")
    monkeypatch.setenv("PGPORT", "5544")
    monkeypatch.setenv("PGDATABASE", "orbit_app")
    monkeypatch.setenv("PGUSER", "orbit_user")
    monkeypatch.setenv("PGPASSWORD", "test:p@ss")
    url = default_database_url()
    engine = build_engine(url)
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.url.host == "db.example.test"
        assert engine.url.port == 5544
        assert engine.url.database == "orbit_app"
        assert engine.url.username == "orbit_user"
        assert engine.url.password == "test:p@ss"
    finally:
        engine.dispose()


def propose_and_approve(client: TestClient, proposal: dict, key: str = "approval-1") -> tuple[dict, dict]:
    action_response = client.post("/api/actions/propose", json=proposal)
    assert action_response.status_code == 201, action_response.text
    action = action_response.json()
    body = {
        "payload_hash": action["payload_hash"],
        "expected_versions": action["target_versions"],
    }
    response = client.post(
        f"/api/actions/{action['id']}/approve",
        headers={"Idempotency-Key": key},
        json=body,
    )
    assert response.status_code == 200, response.text
    return action, response.json()


def test_interpretation_parses_all_five_intents_without_writing_records(client):
    commands = [
        ("sold ₹1,250 to Asha Stores on 2026-11-28", "SALE"),
        ("bought Rs 1,250 from North Supply on 2026-11-28", "PURCHASE"),
        ("expense ₹250 for delivery on 2026-11-28", "EXPENSE"),
        ("received ₹500 from Asha Stores on 2026-11-28", "CUSTOMER_RECEIPT"),
        ("paid INR 500 to North Supply on 2026-11-28", "SUPPLIER_PAYMENT"),
    ]
    for command, intent in commands:
        response = client.post("/api/voice/interpret", json={"transcript": command})
        assert response.status_code == 200, response.text
        assert response.json()["intent"] == intent
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Transaction.id)) is None
        assert session.scalar(select(Payment.id)) is None
        assert session.scalar(select(Draft.id)) is None


@pytest.mark.parametrize(("command", "expected_intent", "amount_paise", "party_field", "party_id"), [
    ("Asha Stores sent me Rs 1050 today.", "CUSTOMER_RECEIPT", 105_000, "customer_id", "cust_asha"),
    ("North Supply was paid Rs 500 today.", "SUPPLIER_PAYMENT", 50_000, "supplier_id", "supp_north"),
    ("To Asha Stores, I sold goods for Rs 300 today.", "SALE", 30_000, "customer_id", "cust_asha"),
    ("From North Supply I bought rice for Rs 450 today.", "PURCHASE", 45_000, "supplier_id", "supp_north"),
    ("For delivery, I spent Rs 250 today.", "EXPENSE", 25_000, None, None),
])
def test_intent_detection_is_not_limited_to_leading_action_verb(
    client, command, expected_intent, amount_paise, party_field, party_id
):
    response = client.post("/api/voice/interpret", json={"transcript": command})

    assert response.status_code == 200
    result = response.json()
    assert result["intent"] == expected_intent
    assert result["fields"]["amount_paise"] == amount_paise
    if "\u0906\u091c" in command:
        assert result["fields"]["business_date"] == resolve_business_date("today").isoformat()
    if party_field:
        assert result["fields"][party_field] == party_id
    if expected_intent == "EXPENSE":
        assert result["fields"]["description"] == "delivery"


def test_simple_purchase_note_keeps_description_and_requires_supplier_review(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "purchase of Rs 150 for milk",
    })

    assert response.status_code == 200, response.text
    parsed = response.json()
    assert parsed["intent"] == "PURCHASE"
    assert parsed["fields"]["amount_paise"] == 15_000
    assert parsed["fields"]["description"] == "milk"
    assert "supplier_id" in parsed["missing_fields"]

    reviewed = {
        **parsed["fields"],
        "supplier_id": "supp_north",
        "business_date": "2026-11-30",
        "purchase_payment_confirmed": True,
        "payment_made_paise": 0,
        "source_transcript": parsed["source_transcript"],
        "source_language": parsed["source_language"],
    }
    record = create_record(client, "PURCHASE", reviewed)
    assert record["type"] == "PURCHASE"
    assert record["total_paise"] == 15_000
    assert record["supplier_id"] == "supp_north"
    assert record["description"] == "milk"


def test_customer_sending_payment_is_detected_as_customer_receipt(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "Asha Stores sent me Rs 1050 today.",
    })

    assert response.status_code == 200
    assert response.json()["intent"] == "CUSTOMER_RECEIPT"
    assert response.json()["fields"].get("amount_paise") == 105_000
    assert response.json()["fields"]["customer_id"] == "cust_asha"
    assert response.json()["fields"]["business_date"] == resolve_business_date("today").isoformat()


def test_we_got_amount_from_customer_is_detected_without_saving(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "We got Rs 1000 from Asha stores.",
        "locale": "en-IN",
    })

    assert response.status_code == 200
    result = response.json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == 100_000
    assert result["fields"]["customer_id"] == "cust_asha"
    assert result["fields"].get("business_date") is None
    assert "unallocated_classification" in result["missing_fields"]
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Payment.id)) is None
        assert session.scalar(select(Draft.id)) is None


def test_we_got_customer_payment_can_be_reviewed_and_confirmed_once(client):
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "We got Rs 1000 from Asha stores.",
        "locale": "en-IN",
    }).json()
    assert interpretation["intent"] == "CUSTOMER_RECEIPT"

    # These are explicit review choices, not inferred by the interpreter.
    fields = {
        **interpretation["fields"],
        "business_date": "2026-11-28",
        "unallocated_classification": "UNALLOCATED",
    }
    payment = create_record(client, interpretation["intent"], fields)
    assert payment["type"] == "CUSTOMER_RECEIPT"
    assert payment["customer_id"] == "cust_asha"
    assert payment["amount_paise"] == 100_000
    assert len(client.get("/api/payments").json()["items"]) == 1

    history = client.get("/api/payments").json()["items"]
    assert [item["id"] for item in history] == [payment["id"]]


def test_proposed_customer_receipt_confirms_atomically_after_explicit_choices(client):
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "We got Rs 1000 from Ramesh Stores.",
        "locale": "en-IN",
    }).json()
    assert interpretation["intent"] == "CUSTOMER_RECEIPT"
    assert interpretation["fields"]["proposed_customer"]["name"] == "Ramesh Stores"

    draft_fields = {
        **interpretation["fields"],
        "business_date": "2026-11-28",
        "unallocated_classification": "UNALLOCATED",
    }
    draft_response = client.post("/api/drafts", json={
        "intent": interpretation["intent"], "fields": draft_fields,
    })
    assert draft_response.status_code == 201
    draft = draft_response.json()
    assert draft["status"] == "READY"

    confirmed = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert confirmed.status_code == 201, confirmed.text
    record = confirmed.json()["record"]
    assert record["type"] == "CUSTOMER_RECEIPT"
    assert record["amount_paise"] == 100_000
    assert record["unallocated_classification"] == "UNALLOCATED"
    with client.app.state.session_factory() as session:
        customer = session.get(Customer, record["customer_id"])
        assert customer.name == "Ramesh Stores"
        assert session.scalar(select(Payment.id)) == record["id"]


def test_spoken_sale_total_with_unpriced_unknown_product_requires_review(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "Sold 2 kg of kaju katli for 1200 rupees.",
        "locale": "en-IN",
    })

    assert response.status_code == 200
    result = response.json()
    assert result["intent"] == "SALE"
    assert result["fields"]["amount_paise"] == 120_000
    assert result["fields"]["proposed_product"] == {
        "name": "kaju katli",
        "unit_label": "kg",
        "quantity_milli": 2000,
        "line_total_paise": 120_000,
    }
    # The parser preserves quantity and the stated line total without inventing a rate.
    assert result["fields"]["items"] == []
    assert any(item["reason"] == "unknown_product" for item in result["ambiguities"])
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Transaction.id)) is None
        assert session.scalar(select(Product.id).where(Product.name == "kaju katli")) is None


def test_unpriced_proposed_item_draft_confirms_quantity_total_and_history_once(client):
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "Sold 2 kg of kaju katli for 1200 rupees.",
        "locale": "en-IN",
    }).json()
    fields = {**interpretation["fields"], "business_date": "2026-11-28"}
    draft = client.post("/api/drafts", json={
        "intent": interpretation["intent"], "fields": fields,
    })
    assert draft.status_code == 201, draft.text
    assert draft.json()["status"] == "READY"
    assert draft.json()["fields"]["proposed_product"]["quantity_milli"] == 2000
    assert draft.json()["fields"]["proposed_product"]["line_total_paise"] == 120_000

    # Establish stock through a confirmed purchase; do not bypass sale stock controls.
    product = client.post("/api/products", json={"name": "kaju katli", "unit_label": "kg"})
    assert product.status_code == 201, product.text
    create_record(client, "PURCHASE", {
        "supplier_id": "supp_north",
        "business_date": "2026-11-28",
        "total_paise": 100_000,
        "items": [{
            "product_id": product.json()["id"],
            "quantity_milli": 2000,
            "unit_price_paise": 50_000,
            "line_total_paise": 100_000,
        }],
    })

    confirmed = client.post(f"/api/drafts/{draft.json()['id']}/confirm", json={
        "expected_version": draft.json()["version"],
        "payload_hash": draft.json()["payload_hash"],
    })
    assert confirmed.status_code == 201, confirmed.text
    record = confirmed.json()["record"]
    assert record["type"] == "SALE"
    assert record["total_paise"] == 120_000
    assert len(record["items"]) == 1
    assert record["items"][0]["quantity_milli"] == 2000
    assert record["items"][0]["unit_price_paise"] is None
    assert record["items"][0]["line_total_paise"] == 120_000
    sales = client.get("/api/transactions?type=SALE").json()["items"]
    assert len(sales) == 1
    assert sales[0]["items"][0]["quantity_milli"] == 2000
    assert sales[0]["items"][0]["unit_price_paise"] is None
    with client.app.state.session_factory() as session:
        movements = list(session.scalars(select(StockMovement).where(
            StockMovement.product_id == product.json()["id"]
        )))
        assert [(movement.direction, movement.quantity_milli) for movement in movements] == [
            ("IN", 2000), ("OUT", 2000),
        ]

    duplicate = client.post(f"/api/drafts/{draft.json()['id']}/confirm", json={
        "expected_version": draft.json()["version"],
        "payload_hash": draft.json()["payload_hash"],
    })
    assert duplicate.status_code == 201
    assert len(client.get("/api/transactions?type=SALE").json()["items"]) == 1


MULTILINGUAL_COMMANDS = [
    ("hi", "hi-IN", "2 किलो Kaju Katli 1200 रुपये में बेचा", "SALE", 120_000),
    ("hi", "hi-IN", "North Supply से 2 किलो Kaju Katli 1200 रुपये में खरीदा", "PURCHASE", 120_000),
    ("hi", "hi-IN", "डिलीवरी के लिए दो सौ रुपये खर्च किए", "EXPENSE", 20_000),
    ("hi", "hi-IN", "Asha Stores से एक हजार रुपये मिले", "CUSTOMER_RECEIPT", 100_000),
    ("hi", "hi-IN", "North Supply को पांच सौ रुपये दिए", "SUPPLIER_PAYMENT", 50_000),
    ("gu", "gu-IN", "2 કિલો Kaju Katli 1200 રૂપિયા માં વેચ્યો", "SALE", 120_000),
    ("gu", "gu-IN", "North Supply થી 2 કિલો Kaju Katli 1200 રૂપિયા માં ખરીદ્યું", "PURCHASE", 120_000),
    ("gu", "gu-IN", "delivery માટે બે સો રૂપિયા ખર્ચ કર્યો", "EXPENSE", 20_000),
    ("gu", "gu-IN", "Asha Stores થી એક હજાર રૂપિયા મળ્યા", "CUSTOMER_RECEIPT", 100_000),
    ("gu", "gu-IN", "North Supply ને પાંચ સો રૂપિયા ચૂકવ્યા", "SUPPLIER_PAYMENT", 50_000),
]


@pytest.mark.parametrize("language,locale,transcript,intent,amount", MULTILINGUAL_COMMANDS)
def test_language_aware_interpretation_keeps_source_and_extracts_fields(
    client, language, locale, transcript, intent, amount,
):
    response = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": language, "locale": locale,
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["intent"] == intent
    assert result["source_transcript"] == transcript
    assert result["source_language"] == language
    assert result["recognition_locale"] == locale
    fields = result["fields"]
    assert fields.get("amount_paise", fields.get("total_paise")) == amount
    if intent in ("SALE", "PURCHASE"):
        assert fields["proposed_product"]["name"] == "Kaju Katli"
        assert fields["proposed_product"]["quantity_milli"] == 2_000
        assert fields["proposed_product"]["line_total_paise"] == 120_000
    elif intent == "EXPENSE":
        assert fields["description"]
    elif intent == "CUSTOMER_RECEIPT":
        assert fields["customer_id"] == "cust_asha"
    elif intent == "SUPPLIER_PAYMENT":
        assert fields["supplier_id"] == "supp_north"
    assert client.get("/api/transactions").json()["items"] == []
    assert client.get("/api/payments").json()["items"] == []


@pytest.mark.parametrize(("language", "locale", "transcript", "intent", "amount", "party_key", "party_id"), [
    ("hi", "hi-IN", "\u0906\u091c \u0928\u094b\u091f \u0938\u092a\u094d\u0932\u093e\u0908 \u0915\u094b \u092a\u093e\u0901\u091a \u0938\u094c \u0930\u0941\u092a\u092f\u0947 \u0926\u093f\u090f", "SUPPLIER_PAYMENT", 50_000, "supplier_id", "supp_note_hi"),
    ("gu", "gu-IN", "\u0a86\u0a9c\u0ac7 \u0aa8\u0acb\u0a9f \u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0a88 \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 \u0aac\u0abe\u0ab0\u0ab8\u0acb \u0aaa\u0a9a\u0abe\u0ab8 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe\u0aa8\u0acb \u0aae\u0abe\u0ab2 \u0a96\u0ab0\u0ac0\u0aa6\u0acd\u0aaf\u0acb", "PURCHASE", 125_000, "supplier_id", "supp_note_gu"),
    ("gu", "gu-IN", "\u0a86\u0a9c\u0ac7 \u0a8f\u0a95 \u0a95\u0abf\u0ab2\u0acb \u0a95\u0abe\u0a9c\u0ac1 \u0a95\u0aa4\u0ab0\u0ac0 \u0aac\u0abe\u0ab0\u0ab8\u0acb \u0aaa\u0a9a\u0abe\u0ab8 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe\u0aae\u0abe\u0a82 \u0ab5\u0ac7\u0a9a\u0abe\u0a88 \u0a97\u0a88", "SALE", 125_000, None, None),
    ("en", "en-IN", "Paid 500 rupees to North Supply today", "SUPPLIER_PAYMENT", 50_000, "supplier_id", "supp_north"),
    ("en", "en-IN", "Sold one kg of kaju katli for 1250 rupees today", "SALE", 125_000, None, None),
])
def test_plain_language_transaction_examples_keep_classification_and_source(
    client, language, locale, transcript, intent, amount, party_key, party_id,
):
    business_id = client.get("/api/auth/me").json()["business"]["id"]
    with client.app.state.session_factory.begin() as session:
        if party_id == "supp_note_hi":
            session.add(Supplier(id=party_id, business_id=business_id, name="\u0928\u094b\u091f \u0938\u092a\u094d\u0932\u093e\u0908"))
        elif party_id == "supp_note_gu":
            session.add(Supplier(id=party_id, business_id=business_id, name="\u0aa8\u0acb\u0a9f \u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0a88"))

    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": language, "locale": locale,
    })
    assert result.status_code == 200, result.text
    parsed = result.json()
    fields = parsed["fields"]
    assert parsed["intent"] == intent
    assert parsed["source_transcript"] == transcript
    assert parsed["source_language"] == language
    assert parsed["recognition_locale"] == locale
    assert fields.get("amount_paise", fields.get("total_paise")) == amount
    assert fields.get("business_date")
    if party_key:
        assert fields[party_key] == party_id
    if transcript.startswith("Sold one kg"):
        assert fields["proposed_product"]["name"] == "kaju katli"
        assert fields["proposed_product"]["quantity_milli"] == 1_000
        assert fields["proposed_product"]["line_total_paise"] == amount
    if language == "gu" and intent == "SALE":
        assert fields.get("proposed_product"), parsed
        assert fields["proposed_product"]["quantity_milli"] == 1_000
        assert fields["proposed_product"]["line_total_paise"] == amount
    if intent in ("CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"):
        assert fields.get("unallocated_classification") is None
    assert client.get("/api/transactions").json()["items"] == []
    assert client.get("/api/payments").json()["items"] == []

    if intent == "SALE" and fields.get("proposed_product"):
        product_id = f"prod_voice_{language}"
        with client.app.state.session_factory.begin() as session:
            session.add(Product(
                id=product_id, business_id=business_id,
                name=fields["proposed_product"]["name"],
                unit_label=fields["proposed_product"]["unit_label"],
            ))
            session.add(StockMovement(
                business_id=business_id, product_id=product_id, direction="IN",
                quantity_milli=fields["proposed_product"]["quantity_milli"],
            ))

    reviewed_fields = {
        **fields,
        "source_transcript": transcript,
        "source_language": language,
        "recognition_locale": locale,
    }
    created = client.post("/api/drafts", json={"intent": intent, "fields": reviewed_fields})
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "INCOMPLETE"
    if intent == "SALE":
        reviewed_fields.update({
            "customer_id": "cust_asha",
            "sale_payment_confirmed": True,
            "payment_received_paise": 0,
        })
    elif intent == "PURCHASE":
        reviewed_fields.update({"purchase_payment_confirmed": True, "payment_made_paise": 0})
    else:
        reviewed_fields["unallocated_classification"] = "ADVANCE"
    updated = client.patch(f"/api/drafts/{draft['id']}", json={
        "expected_version": draft["version"], "fields": reviewed_fields,
    })
    assert updated.status_code == 200, updated.text
    draft = updated.json()
    assert draft["status"] == "READY"
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert saved.status_code == 201, saved.text
    if intent == "SALE":
        record = client.get("/api/transactions?type=SALE").json()["items"][0]
        assert record["total_paise"] == amount
        assert client.get("/api/dashboard/summary").json()["customer_receivables_paise"] == amount
    elif intent == "PURCHASE":
        record = client.get("/api/transactions?type=PURCHASE").json()["items"][0]
        assert record["total_paise"] == amount
        assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == amount
    else:
        record = client.get("/api/payments").json()["items"][0]
        assert record["amount_paise"] == amount
        assert record["unallocated_classification"] == "ADVANCE"
        assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == 0



def test_paid_purchase_confirmation_creates_linked_supplier_payment_atomically(client):
    fields = {
        "supplier_id": "supp_north",
        "amount_paise": 50000,
        "total_paise": 50000,
        "business_date": "2026-11-30",
        "purchase_payment_confirmed": True,
        "payment_made_paise": 50000,
        "source_transcript": "Paid 500 rupees to North Supply for a purchase today",
        "source_language": "en",
        "recognition_locale": "en-IN",
    }
    created = client.post("/api/drafts", json={"intent": "PURCHASE", "fields": fields})
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "READY"
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert saved.status_code == 201, saved.text

    with client.app.state.session_factory() as session:
        purchase = session.scalar(select(Transaction).where(Transaction.type == "PURCHASE"))
        payment = session.scalar(select(Payment).where(Payment.type == "SUPPLIER_PAYMENT"))
        allocation = session.scalar(select(PaymentAllocation).where(PaymentAllocation.payment_id == payment.id))
        assert purchase is not None and payment is not None and allocation is not None
        assert payment.supplier_id == purchase.supplier_id == "supp_north"
        assert payment.amount_paise == allocation.amount_paise == purchase.total_paise == 50000
        assert allocation.transaction_id == purchase.id
    assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == 0

def test_interpretation_keeps_language_and_recognition_locale_as_separate_metadata(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "received Rs 500 from Asha Stores",
        "language": "hi", "locale": "hi-IN",
    })
    assert response.status_code == 200
    result = response.json()
    assert result["source_language"] == "hi"
    assert result["recognition_locale"] == "hi-IN"

    invalid_locale = client.post("/api/voice/interpret", json={
        "transcript": "sold Rs 500", "language": "gu", "locale": "en-GB",
    })
    assert invalid_locale.status_code == 422


def test_nullable_item_price_migration_backs_up_and_preserves_links(tmp_path):
    database_path = tmp_path / "priced-items.db"
    with sqlite3.connect(database_path) as db:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE businesses (id VARCHAR(36) PRIMARY KEY);
            CREATE TABLE products (id VARCHAR(36) PRIMARY KEY);
            CREATE TABLE transactions (id VARCHAR(36) PRIMARY KEY);
            CREATE TABLE transaction_items (
                id VARCHAR(36) PRIMARY KEY,
                business_id VARCHAR(36) NOT NULL REFERENCES businesses(id),
                transaction_id VARCHAR(36) NOT NULL REFERENCES transactions(id),
                product_id VARCHAR(36) NOT NULL REFERENCES products(id),
                quantity_milli INTEGER NOT NULL CHECK (quantity_milli > 0),
                unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise > 0),
                line_total_paise INTEGER NOT NULL CHECK (line_total_paise > 0)
            );
            CREATE TABLE stock_movements (
                id VARCHAR(36) PRIMARY KEY,
                transaction_item_id VARCHAR(36) REFERENCES transaction_items(id)
            );
            INSERT INTO businesses VALUES ('biz');
            INSERT INTO products VALUES ('prod');
            INSERT INTO transactions VALUES ('txn');
            INSERT INTO transaction_items VALUES ('item','biz','txn','prod',2000,50000,100000);
            INSERT INTO stock_movements VALUES ('move','item');
        """)

    engine = build_engine(f"sqlite:///{database_path}")
    try:
        _migrate_nullable_item_prices(engine)
        with engine.begin() as connection:
            row = connection.execute(text(
                "SELECT id,quantity_milli,unit_price_paise,line_total_paise FROM transaction_items"
            )).one()
            assert tuple(row) == ("item", 2000, 50000, 100000)
            assert connection.execute(text(
                "SELECT transaction_item_id FROM stock_movements WHERE id='move'"
            )).scalar_one() == "item"
            assert connection.execute(text(
                "PRAGMA table_info(transaction_items)"
            )).all()[5][3] == 0
            connection.execute(text(
                "INSERT INTO transaction_items VALUES ('item-free','biz','txn','prod',2000,NULL,120000)"
            ))
            assert not connection.execute(text("PRAGMA foreign_key_check")).all()
        backups = list(tmp_path.glob("priced-items.db.pre-nullable-item-price-*.bak"))
        assert len(backups) == 1
        with sqlite3.connect(backups[0]) as backup:
            assert backup.execute("SELECT id,unit_price_paise FROM transaction_items").fetchall() == [
                ("item", 50000),
            ]
    finally:
        engine.dispose()


def test_conflicting_transaction_verbs_require_intent_clarification(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "I sold some goods and bought supplies for Rs 500 today.",
    })

    assert response.status_code == 200
    interpretation = response.json()
    assert interpretation["intent"] is None
    assert interpretation["field_resolution_status"] == "AMBIGUOUS"
    assert interpretation["ambiguities"][0]["reason"] == "ambiguous_intent"


def test_entity_resolution_normalizes_punctuation_and_whitespace(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "sold Rs 250 to Asha-Stores on today",
    })

    assert response.status_code == 200
    assert response.json()["fields"]["customer_id"] == "cust_asha"


@pytest.mark.parametrize("command", [
    "\u0906\u091c \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 \u0939\u092e\u0947\u0902 1000 \u0930\u0941\u092a\u090f \u092e\u093f\u0932\u0947 \u0939\u0948\u0902",
    "\u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 1000 \u0930\u0941\u092a\u092f\u0947 \u092e\u093f\u0932\u0947\u0964",
    "\u0906\u091c \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0928\u0947 1000 \u0930\u0941\u092a\u090f \u0926\u093f\u090f\u0964",
    "\u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930\u094d\u0938 \u0938\u0947 \u0939\u092e\u0947\u0902 \u20b91000 \u092a\u094d\u0930\u093e\u092a\u094d\u0924 \u0939\u0941\u090f\u0964",
])
def test_hindi_customer_receipt_matches_existing_customer_without_writing(client, command):
    response = client.post("/api/voice/interpret", json={
        "transcript": command, "language": "hi", "locale": "hi-IN",
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == 100_000
    assert result["fields"]["customer_id"] == "cust_asha"
    if "\u0906\u091c" in command:
        assert result["fields"]["business_date"] == resolve_business_date("today").isoformat()
    assert result["source_transcript"] == command
    assert result["fields"]["unallocated_classification"] is None
    assert "unallocated_classification" in result["missing_fields"]
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Payment.id)) is None


@pytest.mark.parametrize("command", [
    "\u0a86\u0ab6\u0abe \u0ab8\u0acd\u0a9f\u0acb\u0ab0 \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 \u0a85\u0aae\u0aa8\u0ac7 1000 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe.",
    "\u0a86\u0a9c\u0ac7 \u0a86\u0ab6\u0abe \u0ab8\u0acd\u0a9f\u0acb\u0ab0\u0ac7 1000 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe.",
])
def test_gujarati_customer_receipt_matches_existing_customer_without_writing(client, command):
    response = client.post("/api/voice/interpret", json={
        "transcript": command, "language": "gu", "locale": "gu-IN",
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == 100_000
    assert result["fields"]["customer_id"] == "cust_asha"
    assert result["source_transcript"] == command
    assert result["fields"]["unallocated_classification"] is None
    assert "unallocated_classification" in result["missing_fields"]


def test_receipt_matching_requires_selection_for_ambiguous_or_unknown_customer(client):
    factory = client.app.state.session_factory
    business_id = client.get("/api/auth/me").json()["business"]["id"]
    with factory.begin() as session:
        session.add(Customer(id="cust_asha_store", business_id=business_id, name="Asha Store"))
    ambiguous = client.post("/api/voice/interpret", json={
        "transcript": "\u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 1000 \u0930\u0941\u092a\u092f\u0947 \u092e\u093f\u0932\u0947",
        "language": "hi",
    }).json()
    assert ambiguous["intent"] == "CUSTOMER_RECEIPT"
    assert "customer_id" not in ambiguous["fields"]
    assert ambiguous["ambiguities"][0]["field"] == "counterparty"
    assert len(ambiguous["ambiguities"][0]["options"]) == 2

    unknown = client.post("/api/voice/interpret", json={
        "transcript": "\u0915\u093e\u0936\u0940 \u0938\u0947 1000 \u0930\u0941\u092a\u092f\u0947 \u092e\u093f\u0932\u0947",
        "language": "hi",
    }).json()
    assert unknown["intent"] == "CUSTOMER_RECEIPT"
    assert "customer_id" not in unknown["fields"]
    assert unknown["fields"]["proposed_customer"]["name"]
    assert "customer_id" in unknown["missing_fields"]


@pytest.mark.parametrize(("language", "locale", "transcript", "expected_amount", "customer"), [
    ("en", "en-IN", "received 1020 from Asha store today", 102_000, "cust_asha"),
    ("hi", "hi-IN", "\u0906\u091c \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 \u0939\u092e\u0947\u0902 1,020 \u0930\u0941\u092a\u090f \u092e\u093f\u0932\u0947 \u0939\u0948\u0902", 102_000, "cust_asha"),
    ("hi", "hi-IN", "\u092e\u0948\u0902 \u0938\u0941\u0928 \u0930\u0939\u093e \u0939\u0942\u0902 \u0906\u0938\u0928\u0938\u094b\u0932 \u0938\u0947 1020 \u092e\u093f\u0932 \u0917\u090f \u0939\u0948\u0902", 102_000, None),
    ("gu", "gu-IN", "\u0a86\u0a9c\u0ac7 Asha Stores \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 1,020 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe", 102_000, "cust_asha"),
])
def test_receipt_1020_cases_preserve_source_and_require_unknown_party_resolution(
    client, language, locale, transcript, expected_amount, customer,
):
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": language, "locale": locale,
    }).json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == expected_amount
    assert result["source_transcript"] == transcript
    assert result["source_language"] == language
    assert result["recognition_locale"] == locale
    if customer:
        assert result["fields"]["customer_id"] == customer
    else:
        assert "customer_id" not in result["fields"]
        assert result["fields"]["proposed_customer"]["name"] == "\u0906\u0938\u0928\u0938\u094b\u0932"


@pytest.mark.parametrize(("language", "locale", "transcript", "intent", "party_field", "party_id"), [
    ("hi", "hi-IN", "\u0930\u0941\u092a\u090f 1250 \u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 \u0938\u0947 \u0906\u091c \u092e\u093f\u0932\u0947", "CUSTOMER_RECEIPT", "customer_id", "cust_asha"),
    ("en", "en-IN", "I received Rs 1250 from Asha store today.", "CUSTOMER_RECEIPT", "customer_id", "cust_asha"),
    ("en", "en-IN", "I bought Rs 1250 from North supply today.", "PURCHASE", "supplier_id", "supp_north"),
])
def test_reported_1250_counterparty_commands_keep_canonical_amount_and_entity(
    client, language, locale, transcript, intent, party_field, party_id,
):
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": language, "locale": locale,
    }).json()
    assert result["intent"] == intent
    assert result["fields"]["amount_paise"] == 125_000
    assert result["fields"][party_field] == party_id
    assert result["fields"]["business_date"] == resolve_business_date("today").isoformat()
    assert result["source_transcript"] == transcript
    assert result["source_language"] == language
    assert result["recognition_locale"] == locale
    assert client.get("/api/transactions").json()["items"] == []
    assert client.get("/api/payments").json()["items"] == []

    created = client.post("/api/drafts", json={
        "intent": intent, "fields": result["fields"],
    })
    assert created.status_code == 201, created.text
    draft = created.json()
    if intent == "CUSTOMER_RECEIPT":
        assert draft["status"] == "INCOMPLETE"
        assert "unallocated_classification" in draft["missing_fields"]
        updated = client.patch(f"/api/drafts/{draft['id']}", json={
            "expected_version": draft["version"],
            "fields": {**draft["fields"], "unallocated_classification": "UNALLOCATED"},
        })
        assert updated.status_code == 200, updated.text
        draft = updated.json()
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert saved.status_code == 201, saved.text
    history = client.get("/api/payments" if intent == "CUSTOMER_RECEIPT" else "/api/transactions")
    record = history.json()["items"][0]
    persisted_amount = record["amount_paise"] if intent == "CUSTOMER_RECEIPT" else record["total_paise"]
    assert persisted_amount == 125_000
    dashboard = client.get("/api/dashboard/summary").json()
    metric = "customer_unallocated_paise" if intent == "CUSTOMER_RECEIPT" else "purchase_total_paise"
    assert dashboard[metric] == 125_000


def test_hindi_receipt_accepts_devanagari_digits_without_changing_amount(client):
    transcript = (
        "\u0930\u0941\u092a\u090f \u0967\u0968\u096b\u0966 "
        "\u0906\u0936\u093e \u0938\u094d\u091f\u094b\u0930 "
        "\u0938\u0947 \u0906\u091c \u092e\u093f\u0932\u0947"
    )
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": "hi", "locale": "hi-IN",
    }).json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == 125_000
    assert result["fields"]["customer_id"] == "cust_asha"
    assert result["source_transcript"] == transcript


@pytest.mark.parametrize("transcript", [
    "मैं सुन रहा हूं आशा स्टोर से आज रुपए 130 रुपए मिले",
    "आशा स्टोर से आज 130 रुपए मिले",
    "आज आशा स्टोर से 130 रुपये मिले",
    "आशा स्टोर से 130 रुपए आज मिले",
])
def test_hindi_receipt_accepts_natural_word_orders_and_saves_reviewed_record(client, transcript):
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": "hi", "locale": "hi-IN",
    }).json()

    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["fields"]["amount_paise"] == 13_000
    assert result["fields"]["customer_id"] == "cust_asha"
    assert result["fields"]["business_date"] == resolve_business_date("today").isoformat()
    assert result["source_transcript"] == transcript
    assert client.get("/api/payments").json()["items"] == []

    fields = {
        **result["fields"],
        "source_transcript": result["source_transcript"],
        "source_language": result["source_language"],
        "recognition_locale": result["recognition_locale"],
    }
    draft_response = client.post("/api/drafts", json={
        "intent": result["intent"], "fields": fields,
    })
    assert draft_response.status_code == 201, draft_response.text
    draft = draft_response.json()
    assert draft["status"] == "INCOMPLETE"
    assert "unallocated_classification" in draft["missing_fields"]

    reviewed = client.patch(f"/api/drafts/{draft['id']}", json={
        "expected_version": draft["version"],
        "fields": {**draft["fields"], "unallocated_classification": "UNALLOCATED"},
    })
    assert reviewed.status_code == 200, reviewed.text
    draft = reviewed.json()
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert saved.status_code == 201, saved.text

    payment = client.get("/api/payments").json()["items"][0]
    assert payment["amount_paise"] == 13_000
    assert payment["customer_id"] == "cust_asha"


def test_ambiguous_counterparty_name_is_retained_without_proposing_silent_creation(client):
    business_id = client.get("/api/auth/me").json()["business"]["id"]
    with client.app.state.session_factory.begin() as session:
        session.add(Customer(id="cust_asha_store", business_id=business_id, name="Asha Store"))
    result = client.post("/api/voice/interpret", json={
        "transcript": "received Rs 1250 from Asha store today.",
    }).json()
    assert result["fields"]["amount_paise"] == 125_000
    assert result["fields"]["counterparty_candidate"] == {
        "name": "Asha store", "entity_type": "CUSTOMER",
        "matches": [
            {"id": "cust_asha", "name": "Asha Stores"},
            {"id": "cust_asha_store", "name": "Asha Store"},
        ],
    }
    assert "customer_id" not in result["fields"]
    assert "proposed_customer" not in result["fields"]
    assert len(result["ambiguities"][0]["options"]) == 2


def test_misrecognized_gujarati_customer_is_not_phonetically_assigned(client):
    transcript = "\u0a86\u0a9c\u0ac7 Asha Chor \u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0 1,020 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe"
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript, "language": "gu", "locale": "gu-IN",
    }).json()
    assert result["intent"] == "CUSTOMER_RECEIPT"
    assert result["source_transcript"] == transcript
    assert "customer_id" not in result["fields"]
    assert result["fields"]["proposed_customer"]["name"] == "Asha Chor"
    assert any(item.get("reason") == "unknown_entity" for item in result["ambiguities"])


def test_retired_marathi_locale_is_rejected_by_interpretation_api(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "test", "language": "mr", "locale": "mr-IN",
    })
    assert response.status_code == 422


@pytest.mark.parametrize(("language", "number_words", "expected"), [
    ("hi", "\u090f\u0915 \u0939\u091c\u093e\u0930", "1000"),
    ("hi", "\u092a\u091a\u094d\u091a\u0940\u0938 \u0939\u091c\u093e\u0930", "25000"),
    ("gu", "\u0a8f\u0a95 \u0ab9\u0a9c\u0abe\u0ab0", "1000"),
    ("gu", "\u0aac\u0ac7 \u0ab2\u0abe\u0a96", "200000"),
])
def test_selected_language_number_words_normalize_only_amount_context(language, number_words, expected):
    from app.voice_normalization import normalize_transcript
    currency = "\u0930\u0941\u092a\u092f\u0947" if language == "hi" else "\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe"
    text = normalize_transcript(f"{number_words} {currency}", language)
    assert expected in text


def test_unknown_entity_requires_clarification_without_substitution(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "Unknown Market sent me Rs 1050 today.",
    })

    assert response.status_code == 200
    interpretation = response.json()
    assert interpretation["intent"] == "CUSTOMER_RECEIPT"
    assert "customer_id" not in interpretation["fields"]
    assert any(
        ambiguity.get("reason") == "unknown_entity"
        and ambiguity.get("candidate") == "Unknown Market"
        for ambiguity in interpretation["ambiguities"]
    )
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Payment.id)) is None


def test_walk_in_sale_does_not_require_customer_and_respects_untracked_stock(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "sold 2 packets of biscuits for 100 rupees today",
    })
    assert response.status_code == 200
    interpretation = response.json()
    assert interpretation["intent"] == "SALE"
    assert interpretation["fields"].get("customer_id") is None

    draft_response = client.post("/api/drafts", json={
        "intent": interpretation["intent"],
        "fields": interpretation["fields"],
    })
    assert draft_response.status_code == 201
    draft = draft_response.json()
    if draft["status"] == "READY":
        confirmed = client.post(f"/api/drafts/{draft['id']}/confirm", json={
            "expected_version": draft["version"],
            "payload_hash": draft["payload_hash"],
        })
        assert confirmed.status_code == 409
        assert confirmed.json()["error"]["code"] == "INSUFFICIENT_STOCK"


def test_unknown_customer_and_product_become_atomic_proposed_entities(client):
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "I sold 5 boxes kaju katli to Ramesh for 1250 rupees today",
    }).json()
    assert interpretation["intent"] == "SALE"
    assert interpretation["fields"]["proposed_customer"]["name"] == "Ramesh"
    assert interpretation["fields"]["proposed_product"]["name"] == "kaju katli"
    assert interpretation["fields"]["amount_paise"] == 125_000

    draft = client.post("/api/drafts", json={
        "intent": interpretation["intent"],
        "fields": interpretation["fields"],
    }).json()
    assert draft["status"] == "INCOMPLETE" or draft["status"] == "READY"
    if draft["status"] == "INCOMPLETE":
        draft["fields"]["business_date"] = draft["fields"].get("business_date") or "2026-11-28"
        draft = client.patch(f"/api/drafts/{draft['id']}", json={
            "expected_version": draft["version"],
            "fields": draft["fields"],
        }).json()

    if draft["status"] == "READY":
        # Establish stock using a confirmed purchase so sale validation remains active.
        product = client.post("/api/products", json={"name": "kaju katli", "unit_label": "boxes"})
        assert product.status_code == 201
        create_record(client, "PURCHASE", {
            "supplier_id": "supp_north",
            "business_date": "2026-11-28",
            "total_paise": 100_000,
            "items": [{
                "product_id": product.json()["id"],
                "quantity_milli": 5000,
                "unit_price_paise": 20_000,
                "line_total_paise": 100_000,
            }],
        })
        confirmed = client.post(f"/api/drafts/{draft['id']}/confirm", json={
            "expected_version": draft["version"],
            "payload_hash": draft["payload_hash"],
        })
        assert confirmed.status_code == 201
        assert confirmed.json()["record"]["items"][0]["unit_price_paise"] is None
        with client.app.state.session_factory() as session:
            assert session.scalar(select(Customer.id).where(Customer.name == "Ramesh")) is not None
            assert session.scalar(select(Product.id).where(Product.name == "kaju katli")) is not None


def test_empty_business_setup_and_entity_crud(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'empty.db'}"
    app = create_app(database_url)
    with TestClient(app) as empty:
        registered = empty.post("/api/auth/register", json={
            "email": "empty-owner@example.test",
            "password": "empty-password-123",
            "business_name": "Empty Shop",
            "business_type": "RETAIL",
            "interface_language": "en",
            "spoken_languages": ["en"],
            "preferences": {"recognition_language": "gu", "speech_language": "hi"},
        })
        assert registered.status_code == 201
        assert registered.json()["business"]["name"] == "Empty Shop"
        empty.headers.update({"X-CSRF-Token": empty.cookies.get("orbit_csrf")})
        invalid_registration = empty.post("/api/auth/register", json={
            "email": "unsupported-voice@example.test",
            "password": "empty-password-123",
            "business_name": "Unsupported Voice",
            "business_type": "RETAIL",
            "interface_language": "en",
            "spoken_languages": ["en"],
            "preferences": {"speech_language": "fr"},
        })
        assert invalid_registration.status_code == 422
        with empty.app.state.session_factory() as session:
            assert list(session.scalars(select(Business.name))) == ["Empty Shop"]
        assert registered.json()["business"]["preferences"] == {"recognition_language": "gu", "speech_language": "hi"}
        updated = empty.patch("/api/business", json={
            "preferences": {"recognition_language": "hi"},
        })
        assert updated.status_code == 200
        assert updated.json()["preferences"]["recognition_language"] == "hi"
        invalid_speech = empty.patch("/api/business", json={
            "preferences": {"speech_language": "fr"},
        })
        assert invalid_speech.status_code == 422
        invalid_spoken_language = empty.patch("/api/business", json={
            "spoken_languages": ["mr"],
        })
        assert invalid_spoken_language.status_code == 422
        assert empty.get("/api/customers").json()["items"] == []
        assert empty.get("/api/suppliers").json()["items"] == []
        assert empty.get("/api/products").json()["items"] == []
        assert empty.post("/api/customers", json={"name": "Walk-in Customer"}).status_code == 201
        assert empty.post("/api/suppliers", json={"name": "Local Supplier"}).status_code == 201
        assert empty.post("/api/products", json={
            "name": "Biscuit", "unit_label": "packet", "kind": "PRODUCT"
        }).status_code == 201
        assert empty.post("/api/products", json={
            "name": "Delivery", "unit_label": "job", "kind": "SERVICE"
        }).status_code == 201
        assert empty.post("/api/categories", json={"name": "Food"}).status_code == 201
        assert empty.post("/api/units", json={"name": "Packet", "symbol": "pkt"}).status_code == 201
        assert empty.post("/api/stores", json={"name": "Main Store", "address": "Main Road"}).status_code == 201
        me = empty.get("/api/auth/me").json()
        assert me["business"]["name"] == "Empty Shop"
        assert me["membership"]["role"] == "OWNER"

    restarted_app = create_app(database_url)
    with TestClient(restarted_app) as restarted:
        login = restarted.post("/api/auth/login", json={
            "email": "empty-owner@example.test", "password": "empty-password-123",
        })
        assert login.status_code == 200
        assert restarted.get("/api/auth/me").json()["business"]["preferences"][
            "recognition_language"
        ] == "hi"


def test_cross_business_entity_access_is_denied(client):
    second = client.post("/api/auth/register", json={
        "email": "second-owner@example.test",
        "password": "test-password-456",
        "business_name": "Second Business",
        "business_type": "RETAIL",
        "interface_language": "en",
        "spoken_languages": ["en"],
        "preferences": {},
    })
    assert second.status_code == 201
    created = client.post("/api/customers", json={"name": "Second Customer"})
    assert created.status_code == 201
    second_customer_id = created.json()["id"]

    login = client.post("/api/auth/login", json={
        "email": "owner@example.test",
        "password": "test-password-123",
    })
    assert login.status_code == 200
    customers = client.get("/api/customers").json()["items"]
    assert all(row["name"] != "Second Customer" for row in customers)
    assert client.patch(
        f"/api/customers/{second_customer_id}",
        json={"name": "Unauthorized Edit"},
    ).status_code == 404


def test_multiple_business_membership_requires_explicit_business_selection(client):
    first_business = client.get("/api/auth/me").json()["business"]["id"]
    second = client.post("/api/auth/register", json={
        "email": "multi-business@example.test",
        "password": "test-password-789",
        "business_name": "Second Shop",
        "business_type": "RETAIL",
        "interface_language": "en",
        "spoken_languages": ["en"],
        "preferences": {},
    })
    assert second.status_code == 201
    second_business = second.json()["business"]["id"]

    owner_login = client.post("/api/auth/login", json={
        "email": "owner@example.test",
        "password": "test-password-123",
    })
    assert owner_login.status_code == 200
    added = client.post("/api/business/memberships", json={
        "email": "multi-business@example.test",
        "role": "STAFF",
    })
    assert added.status_code == 201

    staff_login = client.post("/api/auth/login", json={
        "email": "multi-business@example.test",
        "password": "test-password-789",
    })
    assert staff_login.status_code == 200
    choices = staff_login.json()["memberships"]
    assert {item["business_id"] for item in choices} == {first_business, second_business}
    assert {item["business_name"] for item in choices} == {"Test Business", "Second Shop"}
    assert client.get("/api/auth/me").status_code == 409

    first = client.get("/api/auth/me", headers={"X-ORBIT-Business": first_business})
    second_context = client.get("/api/auth/me", headers={"X-ORBIT-Business": second_business})
    assert first.status_code == second_context.status_code == 200
    assert first.json()["business"]["id"] == first_business
    assert second_context.json()["business"]["id"] == second_business
    assert client.get("/api/auth/me", headers={"X-ORBIT-Business": "not-a-member"}).status_code == 403

    staff_headers = {"X-ORBIT-Business": first_business}
    assert client.get("/api/business/memberships", headers=staff_headers).status_code == 403
    assert client.post("/api/customers", json={"name": "Staff Must Not Add"}, headers=staff_headers).status_code == 403
    draft = client.post("/api/drafts", headers=staff_headers, json={
        "intent": "EXPENSE",
        "fields": {"amount_paise": 1500, "description": "fictional delivery", "business_date": "2026-11-28"},
    })
    assert draft.status_code == 201


def test_csrf_token_is_required_for_cookie_authenticated_writes(client):
    csrf_token = client.headers.pop("X-CSRF-Token")
    try:
        absent = client.post("/api/customers", json={"name": "No CSRF Header"})
    finally:
        client.headers["X-CSRF-Token"] = csrf_token
    assert absent.status_code == 403
    assert absent.json()["error"]["code"] == "CSRF_FAILED"
    missing = client.post("/api/customers", json={"name": "No CSRF"}, headers={"X-CSRF-Token": "wrong"})
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "CSRF_FAILED"
    cross_site = client.post("/api/customers", json={"name": "Cross Site"}, headers={
        "X-CSRF-Token": client.cookies.get("orbit_csrf"),
        "Origin": "https://attacker.invalid",
    })
    assert cross_site.status_code == 403
    assert client.post("/api/customers", json={"name": "Valid CSRF"}).status_code == 201


def test_login_rate_limit_and_valid_login(client):
    payload = {"email": "owner@example.test", "password": "incorrect-password"}
    for _ in range(4):
        assert client.post("/api/auth/login", json=payload).status_code == 401
    good = client.post("/api/auth/login", json={
        "email": "owner@example.test", "password": "test-password-123",
    })
    assert good.status_code == 200
    for _ in range(5):
        assert client.post("/api/auth/login", json=payload).status_code == 401
    limited = client.post("/api/auth/login", json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "900"


def test_login_rate_limit_survives_app_restart(client):
    database_url = str(client.app.state.engine.url)
    payload = {"email": "owner@example.test", "password": "incorrect-password"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=payload).status_code == 401
    restarted_app = create_app(database_url)
    with TestClient(restarted_app) as restarted:
        limited = restarted.post("/api/auth/login", json=payload)
        assert limited.status_code == 429


def test_expired_and_revoked_sessions_are_rejected(client):
    with client.app.state.session_factory.begin() as session:
        auth_session = session.scalar(select(AuthSession))
        auth_session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.get("/api/auth/me").status_code == 401
    login = client.post("/api/auth/login", json={
        "email": "owner@example.test", "password": "test-password-123",
    })
    assert login.status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_production_cookie_is_secure_and_local_cookie_is_not(tmp_path, monkeypatch):
    monkeypatch.setenv("ORBIT_ENV", "production")
    secure_app = create_app(f"sqlite:///{tmp_path / 'secure.db'}")
    with TestClient(secure_app) as secure_client:
        response = secure_client.post("/api/auth/register", json={
            "email": "secure@example.test", "password": "secure-test-password",
            "business_name": "Secure Test Shop", "business_type": "RETAIL",
            "interface_language": "en", "spoken_languages": ["en"], "preferences": {},
        })
        assert response.status_code == 201
        cookies = response.headers.get_list("set-cookie")
        assert any("orbit_session=" in item and "HttpOnly" in item and "Secure" in item for item in cookies)
        assert any("orbit_csrf=" in item and "Secure" in item for item in cookies)

    monkeypatch.setenv("ORBIT_ENV", "development")
    local_app = create_app(f"sqlite:///{tmp_path / 'local.db'}")
    with TestClient(local_app) as local_client:
        response = local_client.post("/api/auth/register", json={
            "email": "local@example.test", "password": "local-test-password",
            "business_name": "Local Test Shop", "business_type": "RETAIL",
            "interface_language": "en", "spoken_languages": ["en"], "preferences": {},
        })
        assert response.status_code == 201
        assert not any("orbit_session=" in item and "Secure" in item
                       for item in response.headers.get_list("set-cookie"))


def test_manual_entity_creation_rejects_normalized_duplicates(client):
    first = client.post("/api/customers", json={"name": "Ramesh Patel"})
    assert first.status_code == 201
    duplicate = client.post("/api/customers", json={"name": "Ramesh  Patel"})
    assert duplicate.status_code == 409

    product = client.post("/api/products", json={"name": "Kaju Katli", "unit_label": "box"})
    assert product.status_code == 201
    duplicate_product = client.post("/api/products", json={"name": "kaju katli", "unit_label": "kg"})
    assert duplicate_product.status_code == 409


def test_unknown_supplier_requires_clarification_without_substitution(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "Unknown Supply was paid Rs 500 today.",
    })

    assert response.status_code == 200
    interpretation = response.json()
    assert interpretation["intent"] == "SUPPLIER_PAYMENT"
    assert "supplier_id" not in interpretation["fields"]
    assert any(
        ambiguity.get("reason") == "unknown_entity"
        and ambiguity.get("candidate") == "Unknown Supply"
        for ambiguity in interpretation["ambiguities"]
    )
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Payment.id)) is None


def test_parser_reports_missing_fields_ambiguities_and_unsupported_structure(client):
    missing_date = client.post("/api/voice/interpret", json={
        "transcript": "sold Rs 250 to Asha Stores"
    }).json()
    assert missing_date["parse_status"] == "PARTIAL"
    assert "business_date" in missing_date["missing_fields"]

    ambiguous_customer_id = "cust_asha"
    with client.app.state.session_factory.begin() as session:
        business_id = session.scalar(select(Business.id))
        session.add(Customer(
            id="cust_asha_duplicate", business_id=business_id, name="Asha Stores"
        ))
    ambiguous = client.post("/api/voice/interpret", json={
        "transcript": "sold Rs 250 to Asha Stores on today"
    }).json()
    assert ambiguous["field_resolution_status"] == "AMBIGUOUS"
    assert ambiguous["ambiguities"][0]["field"] == "counterparty"

    unsupported_response = client.post("/api/voice/interpret", json={"transcript": "record a sale"})
    assert unsupported_response.status_code == 200
    unsupported = unsupported_response.json()
    assert unsupported["intent"] is None
    assert unsupported["parse_status"] == "UNSUPPORTED"
    assert unsupported["ambiguities"][0]["reason"] == "unsupported_command_structure"

    unsupported_language = client.post("/api/voice/interpret", json={
        "transcript": "आज Asha Stores से पैसे आए",
    }).json()
    assert unsupported_language["intent"] is None
    assert unsupported_language["ambiguities"][0]["reason"] == "unsupported_language"
    assert ambiguous_customer_id


def test_date_and_money_integer_arithmetic():
    assert parse_amount_paise("Rs 1,25,000.50") == 12_500_050
    assert parse_amount_paise("INR 1,250") == 125_000
    assert parse_amount_paise("Rs 125,000.50") == 12_500_050
    with pytest.raises(ValueError):
        parse_amount_paise("₹1,2,00")
    with pytest.raises(ValueError):
        parse_amount_paise("₹1.001")
    assert parse_quantity_milli("2.125") == 2125
    with pytest.raises(ValueError):
        parse_quantity_milli("2.0001")
    assert line_total_paise(500, 1) == 1
    assert line_total_paise(1500, 101) == 152
    instant = datetime(2026, 1, 1, 18, 40, tzinfo=timezone.utc)
    assert resolve_business_date("today", instant).isoformat() == "2026-01-02"
    assert resolve_business_date("yesterday", instant).isoformat() == "2026-01-01"
    assert resolve_business_date(None, instant) is None
    naive_utc_instant = datetime(2026, 1, 1, 18, 40)
    assert resolve_business_date("today", naive_utc_instant).isoformat() == "2026-01-02"
    assert resolve_business_date("28-11-2026").isoformat() == "2026-11-28"
    assert resolve_business_date("28 November 2026").isoformat() == "2026-11-28"
    assert resolve_business_date("November 28, 2026").isoformat() == "2026-11-28"
    assert resolve_business_date("31-11-2026") is None


@pytest.mark.parametrize(("date_phrase", "expected_date"), [
    ("today", "today"),
    ("on 2026-11-28", "2026-11-28"),
    ("on 28-11-2026", "2026-11-28"),
    ("on 28 November 2026", "2026-11-28"),
    ("on November 28, 2026", "2026-11-28"),
])
def test_interpretation_extracts_supported_date_variations(client, date_phrase, expected_date):
    response = client.post("/api/voice/interpret", json={
        "transcript": f"sold Rs 250 to Asha Stores {date_phrase}",
    })

    assert response.status_code == 200
    fields = response.json()["fields"]
    if expected_date == "today":
        assert fields["business_date"] == resolve_business_date("today").isoformat()
    else:
        assert fields["business_date"] == expected_date


def test_invalid_calendar_date_is_blocking_and_reported(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "sold Rs 250 to Asha Stores on 31-11-2026",
    })

    assert response.status_code == 200
    interpretation = response.json()
    assert "business_date" not in interpretation["fields"]
    assert "business_date" in interpretation["missing_fields"]
    assert any(item["reason"] == "invalid_date" for item in interpretation["ambiguities"])


@pytest.mark.parametrize(("command", "expected_paise"), [
    ("sold Rs 1250 to Asha Stores on today", 125_000),
    ("sold Rs 1250.50 to Asha Stores on today", 125_050),
    ("sold Rs 1,250 to Asha Stores on today", 125_000),
    ("sold Rs 125,000.50 to Asha Stores on today", 12_500_050),
    ("sold Rs 1,25,000 to Asha Stores on today", 12_500_000),
    ("sold Rs 1,25,000.50 to Asha Stores on today", 12_500_050),
    ("sold Rs 12,50,000 to Asha Stores on today", 125_000_000),
    ("sold INR 1,250 to Asha Stores on today", 125_000),
    ("sold ₹1,250 to Asha Stores on today", 125_000),
    ("sold 1 kg rice at Rs 1,250 each to Asha Stores on today", 125_000),
])
def test_interpret_api_extracts_exact_grouped_amounts(client, command, expected_paise):
    response = client.post("/api/voice/interpret", json={"transcript": command})
    assert response.status_code == 200
    assert response.json()["fields"]["total_paise"] == expected_paise
    assert response.json()["parse_status"] == "PARSED"


def test_unknown_product_unit_price_is_not_treated_as_transaction_total(client):
    response = client.post("/api/voice/interpret", json={
        "transcript": "Sold 2 kg turmeric at Rs 200 each to Asha Stores today.",
    })

    assert response.status_code == 200
    interpretation = response.json()
    assert interpretation["intent"] == "SALE"
    assert any(
        ambiguity.get("reason") == "unknown_product"
        and ambiguity.get("code") == "UNKNOWN_PRODUCT"
        and ambiguity.get("candidate") == "turmeric"
        for ambiguity in interpretation["ambiguities"]
    )
    assert "amount_paise" not in interpretation["fields"]
    assert "total_paise" not in interpretation["fields"]
    assert interpretation["fields"]["items"] == []
    assert len(interpretation["missing_fields"]) == len(set(interpretation["missing_fields"]))
    with client.app.state.session_factory() as session:
        assert session.scalar(select(Transaction.id)) is None
        assert session.scalar(select(Draft.id)) is None


@pytest.mark.parametrize(("language", "transcript"), [
    ("en", "Sold goods worth Rs 1200 to Asha Stores and received Rs 700."),
    ("en", "Sold goods worth Rs 1200 to Asha Stores and received Rs 1200."),
    ("gu", "આશા સ્ટોર્સને ૨ કિલો કાજુ કતલી ૧૨૦૦ રૂપિયામાં વેચી. તેણે ૭૦૦ રૂપિયા આપ્યા."),
    ("hi", "आशा स्टोर्स को 2 किलो काजू कतली 1200 रुपये में बेचा। उसने 700 रुपये दिए।"),
])
def test_sale_parser_separates_sale_and_explicit_payment_amount(client, language, transcript):
    result = client.post("/api/voice/interpret", json={
        "transcript": transcript,
        "language": language,
        "locale": {"en": "en-IN", "gu": "gu-IN", "hi": "hi-IN"}[language],
    }).json()

    assert result["intent"] == "SALE"
    fields = result["fields"]
    assert fields["amount_paise"] == 120_000
    assert fields["total_paise"] == 120_000
    assert fields["payment_received_paise"] == (120_000 if "received Rs 1200" in transcript else 70_000)
    if language in ("gu", "hi"):
        assert fields["proposed_product"]["quantity_milli"] == 2000
        assert fields["proposed_product"]["unit_label"] == "kg"
        assert fields["proposed_product"]["line_total_paise"] == 120_000
        assert fields.get("customer_id") or fields.get("proposed_customer")


def test_sale_without_explicit_payment_does_not_infer_receipt(client):
    result = client.post("/api/voice/interpret", json={
        "transcript": "Sold goods worth Rs 1200 to Asha Stores today.",
    }).json()
    assert result["intent"] == "SALE"
    assert result["fields"]["total_paise"] == 120_000
    assert "payment_received_paise" not in result["fields"]


def test_multiple_unlabelled_sale_amounts_require_clarification(client):
    result = client.post("/api/voice/interpret", json={
        "transcript": "Sold goods for Rs 1200 and another item for Rs 500 to Asha Stores today.",
    }).json()
    assert result["intent"] == "SALE"
    assert "total_paise" not in result["fields"]
    assert any(item["reason"] == "multiple_sale_amounts" for item in result["ambiguities"])


def test_sale_with_payment_mention_but_no_payment_amount_requires_clarification(client):
    result = client.post("/api/voice/interpret", json={
        "transcript": "Sold goods worth Rs 1200 to Asha Stores and received a payment.",
    }).json()
    assert result["intent"] == "SALE"
    assert result["fields"]["total_paise"] == 120_000
    assert "payment_received_paise" in result["missing_fields"]


def test_missing_quantity_for_a_stated_unit_requires_clarification(client):
    result = client.post("/api/voice/interpret", json={
        "transcript": "Sold kg rice for Rs 1200 to Asha Stores today.",
    }).json()
    assert result["fields"]["proposed_product"]["name"] == "rice"
    assert "quantity_milli" in result["missing_fields"]


@pytest.mark.parametrize(("spoken_payment", "expected_outstanding"), [
    ("received Rs 700", 50_000),
    ("received Rs 1200", 0),
    (None, 120_000),
])
def test_confirmed_sale_persists_only_explicit_payment_and_allocates_once(
    client, spoken_payment, expected_outstanding,
):
    create_record(client, "PURCHASE", {
        "supplier_id": "supp_north", "business_date": "2026-11-28", "total_paise": 100_000,
        "items": [{"product_id": "prod_rice", "quantity_milli": 4000,
                   "unit_price_paise": 25_000, "line_total_paise": 100_000}],
    })
    payment_sentence = f" and {spoken_payment}" if spoken_payment else ""
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": f"Sold 2 kg rice for Rs 1200 to Asha Stores{payment_sentence}.",
    }).json()
    assert interpretation["fields"]["total_paise"] == 120_000
    assert interpretation["fields"].get("payment_received_paise") == (
        {"received Rs 700": 70_000, "received Rs 1200": 120_000}.get(spoken_payment)
    )
    draft_fields = {**interpretation["fields"], "business_date": "2026-11-28"}
    draft_response = client.post("/api/drafts", json={"intent": "SALE", "fields": draft_fields})
    assert draft_response.status_code == 201, draft_response.text
    draft = draft_response.json()
    assert draft["status"] == "READY"
    first = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert first.status_code == 201, first.text
    assert first.json()["record"]["outstanding_paise"] == expected_outstanding
    second = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"], "payload_hash": draft["payload_hash"],
    })
    assert second.status_code == 201, second.text
    assert second.json()["record"]["id"] == first.json()["record"]["id"]
    assert len(client.get("/api/transactions?type=SALE").json()["items"]) == 1
    customer_receipts = [p for p in client.get("/api/payments").json()["items"]
                         if p["type"] == "CUSTOMER_RECEIPT"]
    assert len(customer_receipts) == (0 if spoken_payment is None else 1)
    if spoken_payment:
        expected_payment = 70_000 if spoken_payment.endswith("700") else 120_000
        assert customer_receipts[0]["amount_paise"] == expected_payment
        assert len(customer_receipts[0]["allocations"]) == 1


@pytest.mark.parametrize("command", [
    "sold Rs 10.001 to Asha Stores on today",
    "sold Rs 1,2,000 to Asha Stores on today",
    "sold Rs 12,50,00 to Asha Stores on today",
    "sold Rs 1,250abc to Asha Stores on today",
])
def test_invalid_amount_tokens_are_blocking_and_cannot_be_confirmed(client, command):
    interpretation = client.post("/api/voice/interpret", json={"transcript": command}).json()
    assert interpretation["fields"].get("invalid_amount") is True
    assert "amount_paise" not in interpretation["fields"]

    draft_response = client.post("/api/drafts", json={
        "intent": interpretation["intent"],
        "fields": interpretation["fields"],
    })
    assert draft_response.status_code == 201
    draft = draft_response.json()
    assert draft["status"] == "INCOMPLETE"
    confirmation = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"],
        "payload_hash": draft["payload_hash"],
    })
    assert confirmation.status_code == 422
    assert client.get("/api/transactions").json()["items"] == []


def test_invalid_stated_amount_on_item_command_cannot_create_confirmable_draft(client):
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "sold 2 kg rice at Rs 10 each to Asha Stores for Rs 10.001 on today",
    }).json()
    assert interpretation["fields"]["items"][0]["line_total_paise"] == 2000
    assert interpretation["fields"]["invalid_amount"] is True
    draft = client.post("/api/drafts", json={
        "intent": interpretation["intent"],
        "fields": interpretation["fields"],
    }).json()
    assert draft["status"] == "INCOMPLETE"
    assert client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"],
        "payload_hash": draft["payload_hash"],
    }).status_code == 422


def test_item_total_conflict_requires_explicit_resolution_and_reconciles(client):
    create_record(client, "PURCHASE", {
        "supplier_id": "supp_north",
        "business_date": "2026-11-28",
        "items": [{
            "product_id": "prod_rice",
            "quantity_milli": 5000,
            "unit_price_paise": 1000,
            "line_total_paise": 5000,
        }],
    })
    interpretation = client.post("/api/voice/interpret", json={
        "transcript": "sold 2 kg rice at Rs 10 each to Asha Stores for Rs 25 on today",
    }).json()
    fields = interpretation["fields"]
    assert fields["total_paise"] == 2000
    assert fields["stated_total_paise"] == 2500
    assert fields.get("item_total_resolution") is None

    draft = client.post("/api/drafts", json={
        "intent": interpretation["intent"],
        "fields": fields,
    }).json()
    assert draft["status"] == "INCOMPLETE"
    assert "resolve_item_total" in draft["missing_fields"]
    bypass = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"],
        "payload_hash": draft["payload_hash"],
    })
    assert bypass.status_code == 422
    assert [item["type"] for item in client.get("/api/transactions").json()["items"]] == ["PURCHASE"]

    use_stated_first = {**draft["fields"], "item_total_resolution": "USE_STATED_TOTAL"}
    unresolved = client.patch(f"/api/drafts/{draft['id']}", json={
        "expected_version": draft["version"],
        "fields": use_stated_first,
    }).json()
    assert unresolved["status"] == "INCOMPLETE"
    assert "resolve_item_total" in unresolved["missing_fields"]
    assert client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": unresolved["version"],
        "payload_hash": unresolved["payload_hash"],
    }).status_code == 422

    use_items = {**unresolved["fields"], "item_total_resolution": "USE_ITEM_TOTAL"}
    resolved = client.patch(f"/api/drafts/{draft['id']}", json={
        "expected_version": unresolved["version"],
        "fields": use_items,
    }).json()
    assert resolved["status"] == "READY"
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": resolved["version"],
        "payload_hash": resolved["payload_hash"],
    })
    assert saved.status_code == 201, saved.text
    assert saved.json()["record"]["total_paise"] == 2000

    stated_draft = client.post("/api/drafts", json={
        "intent": "SALE",
        "fields": fields,
    }).json()
    reconciled_fields = {
        **stated_draft["fields"],
        "item_total_resolution": "USE_STATED_TOTAL",
        "total_paise": 2500,
        "items": [{
            **stated_draft["fields"]["items"][0],
            "unit_price_paise": 1250,
            "line_total_paise": 2500,
        }],
    }
    reconciled = client.patch(f"/api/drafts/{stated_draft['id']}", json={
        "expected_version": stated_draft["version"],
        "fields": reconciled_fields,
    }).json()
    assert reconciled["status"] == "READY"
    saved_stated = client.post(f"/api/drafts/{stated_draft['id']}/confirm", json={
        "expected_version": reconciled["version"],
        "payload_hash": reconciled["payload_hash"],
    })
    assert saved_stated.status_code == 201
    assert saved_stated.json()["record"]["total_paise"] == 2500


def test_payment_draft_requires_explicit_remaining_classification(client):
    response = client.post("/api/drafts", json={
        "intent": "CUSTOMER_RECEIPT",
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 50000,
            "business_date": "2026-11-28",
        },
    })
    assert response.status_code == 201
    assert response.json()["status"] == "INCOMPLETE"
    assert "unallocated_classification" in response.json()["missing_fields"]

    invalid = client.post("/api/drafts", json={
        "intent": "CUSTOMER_RECEIPT",
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 50000,
            "business_date": "2026-11-28", "unallocated_classification": "MAYBE",
        },
    })
    assert invalid.status_code == 422


def test_draft_edit_invalidates_review_and_confirmation_is_idempotent(client):
    response = client.post("/api/drafts", json={
        "intent": "SALE",
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 10000,
            "total_paise": 10000, "business_date": "2026-11-28",
        },
    })
    draft = response.json()
    old_hash = draft["payload_hash"]
    edited = client.patch(f"/api/drafts/{draft['id']}", json={
        "expected_version": 1,
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 12000,
            "total_paise": 12000, "business_date": "2026-11-28",
        },
    })
    assert edited.status_code == 200
    assert edited.json()["version"] == 2
    assert edited.json()["payload_hash"] != old_hash
    stale = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": 1, "payload_hash": old_hash,
    })
    assert stale.status_code == 409
    confirm_body = {
        "expected_version": 2,
        "payload_hash": edited.json()["payload_hash"],
    }
    first = client.post(f"/api/drafts/{draft['id']}/confirm", json=confirm_body)
    second = client.post(f"/api/drafts/{draft['id']}/confirm", json=confirm_body)
    assert first.status_code == second.status_code == 201
    assert first.json()["record"]["id"] == second.json()["record"]["id"]
    with client.app.state.session_factory() as session:
        assert len(list(session.scalars(select(Transaction)))) == 1
        assert len(list(session.scalars(select(AuditEvent).where(
            AuditEvent.action == "RECORD_CONFIRMED"
        )))) == 1


def test_transaction_items_reconcile_and_stock_movement_requires_product_unit(client):
    purchase = client.post("/api/drafts", json={
        "intent": "PURCHASE",
        "fields": {
            "supplier_id": "supp_north", "business_date": "2026-11-28",
            "items": [{
                "product_id": "prod_rice", "quantity_milli": 1500,
                "unit_price_paise": 101, "line_total_paise": 152,
            }],
            "total_paise": 153,
        },
    })
    assert purchase.status_code == 422
    assert purchase.json()["error"]["code"] == "ITEM_TOTAL_MISMATCH"

    good = create_record(client, "PURCHASE", {
        "supplier_id": "supp_north", "business_date": "2026-11-28",
        "items": [{
            "product_id": "prod_rice", "quantity_milli": 1500,
            "unit_price_paise": 101, "line_total_paise": 152,
        }],
    })
    assert good["total_paise"] == 152
    stock = client.get("/api/products").json()["items"]
    rice = next(item for item in stock if item["id"] == "prod_rice")
    assert rice["stock_milli"] == 1500

    wrong_unit = client.post("/api/voice/interpret", json={
        "transcript": "sold 2 bags rice at ₹10 each to Asha Stores on today"
    }).json()
    assert "quantity_unit" in wrong_unit["missing_fields"]
    assert wrong_unit["fields"].get("items") == []
    item_total_conflict = client.post("/api/voice/interpret", json={
        "transcript": "sold 2 kg rice at ₹10 each to Asha Stores for ₹25 on today"
    }).json()
    assert "resolve_item_total" in item_total_conflict["missing_fields"]
    assert item_total_conflict["field_resolution_status"] == "AMBIGUOUS"
    descriptive = client.post("/api/drafts", json={
        "intent": "SALE", "fields": {
            "customer_id": "cust_asha", "business_date": "2026-11-28",
            "items": [{"description": "rice"}],
        },
    })
    assert descriptive.status_code == 422


def test_multi_transaction_allocation_partial_balance_and_retry_idempotency(client):
    first_sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    second_sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    payment = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 6000,
        "business_date": "2026-11-28", "unallocated_classification": "ADVANCE",
    })
    versions = target_versions(client, payment["id"], first_sale["id"], second_sale["id"])
    proposal = {
        "kind": "ALLOCATE_PAYMENT",
        "payment_id": payment["id"],
        "allocations": [
            {"transaction_id": first_sale["id"], "amount_paise": 3000},
            {"transaction_id": second_sale["id"], "amount_paise": 2000},
        ],
        "target_versions": versions,
    }
    action, applied = propose_and_approve(client, proposal, "allocate-1")
    retry = client.post(
        f"/api/actions/{action['id']}/approve",
        headers={"Idempotency-Key": "allocate-1"},
        json={"payload_hash": action["payload_hash"], "expected_versions": versions},
    )
    assert retry.status_code == 200
    assert retry.json() == applied
    summary = client.get("/api/dashboard/summary").json()
    assert summary["sales_total_paise"] == 20000
    assert summary["customer_receivables_paise"] == 15000
    assert summary["customer_unallocated_paise"] == 0
    assert summary["customer_advances_paise"] == 1000
    payment_data = next(item for item in client.get("/api/payments").json()["items"]
                        if item["id"] == payment["id"])
    assert payment_data["allocated_paise"] == 5000
    assert payment_data["unallocated_paise"] == 1000
    with client.app.state.session_factory() as session:
        assert len(list(session.scalars(select(Transaction).where(Transaction.type == "SALE")))) == 2
        assert len(list(session.scalars(select(PaymentAllocation).where(
            PaymentAllocation.event_type == "ALLOCATE"
        )))) == 2


def test_allocation_limits_release_once_and_release_before_transaction_reversal(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    payment = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 10000,
        "business_date": "2026-11-28", "unallocated_classification": "ADVANCE",
    })
    versions = target_versions(client, payment["id"], sale["id"])
    action, applied = propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": payment["id"],
        "allocations": [{"transaction_id": sale["id"], "amount_paise": 10000}],
        "target_versions": versions,
    }, "allocate-2")
    allocation_event_id = applied["result_ids"][0]

    blocked = client.post("/api/actions/propose", json={
        "kind": "REVERSE_TRANSACTION", "transaction_id": sale["id"],
        "reason": "Entered in error", "target_versions": {sale["id"]: 2},
    })
    assert blocked.status_code == 409

    current_versions = target_versions(client, payment["id"], sale["id"])
    release, released = propose_and_approve(client, {
        "kind": "RELEASE_ALLOCATIONS", "payment_id": payment["id"],
        "allocation_event_ids": [allocation_event_id],
        "target_versions": current_versions,
    }, "release-1")
    assert released["status"] == "APPLIED"

    duplicate = client.post("/api/actions/propose", json={
        "kind": "RELEASE_ALLOCATIONS", "payment_id": payment["id"],
        "allocation_event_ids": [allocation_event_id],
        "target_versions": target_versions(client, payment["id"], sale["id"]),
    })
    assert duplicate.status_code == 409
    after_release_versions = target_versions(client, sale["id"])
    reversal_proposal = client.post("/api/actions/propose", json={
        "kind": "REVERSE_TRANSACTION", "transaction_id": sale["id"],
        "reason": "Entered in error", "target_versions": after_release_versions,
    })
    assert reversal_proposal.status_code == 201
    action_body = reversal_proposal.json()
    confirm = client.post(f"/api/actions/{action_body['id']}/confirm", json={
        "payload_hash": action_body["payload_hash"],
        "confirmation_phrase": f"REVERSE {sale['id']}",
    })
    assert confirm.status_code == 200
    no_approval = client.post(
        f"/api/actions/{action_body['id']}/approve",
        headers={"Idempotency-Key": "reverse-no-confirm"},
        json={"payload_hash": action_body["payload_hash"],
              "expected_versions": action_body["target_versions"]},
    )
    assert no_approval.status_code == 200
    assert no_approval.json()["status"] == "APPLIED"
    assert client.get("/api/dashboard/summary").json()["sales_total_paise"] == 0
    assert action["status"] == "PROPOSED"
    assert release["status"] == "PROPOSED"


def test_payment_correction_preserves_allocations_and_active_balances(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    receipt = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 4000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    allocation_versions = target_versions(client, receipt["id"], sale["id"])
    _action, allocation = propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": receipt["id"],
        "allocations": [{"transaction_id": sale["id"], "amount_paise": 3000}],
        "target_versions": allocation_versions,
    }, "correction-payment-allocation")
    current = target_versions(client, receipt["id"], sale["id"])
    proposal = client.post("/api/actions/propose", json={
        "kind": "CORRECT_PAYMENT", "payment_id": receipt["id"],
        "reason": "Corrected receipt amount",
        "replacement": {
            "amount_paise": 2500, "unallocated_classification": "UNALLOCATED",
            "business_date": "2026-11-29", "method": "CASH",
        },
        "target_versions": current,
    })
    assert proposal.status_code == 201, proposal.text
    action = proposal.json()
    applied = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": "correct-payment-1",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": current})
    assert applied.status_code == 200, applied.text
    retry = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": "correct-payment-1",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": current})
    assert retry.status_code == 200
    assert retry.json() == applied.json()
    assert client.get("/api/dashboard/summary").json()["customer_receivables_paise"] == 7500
    active_receipts = [row for row in client.get("/api/payments").json()["items"]
                       if row["type"] == "CUSTOMER_RECEIPT" and not row["reversed"]]
    assert len(active_receipts) == 1
    assert active_receipts[0]["amount_paise"] == 2500
    assert active_receipts[0]["allocated_paise"] == 2500


def test_receivable_payable_and_unallocated_receipt_scenarios(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 500000,
        "business_date": "2026-11-28", "items": [],
    })
    receipt = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 200000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    versions = target_versions(client, receipt["id"], sale["id"])
    propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": receipt["id"],
        "allocations": [{"transaction_id": sale["id"], "amount_paise": 200000}],
        "target_versions": versions,
    }, "scenario-customer-allocate")
    assert client.get("/api/dashboard/summary").json()["customer_receivables_paise"] == 300000
    versions = target_versions(client, receipt["id"], sale["id"])
    correction = client.post("/api/actions/propose", json={
        "kind": "CORRECT_PAYMENT", "payment_id": receipt["id"], "reason": "Receipt amount corrected",
        "replacement": {"amount_paise": 150000, "unallocated_classification": "UNALLOCATED",
                        "business_date": "2026-11-28"}, "target_versions": versions,
    })
    assert correction.status_code == 201, correction.text
    action = correction.json()
    result = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": "scenario-customer-correct",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": versions})
    assert result.status_code == 200, result.text
    assert client.get("/api/dashboard/summary").json()["customer_receivables_paise"] == 350000
    assistant = client.post("/api/business-assistant/query", json={
        "question": "How much does Asha Stores owe me?",
    }).json()
    assert assistant["answer"]["total_paise"] == 350000

    create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 100000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 75000,
        "business_date": "2026-11-28", "unallocated_classification": "ADVANCE",
    })
    summary = client.get("/api/dashboard/summary").json()
    assert summary["customer_receivables_paise"] == 350000
    assert summary["customer_unallocated_paise"] == 100000
    assert summary["customer_advances_paise"] == 75000

    fully_paid_sale = create_record(client, "SALE", {
        "customer_id": "cust_kiran", "total_paise": 500000,
        "business_date": "2026-11-28", "items": [],
    })
    full_receipt = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_kiran", "amount_paise": 500000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    versions = target_versions(client, full_receipt["id"], fully_paid_sale["id"])
    propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": full_receipt["id"],
        "allocations": [{"transaction_id": fully_paid_sale["id"], "amount_paise": 500000}],
        "target_versions": versions,
    }, "scenario-full-customer-allocate")
    before_full_correction = client.get("/api/dashboard/summary").json()["customer_receivables_paise"]
    versions = target_versions(client, full_receipt["id"], fully_paid_sale["id"])
    correction = client.post("/api/actions/propose", json={
        "kind": "CORRECT_PAYMENT", "payment_id": full_receipt["id"],
        "reason": "Correct fully allocated receipt", "replacement": {
            "amount_paise": 400000, "unallocated_classification": "UNALLOCATED",
            "business_date": "2026-11-28",
        }, "target_versions": versions,
    })
    assert correction.status_code == 201, correction.text
    action = correction.json()
    result = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": "scenario-full-customer-correct",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": versions})
    assert result.status_code == 200, result.text
    assert client.get("/api/dashboard/summary").json()["customer_receivables_paise"] == before_full_correction + 100000

    purchase = create_record(client, "PURCHASE", {
        "supplier_id": "supp_north", "total_paise": 400000,
        "business_date": "2026-11-28", "items": [],
    })
    supplier_payment = create_record(client, "SUPPLIER_PAYMENT", {
        "supplier_id": "supp_north", "amount_paise": 150000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    versions = target_versions(client, supplier_payment["id"], purchase["id"])
    propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": supplier_payment["id"],
        "allocations": [{"transaction_id": purchase["id"], "amount_paise": 150000}],
        "target_versions": versions,
    }, "scenario-supplier-allocate")
    assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == 250000
    versions = target_versions(client, supplier_payment["id"], purchase["id"])
    correction = client.post("/api/actions/propose", json={
        "kind": "CORRECT_PAYMENT", "payment_id": supplier_payment["id"],
        "reason": "Supplier payment amount corrected",
        "replacement": {"amount_paise": 100000, "unallocated_classification": "UNALLOCATED",
                        "business_date": "2026-11-28"}, "target_versions": versions,
    })
    assert correction.status_code == 201, correction.text
    action = correction.json()
    result = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": "scenario-supplier-correct",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": versions})
    assert result.status_code == 200, result.text
    assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == 300000

    create_record(client, "EXPENSE", {
        "amount_paise": 35000, "description": "Electricity",
        "business_date": "2026-11-28",
    })
    summary = client.get("/api/dashboard/summary").json()
    assert summary["expense_total_paise"] == 35000
    # Expense records do not track payment status or an associated payee, so they
    # cannot safely be included in supplier payables.
    assert summary["supplier_payables_paise"] == 300000
    standalone_payment = create_record(client, "SUPPLIER_PAYMENT", {
        "supplier_id": "supp_city", "amount_paise": 12000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    assert standalone_payment["type"] == "SUPPLIER_PAYMENT"
    assert client.get("/api/dashboard/summary").json()["supplier_payables_paise"] == 300000


@pytest.mark.parametrize(("payment_intent", "party_field", "party_id", "transaction_intent",
                         "transaction_amount", "payment_amount", "balance_key", "expected_balance"), [
    ("CUSTOMER_RECEIPT", "customer_id", "cust_asha", "SALE", 500000, 500000,
     "customer_receivables_paise", 500000),
    ("SUPPLIER_PAYMENT", "supplier_id", "supp_north", "PURCHASE", 400000, 150000,
     "supplier_payables_paise", 400000),
])
def test_reversing_allocated_payment_restores_counterparty_balance(
    client, payment_intent, party_field, party_id, transaction_intent,
    transaction_amount, payment_amount, balance_key, expected_balance,
):
    transaction = create_record(client, transaction_intent, {
        party_field: party_id, "total_paise": transaction_amount,
        "business_date": "2026-11-28", "items": [],
    })
    payment = create_record(client, payment_intent, {
        party_field: party_id, "amount_paise": payment_amount,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    allocation_versions = target_versions(client, payment["id"], transaction["id"])
    propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": payment["id"],
        "allocations": [{"transaction_id": transaction["id"], "amount_paise": payment_amount}],
        "target_versions": allocation_versions,
    }, f"allocate-before-reversal-{payment_intent.lower()}")
    before = client.get("/api/dashboard/summary").json()
    assert before[balance_key] == transaction_amount - payment_amount
    versions = target_versions(client, payment["id"], transaction["id"])
    proposal = client.post("/api/actions/propose", json={
        "kind": "REVERSE_PAYMENT", "payment_id": payment["id"],
        "reason": "Entered in error", "target_versions": versions,
    })
    assert proposal.status_code == 201, proposal.text
    action = proposal.json()
    confirmed = client.post(f"/api/actions/{action['id']}/confirm", json={
        "payload_hash": action["payload_hash"],
        "confirmation_phrase": f"REVERSE {payment['id']}",
    })
    assert confirmed.status_code == 200, confirmed.text
    applied = client.post(f"/api/actions/{action['id']}/approve", headers={
        "Idempotency-Key": f"reverse-payment-{payment_intent.lower()}",
    }, json={"payload_hash": action["payload_hash"], "expected_versions": versions})
    assert applied.status_code == 200, applied.text
    assert client.get("/api/dashboard/summary").json()[balance_key] == expected_balance
    payment_history = client.get("/api/payments").json()["items"]
    original = next(row for row in payment_history if row["id"] == payment["id"])
    assert original["reversed"] is True
    assert original["allocations"] == []


def test_reversal_requires_separate_confirmation(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    action_response = client.post("/api/actions/propose", json={
        "kind": "REVERSE_TRANSACTION", "transaction_id": sale["id"],
        "reason": "Duplicate entry", "target_versions": {sale["id"]: 1},
    })
    action = action_response.json()
    attempt = client.post(
        f"/api/actions/{action['id']}/approve",
        headers={"Idempotency-Key": "reverse-early"},
        json={"payload_hash": action["payload_hash"], "expected_versions": {sale["id"]: 1}},
    )
    assert attempt.status_code == 422
    assert client.get("/api/dashboard/summary").json()["sales_total_paise"] == 10000


def test_stale_action_is_rejected_and_marked_stale(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    payment = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 10000,
        "business_date": "2026-11-28", "unallocated_classification": "ADVANCE",
    })
    versions = target_versions(client, sale["id"], payment["id"])
    proposal = client.post("/api/actions/propose", json={
        "kind": "ALLOCATE_PAYMENT", "payment_id": payment["id"],
        "allocations": [{"transaction_id": sale["id"], "amount_paise": 1000}],
        "target_versions": versions,
    }).json()
    with client.app.state.session_factory.begin() as session:
        session.get(Transaction, sale["id"]).version += 1
    result = client.post(
        f"/api/actions/{proposal['id']}/approve",
        headers={"Idempotency-Key": "stale-approve"},
        json={"payload_hash": proposal["payload_hash"], "expected_versions": versions},
    )
    assert result.status_code == 409
    with client.app.state.session_factory() as session:
        assert session.get(Action, proposal["id"]).status == "STALE"
        assert len(list(session.scalars(select(PaymentAllocation)))) == 0


def test_audit_and_ledger_event_tables_are_append_only_in_sqlite(client):
    record = create_record(client, "PURCHASE", {
        "supplier_id": "supp_north", "business_date": "2026-11-28",
        "items": [{
            "product_id": "prod_rice", "quantity_milli": 1000,
            "unit_price_paise": 2000, "line_total_paise": 2000,
        }],
    })
    engine = client.app.state.engine
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text("UPDATE audit_events SET actor='tampered'"))
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM audit_events"))
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text("UPDATE stock_movements SET quantity_milli=1"))
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM stock_movements"))
    assert record["type"] == "PURCHASE"


def test_allocation_and_reversal_events_are_append_only(client):
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 5000,
        "business_date": "2026-11-28",
    })
    payment = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 5000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    action, applied = propose_and_approve(client, {
        "kind": "ALLOCATE_PAYMENT", "payment_id": payment["id"],
        "allocations": [{"transaction_id": sale["id"], "amount_paise": 5000}],
        "target_versions": target_versions(client, payment["id"], sale["id"]),
    }, "immutable-allocation")
    allocation_event_id = applied["result_ids"][0]
    with pytest.raises(IntegrityError):
        with client.app.state.engine.begin() as connection:
            connection.execute(text(
                "UPDATE payment_allocations SET amount_paise=1 WHERE id=:event_id"
            ), {"event_id": allocation_event_id})
    assert action["status"] == "PROPOSED"

    release_action, released = propose_and_approve(client, {
        "kind": "RELEASE_ALLOCATIONS",
        "payment_id": payment["id"],
        "allocation_event_ids": [allocation_event_id],
        "target_versions": target_versions(client, payment["id"], sale["id"]),
    }, "immutable-release")
    release_event_id = released["result_ids"][0]
    with pytest.raises(IntegrityError):
        with client.app.state.engine.begin() as connection:
            connection.execute(text(
                "DELETE FROM payment_allocations WHERE id=:event_id"
            ), {"event_id": release_event_id})
    assert release_action["status"] == "PROPOSED"


def test_cancelled_draft_preserves_ledger_and_actor_is_explicit(client):
    draft = client.post("/api/drafts", json={
        "intent": "SALE",
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 1500,
            "total_paise": 1500, "business_date": "2026-11-28",
        },
    }).json()
    cancelled = client.post(f"/api/drafts/{draft['id']}/cancel", json={
        "expected_version": draft["version"],
    })
    assert cancelled.status_code == 200
    assert client.get("/api/transactions").json()["items"] == []
    with client.app.state.session_factory() as session:
        event = session.scalar(select(AuditEvent).where(AuditEvent.action == "DRAFT_CANCELLED"))
        assert event.actor == "local-demo-user"


def test_invalid_item_rows_and_non_integer_paise_are_rejected_consistently(client):
    descriptive = client.post("/api/drafts", json={
        "intent": "SALE",
        "fields": {
            "customer_id": "cust_asha", "business_date": "2026-11-28",
            "items": [{"description": "rice"}],
        },
    })
    assert descriptive.status_code == 422
    assert descriptive.json()["error"]["code"] == "VALIDATION_ERROR"
    fractional_paise = client.post("/api/drafts", json={
        "intent": "SALE",
        "fields": {
            "customer_id": "cust_asha", "amount_paise": 10.5,
            "business_date": "2026-11-28",
        },
    })
    assert fractional_paise.status_code == 422
    assert fractional_paise.json()["error"]["code"] == "VALIDATION_ERROR"


def test_frontend_visible_dashboard_is_database_derived(client):
    summary = client.get("/api/dashboard/summary")
    assert summary.status_code == 200
    assert summary.json()["sales_total_paise"] == 0
    create_record(client, "EXPENSE", {
        "amount_paise": 3850, "description": "delivery",
        "business_date": "2026-11-28",
    })
    summary = client.get("/api/dashboard/summary").json()
    assert summary["expense_total_paise"] == 3850
    assert summary["sales_total_paise"] == 0


def test_active_drafts_can_be_resumed_and_terminal_drafts_are_not_listed(client):
    created = client.post("/api/drafts", json={
        "intent": "CUSTOMER_RECEIPT",
        "fields": {"amount_paise": 125_000, "business_date": "2026-11-29"},
    })
    assert created.status_code == 201, created.text
    draft = created.json()
    listed = client.get("/api/drafts")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()["items"]] == [draft["id"]]
    assert listed.json()["items"][0]["fields"]["amount_paise"] == 125_000

    cancelled = client.post(f"/api/drafts/{draft['id']}/cancel", json={
        "expected_version": draft["version"],
    })
    assert cancelled.status_code == 200, cancelled.text
    assert client.get("/api/drafts").json()["items"] == []


def test_unexpected_api_errors_are_diagnostic_without_exposing_exception_data(client):
    from unittest.mock import patch

    @client.app.get("/api/test-internal-error")
    def fail_request():
        raise RuntimeError("sensitive customer and transaction payload")

    probe = TestClient(client.app, raise_server_exceptions=False)
    with patch("app.main.logger.error") as logged_error:
        response = probe.get("/api/test-internal-error")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "sensitive customer" not in response.text
    logged_error.assert_called_once_with(
        "Unhandled API failure method=%s path=%s exception_type=%s",
        "GET", "/api/test-internal-error", "RuntimeError",
    )


@pytest.mark.parametrize(("command", "intent"), [
    ("sold ₹1250 to Asha Stores on today", "SALE"),
    ("bought ₹1250 from North Supply on today", "PURCHASE"),
    ("expense ₹250 for delivery on today", "EXPENSE"),
    ("received ₹500 from Asha Stores on today", "CUSTOMER_RECEIPT"),
    ("paid ₹500 to North Supply on today", "SUPPLIER_PAYMENT"),
])
def test_end_to_end_each_intent_from_interpretation_to_ledger_and_dashboard(client, command, intent):
    interpreted = client.post("/api/voice/interpret", json={"transcript": command})
    assert interpreted.status_code == 200
    result = interpreted.json()
    assert result["intent"] == intent
    draft_response = client.post("/api/drafts", json={
        "intent": intent,
        "fields": result["fields"],
    })
    assert draft_response.status_code == 201
    draft = draft_response.json()
    if intent in ("CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"):
        assert draft["status"] == "INCOMPLETE"
        edited_fields = {
            **draft["fields"],
            "unallocated_classification": "UNALLOCATED",
        }
        edited = client.patch(f"/api/drafts/{draft['id']}", json={
            "expected_version": draft["version"],
            "fields": edited_fields,
        })
        assert edited.status_code == 200
        draft = edited.json()
    assert draft["status"] == "READY"
    saved = client.post(f"/api/drafts/{draft['id']}/confirm", json={
        "expected_version": draft["version"],
        "payload_hash": draft["payload_hash"],
    })
    assert saved.status_code == 201, saved.text
    record_type = "payment" if intent in ("CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT") else "transaction"
    assert saved.json()["record"]["type"] == intent
    if record_type == "payment":
        assert len(client.get("/api/payments").json()["items"]) == 1
        assert len(client.get("/api/transactions").json()["items"]) == 0
    else:
        assert len(client.get("/api/transactions").json()["items"]) == 1
        assert len(client.get("/api/payments").json()["items"]) == 0
    summary = client.get("/api/dashboard/summary").json()
    expected_field = {
        "SALE": "sales_total_paise",
        "PURCHASE": "purchase_total_paise",
        "EXPENSE": "expense_total_paise",
        "CUSTOMER_RECEIPT": "customer_unallocated_paise",
        "SUPPLIER_PAYMENT": "supplier_unallocated_paise",
    }[intent]
    assert summary[expected_field] > 0
    assert len(client.get("/api/audit").json()["items"]) > 0


def test_multi_allocation_approval_revalidates_all_limits_and_rolls_back(client):
    first = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    second = create_record(client, "SALE", {
        "customer_id": "cust_asha", "total_paise": 10000,
        "business_date": "2026-11-28",
    })
    payment = create_record(client, "CUSTOMER_RECEIPT", {
        "customer_id": "cust_asha", "amount_paise": 12000,
        "business_date": "2026-11-28", "unallocated_classification": "UNALLOCATED",
    })
    versions = target_versions(client, payment["id"], first["id"], second["id"])
    proposal = client.post("/api/actions/propose", json={
        "kind": "ALLOCATE_PAYMENT", "payment_id": payment["id"],
        "allocations": [
            {"transaction_id": first["id"], "amount_paise": 8000},
            {"transaction_id": second["id"], "amount_paise": 4000},
        ],
        "target_versions": versions,
    })
    assert proposal.status_code == 201
    action = proposal.json()

    with client.app.state.session_factory.begin() as session:
        session.get(Transaction, second["id"]).total_paise = 3000
    approval = client.post(
        f"/api/actions/{action['id']}/approve",
        headers={"Idempotency-Key": "revalidate-allocation"},
        json={"payload_hash": action["payload_hash"], "expected_versions": versions},
    )
    assert approval.status_code == 409
    assert approval.json()["error"]["code"] == "TRANSACTION_OVERALLOCATED"
    with client.app.state.session_factory() as session:
        assert len(list(session.scalars(select(PaymentAllocation)))) == 0
        assert session.get(Payment, payment["id"]).version == 1


def test_correction_and_reversal_validate_final_stock_atomically(client):
    purchase = create_record(client, "PURCHASE", {
        "supplier_id": "supp_north", "business_date": "2026-11-28",
        "items": [{
            "product_id": "prod_rice", "quantity_milli": 2000,
            "unit_price_paise": 1000, "line_total_paise": 2000,
        }],
    })
    sale = create_record(client, "SALE", {
        "customer_id": "cust_asha", "business_date": "2026-11-28",
        "items": [{
            "product_id": "prod_rice", "quantity_milli": 1000,
            "unit_price_paise": 2000, "line_total_paise": 2000,
        }],
    })
    rice = next(row for row in client.get("/api/products").json()["items"] if row["id"] == "prod_rice")
    assert rice["stock_milli"] == 1000

    purchase_versions = target_versions(client, purchase["id"])
    reversal_proposal = client.post("/api/actions/propose", json={
        "kind": "REVERSE_TRANSACTION", "transaction_id": purchase["id"],
        "reason": "Supplier record incorrect", "target_versions": purchase_versions,
    }).json()
    confirm = client.post(f"/api/actions/{reversal_proposal['id']}/confirm", json={
        "payload_hash": reversal_proposal["payload_hash"],
        "confirmation_phrase": f"REVERSE {purchase['id']}",
    })
    assert confirm.status_code == 200
    body = {"payload_hash": reversal_proposal["payload_hash"],
            "expected_versions": purchase_versions}
    cannot_reverse = client.post(
        f"/api/actions/{reversal_proposal['id']}/approve",
        headers={"Idempotency-Key": "reverse-stock-1"},
        json=body,
    )
    assert cannot_reverse.status_code == 409
    assert cannot_reverse.json()["error"]["code"] == "INSUFFICIENT_STOCK"
    with client.app.state.session_factory() as session:
        assert session.scalar(select(TransactionReversal.id).where(
            TransactionReversal.transaction_id == purchase["id"]
        )) is None

    sale_reversal = client.post("/api/actions/propose", json={
        "kind": "REVERSE_TRANSACTION", "transaction_id": sale["id"],
        "reason": "Sale entered in error", "target_versions": target_versions(client, sale["id"]),
    }).json()
    client.post(f"/api/actions/{sale_reversal['id']}/confirm", json={
        "payload_hash": sale_reversal["payload_hash"],
        "confirmation_phrase": f"REVERSE {sale['id']}",
    })
    result = client.post(
        f"/api/actions/{sale_reversal['id']}/approve",
        headers={"Idempotency-Key": "reverse-stock-sale"},
        json={"payload_hash": sale_reversal["payload_hash"],
              "expected_versions": sale_reversal["target_versions"]},
    )
    assert result.status_code == 200

    retry = client.post(
        f"/api/actions/{reversal_proposal['id']}/approve",
        headers={"Idempotency-Key": "reverse-stock-1"},
        json=body,
    )
    assert retry.status_code == 200
    rice = next(row for row in client.get("/api/products").json()["items"] if row["id"] == "prod_rice")
    assert rice["stock_milli"] == 0
    totals = client.get("/api/dashboard/summary").json()
    assert totals["purchase_total_paise"] == 0
    assert totals["sales_total_paise"] == 0
    with pytest.raises(IntegrityError):
        with client.app.state.engine.begin() as connection:
            connection.execute(text(
                "UPDATE transaction_reversals SET reason='tampered' WHERE transaction_id=:txn"
            ), {"txn": purchase["id"]})

