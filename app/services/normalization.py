import re
from urllib.parse import urlsplit

_HOSTNAME = re.compile(
    r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?$"
)


def normalize_domain(value: str | None) -> str | None:
    """'HTTPS://WWW.Example.com/about' -> 'example.com'. None if not a usable domain."""
    if not value or not value.strip():
        return None
    text = value.strip().lower()
    if any(c.isspace() for c in text):
        return None
    if "://" not in text:
        text = "//" + text.lstrip("/")
    try:
        host = urlsplit(text).hostname or ""
    except ValueError:
        return None
    host = host.rstrip(".").removeprefix("www.")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        return None
    return host if _HOSTNAME.match(host) else None


def clean_name(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_name(value: str) -> str:
    """Matching key for names: case, punctuation and spacing are ignored."""
    return clean_name(re.sub(r"[^\w\s]", " ", value.casefold()))
