import pytest

from section_forge.image_audit.rendered import audit_url

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def report(fixture_server):
    (rep,) = audit_url(f"{fixture_server}/images/fixture.html", widths=[1024], dpr=2)
    return rep


def found(report):
    return {(f["status"], f["check"], (f["element"] or "").split(" [")[-1].rstrip("]")) for f in report["findings"]}


def test_lcp_is_the_hero(report):
    assert "photo-1600.jpg" in report["lcp"]


def test_planted_failures_are_caught(report):
    f = found(report)
    assert ("fail", "alt", "photo-1600.jpg") in f
    assert ("fail", "dimensions", "photo-1600.jpg") in f
    assert ("fail", "lcp", "photo-1600.jpg") in f
    assert ("fail", "resolution", "photo-400.jpg") in f
    assert ("fail", "broken", "does-not-exist.jpg") in f
    assert any(s == "fail" and c == "video" for s, c, _ in f)


def test_planted_warnings_are_caught(report):
    checks = {(f["status"], f["check"]) for f in report["findings"]}
    for expected in [("warn", "alt"), ("warn", "srcset"), ("warn", "text-over-image"), ("warn", "svg"), ("warn", "video"), ("info", "bg-image")]:
        assert expected in checks, expected


def test_clean_image_has_no_findings(report):
    assert not [f for f in report["findings"] if f["element"] and "team.jpg" in f["element"]]
