"""knowledge-report.sh and the workspace query labels.rq report what tests/conformance/reader/expected.json holds.

The bundle beside that file has one concept for each trust label a program
can compute from the files alone, and the expected values were worked out by
hand from section 8 of SPEC.md. A second program that reports trust, such as
the KTL Curator plugin, reads the same two things and must agree.

The bundle is copied out of this repository first, so git holds no history of
it and the labels that read git are left out.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil

import pytest

from conftest import REPO, SCRIPTS, bash, run

READER = REPO / "tests" / "conformance" / "reader"
REPORT = SCRIPTS / "knowledge-report.sh"

# The words of a label in a `labels` line, and its key in expected.json.
PHRASES = [
    ("confirmed by a person", "confirmed"),
    ("checked by automation only", "automation-only"),
    ("nobody has checked this yet", "unchecked"),
    ("edited since automation last checked it", "unchecked"),
    ("refuted this", "refuted"),
    ("still a draft", "draft"),
    ("reopened ", "reopened"),
    (", status ", "other-status"),
    ("edited since a person last confirmed it", "edited-since"),
    ("past its review date", "past-review"),
    ("a reader disputed this", "disputed"),
    ("retired", "retired"),
]
HEALTH = {
    "confirmed": r"Confirmed by a person: (\d+) of \d+",
    "total": r"Confirmed by a person: \d+ of (\d+)",
    "automation_only": r"Checked by automation only: (\d+)",
    "unchecked": r"Nobody has checked: (\d+)",
    "drafts": r"Drafts: (\d+)",
    "reopened": r"Reopened: (\d+)",
    "past_review": r"Past review date: (\d+)",
    "refuted": r"Refuted: (\d+)",
    "edited_since": r"Edited since confirmed: (\d+)",
    "retired": r"Retired: (\d+)",
}


@pytest.fixture(scope="module")
def expected():
    return json.loads((READER / "expected.json").read_text())


@pytest.fixture(scope="module")
def whole(tmp_path_factory):
    root = tmp_path_factory.mktemp("reader")
    shutil.copytree(READER / ".lokf", root / ".lokf")
    result = bash(REPORT, cwd=root)
    assert result.rc == 0, result.out
    return result.out


def section(report, heading):
    """The `- ` lines under the line that starts with `heading`."""
    lines = report.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(heading))
    found = []
    for line in lines[start + 1:]:
        if not line.startswith("- "):
            break
        found.append(line[2:])
    return found


def concepts(report):
    """Each concept's title and label text, by path, from the Concepts section."""
    found = {}
    for line in section(report, "Concepts"):
        match = re.fullmatch(r"(.+) \(([^()]+\.md)\) - (.+)", line)
        assert match, line
        found[match.group(2)] = (match.group(1), match.group(3))
    return found


def test_the_health_line_counts_each_label_once(whole, expected):
    line = whole.splitlines()[1]
    counts = {key: int(re.search(pattern, line).group(1)) for key, pattern in HEALTH.items()}
    assert counts == expected["health"]


def test_each_concept_carries_its_labels_and_no_other(whole, expected):
    found = {
        path: [key for phrase, key in PHRASES if phrase in text]
        for path, (_, text) in concepts(whole).items()
    }
    assert found == expected["labels"]


REFUTED = re.compile(r"(?:a person|automation) refuted this(?: on \d{4}-\d{2}-\d{2})?")


def test_a_refutation_shows_after_the_rung_with_who_refuted_and_the_day(whole, expected):
    """A current `refuted` event shows on a concept that is not retired: a person's before automation's, with the day of the latest, and no day for an event with no time. An event counts whatever its `by` holds. An edit ends one, and a later confirmation does not."""
    found = {path: REFUTED.search(text).group(0) for path, (_, text) in concepts(whole).items() if REFUTED.search(text)}
    assert found == expected["refuted"]
    labels = {path: text for path, (_, text) in concepts(whole).items()}
    assert labels["services/refuted-by-person.md"] == "confirmed by a person, 2026-01-06, a person refuted this on 2026-01-20"
    assert labels["services/refuted-then-confirmed.md"] == "confirmed by a person, 2026-01-06, automation refuted this on 2026-01-04"


def test_the_work_list_names_each_refuted_concept_in_the_words_of_its_label(tmp_path, expected):
    """The librarian's work list names each concept that the report labels as refuted, in the same words, and does not print a reason."""
    root = tmp_path / "reader"
    shutil.copytree(READER / ".lokf", root / ".lokf")
    result = bash(REPORT, "worklist", cwd=root)
    assert result.rc == 0, result.out
    listed = dict(line.split(": ", 1) for line in section(result.out, "Concepts with a current refutation"))
    assert listed == expected["refuted"]
    reasons = [line.split("reason: ", 1)[1].strip() for path in sorted((root / ".lokf" / "knowledge").rglob("refuted-*.md")) for line in path.read_text().splitlines() if "reason: " in line]
    assert len(reasons) == 9 and not [reason for reason in reasons if reason in result.out], result.out


def test_a_markdown_file_with_no_type_is_no_concept(whole, expected):
    assert section(whole, "Markdown files with no type, which are not concepts") == expected["not_concepts"]


def test_a_retired_concept_names_its_successor(whole, expected):
    found = {}
    for path, (_, text) in concepts(whole).items():
        match = re.search(r"retired, replaced by (\S+)", text)
        if match:
            found[path] = match.group(1)
    assert found == expected["successor"]


def test_each_citing_concept_counts_once_and_a_retired_one_never(whole, expected):
    found = {}
    for line in section(whole, "Relied on by other concepts"):
        path, count = re.fullmatch(r"(\S+) \((\d+)\)", line).groups()
        found[path] = int(count)
    assert found == expected["relied_on"]


def test_the_lists_beside_the_labels(whole, expected):
    derived = [line.split(":")[0] for line in section(whole, "Confirmed by a person, and derived from")]
    misfit = [line.split(":")[0] for line in section(whole, "Vocabulary fit")]
    questions = [line.split(" ")[0] for line in section(whole, "Open questions a person left")]
    assert derived == expected["derived_from_edited"]
    assert misfit == expected["vocabulary_misfit"]
    assert questions == expected["open_questions"]


def queue_of(report):
    """The paths of the concepts under *Worth ten minutes today*, in the order the report lists them."""
    by_title = {title: path for path, (title, _) in concepts(report).items()}
    lines = report.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Worth ten minutes today"))
    queue = []
    for line in lines[start + 1:]:
        match = re.match(r"\d+\. (.+?) \(\w+\) - ", line)
        if not match:
            break
        queue.append(by_title[match.group(1)])
    return queue


def test_the_queue_is_in_the_order_section_8_2_gives(whole, expected):
    assert queue_of(whole) == expected["queue"]


def test_the_queue_of_the_bundle_without_its_refuted_concepts(tmp_path, expected):
    """A refuted concept is in the first group, and the fixture's fill the five places. Without them the queue reaches the later groups."""
    root = tmp_path / "reader"
    shutil.copytree(READER / ".lokf", root / ".lokf")
    gone = sorted((root / ".lokf" / "knowledge").rglob("refuted-*.md"))
    assert len(gone) == 8
    for path in gone:
        path.unlink()
    result = bash(REPORT, cwd=root)
    assert result.rc == 0, result.out
    assert queue_of(result.out) == expected["queue_without_refuted"]


def test_every_file_of_the_bundle_is_expected(expected):
    paths = sorted(
        str(path.relative_to(READER / ".lokf" / "knowledge"))
        for path in (READER / ".lokf" / "knowledge").rglob("*.md")
        if path.name not in ("index.md", "log.md")
    )
    assert paths == sorted([*expected["labels"], *expected["not_concepts"]])


# Exports the bundle, loads its graph into one named graph, as a workspace
# build does, and prints each concept's labels.rq label by its path.
LABELS_RQ = """
import importlib.util, json, subprocess, sys
import pyoxigraph as ox
script, knowledge, out, base = sys.argv[1:5]
subprocess.run(["lokf", "export", knowledge, "-d", out], check=True, capture_output=True)
spec = importlib.util.spec_from_file_location("kf", script)
kf = importlib.util.module_from_spec(spec); spec.loader.exec_module(kf)
store = ox.Store()
for t in ox.parse(path=out + "/graph.nt", format=ox.RdfFormat.N_TRIPLES):
    store.add(ox.Quad(t.subject, t.predicate, t.object, ox.NamedNode(base)))
query = kf.QUERIES["labels.rq"].replace("TIME_OF_AT", kf.TIME_OF_AT)
print(json.dumps({r["c"].value[len(base):] + ".md": r["label"].value for r in store.query(query)}))
"""


def test_labels_rq_gives_each_concept_the_labels_the_report_gives(tmp_path, expected):
    """A reader's dispute lives in feedback.md, outside the graph, so labels.rq is held to every label but that one."""
    root = tmp_path / "reader"
    shutil.copytree(READER / ".lokf", root / ".lokf")
    base = re.search(r"^base_iri: *(\S+)", (root / ".lokf" / "knowledge" / "index.md").read_text(), re.M).group(1).strip('"')
    r = run(["uv", "run", "--project", REPO / ".lokf", "python", "-I", "-c", LABELS_RQ, SCRIPTS / "knowledge-federate.py",
             root / ".lokf" / "knowledge", tmp_path / "out", base], cwd=tmp_path, stdout_only=True)
    assert r.rc == 0, r.out
    found = {path: [key for phrase, key in PHRASES if phrase in text + " "] for path, text in json.loads(r.out).items()}
    assert found == {path: [k for k in keys if k != "disputed"] for path, keys in expected["labels"].items() if path not in expected["not_concepts"]}
    assert {path: REFUTED.search(text).group(0) for path, text in json.loads(r.out).items() if REFUTED.search(text)} == expected["refuted"]
    # lokf's own flag, in the graph it exports, marks the same concepts, and a retired one too.
    nodes = [node["data"] for node in json.loads((tmp_path / "out" / "graph.json").read_text())["nodes"]]
    flagged = sorted(node["concept_id"] + ".md" for node in nodes if node.get("refuted") and node.get("status") != "deprecated")
    assert flagged == sorted(expected["refuted"])
    assert [node["concept_id"] for node in nodes if node.get("refuted") and node.get("status") == "deprecated"] == ["services/refuted-retired"]


# The query of a page, run over the bundle by `lokf query`: each row as the
# plain text of its cells, with a time cut to its day.
ROWS_OF = """
import json, pathlib, re, subprocess, sys
page, start, knowledge = sys.argv[1:4]
query = re.search(start + r".*?\\n(SELECT .*?)\\n(?:```|\\n###)", pathlib.Path(page).read_text(encoding="utf-8"), re.S).group(1)
for old, new in zip(sys.argv[4::2], sys.argv[5::2]):
    assert old in query, old
    query = query.replace(old, new)
out = subprocess.run(["lokf", "query", knowledge, query, "--format", "tsv"], check=True, capture_output=True, text=True).stdout
def cell(text):
    text = re.sub(r"\\^\\^<[^>]*>$", "", text)
    text = text[1:-1] if text[:1] in '"<' else text
    return text[:10] if re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T", text) else text
head, *rows = [line.split("\\t") for line in out.splitlines()]
print(json.dumps([dict(zip([h.lstrip("?") for h in head], [cell(c) for c in row])) for row in rows]))
"""


def rows_of(tmp_path, page, start, *swaps):
    root = tmp_path / "reader"
    shutil.copytree(READER / ".lokf", root / ".lokf")
    r = run(["uv", "run", "--project", REPO / ".lokf", "python", "-I", "-c", ROWS_OF, page, start, root / ".lokf" / "knowledge", *swaps], cwd=tmp_path, stdout_only=True)
    assert r.rc == 0, r.out
    return json.loads(r.out)


def test_the_curators_rung_query_names_each_refutation_the_report_names(tmp_path, expected):
    """The `?refuted` and `?lastRefuted` columns of the curator's rung query say what the label says, and the query's own filter lists the refuted concepts alone."""
    base = "https://example.test/knowledge/"
    page = REPO / "skills" / "ktl-curator" / "references" / "queries.md"
    said = {}
    for row in rows_of(tmp_path / "all", page, "## The rung of each concept"):
        if row["refuted"]:
            said[row["c"][len(base):] + ".md"] = row["refuted"] + (" on " + row["lastRefuted"] if row["lastRefuted"] else "")
        else:
            assert not row["lastRefuted"], row
    assert said == expected["refuted"]
    listed = rows_of(tmp_path / "some", page, "## The rung of each concept", '  # FILTER(?refuted != "")', '  FILTER(?refuted != "")')
    assert sorted(row["c"][len(base):] + ".md" for row in listed) == sorted(expected["refuted"])


def test_the_curators_rung_query_gives_each_concept_the_rung_the_report_gives(tmp_path, expected):
    """The `?rung` and `?draft` columns say what the label says of the rung, a draft and a status that OKF does not define. The time of an edit is the older `timestamp` on a concept with no `generated`."""
    base = "https://example.test/knowledge/"
    page = REPO / "skills" / "ktl-curator" / "references" / "queries.md"
    keys = dict(PHRASES) | {"reopened": "reopened", "status archived": "other-status"}
    said = {row["c"][len(base):] + ".md": [keys[text] for text in (row["rung"], row["draft"]) if text] for row in rows_of(tmp_path, page, "## The rung of each concept")}
    beside = {"past-review", "disputed", "refuted"}
    assert said == {path: [k for k in labels if k not in beside] for path, labels in expected["labels"].items() if path not in expected["not_concepts"]}


def test_the_curators_relied_upon_query_counts_as_the_report_counts(tmp_path, expected):
    """Each citing concept once, a retired one on neither side, and a relation under `relations` or to a path as one to an IRI. The bundle holds no link from one body to another concept, which the query would count and the report does not."""
    base = "https://example.test/knowledge/"
    page = REPO / "skills" / "ktl-curator" / "references" / "queries.md"
    rows = rows_of(tmp_path, page, "## Most relied-upon")
    assert {row["target"][len(base):] + ".md": int(row["reliedOnBy"]) for row in rows} == expected["relied_on"]


QUERIES_HTTP = pytest.mark.parametrize("page", [REPO / "skills" / "ktl-sidecar" / "templates" / "queries.http", REPO / ".lokf" / "queries.http"], ids=["the template", "this repository"])


@QUERIES_HTTP
def test_the_query_of_unconfirmed_concepts_lists_each_whose_text_no_person_confirmed(tmp_path, expected, page):
    """Query 3 of queries.http lists the concepts the report does not label as confirmed, and a retired one that no person confirmed too."""
    titles = {path: re.search(r"^title: *(.+)$", (READER / ".lokf" / "knowledge" / path).read_text(), re.M).group(1) for path in expected["labels"]}
    listed = sorted(row["title"] for row in rows_of(tmp_path, page, "### 3[.] Not confirmed by a person"))
    assert listed == sorted(titles[path] for path, labels in expected["labels"].items() if "confirmed" not in labels and path != "services/legacy-sync.md")


@QUERIES_HTTP
def test_the_refuted_query_lists_each_event_that_stands_with_its_reason(tmp_path, page):
    """Query 5 of queries.http gives one row for each current `refuted` event of a concept that is not retired, an event with no time and one by no actor among them, and leaves out one that an edit ended."""
    rows = rows_of(tmp_path, page, "### 5[.] Refuted as it stands")
    assert [(row["title"], row["by"], row["at"]) for row in rows] == [
        ("Coupon Service", "process:acme-checker", ""),
        ("Invoice Worker", "process:acme-checker", "2026-01-09"),
        ("Label Printer", "grace", "2026-01-09"),
        ("Pricing Service", "process:acme-checker", "2026-01-04"),
        ("Returns Service", "human:grace", "2026-01-20"),
        ("Returns Service", "process:acme-checker", "2026-01-22"),
    ]
    assert rows[4]["reason"] == "The source gives a return 30 days, and this concept says 14."


# The curator's SKOS query, run over the bundle by `lokf query`: the path of
# each skos:Concept it writes, its label, and each source address.
SKOS_QUERY = """
import json, pathlib, re, subprocess, sys
import pyoxigraph as ox
page, knowledge, base = sys.argv[1:4]
query = re.search(r"PREFIX schema:[^`]*?CONSTRUCT.*?(?=\\n```)", pathlib.Path(page).read_text(encoding="utf-8"), re.S).group(0)
turtle = subprocess.run(["lokf", "query", knowledge, query, "--format", "ttl"], check=True, capture_output=True).stdout
store = ox.Store()
store.load(turtle, format=ox.RdfFormat.TURTLE)
skos = "http://www.w3.org/2004/02/skos/core#"
rows = store.query(f"SELECT ?c ?label WHERE {{ ?c a <{skos}Concept> ; <{skos}prefLabel> ?label }}")
sources = store.query("SELECT ?c ?s WHERE { ?c <http://purl.org/dc/terms/source> ?s }")
other = store.query(f"SELECT ?p WHERE {{ ?c ?p ?o FILTER(!STRSTARTS(STR(?p), '{skos}') && !STRSTARTS(STR(?p), 'http://purl.org/dc/terms/') && ?p != <http://www.w3.org/1999/02/22-rdf-syntax-ns#type>) }}")
term = base + "glossary/service-level"
print(json.dumps({"concepts": {r["c"].value[len(base):] + ".md": r["label"].value for r in rows},
                  "sources": sorted([r["c"].value[len(base):] + ".md", r["s"].value] for r in sources), "other": sorted({r["p"].value for r in other}),
                  "term": sorted([q.predicate.value[len(skos):], q.object.value] for q in store.quads_for_pattern(ox.NamedNode(term), None, None, None)
                                 if q.predicate.value.startswith(skos))}))
"""

# A glossary term with an abbreviation, a relation to a concept and one to a
# retired concept, a `resource`, and a source of each kind: a repository path,
# a path that starts with a dot, one that holds a space, a web address, and an
# address of another scheme.
SKOS_TERM = """---
type: GlossaryTerm
title: Service level
description: The share of requests a service answers in time.
abbreviation: SL
resource: docs/terms of service.md
relatedTo:
  - {base}services/orders-api
  - {base}{retired}
sources:
  - resource: docs/service-levels.md
  - resource: .github/workflows/probe.yaml
  - resource: docs/error budgets.md
  - resource: https://example.test/handbook/service-levels
  - resource: doi:10.1000/182
  - resource: urn:isbn:9780000000002
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
---

# Service level

The share of requests a service answers in time.
"""


def test_the_curators_skos_query_writes_each_concept_that_is_not_deprecated(tmp_path):
    """`lokf query` runs the page's CONSTRUCT query on the bundle folder: one skos:Concept for each concept that is not deprecated, in SKOS and Dublin Core terms only, related to such concepts alone, and the `resource` and each source as an address."""
    root = tmp_path / "reader"
    shutil.copytree(READER / ".lokf", root / ".lokf")
    knowledge = root / ".lokf" / "knowledge"
    base = re.search(r"^base_iri: *(\S+)", (knowledge / "index.md").read_text(), re.M).group(1).strip('"')
    (knowledge / "glossary").mkdir(exist_ok=True)
    retired = sorted(p.relative_to(knowledge).with_suffix("").as_posix() for p in knowledge.rglob("*.md") if re.search(r"^status: *deprecated *$", p.read_text(encoding="utf-8").split("\n---\n")[0], re.M))[0]
    (knowledge / "glossary" / "service-level.md").write_text(SKOS_TERM.format(base=base, retired=retired), encoding="utf-8")
    r = run(["uv", "run", "--project", REPO / ".lokf", "python", "-I", "-c", SKOS_QUERY, REPO / "skills" / "ktl-curator" / "references" / "queries.md", knowledge, base],
            cwd=tmp_path, stdout_only=True)
    assert r.rc == 0, r.out
    found = json.loads(r.out)
    concepts, sourced = {}, set()
    for path in sorted(knowledge.rglob("*.md")):
        head = path.read_text(encoding="utf-8").split("\n---\n")[0]
        title = re.search(r"^title: *(.+)$", head, re.M)
        if path.name in ("index.md", "log.md") or not title or re.search(r"^status: *deprecated *$", head, re.M):
            continue
        name = path.relative_to(knowledge).as_posix()
        concepts[name] = title.group(1).strip().strip("\"'")
        if re.search(r"^ *(- )?resource: *\S", head, re.M):
            sourced.add(name)
    assert found["concepts"] == concepts
    assert found["other"] == []
    assert {concept for concept, _ in found["sources"]} == sourced, "a concept that names a file has no source"
    address = "https://example.org/repository/blob/main/"
    assert sorted(source for concept, source in found["sources"] if concept == "glossary/service-level.md") == sorted([
        address + ".github/workflows/probe.yaml", address + "docs/error%20budgets.md", address + "docs/service-levels.md", address + "docs/terms%20of%20service.md",
        "doi:10.1000/182", "https://example.test/handbook/service-levels", "urn:isbn:9780000000002"])
    assert found["term"] == [["altLabel", "SL"], ["definition", "The share of requests a service answers in time."], ["prefLabel", "Service level"],
                             ["related", base + "services/orders-api"]]


# The curator's review-date query, run over one concept for each review date
# given, with the engine `lokf serve` answers a query with: the names it lists.
REVIEW_DATE_QUERY = """
import json, pathlib, re, sys
import pyoxigraph
found = re.search(r"SELECT [^\\n]*\\nWHERE \\{ \\?\\w+ schema:name \\?title ; schema:expires \\?due \\..*?ORDER BY \\?due", pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), re.S)
dates = json.loads(sys.argv[2])
turtle = "@prefix schema: <https://schema.org/> .\\n" + "".join(f'<urn:c:{n}> schema:name "{name}" ; schema:expires "{date}" .\\n' for n, (name, date) in enumerate(dates.items()))
store = pyoxigraph.Store()
store.load(turtle.encode(), format=pyoxigraph.RdfFormat.TURTLE)
prefixes = "PREFIX schema: <https://schema.org/>\\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\\n"
print(json.dumps(sorted(row["title"].value for row in store.query(prefixes + found.group(0)))))
"""


@pytest.mark.parametrize("page", [REPO / "skills" / "ktl-curator" / "references" / "queries.md", REPO / "skills" / "ktl-sidecar" / "templates" / "queries.http"], ids=["queries.md", "queries.http"])
def test_the_curators_query_lists_a_review_date_from_its_instant(tmp_path, page):
    """The query reads a review date as the report does: a concept is past its review date from the instant the date names, whatever offset it is written with, a bare date is that day at 00:00 in UTC, and a value that does not read as a date is never fresh."""
    for _ in range(2):
        now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
        today = now.date()
        tomorrow, yesterday = today + datetime.timedelta(days=1), today - datetime.timedelta(days=1)
        ago, ahead = now - datetime.timedelta(hours=1), now + datetime.timedelta(hours=1)
        east, west = datetime.timezone(datetime.timedelta(hours=2)), datetime.timezone(datetime.timedelta(hours=-5))
        dates = {
            "today": (f"{today}", True),
            "tomorrow": (f"{tomorrow}", False),
            "an hour ago": (ago.strftime("%Y-%m-%dT%H:%M:%SZ"), True),
            "an hour ahead": (ahead.strftime("%Y-%m-%dT%H:%M:%SZ"), False),
            "an hour ago, written with an offset": (ago.astimezone(east).isoformat(), True),
            "an hour ahead, written with an offset": (ahead.astimezone(west).isoformat(), False),
            "yesterday in lower case": (f"{yesterday}t10:00:00z", True),
            "no date": ("soon", True),
            "an hour the clock lacks": (f"{tomorrow}T25:00:00Z", True),
        }
        r = run(["uv", "run", "--project", REPO / ".lokf", "python", "-I", "-c", REVIEW_DATE_QUERY, page, json.dumps({name: date for name, (date, _) in dates.items()})], cwd=tmp_path, stdout_only=True)
        assert r.rc == 0, r.out
        # A run that crosses midnight in UTC is made again.
        if datetime.datetime.now(datetime.timezone.utc).date() == today:
            break
    assert json.loads(r.out) == sorted(name for name, (_, listed) in dates.items() if listed), r.out
