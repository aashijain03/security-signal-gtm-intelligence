"""The single place to edit signal keywords, points and priority bands.

These are illustrative prototype rules. They have not been validated against
sales conversion data.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class SignalRule:
    label: str
    points: int
    patterns: tuple[str, ...]  # regular expressions, matched case-insensitively
    short_label: str = ""  # used where space is tight


SIGNAL_RULES: dict[str, SignalRule] = {
    "security_hiring": SignalRule(
        "Security / compliance hiring",
        25,
        (
            r"security engineers?", r"information security", r"GRC", r"compliance officer",
            r"security lead", r"privacy officer",
        ),
        short_label="Hiring",
    ),
    "compliance_mention": SignalRule(
        "Compliance mention",
        25,
        (
            r"ISO(?:/IEC)?[\s-]?27001", r"SOC[\s-]?2", r"GDPR", r"TISAX",
            r"compliance certifications?", r"audit readiness",
        ),
        short_label="Compliance",
    ),
    "enterprise_expansion": SignalRule(
        "Enterprise expansion",
        20,
        (
            r"enterprise customers?", r"enterprise launch", r"B2B enterprise",
            r"large enterprise contracts?",
        ),
        short_label="Enterprise",
    ),
    "geographic_expansion": SignalRule(
        "Geographic expansion",
        15,
        (
            r"expanding (?:in)?to Europe", r"expansion (?:in)?to Europe", r"EU launch",
            r"international expansion",
        ),
        short_label="Geography",
    ),
    "funding_growth": SignalRule(
        "Funding / growth",
        10,
        (r"Series [AB]", r"funding round", r"raised capital"),
        short_label="Funding",
    ),
}

MAX_SCORE = 100
HIGH_THRESHOLD = 70
MEDIUM_THRESHOLD = 40
