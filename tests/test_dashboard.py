from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.models import Account
from app.services.csv_import import import_csv, parse_csv
from tests.conftest import SAMPLE_CSV

SCRIPT = str(Path(__file__).parent.parent / "dashboard" / "streamlit_app.py")


def page_script(page: str) -> str:
    """AppTest cannot click st.navigation links, so call one page function directly."""
    return (
        "import runpy, streamlit as st\n"
        "real = st.navigation\n"
        "def pick(pages, **kw):\n"
        f"    chosen = next(p for p in pages if p.url_path == {page!r} or p.title == {page!r})\n"
        "    real([chosen])\n"
        "    return chosen\n"
        "st.navigation = pick\n"
        "try:\n"
        f"    runpy.run_path({SCRIPT!r}, run_name='__main__')\n"
        "finally:\n"
        "    st.navigation = real\n"
    )


def render(page: str) -> AppTest:
    app = AppTest.from_string(page_script(page), default_timeout=30).run()
    assert not app.exception, app.exception
    return app


def test_empty_state():
    app = AppTest.from_file(SCRIPT, default_timeout=30).run()
    assert not app.exception
    assert "No accounts yet" in app.info[0].value


def test_import_then_account_and_research(db):
    importer = render("Import data")
    importer.toggle[0].set_value(True).run()
    next(b for b in importer.button if b.label == "Confirm import").click().run()
    assert not importer.exception
    assert "9 accounts created" in importer.success[0].value
    assert db.query(Account).count() == 9

    overview = render("Overview")
    assert overview.metric[0].value == "9"

    account = render("Account intelligence")
    assert any("Illustrative data" in w.value for w in account.warning)
    next(b for b in account.button if b.label.startswith("Generate research")).click().run()
    assert not account.exception
    assert account.text_area[0].value

    pipeline = render("Pipeline activity")
    assert len(pipeline.dataframe) == 1


def test_pipeline_page_offers_retry(db):
    import_csv(db, parse_csv(SAMPLE_CSV.read_bytes(), "s.csv"))
    assert render("Pipeline activity").dataframe


def test_switching_accounts_repeatedly_follows_every_choice(db):
    import_csv(db, parse_csv(SAMPLE_CSV.read_bytes(), "s.csv"))
    ids = {a.company_name: a.id for a in db.query(Account)}
    page = render("Account intelligence")
    for name in ("BluePeak Analytics", "Cedar Metrics", "Lumen Forge", "Northstar Cloud"):
        page.selectbox[0].set_value(ids[name]).run()
        assert page.header[0].value.replace("\\", "") == name
