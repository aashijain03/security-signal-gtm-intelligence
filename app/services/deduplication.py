"""Idempotent upsert of one company record with its evidence.

Merge rule: a new non-empty value overwrites an optional field; empty values never
erase data; the first company name seen is kept.
"""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Evidence
from app.schemas.webhook import CompanyRecordIn
from app.services.normalization import clean_name, normalize_domain, normalize_name
from app.utils.text_hashing import evidence_hash

PROVENANCE_LABELS = {
    "csv_user_supplied": "User-provided CSV evidence",
    "webhook_sender_supplied": "Evidence supplied by webhook sender",
    "illustrative_sample": "Illustrative sample evidence",
}
NOT_VERIFIED_NOTE = "Supplied to the application; not independently retrieved or verified."


@dataclass
class UpsertResult:
    account: Account
    created: bool
    updated: bool
    evidence_created: int
    evidence_skipped: int
    name_only: bool

    @property
    def outcome(self) -> str:
        return "created" if self.created else "updated" if self.updated else "unchanged"


def find_account(db: Session, domain: str | None, name_key: str) -> Account | None:
    if domain:
        match = db.scalar(select(Account).where(Account.normalized_domain == domain))
        if match:
            return match
        # A record that was first seen without a domain can now be completed.
        return db.scalar(
            select(Account)
            .where(Account.normalized_name == name_key, Account.normalized_domain.is_(None))
            .order_by(Account.id)
        )
    # Name-only fallback: less reliable, so never guess between several companies.
    matches = db.scalars(
        select(Account).where(Account.normalized_name == name_key).order_by(Account.id)
    ).all()
    without_domain = [a for a in matches if a.normalized_domain is None]
    if without_domain:
        return without_domain[0]
    return matches[0] if len(matches) == 1 else None


def upsert_record(db: Session, record: CompanyRecordIn, provenance: str) -> UpsertResult:
    domain = normalize_domain(record.domain)
    name_key = normalize_name(record.company_name)
    account = find_account(db, domain, name_key)
    created = account is None
    updated = False

    if account is None:
        account = Account(
            company_name=clean_name(record.company_name),
            normalized_name=name_key,
            domain=record.domain,
            normalized_domain=domain,
        )
        db.add(account)
    elif domain and account.normalized_domain is None:
        account.domain, account.normalized_domain = record.domain, domain
        updated = True

    for field in ("industry", "description", "country", "employee_count"):
        value = getattr(record, field)
        if value not in (None, "") and getattr(account, field) != value:
            setattr(account, field, value)
            updated = True
    db.flush()

    existing = set(
        db.scalars(select(Evidence.content_hash).where(Evidence.account_id == account.id))
    )
    new = skipped = 0
    for item in record.evidence:
        digest = evidence_hash(item.evidence_text, item.source_url)
        if digest in existing:
            skipped += 1
            continue
        existing.add(digest)
        account.evidence.append(
            Evidence(
                source_url=item.source_url,
                source_label=PROVENANCE_LABELS.get(provenance, provenance),
                evidence_text=item.evidence_text,
                evidence_type=item.evidence_type,
                source_date=item.evidence_date,
                content_hash=digest,
                provenance=provenance,
                reliability_note=NOT_VERIFIED_NOTE,
            )
        )
        new += 1
    db.flush()

    return UpsertResult(
        account=account,
        created=created,
        updated=not created and (updated or new > 0),
        evidence_created=new,
        evidence_skipped=skipped,
        name_only=domain is None,
    )
