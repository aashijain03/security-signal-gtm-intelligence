from app.schemas.webhook import CompanyRecordIn
from app.services.deduplication import upsert_record
from app.services.scoring import analyze_account


def make_account(db, name="Acme", domain="acme.example", texts=("We are hiring a security engineer.",)):
    record = CompanyRecordIn(
        company_name=name, domain=domain, evidence=[{"evidence_text": t} for t in texts]
    )
    account = upsert_record(db, record, "illustrative_sample").account
    analyze_account(db, account)
    db.commit()
    return account
