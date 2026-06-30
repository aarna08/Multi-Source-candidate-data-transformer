"""GitHub public API extractor."""
from __future__ import annotations
import logging
import re
from typing import Optional

import requests

from src.models import RawRecord, Links
from src.normalizers import parse_location_string

logger = logging.getLogger(__name__)

_GH_API = "https://api.github.com"
_TIMEOUT = 10


def _username_from_url(url: str) -> Optional[str]:
    m = re.search(r"github\.com/([A-Za-z0-9_.-]+)", url)
    return m.group(1) if m else None


def extract_from_github(url_or_username: str, token: Optional[str] = None) -> Optional[RawRecord]:
    username = _username_from_url(url_or_username) or url_or_username.strip().lstrip("@")
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        resp = requests.get(f"{_GH_API}/users/{username}", headers=headers, timeout=_TIMEOUT)
        resp.raise_for_status()
        user = resp.json()
    except Exception as e:
        logger.warning("GitHub API error for %s: %s", username, e)
        return None

    # Repos for language extraction
    skills: list[str] = []
    try:
        repos_resp = requests.get(
            f"{_GH_API}/users/{username}/repos",
            headers=headers,
            params={"per_page": 30, "sort": "pushed"},
            timeout=_TIMEOUT,
        )
        if repos_resp.ok:
            langs: dict[str, int] = {}
            for repo in repos_resp.json():
                lang = repo.get("language")
                if lang:
                    langs[lang] = langs.get(lang, 0) + 1
            # Top languages by repo count
            skills = [k for k, _ in sorted(langs.items(), key=lambda x: -x[1])[:10]]
    except Exception as e:
        logger.warning("GitHub repos fetch failed for %s: %s", username, e)

    loc = parse_location_string(user.get("location") or "") if user.get("location") else None

    links = Links(
        github=f"https://github.com/{username}",
        linkedin=None,
    )

    name = user.get("name") or None
    email = user.get("email") or None

    return RawRecord(
        source_name="github",
        source_label=f"https://github.com/{username}",
        full_name=name,
        emails=[email] if email else [],
        location=loc,
        links=links,
        headline=user.get("bio") or None,
        skills=skills,
        confidence=0.7,
        raw=user,
    )
