"""Location normalisation — country to ISO-3166 alpha-2."""
from __future__ import annotations
from typing import Optional
import pycountry

from src.models import Location


_COUNTRY_ALIASES: dict[str, str] = {
    "usa": "US", "united states": "US", "u.s.": "US", "u.s.a.": "US",
    "uk": "GB", "united kingdom": "GB", "england": "GB",
    "india": "IN",
    "australia": "AU",
    "canada": "CA",
    "germany": "DE",
    "france": "FR",
    "singapore": "SG",
}


def country_to_iso2(raw: str) -> Optional[str]:
    if not raw:
        return None
    key = raw.strip().lower()
    if key in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[key]
    # Try exact alpha_2
    if len(raw) == 2:
        c = pycountry.countries.get(alpha_2=raw.upper())
        if c:
            return c.alpha_2
    # Fuzzy by name
    try:
        results = pycountry.countries.search_fuzzy(raw)
        if results:
            return results[0].alpha_2
    except LookupError:
        pass
    return None


def parse_location_string(raw: str) -> Location:
    """
    Parse free-form 'City, Region, Country' or 'City, Country' strings.
    """
    if not raw or not raw.strip():
        return Location()
    parts = [p.strip() for p in raw.split(",")]
    city = region = country_raw = None
    if len(parts) >= 3:
        city, region, country_raw = parts[0], parts[1], parts[2]
    elif len(parts) == 2:
        city, country_raw = parts[0], parts[1]
    else:
        city = parts[0]

    return Location(
        city=city or None,
        region=region or None,
        country=country_to_iso2(country_raw) if country_raw else None,
    )
