"""Curation: /verify, and verified records that change"""

import datetime
import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from h_transport_materials.records import build, contribute, curate, report
from h_transport_materials.records.curate import CurationError
from h_transport_materials.records.models import Curation

TODAY = datetime.date(2026, 11, 10)
W = "htm:W-D-H-frauenfelder1969"
AG = "htm:Ag-S-H-mclellan1973"
# Copies of three records as they were on 15 December 2026, so that these tests
# do not break when a contribution changes the real ones (it did: filling the
# location of the tungsten record made nine tests fail).
FROZEN = Path(__file__).parent / "curate_records"


def _copy(target):
    shutil.copytree(build.DATA_DIR, target, ignore=shutil.ignore_patterns("records"))
    shutil.copytree(FROZEN, target / "records")
    return target


@pytest.fixture
def base(tmp_path):
    return _copy(tmp_path / "base" / "data")


@pytest.fixture
def data(tmp_path):
    return _copy(tmp_path / "head" / "data")


def _read(data, record_id):
    return yaml.safe_load(curate.record_path(data, record_id).read_text(encoding="utf-8"))


def _text(data, record_id):
    return curate.record_path(data, record_id).read_text(encoding="utf-8")


# --- verify ----------------------------------------------------------------------


def test_open_flags_need_a_note(data):
    with pytest.raises(CurationError, match="open flags") as e:
        curate.verify(W, "github:remi", data)
    assert "fill method and location" in str(e.value)
    assert _read(data, W)["curation"]["status"] == "draft"


def test_verify_resolves_the_flags_into_the_verification(data):
    before = _text(data, W)
    curate.verify(W, "github:remi", data, note="Table 1: gas permeation", pr=12, commit="abc1234", today=TODAY)
    rec = _read(data, W)
    assert rec["curation"] == {
        "status": "verified",
        "verifications": [
            {
                "by": "github:remi",
                "date": TODAY,
                "pr": 12,
                "commit": "abc1234",
                "note": "Table 1: gas permeation",
                "resolved_flags": ["fill method and location (table or equation) from the paper"],
            }
        ],
    }
    # only the curation block is rewritten
    after = _text(data, W)
    assert after.split("curation:")[0] == before.split("curation:")[0]
    assert "pre_exp: {value: 4.1e-3" in after


def test_verify_without_flags_needs_no_note(data):
    path = curate.record_path(data, W)
    path.write_text(path.read_text(encoding="utf-8").split("curation:")[0], encoding="utf-8")
    curate.verify("W-D-H-frauenfelder1969", "github:remi", data, today=TODAY)
    assert _read(data, W)["curation"] == {"status": "verified", "verifications": [{"by": "github:remi", "date": TODAY}]}


def test_contributors_cannot_verify(data):
    path = curate.record_path(data, W)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("  status: draft\n", "  status: draft\n  contributed_by: [github:jane]\n"))
    with pytest.raises(CurationError, match="someone else"):
        curate.verify(W, "github:jane", data, note="ok")
    curate.verify(W, "github:remi", data, note="ok")


def test_the_same_person_does_not_verify_twice(data):
    curate.verify(W, "github:remi", data, note="ok")
    with pytest.raises(CurationError, match="already verified"):
        curate.verify(W, "github:remi", data)
    curate.verify(W, "github:jane", data)  # a second verifier
    assert [v["by"] for v in _read(data, W)["curation"]["verifications"]] == ["github:remi", "github:jane"]


def test_a_question_on_a_verified_record(data):
    """A problem is an open flag: the record is a draft until it is verified again"""
    curate.verify(W, "github:remi", data, note="ok")
    path = data / "records" / "W-D-H-frauenfelder1969.yaml"
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    content["curation"] |= {"status": "draft", "flags": ["Fig. 3 gives another range"]}
    path.write_text(yaml.safe_dump(content, sort_keys=False), encoding="utf-8")
    with pytest.raises(CurationError, match="open flags"):
        curate.verify(W, "github:bob", data)
    curate.verify(W, "github:bob", data, note="Fig. 3 is for D, not H")
    assert _read(data, W)["curation"]["status"] == "verified"


def test_unknown_status():
    with pytest.raises(ValidationError):
        Curation(status="rejected")


def test_unknown_record(data):
    with pytest.raises(CurationError, match="Did you mean `htm:W-D-H-frauenfelder1969`"):
        curate.verify("W-D-H-frauenfelder1968", "github:remi", data)


def test_a_verified_record_has_no_open_flag():
    Curation(status="verified", verifications=[{"by": "github:remi", "date": TODAY}])
    with pytest.raises(ValidationError, match="open flags"):
        Curation(status="verified", verifications=[{"by": "github:remi", "date": TODAY}], flags=["?"])
    with pytest.raises(ValidationError, match="verifications"):
        Curation(status="verified")


def test_replace_curation_keeps_what_follows():
    text = "id: x\ncuration:\n  status: draft\n  flags:\n    - a\n\n# about the next key\nnotes: kept\n"
    out = curate.replace_curation(text, {"status": "draft"})
    assert out == "id: x\ncuration:\n  status: draft\n\n# about the next key\nnotes: kept\n"
    assert curate.replace_curation("id: x\n", {"status": "draft"}) == "id: x\ncuration:\n  status: draft\n"


# --- the bot ----------------------------------------------------------------------


def _pr(author="jane", bot=False):
    return {"number": 7, "user": {"login": author, "type": "Bot" if bot else "User"}, "head": {"sha": "0123456789abc"}}


def _comment(body, login="remi"):
    return {"body": body, "user": {"login": login}}


def _change_W(data):
    path = curate.record_path(data, W)
    path.write_text(path.read_text(encoding="utf-8").replace("location: null", "location: Table 1"), encoding="utf-8")


def test_parse_comment():
    commands, note = curate.parse_comment("/verify htm:a htm:b\r\nChecked Table 2.\n\n/verify htm:c\n")
    assert commands == ["htm:a htm:b", "htm:c"]
    assert note == "Checked Table 2."
    assert curate.parse_comment("LGTM")[0] == []
    assert curate.parse_comment("see /verify in the docs")[0] == []  # only at the start of a line


def test_verify_all_from_a_comment(data, base):
    _change_W(data)
    result = curate.from_comment(_comment("/verify all\nTable 1, eq. 2"), _pr(), data, base, today=TODAY)
    assert result["ok"], result["comment"]
    assert list(result["files"]) == ["data/records/W-D-H-frauenfelder1969.yaml"]
    assert result["done"] == [f"verified `{W}` (1 flag resolved)"]
    v = _read(data, W)["curation"]["verifications"][0]
    assert v == {
        "by": "github:remi",
        "date": TODAY,
        "pr": 7,
        "commit": "0123456789abc",
        "note": "Table 1, eq. 2",
        "resolved_flags": ["fill method and location (table or equation) from the paper"],
    }
    assert "Done, as `github:remi` at 0123456" in result["comment"]


def test_the_author_of_a_change_cannot_verify_it(data, base):
    _change_W(data)
    result = curate.from_comment(_comment("/verify all\nok", login="jane"), _pr("jane"), data, base)
    assert not result["ok"] and "someone else" in result["comment"]
    # nor the author of the issue a bot PR comes from
    issue = {"user": {"login": "jane"}}
    bot_pr = _pr("htm-bot[bot]", bot=True)
    result = curate.from_comment(_comment("/verify all\nok", login="jane"), bot_pr, data, base, issue=issue)
    assert not result["ok"]
    # but the PR author can verify a record the PR does not change
    result = curate.from_comment(_comment(f"/verify {AG}\nok", login="jane"), _pr("jane"), data, base)
    assert result["ok"], result["comment"]


def test_a_listed_maintainer_can_verify_their_own_contribution(data, base, tmp_path):
    _change_W(data)
    issue = {"user": {"login": "Jane"}}
    bot_pr = _pr("htm-bot[bot]", bot=True)
    config = tmp_path / "curation.yaml"
    config.write_text("verify_own:\n- Jane\n", encoding="utf-8")
    own = curate.verify_own(config)
    assert own == {"jane"} and curate.verify_own(tmp_path / "missing.yaml") == set()
    # the note is required, also without open flags
    result = curate.from_comment(_comment("/verify all", login="Jane"), bot_pr, data, base, issue=issue, own=own)
    assert not result["ok"] and "needs a note" in result["comment"]
    result = curate.from_comment(
        _comment("/verify all\nTable 1, eq. 2", login="Jane"), bot_pr, data, base, issue=issue, own=own, today=TODAY
    )
    assert result["ok"], result["comment"]
    assert result["done"] == [f"verified `{W}` (1 flag resolved), your own contribution"]
    v = _read(data, W)["curation"]["verifications"][0]
    assert v["by"] == "github:Jane" and v["note"] == f"Table 1, eq. 2\n\n{curate.OWN_NOTE}"
    # someone not listed still needs a second person, and a normal verification says nothing more
    result = curate.from_comment(_comment(f"/verify {AG}\nok", login="Jane"), _pr("bob"), data, base, own=own)
    assert result["ok"] and curate.OWN_NOTE not in _read(data, AG)["curation"]["verifications"][-1]["note"]


def test_the_repository_lists_who_verifies_their_own():
    assert curate.verify_own(Path(__file__).parent.parent / curate.CONFIG)


def test_a_comment_changes_all_or_nothing(data, base):
    before = _text(data, AG)
    result = curate.from_comment(_comment(f"/verify {AG}\n/verify htm:nope"), _pr(), data, base)
    assert not result["ok"]
    assert "There is no record `htm:nope`" in result["comment"]
    assert _text(data, AG) == before


def test_verify_all_with_nothing_changed(data, base):
    result = curate.from_comment(_comment("/verify all"), _pr(), data, base)
    assert not result["ok"] and "adds or changes no record" in result["comment"]


def test_dry_run_changes_no_file(data, base):
    result = curate.from_comment(_comment(f"/verify {W}\nChecked Table 2."), _pr(), data, base, dry_run=True)
    assert result["ok"], result["comment"]
    cur = yaml.safe_load(result["files"]["data/records/W-D-H-frauenfelder1969.yaml"])["curation"]
    assert cur["status"] == "verified"
    assert _read(data, W)["curation"]["status"] == "draft"


def test_cli_from_comment(data, base, tmp_path, capsys):
    import json

    _change_W(data)
    (tmp_path / "comment.json").write_text(json.dumps({"comment": _comment("/verify all\nok")}))
    (tmp_path / "pr.json").write_text(json.dumps(_pr()))
    curate.main([
        "from-comment", str(tmp_path / "comment.json"), "--pr", str(tmp_path / "pr.json"),
        "--data", str(data), "--base", str(base), "--result", str(tmp_path / "result.json"),
    ])
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert result["ok"] and result["done"] == [f"verified `{W}` (1 flag resolved)"]
    assert "Done" in capsys.readouterr().out


# --- verified records that change -------------------------------------------------


def test_changed_records_ignore_curation(data, base):
    curate.verify(W, "github:remi", data, note="ok")
    assert curate.changed_records(base, data) == {}
    _change_W(data)
    csv = data / "records" / "Ag-S-H-mclellan1973.csv"
    csv.write_text(csv.read_text(encoding="utf-8") + "900,0.5\n", encoding="utf-8")
    assert curate.changed_records(base, data) == {W: "changed", AG: "changed"}


def test_stale_verification(data, base):
    curate.verify(W, "github:remi", base, note="ok")
    curate.verify(W, "github:remi", data, note="ok")
    assert curate.stale_verifications(base, data) == []
    _change_W(data)
    assert len(curate.stale_verifications(base, data)) == 1
    with pytest.raises(SystemExit):
        curate.main(["check", "--base", str(base), "--head", str(data)])
    curate.verify(W, "github:jane", data)  # verified again
    assert curate.stale_verifications(base, data) == []


def test_the_same_person_verifies_a_changed_record_again(data, base):
    """As in PR #379: a record verified on main changes, and its verifier checks it again"""
    curate.verify(W, "github:remi", base, note="ok", pr=5)
    curate.verify(W, "github:remi", data, note="ok", pr=5)
    _change_W(data)
    result = curate.from_comment(_comment(f"/verify {W}\nTable 1 again"), _pr(), data, base, today=TODAY)
    assert result["ok"], result["comment"]
    assert [v.get("pr") for v in _read(data, W)["curation"]["verifications"]] == [5, 7]
    assert curate.stale_verifications(base, data) == []
    # once per pull request
    result = curate.from_comment(_comment(f"/verify {W}\nonce more"), _pr(), data, base)
    assert not result["ok"] and "already verified" in result["comment"]
    # a record the pull request does not change is not verified twice by the same person
    curate.verify(AG, "github:remi", data, note="ok", pr=5)
    result = curate.from_comment(_comment(f"/verify {AG}\nok"), _pr(), data, base)
    assert not result["ok"] and "already verified" in result["comment"]


def test_flagging_a_verified_record_takes_it_back_to_draft(data):
    curate.verify(W, "github:remi", data, note="ok")
    fields = {"record": W, "kind": "Only flag it for a verifier", "reason": "Is it really 1100 K?"}
    rec = yaml.safe_load(contribute.change_record(fields, data, issue=11).files["records/W-D-H-frauenfelder1969.yaml"])
    assert rec["curation"]["status"] == "draft"
    assert rec["curation"]["verifications"][0]["by"] == "github:remi"


def test_report_shows_curation(data, base, tmp_path):
    _change_W(data)
    curate.verify(W, "github:remi", data, note="ok", pr=7, today=TODAY)
    text = report.report_markdown(build.build(base), build.build(data))
    assert "| Curation | **verified**; verified by github:remi on 2026-11-10 (#7) |" in text
    assert f"| `{W}` | verified | 0 |" in text
    assert "/verify all" in text


def test_report_says_when_to_verify_again(data, base):
    curate.verify(W, "github:remi", base, note="ok")
    curate.verify(W, "github:remi", data, note="ok")
    b = build.build(base)
    assert "### Curation" not in report.report_markdown(b, build.build(data))  # nothing changed
    _change_W(data)
    text = report.report_markdown(b, build.build(data))
    assert f"| `{W}` | verified, **needs verifying again**: its values changed | 0 |" in text
    curate.verify(W, "github:jane", data)
    assert f"| `{W}` | verified | 0 |" in report.report_markdown(b, build.build(data))
