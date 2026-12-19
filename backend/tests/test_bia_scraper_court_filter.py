"""AAO/BIA scrape must not ingest opinions from the wrong court."""
import os

os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_USER", "postgres")
os.environ.setdefault("POSTGRES_PASSWORD", "postgres")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("MILVUS_HOST", "localhost")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("OPENAI_API_KEY", "sk-test")

from app.scrapers.bia_scraper import BIAScraper


def test_aao_search_params_include_court():
    scraper = BIAScraper()
    params = scraper._search_params(
        "extraordinary ability O-1 visa denial",
        "aao",
        1,
    )
    assert params["court"] == "aao"


def test_bia_search_params_include_court():
    scraper = BIAScraper()
    params = scraper._search_params("H-1B specialty occupation denial appeal", "bia", 1)
    assert params["court"] == "bia"


def test_aao_filter_rejects_credit_card_visa_case():
    scraper = BIAScraper()
    result = {
        "court_id": "ca10",
        "court": "Court of Appeals for the Tenth Circuit",
        "caseName": "SCFC ILC, Inc. v. Visa USA, Inc.",
    }
    assert scraper._result_matches_court(result, "aao") is False


def test_aao_filter_rejects_circuit_immigration_case():
    scraper = BIAScraper()
    result = {
        "court_id": "ca9",
        "court": "Court of Appeals for the Ninth Circuit",
        "caseName": "Anil Rijal v. Uscis",
    }
    assert scraper._result_matches_court(result, "aao") is False


def test_bia_filter_accepts_bia_hit():
    scraper = BIAScraper()
    result = {
        "court_id": "bia",
        "court": "Board of Immigration Appeals",
        "caseName": "Matter of Example",
    }
    assert scraper._result_matches_court(result, "bia") is True


def test_bia_filter_rejects_non_bia_hit():
    scraper = BIAScraper()
    result = {
        "court_id": "ca2",
        "court": "Court of Appeals for the Second Circuit",
        "caseName": "Example v. Garland",
    }
    assert scraper._result_matches_court(result, "bia") is False


def test_aao_filter_accepts_administrative_appeals_hit():
    scraper = BIAScraper()
    result = {
        "court_id": "aao",
        "court": "Administrative Appeals Office",
        "caseName": "Matter of Example AAO",
    }
    assert scraper._result_matches_court(result, "aao") is True
