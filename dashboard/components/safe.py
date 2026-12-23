import re

_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~$:=&])")


def md(text: str | None) -> str:
    """Escape untrusted text for st.markdown, so it cannot create links, images or HTML."""
    return _SPECIAL.sub(r"\\\1", " ".join((text or "").split()))
