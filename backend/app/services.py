from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    Action,
    AuditEvent,
    Customer,
    Draft,
    IdempotencyResult,
    Payment,
    PaymentAllocation,
    PaymentReversal,
    Product,
    StockMovement,
    Supplier,
    Transaction,
    TransactionItem,
    TransactionReversal,
    new_id,
)
from .schemas import DraftFields, Intent
from .voice_normalization import normalize_transcript

ACTOR = "local-demo-user"
KOLKATA = ZoneInfo("Asia/Kolkata")
AMOUNT_PREFIX = r"(?:₹|INR\b|Rs\.?)"
AMOUNT_BODY = r"\d[\d,]*(?:\.\d*)?"
AMOUNT_GRAMMAR = r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?"


class DomainError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: list[dict] | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def payload_hash(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def audit(
    session: Session,
    action: str,
    target_type: str,
    target_id: str,
    before: dict | None = None,
    after: dict | None = None,
    approval_reference: str | None = None,
    business_id: str | None = None,
) -> AuditEvent:
    event = AuditEvent(
        business_id=business_id or "demo-business",
        actor=ACTOR,
        action=action,
        target_type=target_type,
        target_id=target_id,
        before_values=before,
        after_values=after,
        approval_reference=approval_reference,
    )
    session.add(event)
    session.flush()
    return event


def parse_amount_paise(token: str) -> int:
    raw_number = re.sub(
        rf"^{AMOUNT_PREFIX}\s*", "", token.strip(), count=1, flags=re.IGNORECASE
    )
    raw_number = re.sub(r"\s+rupees?$", "", raw_number, count=1, flags=re.IGNORECASE).strip()
    if not re.fullmatch(AMOUNT_GRAMMAR, raw_number):
        raise ValueError("Invalid rupee amount grouping or precision")
    whole, _, fraction = raw_number.replace(",", "").partition(".")
    paise = int(whole) * 100 + int(fraction.ljust(2, "0") or "0")
    if paise <= 0:
        raise ValueError("Amount must be positive")
    return paise


def parse_quantity_milli(token: str) -> int:
    try:
        quantity = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("Invalid quantity") from exc
    if quantity <= 0 or quantity.as_tuple().exponent < -3:
        raise ValueError("Quantity must be positive with at most three decimal places")
    milli = quantity * 1000
    if milli != milli.to_integral_value():
        raise ValueError("Quantity precision exceeds three decimal places")
    return int(milli)


def line_total_paise(quantity_milli: int, unit_price_paise: int) -> int:
    return (quantity_milli * unit_price_paise + 500) // 1000


def resolve_business_date(token: str | None, now: datetime | None = None) -> date | None:
    if token is None:
        return None
    token = token.strip().lower().replace(".", "").replace(",", "")
    reference = now or datetime.now(KOLKATA)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    local_now = reference.astimezone(KOLKATA)
    if token == "today":
        return local_now.date()
    if token == "yesterday":
        return local_now.date() - timedelta(days=1)
    try:
        return date.fromisoformat(token)
    except ValueError:
        pass
    for date_format in ("%d-%m-%Y", "%d/%m/%Y", "%d %B %Y", "%d %b %Y",
                        "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(token, date_format).date()
        except ValueError:
            continue
    return None


def _normalized_name(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


_INDIC_CONSONANTS = {
    **dict(zip("\u0915\u0916\u0917\u0918\u091a\u091b\u091c\u091d\u091f\u0920\u0921\u0922\u0924\u0925\u0926\u0927\u0928\u092a\u092b\u092c\u092d\u092e\u092f\u0930\u0932\u0935\u0936\u0937\u0938\u0939", "k kh g gh ch chh j jh t th d dh t th d dh n p ph b bh m y r l v sh sh s h".split())),
    **dict(zip("\u0a95\u0a96\u0a97\u0a98\u0a9a\u0a9b\u0a9c\u0a9d\u0a9f\u0aa0\u0aa1\u0aa2\u0aa4\u0aa5\u0aa6\u0aa7\u0aa8\u0aaa\u0aab\u0aac\u0aad\u0aae\u0aaf\u0ab0\u0ab2\u0ab5\u0ab6\u0ab7\u0ab8\u0ab9", "k kh g gh ch chh j jh t th d dh t th d dh n p ph b bh m y r l v sh sh s h".split())),
}
_INDIC_VOWELS = dict(zip("\u0905\u0906\u0907\u0908\u0909\u090a\u090f\u0910\u0913\u0914", "a aa i ii u uu e ai o au".split()))
_INDIC_MATRAS = dict(zip("\u093e\u093f\u0940\u0941\u0942\u0947\u0948\u094b\u094c", "a i ii u uu e ai o au".split()))
_GUJARATI_VOWELS = dict(zip("\u0a85\u0a86\u0a87\u0a88\u0a89\u0a8a\u0a8f\u0a90\u0a93\u0a94", "a aa i ii u uu e ai o au".split()))
_GUJARATI_MATRAS = dict(zip("\u0abe\u0abf\u0ac0\u0ac1\u0ac2\u0ac7\u0ac8\u0acb\u0acc", "a i ii u uu e ai o au".split()))


def _indic_latin(value: str) -> str:
    if not any("\u0900" <= char <= "\u097f" or "\u0a80" <= char <= "\u0aff" for char in value):
        return value
    def transliterate_word(word: str) -> str:
        result: list[str] = []
        final_inherent_vowel = False
        for char in word.casefold():
            if char in _INDIC_CONSONANTS:
                result.append(_INDIC_CONSONANTS[char] + "a")
                final_inherent_vowel = True
            elif char in _INDIC_VOWELS:
                result.append(_INDIC_VOWELS[char])
                final_inherent_vowel = False
            elif char in _INDIC_MATRAS:
                if result:
                    result[-1] = result[-1][:-1] + _INDIC_MATRAS[char] if result[-1].endswith("a") else result[-1] + _INDIC_MATRAS[char]
                final_inherent_vowel = False
            elif char in _GUJARATI_VOWELS:
                result.append(_GUJARATI_VOWELS[char])
                final_inherent_vowel = False
            elif char in _GUJARATI_MATRAS:
                if result:
                    result[-1] = result[-1][:-1] + _GUJARATI_MATRAS[char] if result[-1].endswith("a") else result[-1] + _GUJARATI_MATRAS[char]
                final_inherent_vowel = False
            elif char in ("\u094d", "\u0acd"):
                if result and result[-1].endswith("a"):
                    result[-1] = result[-1][:-1]
                final_inherent_vowel = False
            elif char.isascii():
                result.append(char)
                if char.isalnum():
                    final_inherent_vowel = False
        rendered = "".join(result)
        if final_inherent_vowel and rendered.endswith("a"):
            rendered = rendered[:-1]
        return rendered.replace("aa", "a")

    return "".join(transliterate_word(part) if any(
        "\u0900" <= char <= "\u097f" or "\u0a80" <= char <= "\u0aff" for char in part
    ) else part for part in re.split(r"(\s+)", value))


def _name_key(value: str) -> tuple[str, ...]:
    transliterated = _indic_latin(value)
    tokens = _normalized_name(transliterated or value).split()
    # Account for common silent final e and spoken plural endings when matching
    # a transliteration, while retaining exact token boundaries.
    result = []
    for token in tokens:
        if token.endswith("s") and len(token) > 3:
            token = token[:-1]
        if token.endswith("e") and len(token) > 2:
            token = token[:-1]
        result.append(token)
    return tuple(result)


def _resolve_name(text: str, entities: list[Any], candidate: str | None = None) -> tuple[Any | None, list[dict]]:
    normalized_text = _name_key(text)
    candidate_key = _name_key(candidate) if candidate else ()
    matches = [
        entity for entity in entities
        if _name_key(entity.name) and (
            " " + " ".join(_name_key(entity.name)) + " " in " " + " ".join(normalized_text) + " "
            or (candidate_key and _name_key(entity.name) == candidate_key)
        )
    ]
    if len(matches) == 1:
        return matches[0], []
    if len(matches) > 1:
        return None, [{"field": "counterparty", "options": [{"id": e.id, "name": e.name} for e in matches]}]
    return None, []


def _party_candidate(text: str, intent: Intent) -> str | None:
    stop = r"(?=\s+\b(?:on|today|yesterday|for|at|using|sold|bought|received|paid|and)\b|[,.;!?।]|$)"
    patterns = []
    if intent in (Intent.SALE, Intent.SUPPLIER_PAYMENT):
        patterns.append(r"\bto\s+(.+?)" + stop)
    if intent == Intent.SALE:
        patterns.insert(0, r"^(.+?)\s+to\s+(?=(?:sold|sell|\d|Rs\b|₹))")
    if intent in (Intent.PURCHASE, Intent.CUSTOMER_RECEIPT):
        patterns.append(r"\bfrom\s+(.+?)" + stop)
    if intent == Intent.CUSTOMER_RECEIPT:
        patterns.extend((r"\bfrom\s+(.+?)" + stop,
                         r"^(.+?)\s+(?:sent\s+me|paid\s+me|received|collected)\b"))
    if intent == Intent.SUPPLIER_PAYMENT:
        patterns.extend((
            r"^(.+?)\s+(?:was|were)\s+paid\b",
            rf"\bpaid\s+(?:(?:{AMOUNT_PREFIX})\s*{AMOUNT_BODY}\s+)?(?:to\s+)?"
            r"(.+?)(?=\s+(?:₹|INR\b|Rs\.?|on\b|today\b|yesterday\b)|[,.;!?]|$)",
        ))
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            candidate = match.group(1).strip(" \t\r\n.,;:!?")
            if candidate:
                return candidate
    return None


def _find_amounts(text: str) -> list[tuple[int, int, str, int]]:
    prefix_pattern = re.compile(rf"(?<!\w){AMOUNT_PREFIX}\s*", re.IGNORECASE)
    suffix_pattern = re.compile(rf"(?<!\w)({AMOUNT_BODY})\s+rupees?\b", re.IGNORECASE)
    found: list[tuple[int, int, str, int]] = []

    for match in prefix_pattern.finditer(text):
        number = re.match(AMOUNT_BODY, text[match.end():])
        if number is None:
            raise ValueError("A currency prefix must be followed by a valid amount")
        end = match.end() + number.end()
        trailing_sentence_dot = number.group().endswith(".") and (
            end == len(text) or text[end].isspace() or text[end] in ",;!?)]}"
        )
        if trailing_sentence_dot:
            end -= 1
        if end < len(text) and (text[end].isalnum() or text[end] in "_.") and not (
            trailing_sentence_dot and text[end] == "."
        ):
            raise ValueError("Invalid rupee amount grouping or precision")
        token = text[match.start():end]
        found.append((match.start(), end, token, parse_amount_paise(token)))

    for match in suffix_pattern.finditer(text):
        start, end = match.span(1)
        if any(start < prefix_end and end > prefix_start
               for prefix_start, prefix_end, _, _ in found):
            continue
        if end < len(text) and (text[end].isalnum() or text[end] in "_."):
            raise ValueError("Invalid rupee amount grouping or precision")
        token = match.group(1)
        found.append((start, end, token, parse_amount_paise(token)))

    bare_pattern = re.compile(
        r"\b(?:for|of|at|total|worth|received|paid|got|collected|gave)\s+"
        r"(?P<number>\d[\d,]*(?:\.\d{1,2})?)\s*(?:rupees?|₹)?\b",
        re.IGNORECASE,
    )
    for match in bare_pattern.finditer(text):
        number_match = match.group("number")
        start, end = match.span("number")
        if any(start < prefix_end and end > prefix_start
               for prefix_start, prefix_end, _, _ in found):
            continue
        try:
            paise = parse_amount_paise(number_match)
        except ValueError:
            raise
        found.append((start, end, number_match, paise))

    return sorted(found)


def _sale_receipt_cue(text: str) -> bool:
    """Only treat a payment verb as a sale receipt when the buyer context is explicit."""
    sale = re.search(r"\b(?:sold|sell)\b", text, re.IGNORECASE)
    if sale is None:
        return False
    after_sale = text[sale.end():]
    receipt_action = re.search(r"\b(?:received?|collected|got)\b|\bpaid\s+me\b", after_sale, re.IGNORECASE)
    buyer_paid = re.search(
        r"(?:\b(?:he|she|they|customer|buyer)\b|उसने|उन्होंने|તેણે|તેણીએ|એણે|त्याने|तिने)"
        r"[^.!?।;]{0,48}\b(?:paid|gave)\b",
        after_sale,
        re.IGNORECASE,
    )
    # The receipt clause must describe this same sale. A separate "from" party is ambiguous.
    return bool((receipt_action or buyer_paid) and not re.search(r"\bfrom\b", after_sale, re.IGNORECASE))


def _amount_is_receipt(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 54):start]
    after = text[end:min(len(text), end + 54)]
    return bool(
        re.search(r"\b(?:received?|collected|got|paid|gave)\s+(?:Rs\.?\s*)?$", before, re.IGNORECASE)
        or re.match(r"\s*(?:rupees?\s+)?(?:(?:was|were)\s+)?(?:received?|collected|got|paid|gave)\b", after, re.IGNORECASE)
    )


def _date_token(text: str) -> str | None:
    month = (
        r"january|february|march|april|may|june|july|august|september|"
        r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec"
    )
    date_expression = (
        rf"\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[-/]\d{{1,2}}[-/]\d{{4}}|"
        rf"\d{{1,2}}\s+(?:{month})\.?\s+\d{{4}}|"
        rf"(?:{month})\.?\s+\d{{1,2}},?\s+\d{{4}}|today|yesterday"
    )
    match = re.search(
        rf"\b(?:on\s+)?(?P<date>{date_expression})\b",
        text,
        re.IGNORECASE,
    )
    return match.group("date").lower() if match else None


def _item_match(text: str, products: list[Product]) -> tuple[dict | None, bool, str | None]:
    match = re.search(
        r"\b(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>[\w-]+)\s+"
        + r"(?P<product>.+?)\s+at\s+"
        + rf"(?P<price>{AMOUNT_PREFIX}\s*{AMOUNT_BODY})\s+each\b",
        text,
        re.IGNORECASE,
    )
    if match is None:
        match = re.search(
            r"\b(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>[\w-]+)"
            r"(?:\s+of)?\s+(?P<product>.+?)"
            r"(?=\s+(?:to|for|at)\b|[,.]|$)",
            text,
            re.IGNORECASE,
        )
    if match is None:
        return None, False, None

    stop_units = {"to", "from", "for", "at", "on", "today", "yesterday",
                  "rupees", "rupee", "rs", "inr"}
    if match.group("unit").casefold() in stop_units:
        return None, False, None

    product_name = match.group("product").strip(" \t\r\n.,;:!?")
    normalized_product = _normalized_name(product_name)
    product = next(
        (candidate for candidate in products
         if _normalized_name(candidate.name) == normalized_product),
        None,
    )
    if product is None:
        return None, False, product_name
    if product.unit_label.casefold() != match.group("unit").casefold():
        return None, True, None

    quantity = parse_quantity_milli(match.group("quantity"))
    price_text = match.groupdict().get("price")
    if price_text:
        price = parse_amount_paise(price_text)
        total = line_total_paise(quantity, price)
        if total <= 0:
            raise ValueError("Item line total must be at least one paisa")
        return ({
            "product_id": product.id,
            "quantity_milli": quantity,
            "unit_price_paise": price,
            "line_total_paise": total,
        }, False, None)
    # Keep a product and quantity from the utterance when the user gave a total,
    # but don't invent a per-unit price. The confirmation path can bind the known
    # product or explicitly propose a new one using the stated line total.
    return None, False, product_name


def _intent_candidates(text: str) -> set[Intent]:
    candidates: set[Intent] = set()
    patterns = (
        (Intent.SALE, r"\b(?:sold|sell)\b|^\s*sale\b"),
        (Intent.PURCHASE, r"\b(?:bought|buy|purchased)\b|^\s*purchase\b"),
        (Intent.EXPENSE, r"\b(?:spent|spend)\b|^\s*expense\b"),
        (
            Intent.CUSTOMER_RECEIPT,
            r"\b(?:received?|collected|got\s+(?:a\s+)?payment|sent\s+me|paid\s+me|came\s+in)\b"
            rf"|\bgot\s+(?:(?:{AMOUNT_PREFIX})\s*{AMOUNT_BODY}|{AMOUNT_BODY}\s+rupees?)\s+from\b",
        ),
        (
            Intent.SUPPLIER_PAYMENT,
            r"\b(?:paid|pay)\b(?!\s+me)|\b(?:was|were)\s+paid\b|\b(?:sent|transferred)\b(?=.*\bto\b)",
        ),
    )
    for intent, pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            candidates.add(intent)
    if Intent.SALE in candidates and _sale_receipt_cue(text):
        candidates.discard(Intent.CUSTOMER_RECEIPT)
        candidates.discard(Intent.SUPPLIER_PAYMENT)
    return candidates


def _unsupported_parse_reason(text: str) -> str:
    if any(character.isalpha() and not character.isascii() for character in text):
        return "unsupported_language"
    return "unsupported_command_structure"


def interpret(session: Session, transcript: str, now: datetime | None = None,
              business_id: str | None = None, language: str = "en") -> dict:
    original_transcript = transcript.strip()
    text = normalize_transcript(original_transcript, language)
    customer_query = select(Customer)
    supplier_query = select(Supplier)
    product_query = select(Product)
    if business_id:
        customer_query = customer_query.where(Customer.business_id == business_id)
        supplier_query = supplier_query.where(Supplier.business_id == business_id)
        product_query = product_query.where(Product.business_id == business_id)
    customers = list(session.scalars(customer_query))
    suppliers = list(session.scalars(supplier_query))
    products = list(session.scalars(product_query))
    candidates = _intent_candidates(text)
    if not candidates:
        reason = _unsupported_parse_reason(text)
        return {
            "intent": None, "fields": {"items": []}, "parse_status": "UNSUPPORTED",
            "field_resolution_status": "MISSING", "missing_fields": ["intent"],
            "ambiguities": [{"field": "intent", "reason": reason}],
            "source_transcript": original_transcript, "source_language": language,
        }
    if len(candidates) > 1:
        options = [
            {"id": intent.value, "name": intent.value.replace("_", " ").title()}
            for intent in sorted(candidates, key=lambda item: item.value)
        ]
        return {
            "intent": None,
            "fields": {"items": []},
            "parse_status": "PARTIAL",
            "field_resolution_status": "AMBIGUOUS",
            "missing_fields": ["intent"],
            "ambiguities": [{"field": "intent", "reason": "ambiguous_intent", "options": options}],
            "source_transcript": original_transcript, "source_language": language,
        }
    intent = next(iter(candidates))
    fields: dict[str, Any] = {"items": []}
    ambiguities: list[dict] = []
    parse_status = "PARTIAL"
    party_table = customers if intent in (Intent.SALE, Intent.CUSTOMER_RECEIPT) else suppliers
    party_key = (
        "customer_id" if intent in (Intent.SALE, Intent.CUSTOMER_RECEIPT)
        else "supplier_id" if intent in (Intent.PURCHASE, Intent.SUPPLIER_PAYMENT)
        else ""
    )

    date_token = _date_token(text)
    business_date = resolve_business_date(date_token, now)
    if business_date is not None:
        fields["business_date"] = business_date.isoformat()
    elif date_token is not None:
        ambiguities.append({"field": "business_date", "reason": "invalid_date", "candidate": date_token})

    invalid_item = False
    unknown_product: str | None = None
    try:
        item, wrong_unit, unknown_product = (
            _item_match(text, products)
            if intent in (Intent.SALE, Intent.PURCHASE)
            else (None, False, None)
        )
    except ValueError:
        item, wrong_unit, unknown_product = None, False, None
        invalid_item = True
        ambiguities.append({"field": "item", "reason": "invalid_quantity_or_price"})
    if wrong_unit:
        ambiguities.append({"field": "quantity_unit", "reason": "unit_must_match_product"})
    missing_quantity_match = None
    if intent in (Intent.SALE, Intent.PURCHASE) and not item and not unknown_product:
        missing_quantity_match = re.search(
            r"\b(?P<unit>kg|kilo(?:gram)?|box|piece|unit|litre|liter)\s+(?:of\s+)?"
            r"(?P<product>[\w][\w -]*?)(?=\s+(?:for|to|from|at|on|today|sold|bought)\b|[,.;!?]|$)",
            text, re.IGNORECASE,
        )
        if missing_quantity_match:
            fields["proposed_product"] = {
                "name": missing_quantity_match.group("product").strip(),
                "unit_label": missing_quantity_match.group("unit"),
            }
            ambiguities.append({"field": "quantity_milli", "reason": "missing_quantity"})
    if unknown_product:
        unit_match = re.search(
            rf"\b(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>[\w-]+)"
            rf"(?:\s+of)?\s+{re.escape(unknown_product)}(?=\s|$|[,.;!?।])",
            text,
            re.IGNORECASE,
        )
        fields["proposed_product"] = {
            "name": unknown_product,
            "unit_label": unit_match.group("unit") if unit_match else "unit",
            "quantity_milli": (
                parse_quantity_milli(unit_match.group("quantity")) if unit_match else None
            ),
        }
        known_product = next((candidate for candidate in products
                              if _normalized_name(candidate.name) == _normalized_name(unknown_product)), None)
        if known_product is None:
            ambiguities.append({
                "field": "product_id",
                "reason": "unknown_product",
                "code": "UNKNOWN_PRODUCT",
                "candidate": unknown_product,
            })
    invalid_amount = False
    try:
        extracted_amounts = _find_amounts(text)
    except ValueError:
        extracted_amounts = []
        invalid_amount = True
        ambiguities.append({"field": "amount_paise", "reason": "invalid_amount"})
    amount_spans = [] if wrong_unit or invalid_item or invalid_amount else extracted_amounts
    if unknown_product and not (
        re.search(rf"\b(?:for|total|worth)\s+(?:{AMOUNT_PREFIX}\s*)?{AMOUNT_BODY}(?:\s+rupees?|\b)", text, re.IGNORECASE)
        or re.search(r"\b\d[\d,]*(?:\.\d{1,2})?\s+rupees?\b", text, re.IGNORECASE)
    ):
        amount_spans = []
    receipt_cue = intent == Intent.SALE and _sale_receipt_cue(text)
    payment_spans = [span for span in amount_spans if receipt_cue and _amount_is_receipt(text, span[0], span[1])]
    sale_spans = [span for span in amount_spans if span not in payment_spans]
    payment_amount_missing = False
    if receipt_cue:
        if len(payment_spans) == 1:
            fields["payment_received_paise"] = payment_spans[0][3]
            fields["sale_payment_confirmed"] = True
        elif len(payment_spans) > 1:
            ambiguities.append({"field": "payment_received_paise", "reason": "multiple_payment_amounts"})
            payment_amount_missing = True
        else:
            ambiguities.append({"field": "payment_received_paise", "reason": "payment_amount_not_stated"})
            payment_amount_missing = True
    if invalid_amount:
        fields["invalid_amount"] = True
    if item:
        fields["items"] = [item]
        fields["total_paise"] = item["line_total_paise"]
        # In an item-price phrase, the amount is a unit price already represented by the line.
        explicit_totals = [span for span in sale_spans if re.search(
            rf"\b(?:for|total|worth)\s+(?:{AMOUNT_PREFIX}\s*)?{AMOUNT_BODY}",
            text[max(0, span[0] - 24):span[1] + 1], re.IGNORECASE,
        )]
        if explicit_totals:
            if len(explicit_totals) == 1 and explicit_totals[0][3] != item["line_total_paise"]:
                fields["stated_total_paise"] = explicit_totals[0][3]
                fields["item_total_resolution"] = None
                ambiguities.append({"field": "total_paise", "reason": "item_total_mismatch"})
            elif len(explicit_totals) > 1:
                ambiguities.append({"field": "total_paise", "reason": "multiple_sale_amounts"})
    elif intent in (Intent.SALE, Intent.PURCHASE):
        if receipt_cue and len(sale_spans) != 1:
            ambiguities.append({"field": "total_paise", "reason": "sale_amount_missing_or_ambiguous"})
        elif not receipt_cue and len(sale_spans) > 1:
            ambiguities.append({"field": "total_paise", "reason": "multiple_sale_amounts"})
        elif sale_spans:
            fields["amount_paise"] = sale_spans[0][3]
            fields["total_paise"] = sale_spans[0][3]
            if unknown_product and fields.get("proposed_product", {}).get("quantity_milli"):
                fields["proposed_product"]["line_total_paise"] = sale_spans[0][3]
    elif len(amount_spans) == 1:
        fields["amount_paise"] = amount_spans[0][3]
    elif len(amount_spans) > 1:
        ambiguities.append({"field": "amount_paise", "reason": "multiple_amounts"})

    if party_key:
        candidate = _party_candidate(text, intent)
        party, party_ambiguities = _resolve_name(text, party_table, candidate)
        if party:
            fields[party_key] = party.id
        elif candidate:
            # Retain the spoken candidate even when matching is ambiguous. A
            # candidate is not a proposed new entity: the user must select a
            # match or explicitly approve creation in draft review.
            fields["counterparty_candidate"] = {
                "name": candidate,
                "entity_type": "CUSTOMER" if party_key == "customer_id" else "SUPPLIER",
                "matches": party_ambiguities[0].get("options", []) if party_ambiguities else [],
            }
            if not party_ambiguities:
                party_ambiguities.append({
                    "field": "counterparty",
                    "reason": "unknown_entity",
                    "candidate": candidate,
                })
                # Unknown entities can be proposed for explicit review. The
                # separate candidate field remains the canonical transcript
                # extraction; nothing is created until draft confirmation.
                if intent in (Intent.SALE, Intent.CUSTOMER_RECEIPT):
                    fields["proposed_customer"] = {"name": candidate}
                else:
                    fields["proposed_supplier"] = {"name": candidate}
        ambiguities.extend(party_ambiguities)

    if intent == Intent.PURCHASE:
        # A simple note such as "purchase of Rs 150 for milk" has a total and
        # a description, but no quantity or supplier. Preserve it for review
        # without treating it as a product-linked inventory movement.
        purchase_note = re.search(
            rf"^\s*purchase\s+of\s+(?:{AMOUNT_PREFIX}\s*)?{AMOUNT_BODY}"
            rf"(?:\s+rupees?)?\s+for\s+(?P<description>.+?)\s*$",
            text,
            re.IGNORECASE,
        )
        if purchase_note:
            fields["description"] = purchase_note.group("description").strip(" .,;:!?।")

    if intent == Intent.EXPENSE:
        desc_match = re.search(
            r"\bfor\s+(.+?)(?=\s+(?:on\s+)?(?:today|yesterday|\d{4}-\d{2}-\d{2}|"
            r"\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4}|"
            r"[A-Za-z]+\s+\d{1,2},?\s+\d{4})\b|\s+(?:₹|INR\b|Rs\.?)|[,.;]|$)",
            text,
            re.IGNORECASE,
        )
        if desc_match:
            fields["description"] = desc_match.group(1).strip()

    if intent in (Intent.CUSTOMER_RECEIPT, Intent.SUPPLIER_PAYMENT):
        fields["unallocated_classification"] = None

    required: list[str]
    if intent == Intent.SALE:
        required = ["business_date"]
        required.append("total_paise" if fields.get("items") else "amount_paise")
    elif intent == Intent.PURCHASE:
        required = ["supplier_id", "business_date"]
        required.append("total_paise" if fields.get("items") else "amount_paise")
    elif intent == Intent.EXPENSE:
        required = ["amount_paise", "description", "business_date"]
    elif intent == Intent.CUSTOMER_RECEIPT:
        required = ["customer_id", "amount_paise", "business_date", "unallocated_classification"]
    else:
        required = ["supplier_id", "amount_paise", "business_date", "unallocated_classification"]
    missing = [field for field in required if not fields.get(field)]
    if fields.get("proposed_product") and fields["proposed_product"].get("quantity_milli") is None:
        missing.append("quantity_milli")
    if payment_amount_missing:
        missing.append("payment_received_paise")
    received = fields.get("payment_received_paise")
    sale_total = fields.get("total_paise", fields.get("amount_paise"))
    if received is not None and sale_total is not None and received > sale_total:
        fields.pop("payment_received_paise", None)
        ambiguities.append({"field": "payment_received_paise", "reason": "payment_exceeds_sale"})
        missing.append("payment_received_paise")
    if received is not None and not fields.get("customer_id") and not fields.get("proposed_customer"):
        missing.append("customer_id")
    if ambiguities and any(a.get("reason") == "item_total_mismatch" for a in ambiguities):
        missing.append("resolve_item_total")
    if invalid_amount:
        missing.append("amount_paise")
    if any(a.get("field") == "quantity_unit" for a in ambiguities):
        missing.append("quantity_unit")
    if invalid_item:
        missing.append("item")
    missing = list(dict.fromkeys(missing))
    if missing and parse_status != "UNSUPPORTED":
        parse_status = "PARTIAL"
    elif parse_status != "UNSUPPORTED":
        parse_status = "PARSED"
    field_status = "AMBIGUOUS" if ambiguities else ("MISSING" if missing else "RESOLVED")
    return {
        "intent": intent.value,
        "fields": fields,
        "parse_status": parse_status,
        "field_resolution_status": field_status,
        "missing_fields": missing,
        "ambiguities": ambiguities,
        "source_transcript": original_transcript,
        "source_language": language,
    }


def _validate_draft(session: Session, intent: Intent, fields: DraftFields,
                    business_id: str | None = None) -> list[str]:
    values = fields.model_dump(mode="json", exclude_none=True)
    missing: list[str] = []
    if intent == Intent.SALE:
        forbidden = ("supplier_id", "description", "unallocated_classification", "method",
                     "payment_made_paise", "purchase_payment_confirmed")
        allowed_party = "customer_id"
    elif intent == Intent.PURCHASE:
        forbidden = ("customer_id", "payment_received_paise", "sale_payment_confirmed",
                     "unallocated_classification", "method")
        allowed_party = "supplier_id"
    elif intent == Intent.EXPENSE:
        forbidden = ("customer_id", "supplier_id", "payment_received_paise", "sale_payment_confirmed",
                     "payment_made_paise", "purchase_payment_confirmed", "total_paise", "items",
                     "stated_total_paise", "item_total_resolution",
                     "unallocated_classification", "method")
        allowed_party = ""
    elif intent == Intent.CUSTOMER_RECEIPT:
        forbidden = ("supplier_id", "payment_received_paise", "sale_payment_confirmed", "payment_made_paise",
                     "purchase_payment_confirmed", "total_paise", "stated_total_paise",
                     "item_total_resolution", "items", "description")
        allowed_party = "customer_id"
    else:
        forbidden = ("customer_id", "payment_received_paise", "sale_payment_confirmed", "payment_made_paise",
                     "purchase_payment_confirmed", "total_paise", "stated_total_paise",
                     "item_total_resolution", "items", "description")
        allowed_party = "supplier_id"
    for key in forbidden:
        value = values.get(key)
        if value not in (None, [], ""):
            raise DomainError(422, "INVALID_FIELD_COMBINATION",
                              f"{key} is not valid for {intent.value}.",
                              [{"field": key, "reason": "not_allowed_for_intent"}])
    if intent in (Intent.SALE, Intent.PURCHASE):
        if values.get("stated_total_paise") is not None and not values.get("items"):
            raise DomainError(422, "INVALID_FIELD_COMBINATION",
                              "A stated item total requires product-linked items.")
        if values.get("item_total_resolution") is not None and not values.get("items"):
            raise DomainError(422, "INVALID_FIELD_COMBINATION",
                              "An item total resolution requires product-linked items.")
        if values.get("stated_total_paise") is not None and values.get("amount_paise") is not None:
            raise DomainError(422, "INVALID_FIELD_COMBINATION",
                              "Use stated_total_paise instead of amount_paise for item totals.")
    if intent in (Intent.SALE, Intent.PURCHASE) and values.get("amount_paise") is not None \
            and values.get("total_paise") is not None and not values.get("items") \
            and values["amount_paise"] != values["total_paise"]:
        raise DomainError(422, "TOTAL_MISMATCH", "Amount and transaction total must match.")
    if intent == Intent.SALE:
        if not values.get("business_date"):
            missing.append("business_date")
        if not values.get("items") and not values.get("total_paise") and not values.get("amount_paise"):
            missing.append("amount_paise")
        if values.get("items"):
            total = sum(item["line_total_paise"] for item in values["items"])
            if values.get("total_paise") is not None and values["total_paise"] != total:
                raise DomainError(422, "ITEM_TOTAL_MISMATCH", "Item totals must equal the transaction total.",
                                  [{"field": "total_paise", "reason": "does_not_match_items"}])
            _validate_item_total_resolution(values, total, missing)
        payment_received = values.get("payment_received_paise")
        sale_total = values.get("total_paise", values.get("amount_paise"))
        if values.get("source_transcript"):
            if values.get("sale_payment_confirmed") is not True:
                missing.append("sale_payment_confirmed")
            if payment_received is None:
                missing.append("payment_received_paise")
        if payment_received is not None:
            if not values.get("customer_id") and not values.get("proposed_customer"):
                missing.append("customer_id")
            if sale_total is None:
                missing.append("amount_paise")
            elif payment_received > sale_total:
                raise DomainError(422, "PAYMENT_EXCEEDS_SALE",
                                  "Payment received cannot exceed the sale amount.",
                                  [{"field": "payment_received_paise", "reason": "exceeds_sale_total"}])
    elif intent == Intent.PURCHASE:
        if not values.get("supplier_id"):
            missing.append("supplier_id")
        if not values.get("business_date"):
            missing.append("business_date")
        if not values.get("items") and not values.get("total_paise") and not values.get("amount_paise"):
            missing.append("amount_paise")
        if values.get("items"):
            total = sum(item["line_total_paise"] for item in values["items"])
            if values.get("total_paise") is not None and values["total_paise"] != total:
                raise DomainError(422, "ITEM_TOTAL_MISMATCH", "Item totals must equal the transaction total.",
                                  [{"field": "total_paise", "reason": "does_not_match_items"}])
            _validate_item_total_resolution(values, total, missing)
        payment_made = values.get("payment_made_paise")
        if values.get("source_transcript"):
            if values.get("purchase_payment_confirmed") is not True:
                missing.append("purchase_payment_confirmed")
            if payment_made is None:
                missing.append("payment_made_paise")
        purchase_total = values.get("total_paise", values.get("amount_paise"))
        if payment_made is not None and purchase_total is not None and payment_made > purchase_total:
            raise DomainError(422, "PAYMENT_EXCEEDS_PURCHASE",
                              "Supplier payment cannot exceed the purchase amount.",
                              [{"field": "payment_made_paise", "reason": "exceeds_purchase_total"}])
    elif intent == Intent.EXPENSE:
        for key in ("amount_paise", "description", "business_date"):
            if not values.get(key):
                missing.append(key)
    elif intent == Intent.CUSTOMER_RECEIPT:
        for key in ("amount_paise", "business_date", "unallocated_classification"):
            if not values.get(key):
                missing.append(key)
        if not values.get("customer_id") and not values.get("proposed_customer"):
            missing.append("customer_id")
    else:
        for key in ("amount_paise", "business_date", "unallocated_classification"):
            if not values.get(key):
                missing.append(key)
        if not values.get("supplier_id") and not values.get("proposed_supplier"):
            missing.append("supplier_id")
    if values.get("unallocated_classification") not in (None, "ADVANCE", "UNALLOCATED"):
        raise DomainError(422, "INVALID_CLASSIFICATION", "Choose ADVANCE or UNALLOCATED.")
    if values.get("invalid_amount"):
        missing.append("amount_paise")

    party_id = values.get(allowed_party) if allowed_party else None
    party_model = Customer if intent in (Intent.SALE, Intent.CUSTOMER_RECEIPT) else Supplier
    party = session.get(party_model, party_id) if party_id and intent != Intent.EXPENSE else None
    if party_id and intent != Intent.EXPENSE and (
        party is None or (business_id is not None and party.business_id != business_id)
    ):
        raise DomainError(422, "UNKNOWN_PARTY", "Select an existing customer or supplier.")
    proposed_customer = values.get("proposed_customer")
    if proposed_customer:
        if intent not in (Intent.SALE, Intent.CUSTOMER_RECEIPT):
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "A customer cannot be proposed for this intent.")
        if not proposed_customer.get("name", "").strip():
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "The proposed customer name is required.")
    proposed_supplier = values.get("proposed_supplier")
    if proposed_supplier:
        if intent not in (Intent.PURCHASE, Intent.SUPPLIER_PAYMENT):
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "A supplier cannot be proposed for this intent.")
        if not proposed_supplier.get("name", "").strip():
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "The proposed supplier name is required.")
    proposed_product = values.get("proposed_product")
    if proposed_product:
        if intent not in (Intent.SALE, Intent.PURCHASE):
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "A product cannot be proposed for this intent.")
        if not proposed_product.get("name", "").strip() or not proposed_product.get("unit_label", "").strip():
            raise DomainError(422, "INVALID_PROPOSED_ENTITY", "The proposed product name and unit are required.")
        quantity = proposed_product.get("quantity_milli")
        line_total = proposed_product.get("line_total_paise")
        if quantity is None:
            missing.append("quantity_milli")
        if (quantity is None) != (line_total is None):
            raise DomainError(422, "INVALID_PROPOSED_ITEM", "A proposed quantity requires its explicitly stated line total.")
        if line_total is not None and values.get("total_paise") != line_total:
            raise DomainError(422, "ITEM_TOTAL_MISMATCH", "The proposed item total must match the transaction total.")
    for item in values.get("items", []):
        product = session.get(Product, item["product_id"])
        if product is None or (business_id is not None and product.business_id != business_id):
            raise DomainError(422, "UNKNOWN_PRODUCT", "Select an existing product.")
    return missing


def _validate_item_total_resolution(values: dict, calculated_total: int, missing: list[str]) -> None:
    stated_total = values.get("stated_total_paise")
    resolution = values.get("item_total_resolution")
    if stated_total is None:
        if resolution is not None:
            raise DomainError(422, "INVALID_FIELD_COMBINATION",
                              "An item total resolution requires a stated transaction total.")
        if values.get("amount_paise") is not None and values["amount_paise"] != calculated_total:
            raise DomainError(422, "ITEM_TOTAL_MISMATCH", "Item totals must equal the transaction total.",
                              [{"field": "amount_paise", "reason": "does_not_match_items"}])
        values["total_paise"] = calculated_total
        return

    if resolution is None:
        missing.append("resolve_item_total")
    elif resolution == "USE_ITEM_TOTAL":
        values["total_paise"] = calculated_total
    elif resolution == "USE_STATED_TOTAL":
        if stated_total != calculated_total:
            missing.append("resolve_item_total")
        else:
            values["total_paise"] = stated_total


def create_draft(session: Session, intent: Intent, fields: DraftFields,
                 business_id: str | None = None) -> Draft:
    missing = _validate_draft(session, intent, fields, business_id)
    normalized = fields.model_dump(mode="json", exclude_none=True)
    status = "INCOMPLETE" if missing else "READY"
    draft = Draft(
        business_id=business_id or "demo-business",
        intent=intent.value,
        fields=normalized,
        status=status,
        payload_hash=payload_hash({"intent": intent.value, "fields": normalized}),
    )
    session.add(draft)
    session.flush()
    audit(session, "DRAFT_CREATED", "draft", draft.id,
          after={"status": status, "version": draft.version}, business_id=business_id)
    return draft


def edit_draft(session: Session, draft: Draft, expected_version: int, fields: DraftFields,
               business_id: str | None = None) -> Draft:
    if draft.status not in ("INCOMPLETE", "READY"):
        raise DomainError(409, "DRAFT_TERMINAL", "This draft can no longer be edited.")
    if draft.version != expected_version:
        raise DomainError(409, "STALE_DRAFT", "The draft changed; reload it before editing.")
    missing = _validate_draft(session, Intent(draft.intent), fields, business_id)
    previous = {"fields": draft.fields, "payload_hash": draft.payload_hash, "version": draft.version}
    normalized = fields.model_dump(mode="json", exclude_none=True)
    draft.fields = normalized
    draft.version += 1
    draft.status = "INCOMPLETE" if missing else "READY"
    draft.payload_hash = payload_hash({"intent": draft.intent, "fields": normalized})
    audit(session, "DRAFT_EDITED", "draft", draft.id, before=previous,
          after={"fields": normalized, "payload_hash": draft.payload_hash, "version": draft.version},
          business_id=business_id)
    return draft


def _allocation_totals(session: Session, payment_id: str | None = None,
                       transaction_id: str | None = None,
                       business_id: str | None = None) -> dict[tuple[str, str], int]:
    query = select(PaymentAllocation)
    if business_id:
        query = query.where(PaymentAllocation.business_id == business_id)
    if payment_id:
        query = query.where(PaymentAllocation.payment_id == payment_id)
    if transaction_id:
        query = query.where(PaymentAllocation.transaction_id == transaction_id)
    result: dict[tuple[str, str], int] = {}
    for event in session.scalars(query):
        key = (event.payment_id, event.transaction_id)
        delta = event.amount_paise if event.event_type == "ALLOCATE" else -event.amount_paise
        result[key] = result.get(key, 0) + delta
    return result


def _transaction_allocated(session: Session, transaction_id: str) -> int:
    return sum(amount for (_, txn_id), amount in _allocation_totals(session, transaction_id=transaction_id).items()
               if txn_id == transaction_id)


def _payment_allocated(session: Session, payment_id: str) -> int:
    return sum(amount for (pay_id, _), amount in _allocation_totals(session, payment_id=payment_id).items()
               if pay_id == payment_id)


def _stock_balances(session: Session, business_id: str | None = None) -> dict[str, int]:
    balances: dict[str, int] = {}
    query = select(StockMovement)
    if business_id:
        query = query.where(StockMovement.business_id == business_id)
    for movement in session.scalars(query):
        delta = movement.quantity_milli if movement.direction == "IN" else -movement.quantity_milli
        balances[movement.product_id] = balances.get(movement.product_id, 0) + delta
    return balances


def _make_record(
    session: Session,
    intent: Intent,
    fields: dict,
    approval_ref: str,
    validate_stock: bool = True,
    business_id: str | None = None,
) -> tuple[list[str], list[str]]:
    if intent in (Intent.SALE, Intent.PURCHASE):
        total = fields.get("total_paise", fields.get("amount_paise"))
        item_list = fields.get("items", [])
        if item_list:
            calculated = sum(item["line_total_paise"] for item in item_list)
            if total is not None and total != calculated:
                raise DomainError(422, "ITEM_TOTAL_MISMATCH", "Item totals do not reconcile.")
            total = calculated
            if validate_stock:
                deltas: dict[str, int] = {}
                for item in item_list:
                    delta = -item["quantity_milli"] if intent == Intent.SALE else item["quantity_milli"]
                    deltas[item["product_id"]] = deltas.get(item["product_id"], 0) + delta
                _final_stock_check(session, deltas)
        if not total:
            raise DomainError(422, "MISSING_AMOUNT", "A positive transaction total is required.")
        record = Transaction(
            business_id=business_id or "demo-business",
            type=intent.value, customer_id=fields.get("customer_id"),
            supplier_id=fields.get("supplier_id"), total_paise=total,
            description=fields.get("description"),
            business_date=date.fromisoformat(fields["business_date"]),
        )
    elif intent == Intent.EXPENSE:
        total = fields.get("amount_paise")
        if not total:
            raise DomainError(422, "MISSING_AMOUNT", "A positive expense amount is required.")
        record = Transaction(
            business_id=business_id or "demo-business",
            type="EXPENSE", total_paise=total, description=fields.get("description"),
            business_date=date.fromisoformat(fields["business_date"]),
        )
    elif intent in (Intent.CUSTOMER_RECEIPT, Intent.SUPPLIER_PAYMENT):
        if fields.get("unallocated_classification") not in ("ADVANCE", "UNALLOCATED"):
            raise DomainError(422, "MISSING_CLASSIFICATION", "Classify the remaining amount as ADVANCE or UNALLOCATED.")
        record = Payment(
            business_id=business_id or "demo-business",
            type=intent.value, customer_id=fields.get("customer_id"),
            supplier_id=fields.get("supplier_id"), amount_paise=fields["amount_paise"],
            unallocated_classification=fields["unallocated_classification"],
            method=fields.get("method"), business_date=date.fromisoformat(fields["business_date"]),
        )
    else:
        raise DomainError(422, "UNSUPPORTED_INTENT", "This intent is not supported.")

    session.add(record)
    session.flush()
    record_ids = [record.id]
    stock_ids: list[str] = []
    if isinstance(record, Transaction):
        for item in fields.get("items", []):
            line = TransactionItem(
                business_id=business_id or "demo-business",
                transaction_id=record.id, **item
            )
            session.add(line)
            session.flush()
            if intent in (Intent.SALE, Intent.PURCHASE):
                direction = "OUT" if intent == Intent.SALE else "IN"
                movement = StockMovement(
                    business_id=business_id or "demo-business",
                    product_id=item["product_id"], transaction_id=record.id,
                    transaction_item_id=line.id, direction=direction,
                    quantity_milli=item["quantity_milli"], action_id=approval_ref,
                )
                session.add(movement)
                session.flush()
                stock_ids.append(movement.id)
        payment_received = fields.get("payment_received_paise") if intent == Intent.SALE else None
        if payment_received:
            if not record.customer_id or payment_received > record.total_paise:
                raise DomainError(422, "INVALID_SALE_PAYMENT",
                                  "A sale payment needs its customer and cannot exceed the sale total.")
            payment = Payment(
                business_id=business_id or "demo-business",
                type="CUSTOMER_RECEIPT",
                customer_id=record.customer_id,
                amount_paise=payment_received,
                unallocated_classification="UNALLOCATED",
                business_date=record.business_date,
            )
            session.add(payment)
            session.flush()
            allocation = PaymentAllocation(
                business_id=business_id or "demo-business",
                payment_id=payment.id,
                transaction_id=record.id,
                event_type="ALLOCATE",
                amount_paise=payment_received,
                action_id=approval_ref,
            )
            session.add(allocation)
            session.flush()
            record.version += 1
            record_ids.append(payment.id)
            audit(session, "RECORD_CONFIRMED", "payment", payment.id,
                  after={"type": payment.type, "amount_paise": payment.amount_paise,
                         "allocated_transaction_id": record.id},
                  approval_reference=approval_ref, business_id=business_id)
        payment_made = fields.get("payment_made_paise") if intent == Intent.PURCHASE else None
        if payment_made:
            if not record.supplier_id or payment_made > record.total_paise:
                raise DomainError(422, "INVALID_PURCHASE_PAYMENT",
                                  "A supplier payment needs the purchase supplier and cannot exceed the purchase total.")
            payment = Payment(
                business_id=business_id or "demo-business",
                type="SUPPLIER_PAYMENT",
                supplier_id=record.supplier_id,
                amount_paise=payment_made,
                unallocated_classification="UNALLOCATED",
                business_date=record.business_date,
            )
            session.add(payment)
            session.flush()
            session.add(PaymentAllocation(
                business_id=business_id or "demo-business",
                payment_id=payment.id,
                transaction_id=record.id,
                event_type="ALLOCATE",
                amount_paise=payment_made,
                action_id=approval_ref,
            ))
            session.flush()
            record.version += 1
            record_ids.append(payment.id)
            audit(session, "RECORD_CONFIRMED", "payment", payment.id,
                  after={"type": payment.type, "amount_paise": payment.amount_paise,
                         "allocated_transaction_id": record.id},
                  approval_reference=approval_ref, business_id=business_id)
    audit(
        session, "RECORD_CONFIRMED", "payment" if isinstance(record, Payment) else "transaction",
        record.id, after={"type": record.type, "total_paise": getattr(record, "total_paise", None)
                          or getattr(record, "amount_paise", None)},
        approval_reference=approval_ref,
        business_id=business_id,
    )
    return record_ids, stock_ids


def confirm_draft(session: Session, draft: Draft, expected_version: int, expected_hash: str,
                  business_id: str | None = None) -> dict:
    if draft.status == "CONFIRMED":
        if draft.version == expected_version and draft.payload_hash == expected_hash:
            return {"draft_id": draft.id, "status": draft.status,
                    "record_ids": draft.result_record_ids, "audit_event_id": draft.audit_event_id}
        raise DomainError(409, "DRAFT_ALREADY_CONFIRMED", "Draft was confirmed with a different reviewed version.")
    if draft.status != "READY":
        raise DomainError(422, "DRAFT_INCOMPLETE", "Complete required fields before confirmation.")
    if draft.version != expected_version or draft.payload_hash != expected_hash:
        raise DomainError(409, "STALE_DRAFT", "The reviewed draft has changed.")
    expected = payload_hash({"intent": draft.intent, "fields": draft.fields})
    if expected != expected_hash:
        raise DomainError(409, "DRAFT_HASH_MISMATCH", "The reviewed payload does not match the stored draft.")
    missing = _validate_draft(
        session, Intent(draft.intent), DraftFields.model_validate(draft.fields), business_id
    )
    if missing:
        raise DomainError(422, "DRAFT_INCOMPLETE", "Complete required fields before confirmation.",
                          [{"field": item, "reason": "required"} for item in missing])
    fields = dict(draft.fields)
    proposed_customer = fields.pop("proposed_customer", None)
    if proposed_customer:
        name = proposed_customer["name"].strip()
        existing = next(
            (row for row in session.scalars(select(Customer).where(
                Customer.business_id == (business_id or "demo-business")
            )) if _normalized_name(row.name) == _normalized_name(name)),
            None,
        )
        customer = existing or Customer(name=name, business_id=business_id or "demo-business")
        if existing is None:
            session.add(customer)
            session.flush()
            audit(session, "ENTITY_CREATED", "customer", customer.id,
                  after={"name": customer.name}, approval_reference=draft.id,
                  business_id=business_id)
        if not fields.get("customer_id"):
            fields["customer_id"] = customer.id
    proposed_supplier = fields.pop("proposed_supplier", None)
    if proposed_supplier:
        name = proposed_supplier["name"].strip()
        existing = next(
            (row for row in session.scalars(select(Supplier).where(
                Supplier.business_id == (business_id or "demo-business")
            )) if _normalized_name(row.name) == _normalized_name(name)),
            None,
        )
        supplier = existing or Supplier(name=name, business_id=business_id or "demo-business")
        if existing is None:
            session.add(supplier)
            session.flush()
            audit(session, "ENTITY_CREATED", "supplier", supplier.id,
                  after={"name": supplier.name}, approval_reference=draft.id,
                  business_id=business_id)
        if not fields.get("supplier_id"):
            fields["supplier_id"] = supplier.id
    proposed_product = fields.pop("proposed_product", None)
    if proposed_product:
        name = proposed_product["name"].strip()
        unit_label = proposed_product["unit_label"].strip()
        existing = next(
            (row for row in session.scalars(select(Product).where(
                Product.business_id == (business_id or "demo-business")
            )) if _normalized_name(row.name) == _normalized_name(name)),
            None,
        )
        product = existing or Product(
            name=name, unit_label=unit_label, business_id=business_id or "demo-business"
        )
        if existing is None:
            session.add(product)
            session.flush()
            audit(session, "ENTITY_CREATED", "product", product.id,
                  after={"name": product.name, "unit_label": product.unit_label},
                  approval_reference=draft.id, business_id=business_id)
        quantity_milli = proposed_product.get("quantity_milli")
        line_total_paise = proposed_product.get("line_total_paise")
        if quantity_milli is not None and line_total_paise is not None:
            fields["items"] = [{
                "product_id": product.id,
                "quantity_milli": quantity_milli,
                "unit_price_paise": None,
                "line_total_paise": line_total_paise,
            }]
            fields.pop("amount_paise", None)
    ids, _ = _make_record(
        session, Intent(draft.intent), fields, draft.id, business_id=business_id
    )
    draft.status = "CONFIRMED"
    event = audit(session, "DRAFT_CONFIRMED", "draft", draft.id,
                  before={"status": "READY", "version": draft.version},
                  after={"status": "CONFIRMED", "record_ids": ids},
                  approval_reference=draft.id, business_id=business_id)
    draft.result_record_ids = ids
    draft.audit_event_id = event.id
    return {"draft_id": draft.id, "status": draft.status, "record_ids": ids, "audit_event_id": event.id}


def _action_payload(action: Action) -> dict:
    return {"kind": action.kind, "payload": action.payload, "target_versions": action.target_versions}


def propose_action(session: Session, request_data: dict,
                   business_id: str | None = None) -> Action:
    kind = request_data["kind"]
    payload: dict
    targets = request_data["target_versions"]
    if kind == "ALLOCATE_PAYMENT":
        payment = session.get(Payment, request_data.get("payment_id"))
        if payment is None or (business_id and payment.business_id != business_id):
            raise DomainError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
        allocations = request_data.get("allocations", [])
        if not allocations:
            raise DomainError(422, "EMPTY_ALLOCATIONS", "At least one allocation is required.")
        payload = {"payment_id": payment.id, "allocations": allocations}
        expected_targets = {payment.id}
        expected_targets.update(item["transaction_id"] for item in allocations)
        _validate_allocation_proposal(session, payment, allocations)
    elif kind == "RELEASE_ALLOCATIONS":
        payment = session.get(Payment, request_data.get("payment_id"))
        if payment is None or (business_id and payment.business_id != business_id):
            raise DomainError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
        allocation_ids = request_data.get("allocation_event_ids", [])
        if not allocation_ids:
            raise DomainError(422, "EMPTY_ALLOCATIONS", "Select allocation events to release.")
        if len(set(allocation_ids)) != len(allocation_ids):
            raise DomainError(422, "DUPLICATE_ALLOCATION", "An allocation can be released only once.")
        events = [session.get(PaymentAllocation, event_id) for event_id in allocation_ids]
        if any(event is None or event.event_type != "ALLOCATE" or event.payment_id != payment.id
               for event in events):
            raise DomainError(422, "INVALID_ALLOCATION_RELEASE",
                              "Each release must reference an original allocation for this payment.")
        already_released = {event.reverses_allocation_event_id for event in session.scalars(
            select(PaymentAllocation).where(PaymentAllocation.event_type == "RELEASE")
        )}
        if any(event.id in already_released for event in events if event is not None):
            raise DomainError(409, "ALLOCATION_ALREADY_RELEASED", "An allocation was already released.")
        payload = {"payment_id": payment.id, "allocation_event_ids": allocation_ids}
        expected_targets = {payment.id}
        expected_targets.update(event.transaction_id for event in events if event is not None)
    elif kind in ("CORRECT_TRANSACTION", "REVERSE_TRANSACTION"):
        target = session.get(Transaction, request_data.get("transaction_id"))
        if target is None or (business_id and target.business_id != business_id):
            raise DomainError(404, "TRANSACTION_NOT_FOUND", "Transaction not found.")
        if session.scalar(select(TransactionReversal.id).where(TransactionReversal.transaction_id == target.id)):
            raise DomainError(409, "ALREADY_REVERSED", "Transaction is already reversed.")
        if _transaction_allocated(session, target.id) != 0:
            raise DomainError(409, "ALLOCATIONS_ACTIVE", "Release active allocations before correction or reversal.")
        payload = {
            "transaction_id": target.id,
            "replacement": request_data.get("replacement"),
            "reason": request_data.get("reason", ""),
        }
        if kind == "CORRECT_TRANSACTION":
            replacement = payload["replacement"]
            if not replacement:
                raise DomainError(422, "REPLACEMENT_REQUIRED", "A replacement transaction is required.")
            if replacement.get("type") != target.type:
                raise DomainError(422, "TRANSACTION_TYPE_IMMUTABLE",
                                  "A correction cannot change transaction type.")
            replacement_fields = {key: value for key, value in replacement.items() if key != "type"}
            normalized_replacement = DraftFields.model_validate(replacement_fields)
            missing = _validate_draft(session, Intent(target.type), normalized_replacement)
            if missing:
                raise DomainError(422, "REPLACEMENT_INCOMPLETE", "Replacement transaction is incomplete.",
                                  [{"field": field, "reason": "required"} for field in missing])
        expected_targets = {target.id}
        if kind == "REVERSE_TRANSACTION" and not payload["reason"]:
            raise DomainError(422, "REASON_REQUIRED", "A reversal reason is required.")
    elif kind in ("REVERSE_PAYMENT", "CORRECT_PAYMENT"):
        payment = session.get(Payment, request_data.get("payment_id"))
        if payment is None or (business_id and payment.business_id != business_id):
            raise DomainError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
        if session.scalar(select(PaymentReversal.id).where(PaymentReversal.payment_id == payment.id)):
            raise DomainError(409, "ALREADY_REVERSED", "Payment is already reversed.")
        payload = {"payment_id": payment.id, "reason": request_data.get("reason", "")}
        expected_targets = {payment.id}
        totals = _allocation_totals(session, payment_id=payment.id)
        active_allocations = [{"transaction_id": transaction_id, "amount_paise": amount}
                              for (payment_id, transaction_id), amount in totals.items()
                              if payment_id == payment.id and amount > 0]
        expected_targets.update(item["transaction_id"] for item in active_allocations)
        if kind == "CORRECT_PAYMENT":
            if not payload["reason"]:
                raise DomainError(422, "REASON_REQUIRED", "A correction reason is required.")
            replacement = request_data.get("replacement")
            if not isinstance(replacement, dict):
                raise DomainError(422, "REPLACEMENT_REQUIRED", "A replacement payment is required.")
            amount = replacement.get("amount_paise")
            if type(amount) is not int or amount <= 0:
                raise DomainError(422, "INVALID_REPLACEMENT_AMOUNT", "Replacement amount must be a positive integer number of paise.")
            for immutable in ("type", "customer_id", "supplier_id"):
                if replacement.get(immutable, getattr(payment, immutable)) != getattr(payment, immutable):
                    raise DomainError(422, "PAYMENT_PARTY_IMMUTABLE", "A correction cannot change payment type or party.")
            try:
                corrected_date = date.fromisoformat(replacement.get("business_date", payment.business_date.isoformat()))
            except (TypeError, ValueError):
                raise DomainError(422, "INVALID_BUSINESS_DATE", "Enter a valid business date.")
            payload["replacement"] = {
                "amount_paise": amount,
                "unallocated_classification": replacement.get("unallocated_classification", payment.unallocated_classification),
                "method": replacement.get("method", payment.method),
                "description": replacement.get("description", payment.description),
                "business_date": corrected_date.isoformat(),
            }
            if payload["replacement"]["unallocated_classification"] not in ("ADVANCE", "UNALLOCATED"):
                raise DomainError(422, "INVALID_CLASSIFICATION", "Choose ADVANCE or UNALLOCATED.")
        elif not payload["reason"]:
            raise DomainError(422, "REASON_REQUIRED", "A reversal reason is required.")
    else:
        raise DomainError(422, "UNSUPPORTED_ACTION", "This action is not supported.")

    if set(targets) != expected_targets:
        raise DomainError(422, "TARGET_VERSION_SET_INVALID",
                          "Include the current version for every affected record and no others.")
    for record_id, expected_version in targets.items():
        actual = _current_version(session, record_id)
        if actual is None:
            raise DomainError(404, "TARGET_NOT_FOUND", "A target record was not found.")
        if actual != expected_version:
            raise DomainError(409, "STALE_TARGET", "A target record changed; create a new proposal.")

    action = Action(
        business_id=business_id or "demo-business",
        kind=kind, payload=payload, payload_hash="",
        target_versions=targets, status="PROPOSED",
    )
    action.payload_hash = payload_hash(_action_payload(action))
    session.add(action)
    session.flush()
    audit(session, "ACTION_PROPOSED", "action", action.id,
          after={"kind": kind, "payload_hash": action.payload_hash},
          business_id=action.business_id)
    return action


def _validate_allocation_proposal(session: Session, payment: Payment, allocations: list[dict],
                                  business_id: str | None = None) -> None:
    payment_reversed = session.scalar(select(PaymentReversal.id).where(PaymentReversal.payment_id == payment.id))
    if payment_reversed:
        raise DomainError(409, "PAYMENT_REVERSED", "Cannot allocate a reversed payment.")
    tx_allocations: dict[str, int] = {}
    for item in allocations:
        txn = session.get(Transaction, item.get("transaction_id"))
        amount = item.get("amount_paise")
        if txn is None:
            raise DomainError(404, "TRANSACTION_NOT_FOUND", "An allocation target was not found.")
        if not isinstance(amount, int) or amount <= 0:
            raise DomainError(422, "INVALID_ALLOCATION", "Allocation amounts must be positive integer paise.")
        if session.scalar(select(TransactionReversal.id).where(TransactionReversal.transaction_id == txn.id)):
            raise DomainError(409, "TRANSACTION_REVERSED", "Cannot allocate to a reversed transaction.")
        expected_party = payment.customer_id if payment.type == "CUSTOMER_RECEIPT" else payment.supplier_id
        transaction_party = txn.customer_id if payment.type == "CUSTOMER_RECEIPT" else txn.supplier_id
        expected_type = "SALE" if payment.type == "CUSTOMER_RECEIPT" else "PURCHASE"
        if txn.type != expected_type or transaction_party != expected_party:
            raise DomainError(422, "PARTY_MISMATCH", "Payment and transaction must have the same party and direction.")
        tx_allocations[txn.id] = tx_allocations.get(txn.id, 0) + amount
    if sum(tx_allocations.values()) + _payment_allocated(session, payment.id) > payment.amount_paise:
        raise DomainError(409, "PAYMENT_OVERALLOCATED", "Allocations exceed the payment amount.")
    for transaction_id, amount in tx_allocations.items():
        txn = session.get(Transaction, transaction_id)
        outstanding = txn.total_paise - _transaction_allocated(session, transaction_id)
        if amount > outstanding:
            raise DomainError(409, "TRANSACTION_OVERALLOCATED", "Allocation exceeds transaction outstanding.")


def confirm_action(session: Session, action: Action, request_data: dict) -> Action:
    if action.status == "DESTRUCTIVE_CONFIRMED":
        if (action.payload_hash == request_data["payload_hash"]
                and action.confirmation_phrase == request_data["confirmation_phrase"]):
            return action
        raise DomainError(409, "ACTION_ALREADY_CONFIRMED",
                          "The destructive confirmation is already bound to this exact action.")
    if action.status in ("APPLIED", "CANCELLED", "STALE"):
        raise DomainError(409, "ACTION_TERMINAL", "This action is already terminal.")
    if action.payload_hash != request_data["payload_hash"]:
        raise DomainError(409, "ACTION_HASH_MISMATCH", "Confirmation does not match the proposal.")
    if action.kind not in ("REVERSE_TRANSACTION", "REVERSE_PAYMENT"):
        raise DomainError(422, "NOT_DESTRUCTIVE", "This action does not require destructive confirmation.")
    expected_phrase = f"REVERSE {action.payload.get('transaction_id') or action.payload.get('payment_id')}"
    if request_data["confirmation_phrase"] != expected_phrase:
        raise DomainError(422, "CONFIRMATION_PHRASE_INVALID", "Enter the exact confirmation phrase shown.")
    action.status = "DESTRUCTIVE_CONFIRMED"
    action.confirmation_phrase = expected_phrase
    audit(session, "DESTRUCTIVE_ACTION_CONFIRMED", "action", action.id,
          after={"confirmation_phrase": expected_phrase}, approval_reference=action.id,
          business_id=action.business_id)
    return action


def _current_version(session: Session, record_id: str) -> int | None:
    return session.get(Transaction, record_id).version if session.get(Transaction, record_id) else (
        session.get(Payment, record_id).version if session.get(Payment, record_id) else None
    )


def _validate_action_versions(session: Session, action: Action, versions: dict) -> None:
    if versions != action.target_versions:
        raise DomainError(409, "VERSION_SNAPSHOT_MISMATCH", "Approval versions differ from the proposal.")
    stale = False
    for record_id, expected in action.target_versions.items():
        actual = _current_version(session, record_id)
        if actual != expected:
            stale = True
    if stale:
        action.status = "STALE"
        audit(session, "ACTION_STALE", "action", action.id,
              after={"expected_versions": action.target_versions}, approval_reference=action.id,
              business_id=action.business_id)
        raise DomainError(409, "STALE_ACTION", "A target record changed; create a new proposal.")


def _final_stock_check(session: Session, stock_deltas: dict[str, int]) -> None:
    balances = _stock_balances(session)
    for product_id, delta in stock_deltas.items():
        if balances.get(product_id, 0) + delta < 0:
            raise DomainError(409, "INSUFFICIENT_STOCK", "The final stock balance would be negative.")


def approve_action(session: Session, action: Action, request_data: dict, idempotency_key: str) -> dict:
    request_hash = payload_hash({"action_id": action.id, "request": request_data})
    prior = session.get(IdempotencyResult, idempotency_key)
    if prior:
        if prior.business_id != action.business_id:
            raise DomainError(409, "IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another business.")
        if prior.request_hash != request_hash:
            raise DomainError(409, "IDEMPOTENCY_KEY_REUSED", "Idempotency key was used with a different request.")
        return prior.response
    if action.status == "APPLIED":
        if (action.payload_hash == request_data.get("payload_hash")
                and action.target_versions == request_data.get("expected_versions")):
            result = {"id": action.id, "status": "APPLIED", "result_ids": action.result_ids,
                      "audit_event_id": action.audit_event_id}
            session.add(IdempotencyResult(
                key=idempotency_key, business_id=action.business_id,
                request_hash=request_hash, response=result
            ))
            return result
        raise DomainError(409, "ACTION_ALREADY_APPLIED", "Action was already applied with another request.")
    if action.status in ("CANCELLED", "STALE"):
        raise DomainError(409, "ACTION_TERMINAL", "This action is no longer applicable.")
    if request_data.get("payload_hash") != action.payload_hash:
        raise DomainError(409, "ACTION_HASH_MISMATCH", "Approval does not match the proposal.")
    if payload_hash(_action_payload(action)) != action.payload_hash:
        raise DomainError(409, "ACTION_PAYLOAD_CHANGED", "Stored proposal integrity check failed.")
    destructive = action.kind in ("REVERSE_TRANSACTION", "REVERSE_PAYMENT")
    if destructive and action.status != "DESTRUCTIVE_CONFIRMED":
        raise DomainError(422, "DESTRUCTIVE_CONFIRMATION_REQUIRED",
                          "Confirm the destructive action separately before approval.")
    if not destructive and action.status != "PROPOSED":
        raise DomainError(409, "ACTION_STATE_INVALID", "Action is not awaiting approval.")
    _validate_action_versions(session, action, request_data.get("expected_versions", {}))

    result_ids: list[str] = []
    if action.kind == "ALLOCATE_PAYMENT":
        payment = session.get(Payment, action.payload["payment_id"])
        _validate_allocation_proposal(session, payment, action.payload["allocations"])
        for item in action.payload["allocations"]:
            event = PaymentAllocation(
                business_id=action.business_id,
                payment_id=payment.id, transaction_id=item["transaction_id"],
                event_type="ALLOCATE", amount_paise=item["amount_paise"], action_id=action.id,
            )
            session.add(event)
            session.flush()
            txn = session.get(Transaction, item["transaction_id"])
            txn.version += 1
            result_ids.append(event.id)
        payment.version += 1
    elif action.kind == "RELEASE_ALLOCATIONS":
        payment = session.get(Payment, action.payload["payment_id"])
        original_events = []
        for event_id in action.payload["allocation_event_ids"]:
            allocation = session.get(PaymentAllocation, event_id)
            if (allocation is None or allocation.event_type != "ALLOCATE"
                    or allocation.payment_id != payment.id):
                raise DomainError(409, "ALLOCATION_CHANGED", "An allocation is no longer releasable.")
            if session.scalar(select(PaymentAllocation.id).where(
                PaymentAllocation.reverses_allocation_event_id == allocation.id
            )):
                raise DomainError(409, "ALLOCATION_ALREADY_RELEASED", "An allocation was already released.")
            original_events.append(allocation)
        for allocation in original_events:
            active = _allocation_totals(session, payment_id=payment.id,
                                        transaction_id=allocation.transaction_id).get(
                                            (payment.id, allocation.transaction_id), 0)
            if active < allocation.amount_paise:
                raise DomainError(409, "ALLOCATION_RELEASE_EXCEEDS_ACTIVE",
                                  "Release cannot exceed the active allocation.")
            release_event = PaymentAllocation(
                business_id=action.business_id,
                payment_id=payment.id,
                transaction_id=allocation.transaction_id,
                event_type="RELEASE",
                amount_paise=allocation.amount_paise,
                reverses_allocation_event_id=allocation.id,
                action_id=action.id,
            )
            session.add(release_event)
            session.flush()
            session.get(Transaction, allocation.transaction_id).version += 1
            result_ids.append(release_event.id)
        payment.version += 1
    elif action.kind in ("REVERSE_TRANSACTION", "CORRECT_TRANSACTION"):
        target = session.get(Transaction, action.payload["transaction_id"])
        if _transaction_allocated(session, target.id) != 0:
            raise DomainError(409, "ALLOCATIONS_ACTIVE", "Release allocations before correction or reversal.")
        if session.scalar(select(TransactionReversal.id).where(TransactionReversal.transaction_id == target.id)):
            raise DomainError(409, "ALREADY_REVERSED", "Transaction is already reversed.")
        replacement = action.payload.get("replacement")
        inverse_stock: dict[str, int] = {}
        original_items = list(session.scalars(select(TransactionItem).where(TransactionItem.transaction_id == target.id)))
        for item in original_items:
            delta = item.quantity_milli if target.type == "SALE" else (
                -item.quantity_milli if target.type == "PURCHASE" else 0
            )
            inverse_stock[item.product_id] = inverse_stock.get(item.product_id, 0) + delta
        final_stock_delta = dict(inverse_stock)
        if action.kind == "CORRECT_TRANSACTION" and replacement:
            for item in replacement.get("items", []):
                delta = -item["quantity_milli"] if replacement["type"] == "SALE" else item["quantity_milli"]
                final_stock_delta[item["product_id"]] = final_stock_delta.get(item["product_id"], 0) + delta
        _final_stock_check(session, final_stock_delta)
        if action.kind == "CORRECT_TRANSACTION" and not replacement:
            raise DomainError(422, "REPLACEMENT_REQUIRED", "A replacement transaction is required.")
        replacement_intent = None
        if action.kind == "CORRECT_TRANSACTION":
            replacement_intent = Intent(replacement["type"])
            replacement_fields = {key: value for key, value in replacement.items() if key != "type"}
            draft_fields = DraftFields.model_validate(replacement_fields)
            missing = _validate_draft(session, replacement_intent, draft_fields, action.business_id)
            if missing:
                raise DomainError(422, "REPLACEMENT_INCOMPLETE", "Replacement transaction is incomplete.")
        new_ids: list[str] = []
        if action.kind == "CORRECT_TRANSACTION":
            new_ids, _ = _make_record(
                session, replacement_intent, replacement, action.id, validate_stock=False,
                business_id=action.business_id
            )
            result_ids.extend(new_ids)
        reversal = TransactionReversal(
            business_id=action.business_id,
            transaction_id=target.id,
            replacement_transaction_id=new_ids[0] if new_ids else None,
            reason=action.payload.get("reason") or "Correction",
            action_id=action.id,
        )
        session.add(reversal)
        session.flush()
        for product_id, delta in inverse_stock.items():
            if delta:
                session.add(StockMovement(
                    business_id=action.business_id,
                    product_id=product_id,
                    transaction_id=target.id,
                    direction="IN" if delta > 0 else "OUT",
                    quantity_milli=abs(delta),
                    action_id=action.id,
                ))
        session.flush()
        target.version += 1
        result_ids.append(reversal.id)
    elif action.kind in ("REVERSE_PAYMENT", "CORRECT_PAYMENT"):
        payment = session.get(Payment, action.payload["payment_id"])
        if session.scalar(select(PaymentReversal.id).where(PaymentReversal.payment_id == payment.id)):
            raise DomainError(409, "ALREADY_REVERSED", "Payment is already reversed.")
        active = _allocation_totals(session, payment_id=payment.id)
        carried_allocations: list[tuple[str, int]] = []
        replacement_amount = action.payload.get("replacement", {}).get("amount_paise") if action.kind == "CORRECT_PAYMENT" else None
        allocation_capacity = replacement_amount
        for (pay_id, txn_id), amount in sorted(active.items(), key=lambda item: item[0][1]):
            if pay_id == payment.id and amount > 0:
                carried_amount = amount if allocation_capacity is None else min(amount, allocation_capacity)
                if carried_amount > 0:
                    carried_allocations.append((txn_id, carried_amount))
                    if allocation_capacity is not None:
                        allocation_capacity -= carried_amount
                events = list(session.scalars(select(PaymentAllocation).where(
                    PaymentAllocation.payment_id == payment.id,
                    PaymentAllocation.transaction_id == txn_id,
                    PaymentAllocation.event_type == "ALLOCATE",
                )))
                already_released = {event.reverses_allocation_event_id for event in session.scalars(
                    select(PaymentAllocation).where(PaymentAllocation.event_type == "RELEASE")
                )}
                remaining = amount
                for allocation in events:
                    if allocation.id in already_released:
                        continue
                    if allocation.amount_paise <= remaining:
                        session.add(PaymentAllocation(
                            business_id=action.business_id,
                            payment_id=payment.id, transaction_id=txn_id, event_type="RELEASE",
                            amount_paise=allocation.amount_paise,
                            reverses_allocation_event_id=allocation.id, action_id=action.id,
                        ))
                        remaining -= allocation.amount_paise
                    if remaining == 0:
                        break
                txn = session.get(Transaction, txn_id)
                txn.version += 1
        reversal = PaymentReversal(
            business_id=action.business_id,
            payment_id=payment.id, reason=action.payload.get("reason") or "Correction", action_id=action.id
        )
        session.add(reversal)
        payment.version += 1
        session.flush()
        result_ids.append(reversal.id)
        if action.kind == "CORRECT_PAYMENT":
            fields = action.payload["replacement"]
            replacement_payment = Payment(
                business_id=action.business_id, type=payment.type,
                customer_id=payment.customer_id, supplier_id=payment.supplier_id,
                amount_paise=fields["amount_paise"],
                unallocated_classification=fields["unallocated_classification"],
                method=fields["method"], description=fields["description"],
                business_date=date.fromisoformat(fields["business_date"]),
            )
            session.add(replacement_payment)
            session.flush()
            result_ids.append(replacement_payment.id)
            for txn_id, amount in carried_allocations:
                session.add(PaymentAllocation(
                    business_id=action.business_id, payment_id=replacement_payment.id,
                    transaction_id=txn_id, event_type="ALLOCATE", amount_paise=amount,
                    action_id=action.id,
                ))

    action.status = "APPLIED"
    action.result_ids = result_ids
    event = audit(session, "ACTION_APPLIED", "action", action.id,
                  after={"kind": action.kind, "result_ids": result_ids}, approval_reference=action.id,
                  business_id=action.business_id)
    action.audit_event_id = event.id
    response = {"id": action.id, "status": "APPLIED", "result_ids": result_ids,
                "audit_event_id": event.id}
    session.add(IdempotencyResult(
        key=idempotency_key, business_id=action.business_id,
        request_hash=request_hash, response=response
    ))
    session.flush()
    return response


def dashboard_summary(session: Session, business_id: str | None = None) -> dict[str, int]:
    reversed_txns = select(TransactionReversal.transaction_id)
    reversed_payments = select(PaymentReversal.payment_id)
    txn_query = select(Transaction).where(~Transaction.id.in_(reversed_txns))
    pay_query = select(Payment).where(~Payment.id.in_(reversed_payments))
    if business_id:
        txn_query = txn_query.where(Transaction.business_id == business_id)
        pay_query = pay_query.where(Payment.business_id == business_id)
    transactions = list(session.scalars(txn_query))
    sales = sum(t.total_paise for t in transactions if t.type == "SALE")
    purchases = sum(t.total_paise for t in transactions if t.type == "PURCHASE")
    expenses = sum(t.total_paise for t in transactions if t.type == "EXPENSE")
    active_payments = list(session.scalars(pay_query))
    allocations = _allocation_totals(session, business_id=business_id)
    txn_allocated: dict[str, int] = {}
    payment_allocated: dict[str, int] = {}
    for (payment_id, transaction_id), amount in allocations.items():
        txn_allocated[transaction_id] = txn_allocated.get(transaction_id, 0) + amount
        payment_allocated[payment_id] = payment_allocated.get(payment_id, 0) + amount
    active_txn_ids = {t.id for t in transactions}
    active_payment_ids = {p.id for p in active_payments}
    receivables = sum(t.total_paise - txn_allocated.get(t.id, 0)
                      for t in transactions if t.type == "SALE")
    payables = sum(t.total_paise - txn_allocated.get(t.id, 0)
                   for t in transactions if t.type == "PURCHASE")
    cust_adv = supp_adv = cust_unalloc = supp_unalloc = 0
    for payment in active_payments:
        remainder = payment.amount_paise - payment_allocated.get(payment.id, 0)
        if payment.type == "CUSTOMER_RECEIPT":
            if payment.unallocated_classification == "ADVANCE":
                cust_adv += remainder
            else:
                cust_unalloc += remainder
        else:
            if payment.unallocated_classification == "ADVANCE":
                supp_adv += remainder
            else:
                supp_unalloc += remainder
    return {
        "sales_total_paise": sales,
        "purchase_total_paise": purchases,
        "expense_total_paise": expenses,
        "customer_receivables_paise": receivables,
        "supplier_payables_paise": payables,
        "customer_advances_paise": cust_adv,
        "supplier_advances_paise": supp_adv,
        "customer_unallocated_paise": cust_unalloc,
        "supplier_unallocated_paise": supp_unalloc,
    }
