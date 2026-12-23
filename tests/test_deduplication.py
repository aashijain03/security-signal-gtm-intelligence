from app.models import Account, Evidence, Signal
from app.services.csv_import import import_csv, parse_csv
from tests.conftest import SAMPLE_CSV


def run(db, text: str):
    return import_csv(db, parse_csv(text.encode(), "a.csv"))


def test_reimport_is_idempotent(db):
    parsed = parse_csv(SAMPLE_CSV.read_bytes(), "sample.csv")
    import_csv(db, parsed)
    before = (db.query(Account).count(), db.query(Evidence).count(), db.query(Signal).count())
    again = import_csv(db, parsed)
    assert (db.query(Account).count(), db.query(Evidence).count(), db.query(Signal).count()) == before
    assert again.accounts_created == again.accounts_updated == again.evidence_created == 0
    assert again.duplicates_skipped == again.valid_rows


def test_domain_variants_merge_and_empty_values_do_not_erase(db):
    run(db, "company_name,domain,industry\nExample,https://WWW.Example.com/about,SaaS\n")
    run(db, "company_name,domain,industry,country\nExample Inc,example.com,,India\n")
    account = db.query(Account).one()
    assert (account.company_name, account.industry, account.country) == ("Example", "SaaS", "India")


def test_name_only_record_merges_and_is_completed_later(db):
    text = "company_name,domain\n Example  Technologies ,\nExample Technologies,example.com\n"
    first = run(db, text)
    run(db, text)
    account = db.query(Account).one()
    assert account.normalized_domain == "example.com"
    assert first.name_only_matches == 1


def test_same_name_different_domains_stay_separate(db):
    run(db, "company_name,domain\nAcme,acme.com\nAcme,acme.io\n")
    assert db.query(Account).count() == 2


def test_same_evidence_with_cosmetic_differences_is_one_record(db):
    run(db, "company_name,domain,evidence_text\nA,a.example,We raised capital\nA,a.example,we  RAISED capital\n")
    assert db.query(Evidence).count() == 1
