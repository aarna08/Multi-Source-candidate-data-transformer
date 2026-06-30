"""Phone normalisation to E.164."""
from __future__ import annotations
from typing import Optional
import phonenumbers


def normalize_phone(raw: str, default_region: str = "US") -> Optional[str]:
    """Return E.164 string or None if unparseable."""
    if not raw or not raw.strip():
        return None
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        pass
    return None
