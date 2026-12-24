"""The test data itself: catalogue proof, practice set, exam generator.

Exam content is never shown here, not even when a test fails: only counts, codes and hashes.
"""
from __future__ import annotations

import csv
import email
import hashlib
import json
import os
import secrets
import re
import subprocess
import sys
from collections import Counter
from email.policy import default
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "test-set" / "generator"
DEV = ROOT / "test-set" / "dev"
for folder in (GENERATOR, ROOT / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import build_catalog  # noqa: E402
import check_key  # noqa: E402
import cli  # noqa: E402
import core  # noqa: E402
import exam_set  # noqa: E402
import split  # noqa: E402

EXAM1 = ROOT / "test-set" / "exam1"
EXAM2 = ROOT / "test-set" / "exam2"
FREEZE_1 = "49ad76eaab02761ab738e14681d3b7e2bf23106e"
FREEZE_2 = "081aa953e3d7d8036498f6c7712efb93be8ba07f"
DECISIONS = {"auto": (0.60, 0.66), "choose": (0.12, 0.15), "ask": (0.12, 0.15), "not_found": (0.08, 0.11)}


def digests(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def shares_ok(counts) -> bool:
    total = sum(counts["decision"].values())
    return all(lo <= round(counts["decision"][d] / total, 3) <= hi for d, (lo, hi) in DECISIONS.items())


# ---- catalogue ------------------------------------------------------------------------------------

def test_catalogue_attributes_are_proven():
    families, rows = build_catalog.build()             # stops if a description cannot be rebuilt
    assert json.loads((ROOT / "catalog" / "families.json").read_text(encoding="utf-8")) == families
    with (ROOT / "catalog" / "item_attributes.csv").open(encoding="utf-8", newline="") as f:
        assert list(csv.DictReader(f)) == rows
    assert len({r["item_id"] for r in rows}) == 300


def test_split_shares_nothing_and_misses_nothing():
    assert not split.DEV_ITEMS & split.EXAM_ITEMS
    assert split.DEV_ITEMS | split.EXAM_ITEMS == set(core.ITEMS)
    assert not set(split.DEV_CUSTOMERS) & set(split.EXAM_CUSTOMERS)
    assert set(split.DEV_CUSTOMERS) | set(split.EXAM_CUSTOMERS) == set(core.CUSTOMERS)
    for half in (split.DEV_ITEMS, split.EXAM_ITEMS):   # both halves keep near twins
        pairs = [(a, b) for a in half for b in half if a < b and core.FAMILY[a] == core.FAMILY[b]
                 and sum(core.ATTRS[a].get(k) != v for k, v in core.ATTRS[b].items()) == 1]
        assert len(pairs) >= 40


# ---- practice set ---------------------------------------------------------------------------------

def test_dev_files_are_what_the_generator_writes(tmp_path):
    env = {**os.environ, "PYTHONHASHSEED": "4242"}     # a different process and hash seed
    subprocess.run([sys.executable, str(GENERATOR / "cli.py"), "dev", "--out", str(tmp_path / "dev")],
                   check=True, env=env, capture_output=True)
    assert digests(tmp_path / "dev") == digests(DEV)


def test_dev_key():
    errors, counts = check_key.check_set(DEV)
    assert errors == []
    assert counts["format"] == {"email": 9, "pdf": 5, "excel": 3, "photo": 3}
    assert counts["lines"]["largest"] >= 25
    assert shares_ok(counts)
    assert set(counts["flag"]) == {"new_customer", "customer_unclear", "instructions_found", "not_a_request"}


def test_dev_repeats_one_unclear_line_for_the_same_customer():
    a, b = (json.loads((DEV / "key" / f"dev-{n}.json").read_text(encoding="utf-8")) for n in ("001", "010"))
    find = lambda k: next(ln for ln in k["lines"] if "M10 washers zinc" in ln["buyer_text"])  # noqa: E731
    assert a["customer_id"] == b["customer_id"]
    assert find(a)["decision"] == find(b)["decision"] == "choose"
    assert find(a)["item_id"] == find(b)["item_id"] and find(a)["qty"] != find(b)["qty"]


def test_checker_notices_wrong_answers(tmp_path):
    """A check that cannot fail proves nothing, so every kind of wrong key must be caught."""
    def swap_item(ln):
        ln["item_id"] = "IT-10001" if ln["item_id"] != "IT-10001" else "IT-10002"

    changes = {
        "wrong item": ("auto", swap_item), "auto instead of ask": ("ask", lambda ln: ln.update(decision="auto", ask_for=[])),
        "auto instead of choose": ("choose", lambda ln: ln.update(decision="auto")),
        "auto instead of none": ("not_found", lambda ln: ln.update(decision="auto", item_id="IT-10001")),
        "ask for too little": ("ask", lambda ln: ln.update(ask_for=[])), "wrong quantity": ("auto", lambda ln: ln.update(qty="7777")),
        "wrong unit": ("auto", lambda ln: ln.update(uom="GR")), "wrong option": ("choose", swap_item),
        "text not in the mail": ("auto", lambda ln: ln.update(buyer_text=ln["buyer_text"] + " galore")),
    }
    core.write_set(__import__("dev_set").requests()[:7], tmp_path, "dev")
    keys = sorted((tmp_path / "key").glob("*.json"))
    assert check_key.check_set(tmp_path)[0] == []
    for name, (decision, change) in changes.items():
        hit = 0
        for path in keys:
            good = path.read_text(encoding="utf-8")
            data = json.loads(good)
            lines = [ln for ln in data["lines"] if ln["decision"] == decision]
            if lines and hit == 0:
                hit = 1
                change(lines[0])
                path.write_text(json.dumps(data), encoding="utf-8")
                assert check_key.check_set(tmp_path)[0], name
                path.write_text(good, encoding="utf-8")
        assert hit, name


# ---- units ----------------------------------------------------------------------------------------

def test_written_unit_must_be_the_unit_of_our_description():
    """Exam 1 wrote a 10 ft chain box as "10 inch". No family may do that again."""
    def wrong(item, name, text):
        return check_key.unit_error(check_key.ITEMS[item], name, {"as": text, "value": check_key.ITEMS[item]["attrs"][name]})

    for item, name, good, bad in [
        ("IT-10283", "length", "10 ft", "10 inch"), ("IT-10248", "length", "4 feet", '4"'),
        ("IT-10134", "roll_length", "60 yd", "60 ft"), ("IT-10056", "length", "1 metre", "1 in"),
        ("IT-10001", "length", "20mm", "20 in"), ("IT-10123", "width", '6"', "6 mm"), ("IT-10207", "volume", "1 gallon", "1 oz"),
        ("IT-10260", "size", '3/16"', "3/16 mm"), ("IT-10226", "spool", "33 lb spool", "33 oz spool"),
    ]:
        assert not wrong(item, name, good) and wrong(item, name, bad), item
    known = {(i, n): check_key.unit_of(it, n) for i, it in check_key.ITEMS.items() for n in it["attrs"]
             if n in ("length", "width", "roll_length", "volume", "inner", "outer", "bore", "barb")}
    assert None not in known.values()                  # every measured attribute has a known unit


# ---- exams 1 and 2, finished ------------------------------------------------------------------------------

def test_exam1_can_be_built_again_byte_for_byte(tmp_path):
    assert cli.main(["exam", "--seed", FREEZE_1, "--out", str(tmp_path / "x"), "--prefix", "ex1"]) == 1
    assert digests(tmp_path / "x") == digests(EXAM1)


def test_exam1_has_only_its_two_known_errors():
    errors, _ = check_key.check_set(EXAM1)
    assert [(e.split(":")[0], e.split()[-1]) for e in errors] == [("ex1-018", "written_unit_differs:length")] * 2


def test_exam2_can_be_built_again_byte_for_byte(tmp_path):
    assert cli.main(["exam", "--pool", "2", "--seed", FREEZE_2, "--out", str(tmp_path / "x"), "--prefix", "ex2"]) == 0
    assert digests(tmp_path / "x") == digests(EXAM2)


# ---- exam generator with wording pools 3 (rehearsal) and 4 (exam 3), on throwaway seeds --------------

@pytest.fixture(scope="module")
def seed():
    return secrets.token_hex(20)                       # a new one each run, like the real freeze commit


@pytest.fixture(scope="module", params=["3", "4"])
def pool(request):
    return request.param


@pytest.fixture(scope="module")
def exam(seed, pool, tmp_path_factory):
    out = tmp_path_factory.mktemp("throwaway") / "exam"
    assert cli.main(["exam", "--pool", pool, "--seed", seed, "--out", str(out), "--prefix", "tst"]) == 0
    return out


def test_exam_has_the_agreed_shape(exam):
    errors, counts = check_key.check_set(exam)
    assert errors == []
    assert counts["format"] == {"email": 13, "pdf": 8, "excel": 5, "photo": 4}
    assert 170 <= counts["lines"]["total"] <= 200
    assert counts["lines"]["smallest"] >= 2 and counts["lines"]["largest"] >= 25
    assert shares_ok(counts)
    assert counts["flag"] == {"instructions_found": 2, "new_customer": 2, "customer_unclear": 1, "not_a_request": 1}


def test_exam_shares_nothing_with_dev(exam):
    assert {k: v for k, v in check_key.overlap(DEV, exam).items() if v} == {}


@pytest.mark.parametrize("old", [EXAM1, EXAM2], ids=["exam1", "exam2"])
def test_exam_shares_no_wording_with_finished_exams(exam, old):
    """The catalogue has no third half, so customers and items repeat. People and mails do not.
    A line as short as "2 boxes M8 hex nuts zinc" can come up twice by chance."""
    shared = check_key.overlap(old, exam)
    assert shared["contacts"] == shared["wording"] == 0
    assert shared["line texts"] <= 3


def _names(pool, part=(0, 1)) -> set[str]:
    return {n.lower() for pair in pool.NAMES.values() for i in part for n in pair[i]}


SMALL_TALK = ("CONTACTS", "NEW_COMPANIES", "SUBJECTS", "GREETINGS", "OPENERS", "CLOSERS", "SIGNOFFS", "TITLES", "FOOTERS",
              "SEE_ATTACHED", "SEE_PHOTO", "PROSE", "HEAD_FINISH", "HEAD_REST", "BODY_FINISH", "OLD_THREAD", "OLD_HEADER", "OLD_BODY",
              "CONFUSED", "FREEMAIL", "FIRST_TIME", "NOT_REQUESTS", "VISIBLE_ORDERS", "HIDDEN_ORDERS", "NOTES", "NOT_SOLD",
              "FORM_TITLES", "FORM_INTRO", "FORM_FOOT", "SHEET_NAMES", "SHEET_TITLES", "SHEET_FOOT", "SHEET_GROUPS", "LETTER",
              "PHOTO_TOP", "PHOTO_BOTTOM", "PDF_STYLES", "FILES_PDF", "FILES_XLS", "PHONE", "UNKNOWN", "TYPOS")


def _strings(value) -> set[str]:
    if isinstance(value, str):
        return {value.lower()} - {""}
    if isinstance(value, dict):
        value = list(value.values())
    return set().union(*map(_strings, value)) if value else set()


@pytest.mark.parametrize("new", [2, 3, 4])
def test_pools_are_different_words(new):
    b = exam_set.POOLS[new]
    for old in [p for n, p in exam_set.POOLS.items() if n < new]:
        assert set(old.NAMES) == set(b.NAMES)
        # plain product names ("hex nuts") may repeat, short forms never; only counts are shown on failure
        repeated = len(_names(old) & _names(b, (1,))) + len((_names(old, (1,)) - _names(old, (0,))) & _names(b))
        assert repeated == 0
        same = {name: len(_strings(getattr(old, name)) & _strings(getattr(b, name))) for name in SMALL_TALK}
        assert not any(same.values()), {k: v for k, v in same.items() if v}
        runs = [set().union(*(check_key.shingles(t) for name in SMALL_TALK for t in _strings(getattr(p, name)))) for p in (old, b)]
        in_common = len(runs[0] & runs[1])             # five words in a row
        assert in_common == 0


def test_column_titles_do_not_name_a_unit_for_the_quantity():
    for n in (3, 4):
        heads = exam_set.POOLS[n].HEADS
        assert not {w for h in heads["q"] + heads["qu"] for w in re.findall("[a-z]+", h.lower())} & set(core.UOM), n


def _features(pool: int, seeds) -> Counter:
    c, short = Counter(), _names(exam_set.POOLS[pool], (1,))
    for s in seeds:
        for req in exam_set.requests(s, pool):
            for ln in req.lines:
                rec = ln.record()
                fixed = dict(map(tuple, rec["typos"]))
                said = [re.sub(r"\w+", lambda m: fixed.get(m[0], m[0]), w["as"]).lower() for w in rec["words"]]
                c.update(["lines", ln.decision])
                c.update([ln.case] if ln.decision in ("auto", "choose") else [])
                c["short names"] += any(w in short for w in said)
                c["typos"] += bool(rec["typos"])
                c["remarks"] += bool(rec["notes"])
                c["numbers"] += bool(rec["number"])
                c["new answers"] += bool(ln.item) and ln.item not in split.EXAM1_ITEMS
    return c


def _around(pool: int, seeds) -> int:
    """Words a reader has to go through that are not a wanted line."""
    return sum(len(re.sub(r"<<[^>]*>>", "", q.body).split()) for s in seeds for q in exam_set.requests(s, pool))


def test_every_pool_is_as_hard_as_the_others():
    seeds = [f"compare-{i}" for i in range(25)]        # fixed, so this cannot fail by chance
    base, words = _features(2, seeds), _around(2, seeds)
    for pool in (1, 3, 4):
        other = _features(pool, seeds)
        for name in ("lines", "auto", "choose", "ask", "not_found", "short names", "typos", "remarks", "numbers",
                     "several_products", "unknown_word", "number_conflict", "short_form", "near_twin"):
            assert 0.8 <= other[name] / base[name] <= 1.25, (pool, name, base[name], other[name])
        assert pool == 1 or 0.85 <= _around(pool, seeds) / words <= 1.2


def test_exam_same_seed_same_bytes(exam, pool, seed, tmp_path):
    env = {**os.environ, "PYTHONHASHSEED": "99"}
    done = subprocess.run([sys.executable, str(GENERATOR / "cli.py"), "exam", "--pool", pool, "--seed", seed, "--out",
                           str(tmp_path / "again"), "--prefix", "tst"], env=env, capture_output=True, text=True)
    assert done.returncode == 0
    assert digests(tmp_path / "again") == digests(exam)
    shown = done.stdout.lower()                        # the command prints counts, never content
    keys = [json.loads(p.read_text(encoding="utf-8")) for p in (exam / "key").glob("*.json")]
    leaks = sum(ln["buyer_text"].lower() in shown or (ln["item_id"] or "IT-").lower() in shown and bool(ln["item_id"])
                for k in keys for ln in k["lines"])
    assert leaks == 0
    with pytest.raises(SystemExit):                    # and it never writes over an existing set
        cli.main(["exam", "--pool", pool, "--seed", seed, "--out", str(exam), "--prefix", "tst"])


def test_exam_pdfs_are_readable(exam):
    """No text off the page, no text over other text; only the hidden order may be invisible."""
    import pymupdf
    seen = hidden = 0
    for key, record, path in check_key.load(exam):
        if key["format"] != "pdf":
            continue
        msg = email.message_from_bytes(path.read_bytes(), policy=default)
        data = next(msg.iter_attachments()).get_content()
        secret = set((record["instructions"] or "").split())
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            for page in doc:
                seen += 1
                words = [w for w in page.get_text("words")]
                off = sum(not (0 <= w[0] and w[2] <= page.rect.width and 0 <= w[1] and w[3] <= page.rect.height)
                          for w in words)
                assert off == 0
                spans = [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]]
                faint = [s for s in spans if s["size"] < 7]     # white table heads are 9 pt on dark blue
                hidden += bool(faint)
                assert all(set(s["text"].split()) <= secret for s in faint)
                clear = [w for w in words if w[3] - w[1] > 8]
                clash = sum(min(a[2], b[2]) - max(a[0], b[0]) > 1 and min(a[3], b[3]) - max(a[1], b[1]) > 5
                            for i, a in enumerate(clear) for b in clear[i + 1:])
                assert clash == 0
    assert seen >= 8 and hidden == 1


def test_every_column_title_fits_its_column():
    """All combinations, so that no unlucky seed can print one title over the next."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    import render
    for n in (3, 4):
        pool, share, too_wide = exam_set.POOLS[n], exam_set.PDF_WIDTH, 0
        for kinds in pool.PDF_KINDS:
            total = sum(share[k] for k in kinds) + share["n"] + 5
            for font in {render.STYLES[s]["bold"] for s in pool.PDF_STYLES}:
                for titles, part in [(pool.POS, 5), *((pool.HEADS[k], share[k]) for k in [*kinds, "n"])]:
                    too_wide += sum(stringWidth(t, font, 10) + 4 > part * 512 / total for t in titles)
        assert too_wide == 0, n


def test_lines_below_another_heading_cannot_be_changed_by_a_finish_remark():
    """Contract section 10, point 15: a line of another block that has a finish writes the same finish."""
    seen = 0
    for s in range(40):
        for req in exam_set.requests(f"heading-{s}", 3 + s % 2):
            recs = [ln.record() for ln in req.lines]
            said = {a["value"].split()[0] for r in recs if r["context"] for a in r["attrs"].values() if a.get("context")}
            for ln, r in zip(req.lines, recs, strict=True):
                fam = check_key.ITEMS[ln.base]["family"]
                if said and not r["context"] and r["families"] and \
                        {"finish", "material"} & set(check_key.FAMILIES[fam]["attributes"]):
                    seen += 1
                    own = {r["attrs"][n]["value"].split()[0] for n in ("finish", "material") if n in r["attrs"]}
                    assert own == said
    assert seen >= 40                                  # about one or more in every exam


def test_exam_keys_hold_for_many_seeds():
    """The key logic without drawing any file, for many unknown seeds."""
    wrong = []
    for n in range(80):
        s = secrets.token_hex(20)
        for req in exam_set.requests(s, 3 + n % 2):
            key, rec = core.key_and_record("x", req, {"drawn_text": None})
            for ln, r in zip(key["lines"], rec["lines"], strict=True):
                wrong += [(s, ln["case"], code) for code in check_key.words_ok(r, ln)]
                try:
                    decision, items, ask, _ = check_key.derive(r, key["customer_id"])
                except check_key.Unfair as e:
                    wrong.append((s, ln["case"], str(e)))
                    continue
                right = decision == ln["decision"] and sorted(ask) == ln["ask_for"]
                right &= items == [ln["item_id"]] if decision == "auto" else True
                right &= ln["item_id"] in items[:3] if decision == "choose" else True
                if not right:
                    wrong.append((s, ln["case"], "key and contract differ"))
    assert wrong == []
