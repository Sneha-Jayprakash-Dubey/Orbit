from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def validate_voice_preferences(preferences: dict[str, Any] | None) -> None:
    if preferences is None:
        return
    for key in ("recognition_language", "speech_language"):
        language = preferences.get(key)
        if language is not None and language not in ("en", "hi", "gu"):
            raise ValueError("Choose Gujarati, Hindi, or Indian English.")


def validate_spoken_languages(languages: list[str] | None) -> None:
    if languages is not None and any(language not in ("en", "hi", "gu") for language in languages):
        raise ValueError("Choose only Gujarati, Hindi, or Indian English.")


class Intent(StrEnum):
    SALE = "SALE"
    PURCHASE = "PURCHASE"
    EXPENSE = "EXPENSE"
    CUSTOMER_RECEIPT = "CUSTOMER_RECEIPT"
    SUPPLIER_PAYMENT = "SUPPLIER_PAYMENT"


class ItemInput(RequestModel):
    product_id: str = Field(min_length=1)
    quantity_milli: int = Field(strict=True, gt=0)
    unit_price_paise: int | None = Field(default=None, strict=True, gt=0)
    line_total_paise: int = Field(strict=True, gt=0)


class ProposedProduct(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    unit_label: str = Field(min_length=1, max_length=32)
    quantity_milli: int | None = Field(default=None, strict=True, gt=0)
    line_total_paise: int | None = Field(default=None, strict=True, gt=0)


class CounterpartyMatch(RequestModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)


class CounterpartyCandidate(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    entity_type: Literal["CUSTOMER", "SUPPLIER"]
    matches: list[CounterpartyMatch] = Field(default_factory=list, max_length=20)


class DraftFields(RequestModel):
    customer_id: str | None = None
    supplier_id: str | None = None
    amount_paise: int | None = Field(default=None, strict=True, gt=0)
    payment_received_paise: int | None = Field(default=None, strict=True, ge=0)
    sale_payment_confirmed: bool | None = None
    payment_made_paise: int | None = Field(default=None, strict=True, ge=0)
    purchase_payment_confirmed: bool | None = None
    total_paise: int | None = Field(default=None, strict=True, gt=0)
    stated_total_paise: int | None = Field(default=None, strict=True, gt=0)
    item_total_resolution: Literal["USE_ITEM_TOTAL", "USE_STATED_TOTAL"] | None = None
    invalid_amount: bool | None = None
    business_date: date | None = None
    due_date: date | None = None
    description: str | None = Field(default=None, max_length=240)
    items: list[ItemInput] = Field(default_factory=list, max_length=1)
    unallocated_classification: Literal["ADVANCE", "UNALLOCATED"] | None = None
    method: str | None = Field(default=None, max_length=24)
    proposed_customer: dict[str, Any] | None = None
    proposed_supplier: dict[str, Any] | None = None
    counterparty_candidate: CounterpartyCandidate | None = None
    proposed_product: ProposedProduct | None = None
    source_transcript: str | None = Field(default=None, max_length=1000)
    source_language: Literal["en", "hi", "gu"] | None = None
    recognition_locale: Literal["en-IN", "hi-IN", "gu-IN"] | None = None

    @model_validator(mode="after")
    def positive_item_lines(self) -> "DraftFields":
        for item in self.items:
            if item.unit_price_paise is not None:
                calculated = (item.quantity_milli * item.unit_price_paise + 500) // 1000
                if item.line_total_paise != calculated:
                    raise ValueError("line_total_paise does not match quantity and unit price")
        return self


class InterpretRequest(RequestModel):
    transcript: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "hi", "gu"] = "en"
    locale: Literal["en-IN", "hi-IN", "gu-IN"] | None = None

    @model_validator(mode="after")
    def locale_matches_language(self) -> "InterpretRequest":
        expected = {"en": "en-IN", "hi": "hi-IN", "gu": "gu-IN"}[self.language]
        if self.locale is not None and self.locale != expected:
            raise ValueError("Recognition locale must match the selected language.")
        self.locale = expected
        return self


class InterpretResponse(RequestModel):
    intent: Intent | None
    fields: dict[str, Any]
    parse_status: str
    field_resolution_status: str
    missing_fields: list[str]
    ambiguities: list[dict[str, Any]]


class DraftCreate(RequestModel):
    intent: Intent
    fields: DraftFields


class DraftPatch(RequestModel):
    expected_version: int = Field(strict=True, ge=1)
    fields: DraftFields


class DraftConfirm(RequestModel):
    expected_version: int = Field(ge=1)
    payload_hash: str = Field(min_length=1, max_length=72)


class DraftCancel(RequestModel):
    expected_version: int = Field(strict=True, ge=1)


class ActionPropose(RequestModel):
    kind: Literal[
        "ALLOCATE_PAYMENT", "RELEASE_ALLOCATIONS",
        "CORRECT_TRANSACTION", "REVERSE_TRANSACTION",
        "CORRECT_PAYMENT", "REVERSE_PAYMENT",
    ]
    payment_id: str | None = None
    transaction_id: str | None = None
    allocation_event_ids: list[str] = Field(default_factory=list)
    allocations: list[dict[str, Any]] = Field(default_factory=list)
    replacement: dict[str, Any] | None = None
    reason: str = Field(default="", max_length=240)
    target_versions: dict[str, int]


class ActionConfirm(RequestModel):
    payload_hash: str = Field(min_length=1, max_length=72)
    confirmation_phrase: str = Field(min_length=1, max_length=120)


class ActionApprove(RequestModel):
    payload_hash: str = Field(min_length=1, max_length=72)
    expected_versions: dict[str, int]


class ActionCancel(RequestModel):
    payload_hash: str = Field(min_length=1, max_length=72)


class EntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str


class RegisterRequest(RequestModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    business_name: str = Field(min_length=1, max_length=120)
    business_type: str = Field(min_length=1, max_length=48)
    interface_language: Literal["en", "hi", "gu"] = "en"
    spoken_languages: list[str] = Field(default_factory=lambda: ["en"], max_length=5)
    preferences: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def supported_voice_languages(self) -> "RegisterRequest":
        validate_voice_preferences(self.preferences)
        validate_spoken_languages(self.spoken_languages)
        return self


class LoginRequest(RequestModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class BusinessPatch(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    business_type: str | None = Field(default=None, min_length=1, max_length=48)
    interface_language: Literal["en", "hi", "gu"] | None = None
    spoken_languages: list[str] | None = Field(default=None, max_length=5)
    preferences: dict[str, Any] | None = None

    @model_validator(mode="after")
    def supported_voice_languages(self) -> "BusinessPatch":
        validate_voice_preferences(self.preferences)
        validate_spoken_languages(self.spoken_languages)
        return self


class MembershipCreate(RequestModel):
    email: str = Field(min_length=3, max_length=254)
    role: Literal["OWNER", "STAFF"] = "STAFF"


class CustomerCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class CustomerPatch(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class SupplierCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class SupplierPatch(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class ProductCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    unit_label: str = Field(min_length=1, max_length=32)
    sku: str | None = Field(default=None, max_length=64)
    kind: Literal["PRODUCT", "SERVICE"] = "PRODUCT"


class ProductPatch(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    unit_label: str | None = Field(default=None, min_length=1, max_length=32)
    sku: str | None = Field(default=None, max_length=64)
    kind: Literal["PRODUCT", "SERVICE"] | None = None


class CategoryCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class CategoryPatch(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class UnitCreate(RequestModel):
    name: str = Field(min_length=1, max_length=32)
    symbol: str = Field(min_length=1, max_length=16)


class UnitPatch(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=32)
    symbol: str | None = Field(default=None, min_length=1, max_length=16)


class StoreCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    address: str | None = Field(default=None, max_length=240)
    active: bool = True


class StorePatch(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, max_length=240)
    active: bool | None = None
