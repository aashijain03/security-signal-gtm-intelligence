import hashlib
import re


def collapse(text: str) -> str:
    """Lowercase and collapse whitespace, so cosmetic differences compare equal."""
    return re.sub(r"\s+", " ", text).strip().lower()


def evidence_hash(evidence_text: str, source_url: str | None) -> str:
    payload = f"{collapse(evidence_text)}\n{(source_url or '').strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
