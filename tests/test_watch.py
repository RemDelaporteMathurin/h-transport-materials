"""The literature watch: which papers it lists, and the digest it writes"""

import datetime
import re

import pytest

from h_transport_materials.records import watch


@pytest.fixture(scope="module")
def config():
    return watch.load_config()


def _item(doi, title, journal="Journal of Nuclear Materials", issn="0022-3115"):
    created = {"date-parts": [[2026, 11, 7]]}
    return {"DOI": doi, "title": [title], "container-title": [journal], "ISSN": [issn], "created": created}


def _fetch(journals=None, searches=None):
    """A stand-in for Crossref: items per journal ISSN and per search"""
    journals, searches = journals or {}, searches or {}
    calls = []

    def fetch(url):
        calls.append(url)
        if "/journals/" in url:
            issn = url.split("/journals/")[1].split("/")[0]
            first = "cursor=%2A" in url
            return {"message": {"items": journals.get(issn, []) if first else [], "next-cursor": "next"}}
        query = url.split("query.title=")[1]
        return {"message": {"items": searches.get(query, [])}}

    fetch.calls = calls
    return fetch


# --- the rule ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "title",
    [
        "Solution and Diffusion of Hydrogen in Tungsten",
        "Deuterium gas-driven permeation and retention in ZrC dispersion-strengthened W and pure W",
        "Effective diffusivity and solubility of gaseous tritium in selected microporous thermal insulation materials",
        "Permeability of H2 through nickel",
    ],
)
def test_titles_the_rule_keeps(config, title):
    assert watch.matches(title, config, "journals")


@pytest.mark.parametrize(
    "title",
    [
        "Helium bubble growth in tungsten under neutron irradiation",  # no hydrogen species
        "Hydrogen in beryllium",  # no property
        "Thermal diffusivity of irradiated graphite",  # no hydrogen species
    ],
)
def test_titles_the_rule_drops(config, title):
    assert watch.matches(title, config, "journals") is None


def test_the_search_rule_is_stricter(config):
    # "transport" alone is enough in a watched journal, not elsewhere
    assert watch.matches("Tritium transport in a breeding blanket", config, "journals")
    assert watch.matches("Tritium transport in a breeding blanket", config, "search") is None
    # fields HTM does not cover
    assert watch.matches("Hydrogen permeation in steel pipelines", config, "search") is None
    assert watch.matches("Hydrogen permeation through polymer liners", config, "search") is None
    assert watch.matches("Hydrogen permeation in nickel", config, "search") == ["hydrogen", "permeation"]


def test_the_rule_still_catches_most_papers_htm_cites(config):
    """A change of words that loses the papers HTM already has is a bad change.
    On 15 December 2026 the rule caught 116 of 146 titles."""
    result = watch.check(config)
    assert len(result["caught"]["journals"]) / result["total"] > 0.7
    assert len(result["missed"]) + len(result["caught"]["journals"]) == result["total"]


def test_a_bad_term_is_reported(tmp_path, config):
    bad = tmp_path / "watch.yaml"
    bad.write_text(watch.CONFIG.read_text(encoding="utf-8").replace("  - protium", "  - '(protium'"), encoding="utf-8")
    with pytest.raises(watch.WatchError, match="not a regular expression"):
        watch.load_config(bad)


# --- candidates ----------------------------------------------------------------------


def test_candidates(config):
    journals = [{"name": "JNM", "issn": "0022-3115"}]
    small = {**config, "journals": journals, "searches": ["hydrogen permeation"], "ignore": ["10.1/IGNORED"]}
    fetch = _fetch(
        journals={
            "0022-3115": [
                _item("10.1/A", "Hydrogen transport in tungsten"),
                _item("10.1/known", "Deuterium permeation through steel"),
                _item("10.1/ignored", "Tritium diffusion in lithium"),
                _item("10.1/B", "Swelling of irradiated steel"),
                _item("10.1/seen", "Hydrogen solubility in vanadium"),
            ]
        },
        searches={
            "hydrogen%20permeation": [
                _item("10.2/C", "Hydrogen permeation in nickel &amp; <i>iron</i>", "Acta Materialia", "1359-6454"),
                _item("10.2/D", "Hydrogen permeation in pipelines", "Corrosion Science", "0010-938X"),
                # a paper of a watched journal found again by the search
                _item("10.1/E", "Hydrogen permeation in copper"),
                _item("10.1/A", "Hydrogen transport in tungsten"),
            ]
        },
    )
    papers = watch.candidates(small, "2026-11-01", "2026-11-30", skip={"10.1/KNOWN", "10.1/seen"}, fetch=fetch)
    assert [(p["doi"], p["origin"]) for p in papers] == [("10.1/a", "journal"), ("10.2/c", "search")]
    assert papers[0]["matched"] == ["hydrogen", "transport"]
    assert papers[1]["title"] == "Hydrogen permeation in nickel & iron"
    assert papers[1]["date"] == "2026-11-07"
    assert all("from-created-date:2026-11-01,until-created-date:2026-11-30" in url for url in fetch.calls)


def test_known_dois():
    known = watch.known_dois()
    assert "10.1116/1.1492699" in known  # Frauenfelder 1969
    assert all(doi == doi.lower() for doi in known)


# --- digest --------------------------------------------------------------------------


def test_digest():
    papers = [
        {"doi": "10.1/a", "title": "Hydrogen transport in W [review]", "journal": "JNM", "date": "2026-11-07",
         "matched": ["hydrogen", "transport"], "origin": "journal"},
        {"doi": "10.2/c(1)", "title": "Hydrogen permeation in nickel", "journal": "Acta Materialia", "date": None,
         "matched": ["hydrogen", "permeation"], "origin": "search"},
    ]
    result = watch.digest(papers, datetime.date(2026, 11, 1), datetime.date(2026, 11, 30))
    body = result["body"]
    assert result["title"] == "Literature watch: 2026-11-01 to 2026-11-30"
    assert result["count"] == 2
    assert body.startswith(watch.MARKER)
    assert "### Watched journals (1)" in body and "### Other journals (1)" in body
    assert "- [ ] **Hydrogen transport in W (review)**. *JNM*, 2026-11-07. [10.1/a](https://doi.org/10.1/a)." in body
    assert "issues/new?template=new-record.yml&title=New+record%3A+&doi=10.1%2Fa" in body
    assert "—" not in body  # no em dash
    # a later run finds the papers of this digest and leaves them out
    assert "(https://doi.org/10.2/c%281%29)" in body
    assert watch.dois_in(body) == {"10.1/a", "10.2/c(1)"}


def test_an_empty_digest_has_no_section():
    result = watch.digest([], "2026-11-01", "2026-11-30")
    assert result["count"] == 0 and "###" not in result["body"]


def test_last_month():
    assert watch.last_month(datetime.date(2027, 1, 2)) == (datetime.date(2026, 12, 1), datetime.date(2026, 12, 31))
    assert watch.last_month(datetime.date(2026, 3, 31)) == (datetime.date(2026, 2, 1), datetime.date(2026, 2, 28))


def test_cli_check(capsys):
    watch.main(["check"])
    out = capsys.readouterr().out
    assert re.search(r"rule for watched journals: \d+ of \d+ article titles", out)
