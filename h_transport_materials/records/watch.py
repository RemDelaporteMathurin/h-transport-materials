"""Literature watch: lists newly published papers that may hold a record.

It reads the titles of the papers registered at Crossref in a period, in a few
watched journals and through a few searches across all journals, keeps those
whose title names a hydrogen species and a transport property, drops the
papers HTM already cites or already listed, and writes a digest for the
curators. Nobody has read the papers it lists, and it never proposes a value:
a person reads the paper and fills in the form.

The journals, the searches and the words are in .github/literature-watch.yaml.
"""

import argparse
import datetime
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

from . import build
from .doi import normalize_doi
from .sources import USER_AGENT, clean_text

CONFIG = build.DATA_DIR.parent / ".github" / "literature-watch.yaml"
REPO = "https://github.com/IAEA-NDS/h-transport-materials"
API = "https://api.crossref.org"
MARKER = "<!-- htm-literature-watch -->"
LABEL = "literature-watch"


class WatchError(ValueError):
    pass


# --- configuration and rule ----------------------------------------------------------


def load_config(path=CONFIG) -> dict:
    with open(path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    for key in ("species", "journals", "searches", "rules"):
        if key not in config:
            raise WatchError(f"{path}: `{key}` is missing")
    for name in ("journals", "search"):
        rule = config["rules"].get(name)
        if not rule or not rule.get("property"):
            raise WatchError(f"{path}: rules.{name}.property is missing or empty")
    for terms in [config["species"]] + [r.get(k) or [] for r in config["rules"].values() for k in ("property", "exclude")]:
        for term in terms:
            try:
                re.compile(term)
            except re.error as e:
                raise WatchError(f"{path}: `{term}` is not a regular expression ({e})") from e
    return config


def _found(terms, title):
    """The text each term matched in the title, in the order of the terms"""
    out = []
    for term in terms:
        m = re.search(term, title, re.IGNORECASE)
        if m and m.group(0).lower() not in out:
            out.append(m.group(0).lower())
    return out


def matches(title: str, config: dict, rule: str):
    """Returns the words of the title that make it a candidate, or None.

    A candidate names a hydrogen species and a property of the rule, and none
    of the rule's excluded words."""
    species = _found(config["species"], title)
    prop = _found(config["rules"][rule]["property"], title)
    if not species or not prop or _found(config["rules"][rule].get("exclude") or [], title):
        return None
    return species + prop


# --- Crossref ------------------------------------------------------------------------


def fetch_json(url: str, timeout=90, tries=3) -> dict:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def _period(since, until):
    # the date the DOI was registered: each paper falls in exactly one period,
    # whatever publication date the publisher prints later
    return f"from-created-date:{since},until-created-date:{until},type:journal-article"


def _paper(item):
    title = clean_text(item.get("title")) or ""
    created = (item.get("created") or {}).get("date-parts") or [[]]
    return {
        "doi": normalize_doi(item["DOI"]),
        "title": title,
        "journal": clean_text(item.get("container-title")) or "journal unknown",
        "date": "-".join(f"{part:02d}" for part in created[0]) or None,
        "issn": item.get("ISSN") or [],
    }


SELECT = "DOI,title,container-title,ISSN,created"


def journal_papers(issn, since, until, fetch=fetch_json):
    """Every paper of a journal registered in the period"""
    cursor = "*"
    while True:
        url = (
            f"{API}/journals/{issn}/works?rows=500&select={SELECT}"
            f"&filter={_period(since, until)}&cursor={urllib.parse.quote(cursor)}"
        )
        message = fetch(url)["message"]
        if not message["items"]:
            return
        for item in message["items"]:
            yield _paper(item)
        cursor = message.get("next-cursor")
        if not cursor or len(message["items"]) < 500:
            return


def search_papers(query, since, until, rows, fetch=fetch_json):
    """The papers of the period whose title best answers a search, all journals"""
    url = (
        f"{API}/works?rows={rows}&select={SELECT}&filter={_period(since, until)}"
        f"&query.title={urllib.parse.quote(query)}"
    )
    for item in fetch(url)["message"]["items"]:
        yield _paper(item)


# --- candidates ----------------------------------------------------------------------


def known_dois(data_dir=build.DATA_DIR) -> set:
    """DOIs of the sources HTM already has"""
    out = set()
    for path in (Path(data_dir) / "sources").glob("*.yaml"):
        doi = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("doi")
        if doi:
            out.add(normalize_doi(doi))
    return out


def dois_in(text: str) -> set:
    """DOIs linked in a text, such as an earlier digest"""
    return {normalize_doi(urllib.parse.unquote(d)) for d in re.findall(r"https://doi\.org/([^\s)\]>\"]+)", text)}


def candidates(config, since, until, skip=(), fetch=fetch_json) -> list:
    """Papers of the period to show the curators: watched journals first"""
    skip = {normalize_doi(d) for d in skip} | {normalize_doi(d) for d in config.get("ignore") or []}
    watched = {j["issn"] for j in config["journals"]}
    out, seen = [], set()

    def consider(paper, rule, origin):
        if paper["doi"] in seen or paper["doi"] in skip:
            return
        seen.add(paper["doi"])
        words = matches(paper["title"], config, rule)
        if words:
            out.append({**paper, "matched": words, "origin": origin})

    for journal in config["journals"]:
        for paper in journal_papers(journal["issn"], since, until, fetch):
            consider(paper, "journals", "journal")
    for query in config["searches"]:
        for paper in search_papers(query, since, until, config.get("search_rows", 300), fetch):
            if not watched & set(paper["issn"]):
                consider(paper, "search", "search")
    for paper in out:
        del paper["issn"]
    return sorted(out, key=lambda p: (p["origin"] != "journal", p["journal"], p["title"]))


# --- digest --------------------------------------------------------------------------


def form_url(doi: str) -> str:
    """The new-record form, with only the DOI filled in"""
    query = urllib.parse.urlencode({"template": "new-record.yml", "title": "New record: ", "doi": doi})
    return f"{REPO}/issues/new?{query}"


def _line(paper):
    # brackets are encoded: a DOI such as 10.1016/S0022-3115(01)00486-X would end
    # the markdown link early, and dois_in() would not find it again
    doi_url = "https://doi.org/" + urllib.parse.quote(paper["doi"], safe="/:.-_")
    title = paper["title"].replace("|", "\\|").replace("[", "(").replace("]", ")")
    date = f", {paper['date']}" if paper.get("date") else ""
    return (
        f"- [ ] **{title}**. *{paper['journal']}*{date}. [{paper['doi']}]({doi_url}). "
        f"Matched: {', '.join(paper['matched'])}. [Propose a record]({form_url(paper['doi'])})"
    )


def digest(papers, since, until) -> dict:
    """Title and body of the issue listing the candidates of a period"""
    watched = [p for p in papers if p["origin"] == "journal"]
    others = [p for p in papers if p["origin"] == "search"]
    n = len(papers)
    lines = [
        MARKER,
        f"{n} paper{'s' if n != 1 else ''} registered from {since} to {until} whose title names a hydrogen"
        " species and a transport property, and that HTM does not cite yet.",
        "",
        "Only the titles were read, by a script: nobody has checked that these papers report a value."
        " To deal with a paper, read it, then either propose a record with the link at the end of its line,"
        " or decide it holds nothing for HTM. Tick it either way. Close the issue when every line is ticked.",
    ]
    if watched:
        lines += ["", f"### Watched journals ({len(watched)})", ""] + [_line(p) for p in watched]
    if others:
        lines += [
            "",
            f"### Other journals ({len(others)})",
            "",
            "Found by a title search across all journals: expect more papers outside the scope of HTM here.",
            "",
        ] + [_line(p) for p in others]
    lines += [
        "",
        "<sub>The journals, the searches and the words are in `.github/literature-watch.yaml`."
        " To stop a paper from being listed again, add its DOI to `ignore` there.</sub>",
    ]
    return {"title": f"Literature watch: {since} to {until}", "body": "\n".join(lines) + "\n", "count": n}


# --- check against the papers HTM already cites ---------------------------------------


def check(config, data_dir=build.DATA_DIR) -> dict:
    """How many of the sources HTM already has the rules would catch, from the
    titles in data/sources (no network)"""
    caught = {"journals": [], "search": []}
    missed, total = [], 0
    for path in sorted((Path(data_dir) / "sources").glob("*.yaml")):
        source = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        title = source.get("title") or ""
        if source.get("type", "article") != "article" or not title or title.startswith("["):
            continue
        total += 1
        hit = False
        for rule in caught:
            if matches(title, config, rule):
                caught[rule].append(source["key"])
                hit = hit or rule == "journals"
        if not hit:
            missed.append((source["key"], title))
    return {"total": total, "caught": caught, "missed": missed}


# --- command line --------------------------------------------------------------------


def last_month(today=None):
    """First and last day of the month before today"""
    today = today or datetime.date.today()
    last = today.replace(day=1) - datetime.timedelta(days=1)
    return last.replace(day=1), last


def main(argv=None):
    parser = argparse.ArgumentParser(prog="htm watch", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="list the candidate papers of a period (reads Crossref)")
    r.add_argument("--since", type=datetime.date.fromisoformat, help="first day, YYYY-MM-DD (default: last month)")
    r.add_argument("--until", type=datetime.date.fromisoformat, help="last day, YYYY-MM-DD (default: last month)")
    r.add_argument("--config", type=Path, default=CONFIG)
    r.add_argument("--data", type=Path, default=build.DATA_DIR)
    r.add_argument("--seen", type=Path, nargs="*", default=[], help="texts of earlier digests: their papers are left out")
    r.add_argument("--result", type=Path, help="where to write the digest as JSON (title, body, count, papers)")
    c = sub.add_parser("check", help="how many of the papers HTM already cites the rules would catch (no network)")
    c.add_argument("--config", type=Path, default=CONFIG)
    c.add_argument("--data", type=Path, default=build.DATA_DIR)
    c.add_argument("--missed", action="store_true", help="list the titles the rule misses")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except WatchError as e:
        sys.exit(f"error: {e}")

    if args.command == "check":
        result = check(config, args.data)
        total = result["total"]
        for rule, label in (("journals", "watched journals"), ("search", "other journals")):
            n = len(result["caught"][rule])
            print(f"rule for {label}: {n} of {total} article titles in data/sources caught ({round(100 * n / total)}%)")
        if args.missed:
            for key, title in result["missed"]:
                print(f"  missed {key}: {title}")
        return None

    if (args.since is None) != (args.until is None):
        sys.exit("error: give both --since and --until, or neither")
    since, until = (args.since, args.until) if args.since else last_month()
    skip = known_dois(args.data)
    for path in args.seen:
        skip |= dois_in(path.read_text(encoding="utf-8"))
    papers = candidates(config, since, until, skip)
    result = digest(papers, since, until)
    if args.result:
        args.result.write_text(json.dumps({**result, "papers": papers}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"# {result['title']}\n")
    print(result["body"])
    return None


if __name__ == "__main__":
    main()
