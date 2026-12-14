"""Policy-manual part tags must match the USCIS volume, not a swapped visa code."""
from app.scrapers.policy_visa_map import metadata_from_policy_url, visa_type_from_policy_url


def _url(volume: int, part: str, chapter: int = 1) -> str:
    return (
        f"https://www.uscis.gov/policy-manual/"
        f"volume-{volume}-part-{part}-chapter-{chapter}"
    )


def test_volume_2_part_l_intracompany_is_l1():
    url = _url(2, "l", 2)
    assert visa_type_from_policy_url(url) == "l1"
    assert metadata_from_policy_url(url)["visa_type"] == "l1"


def test_volume_2_part_m_extraordinary_ability_is_o1():
    url = _url(2, "m", 1)
    assert visa_type_from_policy_url(url) == "o1"
    assert metadata_from_policy_url(url)["visa_type"] == "o1"


def test_volume_6_part_f_employment_based_is_not_l1():
    """Part F is EB-1, EB-2, and EB-3 classifications, not L-1."""
    url = _url(6, "f", 2)
    assert visa_type_from_policy_url(url) is None
    assert "visa_type" not in metadata_from_policy_url(url)


def test_volume_6_part_g_investors_are_not_o1():
    url = _url(6, "g", 1)
    assert visa_type_from_policy_url(url) is None
    assert "visa_type" not in metadata_from_policy_url(url)


def test_volume_6_part_h_special_immigrants_are_not_f1():
    url = _url(6, "h", 1)
    assert visa_type_from_policy_url(url) is None
    assert "visa_type" not in metadata_from_policy_url(url)


def test_volume_12_naturalization_is_not_f1():
    for part in ("a", "b", "d"):
        url = _url(12, part, 1)
        assert visa_type_from_policy_url(url) is None
        assert "visa_type" not in metadata_from_policy_url(url)


def test_volume_2_part_h_stays_h1b():
    assert visa_type_from_policy_url(_url(2, "h", 1)) == "h1b"
