"""Conservative, reversible-to-source normalization for command parsing.

Only known cue words and number phrases in numeric contexts are normalized.
The caller must retain the original transcript; unknown words are left intact.
"""
from __future__ import annotations

import re


_NUMBERS: dict[str, dict[str, int | str]] = {
    "en": {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
        "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
        "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
        "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
        "hundred": "hundred", "thousand": "thousand", "lakh": "lakh",
        "lac": "lakh", "million": "million", "crore": "crore", "and": 0,
        "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5,
        "cheh": 6, "chhah": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
        "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14,
        "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18,
        "unnis": 19, "bees": 20, "tees": 30, "chalis": 40, "pachas": 50,
        "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
        "sau": "hundred", "hazar": "thousand", "hazaar": "thousand",
    },
    "hi": {
        "शून्य": 0, "एक": 1, "एक्": 1, "दो": 2, "तीन": 3, "चार": 4,
        "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8,
        "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13,
        "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
        "उन्नीस": 19, "बीस": 20, "तीस": 30, "चालीस": 40, "पचास": 50,
        "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "सौ": "hundred",
        "हज़ार": "thousand", "हजार": "thousand", "लाख": "lakh", "करोड़": "crore",
        "aur": 0, "और": 0,
    },
    "gu": {
        "શૂન્ય": 0, "એક": 1, "બે": 2, "ત્રણ": 3, "ચાર": 4, "પાંચ": 5,
        "છ": 6, "સાત": 7, "આઠ": 8, "નવ": 9, "દસ": 10, "અગિયાર": 11,
        "બાર": 12, "તેર": 13, "ચૌદ": 14, "પંદર": 15, "સોળ": 16,
        "સત્તર": 17, "અઢાર": 18, "ઓગણીસ": 19, "વીસ": 20, "ત્રીસ": 30,
        "ચાલીસ": 40, "પચાસ": 50, "સાઠ": 60, "સિત્તેર": 70, "એંસી": 80,
        "નેવું": 90, "સો": "hundred", "હજાર": "thousand", "લાખ": "lakh",
        "કરોડ": "crore", "અને": 0, "પાંચસો": 500, "બારસો": 1200,
    },
}

_TOKENS = {
    "hi": {
        "sale": (r"बेच(?:ा|ी|े|ना| दिया| दी| दिए)", "sold"),
        "purchase": (r"खरीद(?:ा|ी|े|ना| लिया| ली| लिए)", "bought"),
        "expense": (r"खर्च\s+(?:किया|किए|की|हुआ|हुए)", "spent"),
        "receipt": (r"(?:मिले|मिला|मिली|प्राप्त\s+हुए?|आए|आया)", "received"),
        "payment": (r"(?:दिए|दिया|दी|चुकाए|चुकाया|भुगतान\s+किया)", "paid"),
        "from": (r"से|की\s+तरफ\s+से", "from"),
        "to": (r"को", "to"),
        "for": (r"के\s+लिए|में", "for"),
        "rupees": (r"रुपये|रुपया|रुपए|रु\.?", "rupees"),
        "kg": (r"किलोग्राम|किलो", "kg"),
        "today": (r"आज", "today"),
        "yesterday": (r"कल", "yesterday"),
    },
    "gu": {
        "sale": (r"વેચ(?:્યો|ી|્યું|્યા|ો)", "sold"),
        "purchase": (r"ખરીદ(?:્યું|્યો|ી|્યા)", "bought"),
        "expense": (r"ખર્ચ\s+(?:કર્યો|કર્યું|કર્યા|થયો)", "spent"),
        "receipt": (r"(?:મળ્યા|મળ્યો|મળી|મળ્યું|પ્રાપ્ત\s+થયું)", "received"),
        "payment": (r"(?:ચૂકવ્યા|ચૂકવ્યું|આપ્યા|આપ્યું|ભર્યા)", "paid"),
        "from": (r"થી|તરફથી", "from"),
        "to": (r"ને", "to"),
        "for": (r"માટે|માં", "for"),
        "rupees": (r"રૂપિયા|રૂપિયો|રૂ\.?", "rupees"),
        "kg": (r"કિલોગ્રામ|કિલો", "kg"),
        "today": (r"આજે", "today"),
        "yesterday": (r"ગઈકાલે|ગઇકાલે", "yesterday"),
    },
}

_CURRENCY = {
    "hi": r"\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u0930\u0941\u092a\u090f|\u0930\u0941\.?",
    "gu": r"(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe(?:\u0aa8\u0acb|\u0aae\u0abe\u0a82)?|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u0ab0\u0ac2\.?)",
}

# Correct Unicode cue lexicons. Older tables above contain mojibake from a
# historical encoding conversion; these narrowly bounded patterns are the
# active lexicon for the three current product locales.
_ACTIVE_TOKENS: dict[str, tuple[tuple[str, str], ...]] = {
    "hi": (
        (r"\u092c\u0947\u091a(?:\u093e|\u0940|\u0947|\u0928\u093e)?(?:\s+\u0926\u093f\u092f\u093e)?", "sold"),
        (r"\u0916\u0930\u0940\u0926(?:\u093e|\u0940|\u0947|\u0928\u093e)?", "bought"),
        (r"\u0916\u0930\u094d\u091a\s+(?:\u0915\u093f\u092f\u093e|\u0915\u093f\u090f|\u0939\u0941\u0906)", "spent"),
        (r"(?:\u092e\u093f\u0932\s+\u0917\u090f|\u092e\u093f\u0932\u0947|\u092e\u093f\u0932\u093e|\u092e\u093f\u0932\u0940|\u092a\u094d\u0930\u093e\u092a\u094d\u0924\s+\u0939\u0941\u0906)", "received"),
        (r"(?:\u0926\u093f\u090f|\u0926\u093f\u092f\u093e|\u0926\u0940|\u091a\u0941\u0915\u093e\u090f|\u092d\u0941\u0917\u0924\u093e\u0928\s+\u0915\u093f\u092f\u093e)", "paid"),
        (r"\u0938\u0947", "from"), (r"\u0915\u094b", "to"),
        (r"\u0915\u0947\s+\u0932\u093f\u090f|\u092e\u0947\u0902", "for"),
        (r"\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u093e|\u0930\u0941\.?", "rupees"),
        (r"\u0915\u093f\u0932\u094b\u0917\u094d\u0930\u093e\u092e|\u0915\u093f\u0932\u094b", "kg"),
        (r"\u0906\u091c", "today"), (r"\u0915\u0932", "yesterday"),
    ),
    "gu": (
        (r"\u0ab5\u0ac7\u0a9a\u0abe\u0a88\s+\u0a97\u0a88", "sold"),
        (r"\u0ab5\u0ac7\u0a9a(?:\u094d\u0aaf\u0acb|\u094d\u0aaf\u0ac1\u0a82|\u094d\u0aaf\u0abe|\u0940)", "sold"),
        (r"\u0a96\u0ab0\u0ac0\u0aa6(?:\u094d\u0aaf\u0ac1\u0a82|\u094d\u0aaf\u0acb|\u0940|\u094d\u0aaf\u0abe)", "bought"),
        (r"\u0a96\u0ab0\u094d\u0a9a\s+(?:\u0a95\u0ab0\u094d\u0aaf\u0acb|\u0a95\u0ab0\u094d\u0aaf\u0ac1\u0a82|\u0a95\u0ab0\u094d\u0aaf\u0abe)", "spent"),
        (r"(?:\u0aae\u0ab3\u0acd\u0aaf\u0abe|\u0aae\u0ab3\u0acd\u0aaf\u0ac1\u0a82|\u0aae\u0ab3\u0acd\u0aaf\u0acb|\u0aae\u0ab3\u0ac0|\u0aaa\u0acd\u0ab0\u0abe\u0aaa\u0acd\u0aa4\s+\u0aa5\u0aaf\u0ac1\u0a82)", "received"),
        (r"(?:\u0a86\u0aaa\u0acd\u0aaf\u0abe|\u0a86\u0aaa\u0acd\u0aaf\u0ac1\u0a82|\u0a9a\u0ac2\u0a95\u0ab5\u0acd\u0aaf\u0abe|\u0aad\u0ab0\u0acd\u0aaf\u0abe)", "paid"),
        (r"\u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0|\u0aa5\u0ac0|\u0aa4\u0ab0\u0aab\u0aa5\u0ac0", "from"),
        (r"\u0aa8\u0ac7", "to"), (r"\u0aae\u0abe\u0a9f\u0ac7|\u0aae\u0abe\u0a82", "for"),
        (r"\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe(?:\u0aa8\u0acb|\u0aae\u0abe\u0a82)?|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u0ab0\u0ac2\.?", "rupees"),
        (r"\u0a95\u0abf\u0ab2\u0acb\u0a97\u0acd\u0ab0\u0abe\u0aae|\u0a95\u0abf\u0ab2\u0acb", "kg"),
        (r"\u0a86\u0a9c\u0ac7", "today"),
    ),
}

_ACTIVE_NUMBERS: dict[str, dict[str, int | str]] = {
    "hi": {
        "\u0936\u0942\u0928\u094d\u092f": 0, "\u090f\u0915": 1, "\u0926\u094b": 2, "\u0924\u0940\u0928": 3, "\u091a\u093e\u0930": 4,
        "\u092a\u093e\u0902\u091a": 5, "\u092a\u093e\u0901\u091a": 5, "\u091b\u0939": 6, "\u0938\u093e\u0924": 7, "\u0906\u0920": 8,
        "\u0928\u094c": 9, "\u0926\u0938": 10, "\u0917\u094d\u092f\u093e\u0930\u0939": 11, "\u092c\u093e\u0930\u0939": 12,
        "\u0924\u0947\u0930\u0939": 13, "\u091a\u094c\u0926\u0939": 14, "\u092a\u0902\u0926\u094d\u0930\u0939": 15, "\u0938\u094b\u0932\u0939": 16,
        "\u0938\u0924\u094d\u0930\u0939": 17, "\u0905\u0920\u093e\u0930\u0939": 18, "\u0909\u0928\u094d\u0928\u0940\u0938": 19,
        "\u092c\u0940\u0938": 20, "\u0907\u0915\u094d\u0915\u0940\u0938": 21, "\u092c\u093e\u0908\u0938": 22, "\u0924\u0947\u0908\u0938": 23,
        "\u091a\u094c\u092c\u0940\u0938": 24, "\u092a\u091a\u094d\u091a\u0940\u0938": 25, "\u091b\u092c\u094d\u092c\u0940\u0938": 26,
        "\u0938\u0924\u094d\u0924\u093e\u0908\u0938": 27, "\u0905\u091f\u094d\u0920\u093e\u0908\u0938": 28, "\u0909\u0928\u0924\u0940\u0938": 29,
        "\u0924\u0940\u0938": 30, "\u091a\u093e\u0932\u0940\u0938": 40, "\u092a\u091a\u093e\u0938": 50, "\u0938\u093e\u0920": 60,
        "\u0938\u0924\u094d\u0924\u0930": 70, "\u0905\u0938\u094d\u0938\u0940": 80, "\u0928\u092c\u094d\u092c\u0947": 90,
        "\u0938\u094c": "hundred", "\u0939\u091c\u093e\u0930": "thousand", "\u0939\u091c\u093c\u093e\u0930": "thousand", "\u0932\u093e\u0916": "lakh",
        "\u0932\u093e\u0916\u094b": "lakh", "hundred": "hundred", "thousand": "thousand", "lakh": "lakh",
    },
    "gu": {
        "\u0a8f\u0a95": 1, "\u0aac\u0ac7": 2, "\u0aa4\u0acd\u0ab0\u0aa3": 3, "\u0a9a\u0abe\u0ab0": 4, "\u0aaa\u0abe\u0a82\u0a9a": 5,
        "\u0a9b": 6, "\u0ab8\u0abe\u0aa4": 7, "\u0a86\u0aa0": 8, "\u0aa8\u0ab5": 9, "\u0aa6\u0ab8": 10, "\u0a85\u0a97\u0abf\u0aaf\u0abe\u0ab0": 11,
        "\u0aac\u0abe\u0ab0": 12, "\u0aa4\u0ac7\u0ab0": 13, "\u0a9a\u0acc\u0aa6": 14, "\u0aaa\u0a82\u0aa6\u0ab0": 15, "\u0ab8\u0acb\u0ab3": 16,
        "\u0ab8\u0aa4\u0acd\u0aa4\u0ab0": 17, "\u0a85\u0aa2\u0abe\u0ab0": 18, "\u0a93\u0a97\u0aa3\u0ac0\u0ab8": 19, "\u0ab5\u0ac0\u0ab8": 20,
        "\u0a8f\u0a95\u0ab5\u0ac0\u0ab8": 21, "\u0aac\u0abe\u0ab5\u0ac0\u0ab8": 22, "\u0aa4\u0acd\u0ab0\u0ac7\u0ab5\u0ac0\u0ab8": 23,
        "\u0a9a\u0acb\u0ab5\u0ac0\u0ab8": 24, "\u0aaa\u0a9a\u0acd\u0a9a\u0ac0\u0ab8": 25, "\u0a9b\u0ab5\u0acd\u0ab5\u0ac0\u0ab8": 26,
        "\u0ab8\u0aa4\u0acd\u0aa4\u0abe\u0ab5\u0ac0\u0ab8": 27, "\u0a85\u0aa0\u0acd\u0aa0\u0abe\u0ab5\u0ac0\u0ab8": 28,
        "\u0aa4\u0acd\u0ab0\u0ac0\u0ab8": 30, "\u0a9a\u0abe\u0ab3\u0ac0\u0ab8": 40, "\u0aaa\u0a9a\u0abe\u0ab8": 50, "\u0ab8\u0abe\u0aa0": 60,
        "\u0ab8\u0abf\u0aa4\u0acd\u0aa4\u0ac7\u0ab0": 70, "\u0a8f\u0a82\u0ab8\u0ac0": 80, "\u0aa8\u0ac7\u0ab5\u0ac1\u0a82": 90,
        "\u0ab8\u0acb": "hundred", "\u0ab9\u0a9c\u0abe\u0ab0": "thousand", "\u0ab2\u0abe\u0a96": "lakh",
        "\u0ab2\u0abe\u0a96\u0acb": "lakh", "hundred": "hundred", "thousand": "thousand", "lakh": "lakh",
        "\u0aac\u0abe\u0ab0\u0ab8\u0acb": 1_200,
    },
}


def _word_number(tokens: list[str], table: dict[str, int | str]) -> int | None:
    total = 0
    current = 0
    seen = False
    for token in tokens:
        value = table.get(token.casefold())
        if value is None:
            return None
        seen = True
        if isinstance(value, int):
            current += value
        elif value == "hundred":
            current = max(current, 1) * 100
        else:
            scale = {"thousand": 1_000, "lakh": 100_000, "crore": 10_000_000, "million": 1_000_000}[value]
            total += max(current, 1) * scale
            current = 0
    return total + current if seen else None


def _normalize_word_numbers(text: str, table: dict[str, int | str], currency: str) -> str:
    if not table:
        return text
    word = r"[\w]+"
    alternatives = "|".join(re.escape(key) for key in sorted(table, key=len, reverse=True))
    # Convert only a number phrase immediately before a currency or measurement unit.
    measurement_units = r"kg|kilo|\u0a95\u0abf\u0ab2\u0acb|\u0a95\u0abf\u0ab2\u0acb\u0a97\u0acd\u0ab0\u0abe\u0aae"
    pattern = re.compile(
        rf"(?<!\w)(?P<phrase>(?:{alternatives})(?:\s+(?:{alternatives})){{0,5}})"
        rf"(?=\s+(?:{currency}|{measurement_units}))", re.IGNORECASE,
    )
    def replace(match: re.Match[str]) -> str:
        tokens = match.group("phrase").split()
        parsed = _word_number(tokens, table)
        return str(parsed) if parsed is not None else match.group("phrase")
    return pattern.sub(replace, text)


def normalize_transcript(transcript: str, language: str) -> str:
    """Map supported transaction cue words to the English parser's strict grammar."""
    if language not in {"en", "hi", "gu"}:
        return transcript
    # Defensively strip any assistant-spoken feedback phrases that could echo into mic input.
    for echo in (
        r"^\s*\u092e\u0948\u0902\s+\u0938\u0941\u0928\s+\u0930\u0939\u093e\s+\u0939\u0942\u0902[\s।,.]*",
        r"^\s*\u0938\u0941\u0928\s+\u0930\u0939\u093e\s+\u0939\u0942\u0902[\s।,.]*",
        r"^\s*\u0a85\u0ab5\u0abe\u0a9c\s*\u0ab8\u0abe\u0a82\u0aad\u0ab3\u0ac1\u0a82\s+\u0a9b\u0ac1\u0a82[\s.,]*",
        r"^\s*\u0ab9\u0ac1\u0a82\s+\u0ab8\u0abe\u0a82\u0aad\u0ab3\u0ac1\u0a82\s+\u0a9b\u0ac1\u0a82[\s.,]*",
        r"^\s*i\s+am\s+listening[.,\s]*",
    ):
        transcript = re.sub(echo, "", transcript, flags=re.IGNORECASE)
    # Normalize common customer-receipt word orders before the generic cue-word
    # pass. Keep party words untouched so the resolver can match them later.
    if language == "hi":
        transcript = re.sub(r"\u0939\u092e\u0947\u0902|\u0939\u092e\u0915\u094b|\u092e\u0941\u091d\u0947", " us ", transcript)
        # Amount-first receipt wording is common in Hindi voice entry. Keep
        # the party span intact while moving only the recognized amount and
        # transaction cues into the parser's canonical grammar.
        transcript = re.sub(
            r"(?:\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u20b9)\s*"
            r"(?P<amount>[\d\u0966-\u096f,]+)\s+"
            r"(?P<party>[\w\u0900-\u097f ]+?)\s+(?:\u0938\u0947|\u0928\u0947)\s+"
            r"(?P<today>\u0906\u091c\s+)?(?:us\s+)?"
            r"(?:\u092e\u093f\u0932\u0947|\u092e\u093f\u0932\u093e|\u092e\u093f\u0932\u0940|\u092e\u093f\u0932\s+\u0917\u090f|\u092a\u094d\u0930\u093e\u092a\u094d\u0924\s+\u0939\u0941\u090f?)(?:\s+\u0939\u0948\u0902?)?",
            lambda m: f"received Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}",
            transcript,
        )
        transcript = re.sub(
            r"(?P<today>\u0906\u091c\s+)?(?P<party>[\w\u0900-\u097f ]+?)\s+(?:\u0938\u0947|\u0928\u0947)\s+(?:us\s+)?(?P<amount>[\d\u0966-\u096f,]+)\s*(?:\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u20b9)\s*(?:\u092e\u093f\u0932\u0947|\u092e\u093f\u0932\u093e|\u092e\u093f\u0932\u0940|\u092a\u094d\u0930\u093e\u092a\u094d\u0924\s+\u0939\u0941\u090f?|\u0926\u093f\u090f|\u0926\u093f\u092f\u093e)(?:\s+\u0939\u0948\u0902?)?",
            lambda m: f"received Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}",
            transcript,
        )
        transcript = re.sub(
            r"(?P<today>\u0906\u091c\s+)?(?P<party>[\w\u0900-\u097f ]+?)\s+\u0938\u0947\s+(?P<amount>[\d\u0966-\u096f,]+)\s*(?:\u0930\u0941\u092a\u092f\u0947\s*)?(?:\u092e\u093f\u0932\s+\u0917\u090f|\u092e\u093f\u0932\u0947|\u092e\u093f\u0932\u093e|\u092e\u093f\u0932\u0940)(?:\s+\u0939\u0948\u0902?)?",
            lambda m: f"received Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}",
            transcript,
        )
        # Sale/purchase without explicit item units ("आशा स्टोर को 2500 रुपये का माल बेचा", "नॉर्थ सप्लाई से 3000 रुपये का माल खरीदा")
        transcript = re.sub(
            r"^(?P<today>\u0906\u091c\s+)?(?P<party>[\w\u0900-\u097f .&-]+?)\s+\u0915\u094b\s+(?P<amount>[\d\u0966-\u096f,]+(?:\.\d{1,2})?)\s*(?:\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u20b9)\s+(?:\u0915\u093e\s+(?:\u092e\u093e\u0932|\u0938\u093e\u092e\u093e\u0928)\s+)?(?:\u092c\u0947\u091a(?:\u093e|\u0940|\u0947|\u0928\u093e)?(?:\s+\u0926\u093f\u092f\u093e)?)(?:\s+\u0939\u0948\u0902?)?[।.]*$",
            lambda m: f"sold Rs {m.group('amount')} to {m.group('party').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
        transcript = re.sub(
            r"^(?P<today>\u0906\u091c\s+)?(?P<party>[\w\u0900-\u097f .&-]+?)\s+\u0938\u0947\s+(?P<amount>[\d\u0966-\u096f,]+(?:\.\d{1,2})?)\s*(?:\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u20b9)\s+(?:\u0915\u093e\s+(?:\u092e\u093e\u0932|\u0938\u093e\u092e\u093e\u0928)\s+)?(?:\u0916\u0930\u0940\u0926(?:\u093e|\u0940|\u0947|\u0928\u093e)?(?:\s+\u0932\u093f\u092f\u093e)?)(?:\s+\u0939\u0948\u0902?)?[।.]*$",
            lambda m: f"bought Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
        # Expense paid phrasing ("दुकान के बिजली बिल के 800 रुपये दिए")
        transcript = re.sub(
            r"^(?P<today>\u0906\u091c\s+)?(?P<desc>[\w\u0900-\u097f .&-]+?)\s+\u0915\u0947(?:\s+\u0932\u093f\u090f)?\s+(?P<amount>[\d\u0966-\u096f,]+(?:\.\d{1,2})?)\s*(?:\u0930\u0941\u092a\u090f|\u0930\u0941\u092a\u092f\u0947|\u0930\u0941\u092a\u092f\u093e|\u20b9)\s*(?:\u0926\u093f\u090f|\u0926\u093f\u092f\u093e|\u0926\u0940|\u091a\u0941\u0915\u093e\u090f|\u092d\u0930\u0947|\u0916\u0930\u094d\u091a\s+(?:\u0915\u093f\u090f|\u0915\u093f\u092f\u093e|\u0939\u0941\u090f))(?:\s+\u0939\u0948\u0902?)?[।.]*$",
            lambda m: f"spent Rs {m.group('amount')} for {m.group('desc').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
    elif language == "gu":
        transcript = re.sub(r"\u0a85\u0aae\u0aa8\u0ac7|\u0aae\u0aa8\u0ac7", " us ", transcript)
        transcript = re.sub(
            r"(?P<today>\u0a86\u0a9c\u0ac7\s+)?(?P<party>[\w\u0a80-\u0aff ]+?)\u0ac7\s+(?P<amount>[\d\u0ae6-\u0aef,]+)\s*(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe|\u20b9)\s*(?:\u0a86\u0aaa\u0acd\u0aaf\u0abe|\u0aae\u0ab3\u0acd\u0aaf\u0abe|\u0aae\u0ab3\u0acd\u0aaf\u0acb)",
            lambda m: m.group(0) if m.group('party').strip() in ("\u0aa4\u0ac7\u0aa3", "\u0aa4\u0ac7", "\u0a8f\u0aa3") else f"received Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}", transcript,
        )
        transcript = re.sub(
            r"(?P<today>\u0a86\u0a9c\u0ac7?\s+)?(?P<party>[\w\u0a80-\u0aff ]+?)\s+(?:\u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0|\u0aa5\u0ac0)\s+(?:us\s+)?(?P<amount>[\d\u0ae6-\u0aef,]+)\s*(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u20b9)\s*(?:\u0aae\u0ab3\u0acd\u0aaf\u0abe|\u0aae\u0ab3\u0acd\u0aaf\u0acb|\u0aae\u0ab3\u0ac0|\u0a86\u0aaa\u0acd\u0aaf\u0abe|\u0a86\u0aaa\u0acd\u0aaf\u0ac1\u0a82)",
            lambda m: f"received Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}",
            transcript,
        )
        transcript = re.sub(
            r"^(?P<today>\u0a86\u0a9c\u0ac7\s+)?(?P<party>[\w\u0a80-\u0aff .&-]+?)\u0aa8\u0ac7\s+(?P<amount>[\d\u0ae6-\u0aef,]+(?:\.\d{1,2})?)\s*(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u20b9)\s*(?:\u0aa8\u0acb\s+(?:\u0aae\u0abe\u0ab2|\u0ab8\u0abe\u0aae\u0abe\u0aa8)\s+)?(?:\u0ab5\u0ac7\u0a9a(?:\u0acd\u0aaf\u0acb|\u0acd\u0aaf\u0ac1\u0a82|\u0acd\u0aaf\u0abe|\u0ac0))[।.]*$",
            lambda m: f"sold Rs {m.group('amount')} to {m.group('party').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
        transcript = re.sub(
            r"^(?P<today>\u0a86\u0a9c\u0ac7\s+)?(?P<party>[\w\u0a80-\u0aff .&-]+?)\s+(?:\u0aaa\u0abe\u0ab8\u0ac7\u0aa5\u0ac0|\u0aa5\u0ac0)\s+(?P<amount>[\d\u0ae6-\u0aef,]+(?:\.\d{1,2})?)\s*(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u20b9)\s*(?:\u0aa8\u0acb\s+(?:\u0aae\u0abe\u0ab2|\u0ab8\u0abe\u0aae\u0abe\u0aa8)\s+)?(?:\u0a96\u0ab0\u0ac0\u0aa6(?:\u0acd\u0aaf\u0ac1\u0a82|\u0acd\u0aaf\u0acb|\u0ac0|\u0acd\u0aaf\u0abe))[।.]*$",
            lambda m: f"bought Rs {m.group('amount')} from {m.group('party').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
        transcript = re.sub(
            r"^(?P<today>\u0a86\u0a9c\u0ac7\s+)?(?P<desc>[\w\u0a80-\u0aff .&-]+?)\s+(?:\u0aae\u0abe\u0a9f\u0ac7|\u0aa8\u0abe)\s+(?P<amount>[\d\u0ae6-\u0aef,]+(?:\.\d{1,2})?)\s*(?:\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe|\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0acb|\u20b9)\s*(?:\u0a9a\u0ac2\u0a95\u0ab5\u0acd\u0aaf\u0abe|\u0a86\u0aaa\u0acd\u0aaf\u0abe|\u0aad\u0ab0\u0acd\u0aaf\u0abe|\u0a96\u0ab0\u0acd\u0a9a\s+(?:\u0a95\u0ab0\u0acd\u0aaf\u0acb|\u0a95\u0ab0\u0acd\u0aaf\u0ac1\u0a82))[।.]*$",
            lambda m: f"spent Rs {m.group('amount')} for {m.group('desc').strip()} {'on today' if m.group('today') else ''}".strip(),
            transcript,
        )
    if language == "gu":
        transcript = re.sub(r"(?<=\w)ને(?=\s)", " to", transcript)
        transcript = re.sub(r"(?<=\w)ને(?=[૦-૯0-9])", " to ", transcript)
        transcript = re.sub(r"(?:રૂપિયામાં|રૂપિયાનો|રૂપિયાની|રૂપિયાનું|રૂપિયાના|રૂપિયે|રૂપિયા)", " rupees ", transcript)
        transcript = re.sub(r"તેણીએ|તેણે|એણે", "she", transcript)
        transcript = re.sub(r"અને", "and", transcript)
    text = transcript.translate(str.maketrans("૦૧૨૩૪૫૬૭૮૯०१૨३४५६७८९", "01234567890123456789"))
    if language == "en":
        return _normalize_word_numbers(text, _NUMBERS["en"], r"rupees?")
    table = _ACTIVE_NUMBERS.get(language) or _NUMBERS.get(language)
    if table:
        currency_pattern = _CURRENCY.get(language, r"rupees?")
        if language == "gu":
            currency_pattern += r"|rupees?"
        text = _normalize_word_numbers(text, table, currency_pattern)
        # Amount phrases often use English words in code-switched commands.
        if language != "en":
            text = _normalize_word_numbers(text, _NUMBERS["en"], r"rupees?|" + _CURRENCY.get(language, ""))
    for pattern, replacement in _ACTIVE_TOKENS.get(language, ()):
        text = re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", replacement, text, flags=re.IGNORECASE)
    if language == "gu":
        text = re.sub(
            r"^(?P<today>today\s+)?(?P<party>.+?)\s+from\s+(?P<amount>\d[\d,]*)\s+rupees\s+(?:\u0aae\u0abe\u0ab2\s+)?bought$",
            lambda m: f"bought Rs {m.group('amount')} from {m.group('party').strip()} "
                      f"{'on today' if m.group('today') else ''}".strip(), text, flags=re.IGNORECASE,
        )
        text = re.sub(
            r"^(?P<today>today\s+)?(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>kg|kilo)\s+(?P<product>.+?)\s+(?P<amount>\d[\d,]*)\s+rupees\s+sold$",
            lambda m: f"sold {m.group('quantity')} kg of {m.group('product').strip()} for {m.group('amount')} rupees "
                      f"{'on today' if m.group('today') else ''}".strip(), text, flags=re.IGNORECASE,
        )
        text = re.sub(r"(?<=\w)\u0aa8\u0ac7(?=\s|\d)", " to", text)
    for pattern, replacement in _TOKENS.get(language, {}).values():
        text = re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", replacement, text, flags=re.IGNORECASE)
    if language == "hi":
        # Hindi receipt speech commonly places "today" and the currency word
        # around the amount in different orders (including ASR's repeated
        # currency word). Normalize only a complete, single-amount receipt
        # clause so we do not guess in longer or ambiguous utterances.
        hindi_receipt = re.fullmatch(
            r"(?:(?P<today_before>today)\s+)?"
            r"(?P<party>.+?)\s+from\s+"
            r"(?:(?P<today_after_from>today)\s+)?"
            r"(?:rupees?\s+)?"
            r"(?P<amount>\d[\d,]*(?:\.\d{1,2})?)"
            r"(?:\s+rupees?)?"
            r"(?:\s+(?P<today_after_amount>today))?\s+"
            r"received(?:\s+(?:hai|hain))?[.!\u0964]*",
            text,
            re.IGNORECASE,
        )
        if hindi_receipt:
            is_today = any(hindi_receipt.group(name) for name in (
                "today_before", "today_after_from", "today_after_amount",
            ))
            today_phrase = " on today" if is_today else ""
            text = (
                f"received Rs {hindi_receipt.group('amount')} from "
                f"{hindi_receipt.group('party').strip()}{today_phrase}"
            )
    # Canonicalize common word order while keeping all entity/product words verbatim.
    currency = r"rupees?"
    text = re.sub(rf"(?P<party>.+?)\s+from\s+(?P<amount>\d[\d,]*(?:\.\d{{1,2}})?)\s+{currency}\s+received\b",
                  r"received Rs \g<amount> from \g<party>", text, flags=re.IGNORECASE)
    text = re.sub(rf"(?P<party>.+?)\s+to\s+(?P<amount>\d[\d,]*(?:\.\d{{1,2}})?)\s+{currency}\s+paid\b",
                  r"paid Rs \g<amount> to \g<party>", text, flags=re.IGNORECASE)
    text = re.sub(rf"(?P<description>.+?)\s+for\s+(?P<amount>\d[\d,]*(?:\.\d{{1,2}})?)\s+{currency}\s+spent\b",
                  r"spent Rs \g<amount> for \g<description>", text, flags=re.IGNORECASE)
    text = re.sub(r"(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>kg)\s+(?P<product>.+?)\s+(?P<amount>\d[\d,]*(?:\.\d{1,2})?)\s+rupees\s+for\s+(?P<verb>sold|bought)\b",
                  r"\g<verb> \g<quantity> \g<unit> of \g<product> for \g<amount> rupees", text, flags=re.IGNORECASE)
    text = re.sub(r"(?P<party>.+?)\s+from\s+(?P<verb>bought)\s+(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>kg)\s+of\s+(?P<product>.+?)\s+for\s+(?P<amount>\d[\d,]*(?:\.\d{1,2})?)\s+rupees\b",
                  r"\g<verb> \g<quantity> \g<unit> of \g<product> for \g<amount> rupees from \g<party>", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+for\s+(?P<amount>\d[\d,]*(?:\.\d{1,2})?)\s+rupees?\s+(?P<verb>sold|bought)\b",
                  r" \g<verb> for \g<amount> rupees", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+(?P<verb>sold|bought)\s*$", r" \g<verb>", text, flags=re.IGNORECASE)
    if language == "gu":
        text = re.sub(
            r"(?P<party>.+?)\s+to\s+(?P<quantity>\d+(?:\.\d+)?)\s+(?P<unit>kg)\s+"
            r"(?P<product>.+?)\s+(?P<amount>\d[\d,]*(?:\.\d{1,2})?)\s+rupees\s+(?:for\s+)?sold\b",
            r"sold \g<quantity> \g<unit> of \g<product> for \g<amount> rupees to \g<party>",
            text, flags=re.IGNORECASE,
        )
    return re.sub(r"\s+", " ", text).strip()
