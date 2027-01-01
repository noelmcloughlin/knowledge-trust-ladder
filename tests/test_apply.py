"""knowledge-apply.sh is the pen, the librarian's only way to write the bundle, so it has to earn the refusals the skill promises.

This was check 19 in scripts/validate-repository.sh:

- nothing is written unless every operation passes;
- a human: actor anywhere, a rewrite of text a person wrote and the deletion
  of a concept a person confirmed are refused;
- a person's own verified event survives a patch;
- a person's record is the same after a patch as before, whatever the
  operations were;
- a frontmatter value the operation did not name keeps the text the file
  held, where YAML would read it as a number, a boolean or a time;
- a reader's question reaches the ledger, and a hand-off line its file, with
  no character a reader cannot see;
- the index bullets and the log heading are kept in step;
- a log line many operations give, or the patch gives for them, is written once;
- a bare web address in a log line or a question is written as an autolink;
- the lokf:related block survives a rewrite, and a rewrite sets frontmatter
  as a patch does;
- an operation takes only the keys it reads, and any other is refused by name;
- a handled feedback entry leaves feedback.md for the ledger, with the
  reader's question in a code span;
- a dry run writes nothing;
- a quoted timestamp keeps its double quotes;
- reindex re-derives a bullet without touching the concept;
- resolve withdraws the librarian's own question and never a person's note;
- an exclusion a person decided keeps its resource and its reason;
- a retired concept takes no question, is never deleted, and keeps the
  successor a person named;
- no log line carries a label ktl-curator writes for a person;
- a root index shaped by hand keeps its shape;
- the hand-off reaches the file --handoff names as plain single lines, and
  never the bundle;
- unset removes a key, and never one the script stamps or every concept
  carries;
- retype changes the class and keeps the id, the body and the index bullets;
- repin writes another revision on the run's own records alone, held to what
  the gate asks of a pin, and changes no day, no text and no person's event;
- a key spelt like a reserved one passes only in the letters the domain
  vocabulary declares, on the concept's class, with a value that names no
  person;
- a body over the limit is written and named with its size in bytes, which
  is the size the work list of knowledge-report.sh gives it.

That `--format` prints the block ktl-librarian's references/patch.md shows
stays in the contract script: it is a fact about this repository's own pages.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys

import pytest

from conftest import REPO, SCRIPTS, Git, bash, esc, has_line, matches, mirror_uv, read, run, today_utc, tree_digest, write

APPLY = SCRIPTS / "knowledge-apply.sh"
PROVENANCE = SCRIPTS / "knowledge-provenance.sh"


def lines(*parts):
    """printf '%s\\n' a b c: each part on its own line."""
    return "\n".join(parts) + "\n"


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def apply(root, *args):
    return bash(APPLY, "--root", root, *args)


def patch_file(root):
    return root / ".lokf" / "patch.yaml"


def refuses(root, text, what, expected):
    """The pen refuses the patch in place with the expected finding, and writes nothing."""
    write(patch_file(root), text)
    before = tree_digest(root)
    result = apply(root, patch_file(root))
    assert result.rc == 1 and expected in result.out and tree_digest(root) == before, (
        f"knowledge-apply.sh did not refuse {what} cleanly (exit {result.rc}): {result.out}"
    )


def applies(root, text):
    write(patch_file(root), text)
    result = apply(root, patch_file(root))
    assert result, f"knowledge-apply.sh refused a valid patch: {result.out}"
    return result


@pytest.fixture
def ka(tmp_path):
    """A bundle with a draft, a concept a person confirmed and one a person wrote, their index bullets, a log and one reader entry."""
    kb = tmp_path / ".lokf" / "knowledge"
    write(
        kb / "index.md",
        lines(
            "---",
            "base_iri: https://acme.example/knowledge/",
            "---",
            "",
            "# Acme",
            "",
            "# Playbooks",
            "",
            "* [Draft](playbooks/draft.md) - a draft.",
            "* [Confirmed](playbooks/confirmed.md) - confirmed.",
            "* [Authored](playbooks/authored.md) - authored.",
        ),
    )
    write(
        kb / "playbooks" / "index.md",
        lines(
            "# Playbooks",
            "",
            "* [Draft](draft.md) - a draft.",
            "* [Confirmed](confirmed.md) - confirmed.",
            "* [Authored](authored.md) - authored.",
        ),
    )
    write(
        kb / "playbooks" / "draft.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/draft",
            "title: Draft",
            "description: a draft.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "status: draft",
            "---",
            "",
            "# Overview",
            "",
            "The old text.",
        ),
    )
    write(
        kb / "playbooks" / "confirmed.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/confirmed",
            "title: Confirmed",
            "description: confirmed.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            '    at: "2026-02-02T00:00:00Z"',
            "---",
            "",
            "# Overview",
            "",
            "Confirmed text.",
            "",
            "<!-- lokf:related -->",
            "#how-to",
            "<!-- /lokf:related -->",
        ),
    )
    write(
        kb / "playbooks" / "authored.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/authored",
            "title: Authored",
            "description: authored.",
            "generated:",
            "  by: human:ada",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            '    at: "2026-01-01T00:00:00Z"',
            "---",
            "",
            "# Overview",
            "",
            "Written by a person.",
        ),
    )
    write(kb / "log.md", lines("# Change Log", "", "## 2020-01-01", "", "* **Old**: an old line."))
    write(
        tmp_path / ".lokf" / "feedback.md",
        lines(
            "# Reader feedback for the librarian",
            "",
            "Newest first.",
            "",
            "## 2026-03-03",
            "",
            '- **Miss** - Q: "where?" Answered from here. - docent',
        ),
    )
    return tmp_path


FIRST_PATCH = r"""ops:
  - op: create
    path: playbooks/new.md
    frontmatter: {type: Playbook, title: New, description: brand new., resource: README.md}
    body: "# Overview\n\nBrand new.\n"
  - op: patch
    path: playbooks/draft.md
    edits:
      - replace: {target: "The old text.", content: "The new text."}
    set: {description: a better draft.}
    log: "the text moved on"
    from_feedback: '- **Miss** - Q: "where?" Answered from here. - docent'
    asked: "where is `it`?"
  - op: patch
    path: playbooks/confirmed.md
    edits:
      - append: {content: "A new paragraph."}
    log: "**Changed**: one more paragraph."
  - op: question
    path: playbooks/authored.md
    text: is this still right?
"""


@pytest.fixture
def applied(ka):
    """The bundle after the first valid patch: a create, two patches and a question."""
    write(patch_file(ka), FIRST_PATCH)
    result = apply(ka, patch_file(ka))
    assert result and not patch_file(ka).exists(), f"knowledge-apply.sh failed on a valid patch: {result.out}"
    return ka


def kb_of(root):
    return root / ".lokf" / "knowledge"


def test_create_mints_the_id_stamps_generated_starts_as_a_draft_and_adds_both_bullets(applied):
    kb = kb_of(applied)
    new = read(kb / "playbooks" / "new.md")
    assert (
        has_line(new, "status: draft")
        and has_line(new, "id: https://acme.example/knowledge/playbooks/new")
        and matches(new, rf"^  at: ['\"]{today_utc()}T[0-9:]+Z['\"]$")
        and has_line(new, "  by: process:ktl-librarian")
        and "* [New](playbooks/new.md) - brand new." in read(kb / "index.md")
        and "* [New](new.md) - brand new." in read(kb / "playbooks" / "index.md")
    ), f"create did not produce the expected concept and bullets: {new}"


def test_patch_replaces_the_target_restamps_generated_and_rewrites_both_bullets(applied):
    kb = kb_of(applied)
    draft = read(kb / "playbooks" / "draft.md")
    assert (
        "The new text." in draft
        and "The old text." not in draft
        and "2026-01-01T00:00:00Z" not in draft
        and "* [Draft](playbooks/draft.md) - a better draft." in read(kb / "index.md")
        and "* [Draft](draft.md) - a better draft." in read(kb / "playbooks" / "index.md")
    ), f"patch did not edit the draft as expected: {draft}"


def test_patch_on_a_confirmed_concept_keeps_the_persons_event_and_says_so_in_the_log(applied):
    kb = kb_of(applied)
    confirmed = read(kb / "playbooks" / "confirmed.md")
    assert (
        "A new paragraph." in confirmed
        and matches(confirmed, r"^ *- by: human:ada$")
        and matches(confirmed, r'^ +at: "2026-02-02T00:00:00Z"$')
        and "Edited since a person confirmed it" in read(kb / "log.md")
    ), f"patch on a confirmed concept lost the person's event or the log note: {confirmed}"


def test_a_log_line_that_already_says_edited_since_gets_no_second_note(applied):
    """The note is the pen's own sentence, so a log line that carries it, capital and all, keeps one copy."""
    applies(
        applied,
        lines(
            "ops:",
            "  - op: patch",
            "    path: playbooks/confirmed.md",
            "    edits:",
            '      - append: {content: "A second paragraph."}',
            '    log: "**Changed**: a second paragraph. Edited since a person confirmed it; the label says so until the curator looks again."',
        ),
    )
    entry = [line for line in read(kb_of(applied) / "log.md").split("\n") if "a second paragraph." in line]
    assert len(entry) == 1 and entry[0].count("dited since a person confirmed it") == 1, f"the note was added twice: {entry}"


def test_the_same_log_line_from_many_operations_is_written_once(applied):
    """A conversion that gave each of 22 concepts the same line once left 21 copies to delete by hand."""
    applies(
        applied,
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/draft.md, edits: [{append: {content: "One."}}], log: cites its source by path}',
            '  - {op: patch, path: playbooks/new.md, edits: [{append: {content: "Two."}}], log: cites its source by path}',
        ),
    )
    log = read(kb_of(applied) / "log.md")
    assert log.count("* **Changed**: cites its source by path") == 1, f"the same line was written more than once: {log}"


def test_the_patchs_log_line_stands_in_for_each_operation_that_gives_none(applied):
    """An operation's own line still wins, and a concept a person confirmed is named beside the shared line."""
    applies(
        applied,
        lines(
            "log: each playbook cites its source by path",
            "ops:",
            '  - {op: patch, path: playbooks/draft.md, edits: [{append: {content: "One."}}]}',
            '  - {op: patch, path: playbooks/new.md, edits: [{append: {content: "Two."}}]}',
            '  - {op: create, path: playbooks/newer.md, frontmatter: {type: Playbook, title: Newer, description: newer.}, body: "# Overview"}',
            '  - {op: patch, path: playbooks/confirmed.md, edits: [{append: {content: "Three."}}]}',
            '  - {op: delete, path: playbooks/new.md, log: "**Removal**: New; its source is gone."}',
        ),
    )
    today = read(kb_of(applied) / "log.md").split(f"## {today_utc()}")[1].split("\n## ")[0]
    assert (
        today.count("* **Changed**: each playbook cites its source by path") == 1
        and has_line(
            today,
            "* **Changed**: each playbook cites its source by path `playbooks/confirmed.md` was edited since a person confirmed it; the label says so until the curator looks again.",
        )
        and "**Added**: Newer" not in today
        and has_line(today, "* **Removal**: New; its source is gone.")
    ), f"the patch's line did not stand in once for the operations without one: {today}"


def test_the_patchs_log_line_is_written_once_for_many_confirmed_concepts(applied):
    """One sentence after the shared line names every concept a person confirmed, rather than one copy of the line for each."""
    kb = kb_of(applied)
    second = read(kb / "playbooks" / "confirmed.md").replace("playbooks/confirmed", "playbooks/second").replace("Confirmed", "Second")
    write(kb / "playbooks" / "second.md", second)
    write(kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Second](second.md) - confirmed.\n")
    write(kb / "index.md", read(kb / "index.md") + "* [Second](playbooks/second.md) - confirmed.\n")
    applies(
        applied,
        lines(
            "log: each playbook cites its source by path.",
            "ops:",
            '  - {op: patch, path: playbooks/confirmed.md, edits: [{append: {content: "One."}}]}',
            '  - {op: patch, path: playbooks/draft.md, edits: [{append: {content: "Two."}}]}',
            '  - {op: patch, path: playbooks/second.md, edits: [{append: {content: "Three."}}]}',
        ),
    )
    today = read(kb / "log.md").split(f"## {today_utc()}")[1].split("\n## ")[0]
    assert today.count("each playbook cites its source by path.") == 1 and has_line(
        today,
        "* **Changed**: each playbook cites its source by path. `playbooks/confirmed.md` and `playbooks/second.md` were edited since a person confirmed them; each label says so until the curator looks again.",
    ), f"the shared line was not written once with one sentence naming both: {today}"


def test_a_bare_web_address_in_a_question_and_its_log_line_becomes_an_autolink(applied):
    """markdownlint refused the bare addresses a question carried into the concept and log.md; one in a code span or a link stays as written."""
    applies(
        applied,
        lines(
            "ops:",
            "  - op: question",
            "    path: playbooks/draft.md",
            '    text: "https://a.example/x/ moved (see https://a.example/y). `curl https://a.example/z` and [the page](https://a.example/p) agree?"',
        ),
    )
    wanted = "<https://a.example/x/> moved (see <https://a.example/y>). `curl https://a.example/z` and [the page](https://a.example/p) agree?"
    draft = read(kb_of(applied) / "playbooks" / "draft.md")
    log = read(kb_of(applied) / "log.md")
    assert has_line(draft, f"- {today_utc()}, process:ktl-librarian: {wanted}") and has_line(
        log, f"* **Open question**: Draft: {wanted}"
    ), f"the addresses were not written as autolinks: {draft} // {log}"


def test_question_adds_the_curator_shaped_bullet_and_touches_neither_text_nor_generated(applied):
    authored = read(kb_of(applied) / "playbooks" / "authored.md")
    assert (
        has_line(authored, "status: draft")
        and has_line(authored, f"- {today_utc()}, process:ktl-librarian: is this still right?")
        and has_line(authored, "  by: human:ada")
        and "Written by a person." in authored
    ), f"question did not leave the authored concept as expected: {authored}"


def test_the_log_gains_todays_heading_and_the_handled_feedback_entry_is_gone(applied):
    log = read(kb_of(applied) / "log.md")
    feedback = read(applied / ".lokf" / "feedback.md")
    first_heading = next(line for line in log.split("\n") if line.startswith("## "))
    assert (
        first_heading == f"## {today_utc()}"
        and has_line(log, "## 2020-01-01")
        and matches(log, r"^\* \*\*From reader feedback\*\*: the text moved on")
        and matches(log, r"^\* \*\*Added\*\*: New")
        and "where?" not in feedback
        and not has_line(feedback, "## 2026-03-03")
    ), f"the log or the feedback file is not as expected: {log} // {feedback}"


def test_a_handled_entry_reaches_the_ledger_with_its_question_in_a_code_span(applied):
    """The reader's words stay out of log.md, which the curator opens."""
    questions = read(applied / ".lokf" / "questions.md")
    assert (
        questions.split("\n")[0] == "# Questions readers asked"
        and has_line(questions, f"- {today_utc()} Miss playbooks/draft.md: `where is 'it'?`")
        and "where is" not in read(kb_of(applied) / "log.md")
    ), f"the ledger is not as expected: {questions}"


def test_rewrite_carries_the_related_block_over_and_reuses_todays_heading(applied):
    applies(
        applied,
        'ops:\n  - op: rewrite\n    path: playbooks/confirmed.md\n    body: "# Overview'
        + r"\n\nRewritten from the source.\n"
        + '"\n    log: "rewritten from the source"\n',
    )
    confirmed = read(kb_of(applied) / "playbooks" / "confirmed.md")
    log = read(kb_of(applied) / "log.md")
    assert (
        "Rewritten from the source." in confirmed
        and "<!-- lokf:related -->" in confirmed
        and log.split("\n").count(f"## {today_utc()}") == 1
    ), f"rewrite lost the lokf:related block or doubled today's heading: {confirmed}"


def test_rewrite_sets_frontmatter_as_patch_does_and_both_bullets_follow(applied):
    """A `set` on a rewrite was once dropped without a word, and the dry run passed."""
    kb = kb_of(applied)
    applies(
        applied,
        lines(
            "ops:",
            '  - {op: rewrite, path: playbooks/draft.md, body: "# Overview'
            + r"\n\nRewritten from the source.\n"
            + '", set: {title: Draft Two, description: a rewritten draft.}, log: rewritten}',
        ),
    )
    draft = read(kb / "playbooks" / "draft.md")
    assert (
        "Rewritten from the source." in draft
        and has_line(draft, "title: Draft Two")
        and has_line(draft, "description: a rewritten draft.")
        and has_line(read(kb / "index.md"), "* [Draft Two](playbooks/draft.md) - a rewritten draft.")
        and has_line(read(kb / "playbooks" / "index.md"), "* [Draft Two](draft.md) - a rewritten draft.")
    ), f"rewrite did not set the title and description, or the bullets did not follow: {draft}"


def test_delete_removes_a_draft_both_its_bullets_and_logs_why(applied):
    kb = kb_of(applied)
    applies(
        applied,
        'ops:\n  - op: delete\n    path: playbooks/draft.md\n    log: "**Removal**: Draft; its source is gone."\n',
    )
    assert (
        not (kb / "playbooks" / "draft.md").exists()
        and "draft.md" not in read(kb / "index.md")
        and "draft.md" not in read(kb / "playbooks" / "index.md")
        and matches(read(kb / "log.md"), r"^\* \*\*Removal\*\*: Draft")
    ), "delete did not remove the draft and its bullets"


def test_a_patch_deletes_ten_concepts_at_most(tmp_path):
    """A run that read its sources wrongly finds most of them gone, and an eleventh delete waits for the next run."""
    kk = tmp_path / ".lokf" / "knowledge"
    names = [f"s{i:02d}" for i in range(1, 12)]
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n\n# Services\n\n" + "".join(f"* [{n}](services/{n}.md) - {n}.\n" for n in names))
    write(kk / "services" / "index.md", "# Services\n\n" + "".join(f"* [{n}]({n}.md) - {n}.\n" for n in names))
    stamp = "generated:\n  by: process:ktl-librarian\n  at: 2026-01-01T00:00:00Z\nstatus: draft\n"
    for n in names:
        write(kk / "services" / f"{n}.md", f"---\ntype: Service\ntitle: {n}\ndescription: {n}.\n{stamp}---\n\n# {n}\n")
    ops = [f'  - {{op: delete, path: services/{n}.md, log: "**Removal**: {n}; its source is gone."}}' for n in names]
    refuses(tmp_path, lines("ops:", *ops), "a patch that deletes eleven concepts", "this patch deletes 11 concepts, and one patch deletes at most 10")
    applies(tmp_path, lines("ops:", *ops[:10]))
    left = sorted(p.name for p in (kk / "services").glob("s*.md"))
    assert left == ["s11.md"], f"a patch that deletes ten concepts was not applied as expected: {left} left"
    applies(tmp_path, lines("ops:", ops[10]))
    assert not (kk / "services").exists(), "the next patch did not delete the concept that waited"


REFUSED = [
    (
        "a human: actor anywhere in the file",
        lines("by: human:ada", "ops:", "  - {op: recheck, path: playbooks/new.md}"),
        "names a human: actor",
    ),
    (
        "deleting a concept a person confirmed",
        lines("ops:", "  - {op: delete, path: playbooks/confirmed.md, log: gone}"),
        "a person confirmed this concept",
    ),
    (
        "patching text a person wrote",
        lines("ops:", "  - {op: patch, path: playbooks/authored.md, edits: [{append: {content: x}}], log: x}"),
        "a person wrote this text",
    ),
    (
        "setting status",
        lines("ops:", "  - {op: patch, path: playbooks/new.md, set: {status: stable}, log: x}"),
        "set may not touch status",
    ),
    (
        "setting a capitalised Verified",
        lines("ops:", "  - {op: patch, path: playbooks/new.md, set: {Verified: x}, log: x}"),
        "set may not touch Verified",
    ),
    (
        "setting a top-level by",
        lines("ops:", '  - {op: patch, path: playbooks/new.md, set: {by: "human:ada"}, log: x}'),
        "set may not touch by",
    ),
    (
        "setting status on a rewrite",
        lines("ops:", "  - {op: rewrite, path: playbooks/new.md, body: b, set: {status: stable}, log: x}"),
        "set may not touch status",
    ),
    (
        "setting a title with square brackets on a rewrite",
        lines("ops:", '  - {op: rewrite, path: playbooks/new.md, body: b, set: {title: "New [2]"}, log: x}'),
        "a title may not contain square brackets",
    ),
]


@pytest.mark.parametrize(("what", "text", "expected"), REFUSED, ids=[w for w, _, _ in REFUSED])
def test_refuses(applied, what, text, expected):
    refuses(applied, text, what, expected)


# An operation takes only the keys it reads. Any other key is refused by name,
# so a patch never passes a dry run with a key the pen would drop.
UNKNOWN_KEY_REFUSED = [
    (
        "edits on a rewrite",
        lines("ops:", "  - {op: rewrite, path: playbooks/new.md, body: b, edits: [{append: {content: x}}], log: x}"),
        "playbooks/new.md: rewrite does not take edits; it takes op, path, body, set, unset, revision, log, from_feedback, asked",
    ),
    (
        "a revision on a recheck",
        lines("ops:", '  - {op: recheck, path: playbooks/new.md, revision: "0123456789abcdef0123456789abcdef01234567"}'),
        "playbooks/new.md: recheck does not take revision; it takes op, path",
    ),
    (
        "a misspelt set on a patch",
        lines("ops:", "  - {op: patch, path: playbooks/new.md, edits: [{append: {content: x}}], sets: {description: d.}, log: x}"),
        "patch does not take sets",
    ),
    (
        "an actor on one operation",
        lines("ops:", '  - {op: question, path: playbooks/new.md, text: "is this right?", by: "process:other"}'),
        "question does not take by",
    ),
]


@pytest.mark.parametrize(("what", "text", "expected"), UNKNOWN_KEY_REFUSED, ids=[w for w, _, _ in UNKNOWN_KEY_REFUSED])
def test_refuses_a_key_the_operation_does_not_take(applied, what, text, expected):
    refuses(applied, text, what, expected)


# Each writes the text of `playbooks/draft.md`, or of a new concept, and so
# stamps `generated` with the run's clock.
WRITES = [
    ("create", "playbooks/fresh.md", '  - {op: create, path: playbooks/fresh.md, frontmatter: {type: Playbook, title: Fresh, description: fresh.}, body: "# Overview"}'),
    ("patch", "playbooks/draft.md", "  - {op: patch, path: playbooks/draft.md, edits: [{append: {content: One more line.}}], log: x}"),
    ("rewrite", "playbooks/draft.md", '  - {op: rewrite, path: playbooks/draft.md, body: "# Overview", log: x}'),
    ("retype", "playbooks/draft.md", "  - {op: retype, path: playbooks/draft.md, type: Policy, log: x}"),
]


# A recheck before a `create` is refused sooner, since the concept is not there yet.
SAME_RUN = [(*w, first) for w in WRITES for first in (False, True) if not (first and w[0] == "create")]


@pytest.mark.parametrize(("verb", "path", "write_op", "recheck_first"), SAME_RUN, ids=[f"{v}, recheck {'first' if f else 'last'}" for v, _, _, f in SAME_RUN])
def test_refuses_a_recheck_of_a_concept_the_same_patch_writes(applied, verb, path, write_op, recheck_first):
    """A check by automation counts when a later run makes it.

    The pen stamps the text and the check with one clock, so a check in the
    run that wrote the text would be current and would put the concept on
    the rung *checked by automation only* with nothing read twice. OKF's
    guidance to an agent that writes a bundle has it leave what it generated
    in a run without a `verified` event.
    """
    ops = [write_op, f"  - {{op: recheck, path: {path}}}"]
    refuses(
        applied,
        lines("ops:", *(reversed(ops) if recheck_first else ops)),
        f"a recheck {'before' if recheck_first else 'after'} a {verb} of the same concept",
        f"{path}: recheck is refused beside an operation of the same patch that writes the concept",
    )


def test_a_recheck_stands_beside_a_question_on_the_same_concept_and_a_write_of_another(applied):
    """A question does not write the concept's text, and another concept's edit is not this one's."""
    applies(
        applied,
        lines(
            "ops:",
            "  - {op: recheck, path: playbooks/draft.md}",
            '  - {op: question, path: playbooks/draft.md, text: "is the second step still right?"}',
            "  - {op: patch, path: playbooks/new.md, edits: [{append: {content: One more line.}}], log: x}",
        ),
    )
    draft = read(kb_of(applied) / "playbooks" / "draft.md")
    assert matches(draft, r"^  - by: process:ktl-librarian$"), f"the recheck beside a question left no event: {draft}"


def test_a_replace_target_quoted_in_an_open_question_is_found_once_in_the_text(applied):
    """A question that quotes the text it asks about does not make the target occur twice."""
    applies(applied, lines("ops:", '  - {op: question, path: playbooks/draft.md, text: "is The new text. still right?"}'))
    applies(applied, lines("ops:", '  - {op: patch, path: playbooks/draft.md, edits: [{replace: {target: "The new text.", content: "Newer text."}}], log: x}'))
    draft = read(kb_of(applied) / "playbooks" / "draft.md")
    assert "Newer text." in draft and "is The new text. still right?" in draft, f"the replace missed its one target or edited the question: {draft}"
    refuses(
        applied,
        lines("ops:", '  - {op: patch, path: playbooks/draft.md, edits: [{replace: {target: "still right?", content: "x"}}], log: x}'),
        "a target found only under Open questions",
        "the target lies in the lokf:related block or under ## Open questions",
    )


def test_one_feedback_entry_named_by_two_operations_is_refused_as_such(applied):
    """The second operation used to read as naming an entry the file does not hold."""
    write(
        applied / ".lokf" / "feedback.md",
        read(applied / ".lokf" / "feedback.md") + '- **Miss** - Q: "how?" Answered from here. - docent\n',
    )
    entry = """'- **Miss** - Q: "how?" Answered from here. - docent'"""
    refuses(
        applied,
        lines(
            "ops:",
            f'  - {{op: patch, path: playbooks/draft.md, edits: [{{append: {{content: "One."}}}}], log: x, from_feedback: {entry}}}',
            f'  - {{op: patch, path: playbooks/new.md, edits: [{{append: {{content: "Two."}}}}], log: y, from_feedback: {entry}}}',
        ),
        "one entry named by two operations",
        "from_feedback names an entry another operation of this patch already handles",
    )


def test_a_dry_run_with_diff_shows_each_change_and_writes_nothing(applied):
    write(
        patch_file(applied),
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/draft.md, edits: [{replace: {target: "The new text.", content: "Diffed text."}}], log: x}',
        ),
    )
    before = tree_digest(applied)
    result = apply(applied, "--dry-run", "--diff", patch_file(applied))
    assert (
        result
        and has_line(result.out, "--- a/.lokf/knowledge/playbooks/draft.md")
        and has_line(result.out, "+++ b/.lokf/knowledge/playbooks/draft.md")
        and has_line(result.out, "-The new text.")
        and has_line(result.out, "+Diffed text.")
        and tree_digest(applied) == before
    ), f"the dry run did not show the diff or wrote something: {result.out}"
    result = apply(applied, "--diff", patch_file(applied))
    assert result.rc == 2 and "--diff goes with --dry-run" in result.out and tree_digest(applied) == before, (
        f"--diff without --dry-run was not refused: {result.out}"
    )


def test_a_refused_file_applies_none_of_its_operations(applied):
    refuses(
        applied,
        lines(
            "ops:",
            "  - {op: create, path: playbooks/other.md, frontmatter: {type: Playbook, title: Other, description: d.}, body: b}",
            '  - {op: patch, path: playbooks/new.md, edits: [{replace: {target: "not there", content: x}}], log: x}',
        ),
        "a missing target, with a valid create beside it",
        "must occur exactly once",
    )
    assert not (kb_of(applied) / "playbooks" / "other.md").exists(), "a refused file still created playbooks/other.md"


def test_a_dry_run_reports_writes_nothing_and_keeps_the_patch_file(applied):
    write(
        patch_file(applied),
        lines(
            "ops:",
            "  - {op: create, path: playbooks/dry.md, frontmatter: {type: Playbook, title: Dry, description: d.}, body: b}",
        ),
    )
    result = apply(applied, "--dry-run", patch_file(applied))
    assert (
        result
        and "would write" in result.out
        and not (kb_of(applied) / "playbooks" / "dry.md").exists()
        and patch_file(applied).exists()
    ), f"the dry run wrote something or lost the patch file: {result.out}"



def test_in_the_agents_step_of_a_scheduled_run_the_pen_only_checks(applied):
    """The wrapper sets KNOWLEDGE_PEN_DRY_RUN_ONLY for the agent: a write is refused and the patch file stays for the wrapper, while a dry run still checks it."""
    write(
        patch_file(applied),
        lines(
            "ops:",
            "  - {op: create, path: playbooks/held.md, frontmatter: {type: Playbook, title: Held, description: d.}, body: b}",
        ),
    )
    before = tree_digest(applied)
    only = {"KNOWLEDGE_PEN_DRY_RUN_ONLY": "1"}
    refused = bash(APPLY, "--root", applied, patch_file(applied), env=only)
    checked = bash(APPLY, "--root", applied, "--dry-run", patch_file(applied), env=only)
    assert (
        refused.rc == 2
        and "Nothing was written" in refused.out
        and tree_digest(applied) == before
        and patch_file(applied).exists()
    ), f"the pen wrote in the agent's step, or lost the patch file (exit {refused.rc}): {refused.out}"
    assert checked and "leave the patch file in place" in checked.out, f"the dry run did not tell the agent to leave the file: {checked.out}"

# The hand-off: lines for the reviewer, which never reach the bundle. The pen
# accepts each only as one line of printable text with no backtick. It writes
# them to the file --handoff names, empties that file when a patch has none,
# and refuses a hand-off that is not a short list of short lines.


def test_the_handoff_reaches_its_file_as_plain_single_lines_and_stays_out_of_the_bundle(applied):
    khand = applied / "handoff.txt"
    write(
        patch_file(applied),
        "ops:\n  - {op: recheck, path: playbooks/new.md}\nhandoff:\n"
        '  - "two concepts came back for the same `date`;' + esc(0x200B) + " the rule" + "\\t" + 'needs a look"\n'
        '  - "a source did not answer"\n',
    )
    write(khand, "planted by the agent\n")
    result = apply(applied, "--handoff", khand, patch_file(applied))
    kept_out = not any("did not answer" in read(p) for p in kb_of(applied).rglob("*.md"))
    assert (
        result
        and read(khand).rstrip("\n")
        == "two concepts came back for the same 'date'; the rule needs a look\na source did not answer"
        and has_line(result.out, "  a source did not answer")
        and kept_out
    ), f"the hand-off was not written as expected: {result.out} // {read(khand)}"


def test_a_patch_with_no_handoff_empties_the_file(applied):
    khand = applied / "handoff.txt"
    write(khand, "planted by the agent\n")
    write(patch_file(applied), lines("ops:", "  - {op: recheck, path: playbooks/new.md}"))
    result = apply(applied, "--handoff", khand, patch_file(applied))
    assert result and khand.read_bytes() == b"", (
        f"a patch with no hand-off left the --handoff file holding: {read(khand)}"
    )


HANDOFF_REFUSED = [
    (
        "a hand-off of more than ten lines",
        "ops:\n  - {op: recheck, path: playbooks/new.md}\nhandoff:\n"
        + "".join(f'  - "line {i}"\n' for i in range(1, 12)),
        "a reviewer gets at most 10",
    ),
    (
        "a hand-off line longer than 300 characters",
        lines("ops:", "  - {op: recheck, path: playbooks/new.md}", 'handoff: ["' + "x" * 301 + '"]'),
        "handoff line 1 is 301 characters",
    ),
    (
        "a hand-off that is not a list",
        lines("ops:", "  - {op: recheck, path: playbooks/new.md}", 'handoff: "one line, not a list"'),
        "handoff is a list of lines",
    ),
    (
        "a hand-off line of invisible characters alone",
        lines("ops:", "  - {op: recheck, path: playbooks/new.md}", 'handoff: ["' + esc(0x200B) + esc(0x202E) + '"]'),
        "handoff line 1 holds no printable text",
    ),
]


@pytest.mark.parametrize(("what", "text", "expected"), HANDOFF_REFUSED, ids=[w for w, _, _ in HANDOFF_REFUSED])
def test_refuses_a_bad_handoff(applied, what, text, expected):
    refuses(applied, text, what, expected)


def test_reindex_restores_a_drifted_bullet_and_touches_neither_the_concept_nor_the_log(applied):
    kb = kb_of(applied)
    write(
        kb / "index.md",
        read(kb / "index.md").replace("* [New](playbooks/new.md) - brand new.", "* [New](playbooks/new.md) - stale."),
    )
    before = md5(kb / "playbooks" / "new.md")
    applies(applied, lines("ops:", "  - {op: reindex, path: playbooks/new.md}"))
    assert (
        "* [New](playbooks/new.md) - brand new." in read(kb / "index.md")
        and md5(kb / "playbooks" / "new.md") == before
        and "brand new" not in read(kb / "log.md")
    ), "reindex did not restore the bullet, or touched the concept or the log"


def test_a_concept_with_no_description_gets_its_link_alone_in_both_indexes(ka):
    kb = kb_of(ka)
    write(
        kb / "playbooks" / "bare.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/bare",
            "title: Bare",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "status: draft",
            "---",
            "",
            "# Overview",
            "",
            "Bare.",
        ),
    )
    applies(ka, lines("ops:", "  - {op: patch, path: playbooks/bare.md, edits: [{append: {content: More.}}], log: x}"))
    folder, root = read(kb / "playbooks" / "index.md"), read(kb / "index.md")
    assert has_line(folder, "* [Bare](bare.md)") and has_line(root, "* [Bare](playbooks/bare.md)") and " - \n" not in folder + root, (
        "a concept with no description got a bullet that ends in a bare dash"
    )


def test_resolve_withdraws_the_librarians_own_question_and_leaves_the_rest_alone(applied):
    """The heading goes with its last question; the person's text, their generated record and the status stay."""
    kb = kb_of(applied)
    applies(
        applied,
        lines(
            "ops:",
            '  - {op: resolve, path: playbooks/authored.md, target: "still right", log: "the source settles it"}',
        ),
    )
    authored = read(kb / "playbooks" / "authored.md")
    assert (
        "Open questions" not in authored
        and "still right" not in authored
        and has_line(authored, "status: draft")
        and has_line(authored, "  by: human:ada")
        and "Written by a person." in authored
        and matches(read(kb / "log.md"), r"^\* \*\*Resolved\*\*: the source settles it")
    ), f"resolve did not withdraw the question cleanly: {authored}"


@pytest.fixture
def noted(applied):
    """The bundle after a person left a note on the new concept."""
    path = kb_of(applied) / "playbooks" / "new.md"
    write(path, read(path) + "\n## Open questions\n\n- 2026-03-03, human:ada: send this back\n")
    return applied


def test_resolve_never_clears_a_persons_note(noted):
    refuses(
        noted,
        lines("ops:", '  - {op: resolve, path: playbooks/new.md, target: "send this back", log: x}'),
        "resolving a note a person left",
        "is not one process:ktl-librarian asked",
    )


@pytest.fixture
def related(tmp_path):
    """A bundle of two concepts, the first relating to the second."""
    kk = tmp_path / ".lokf" / "knowledge"
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    stamp = "generated:\n  by: process:ktl-librarian\n  at: 2026-01-01T00:00:00Z\nstatus: draft\n"
    write(kk / "x" / "a.md", f"---\ntype: Service\ntitle: A\ndependsOn:\n  - https://acme.example/knowledge/x/b\n{stamp}---\n\n# A\n")
    write(kk / "x" / "b.md", f"---\ntype: Service\ntitle: B\n{stamp}---\n\n# B\n")
    return tmp_path


def set_relation(field_and_value: str) -> str:
    return lines("ops:", "  - op: patch", "    path: x/b.md", "    set:", f"      {field_and_value}", '    log: "**Changed**: a relation."')


@pytest.mark.parametrize(
    "value",
    [
        "references: [https://acme.example/knowledge/x/none]",
        "references: [x/none.md]",
        "references: [none]",
        "relations: [{predicate: joinsWith, target: https://acme.example/knowledge/x/none}]",
        "isReplacedBy: https://acme.example/knowledge/x/none",
    ],
)
def test_a_relation_that_names_no_concept_is_refused(related, value):
    """Schema validation passes it as a well-formed value, and only --check-refs would catch it, after the patch is written."""
    refuses(related, set_relation(value), "a relation to nothing", "no concept of the bundle has that id")


@pytest.mark.parametrize(
    "value",
    [
        "references: [https://acme.example/knowledge/x/a]",
        "references: [x/a.md]",
        "references: [x/a]",
        "references: [a.md]",
        "references: ['https://acme.example/knowledge/x/a#part']",
        "relations: [{predicate: joinsWith, target: x/a}]",
        "references: [https://elsewhere.example/thing]",
    ],
)
def test_a_relation_to_a_concept_or_outside_the_bundle_is_written(related, value):
    applies(related, set_relation(value))


def test_a_relation_to_a_concept_this_patch_creates_is_written(related):
    applies(
        related,
        lines(
            "ops:",
            "  - op: create",
            "    path: x/new.md",
            "    frontmatter: {type: Service, title: New, description: New.}",
            "    body: |",
            "      # New",
            '    log: "**Added**: New."',
            "  - op: patch",
            "    path: x/b.md",
            "    set: {references: [x/new.md]}",
            '    log: "**Changed**: a relation."',
        ),
    )


def test_a_description_in_a_slot_that_also_takes_one_is_written(related):
    """`measures` takes a description as well as an IRI, and --check-refs skips a value with a space."""
    applies(related, set_relation('measures: ["orders per day"]'))


@pytest.mark.parametrize(
    "value",
    [
        "references: [/x/a.md]",
        "references: [/x/a]",
        "references: [https://acme.example/knowledge/x/a.md]",
        "references: [gist:Thing]",
    ],
)
def test_each_spelling_check_refs_accepts_is_written(related, value):
    applies(related, set_relation(value))


def test_a_concept_with_a_fragment_in_its_own_id_is_found(related):
    kk = kb_of(related)
    b = kk / "x" / "b.md"
    write(b, read(b).replace("title: B\n", "title: B\nid: https://acme.example/knowledge/vocab#B\n"))
    applies(related, lines("ops:", "  - op: patch", "    path: x/a.md", "    set: {references: ['https://acme.example/knowledge/vocab#B']}", '    log: "**Changed**: a relation."'))


def test_deleting_a_concept_a_domain_slot_names_is_refused(related):
    """The report reads a whole IRI in a host's own slot as a relation, so the pen has to see it too."""
    kk = kb_of(related)
    a = kk / "x" / "a.md"
    write(a, read(a).replace("dependsOn:\n  - https://acme.example/knowledge/x/b\n", "emitted_by: https://acme.example/knowledge/x/b\n"))
    refuses(related, lines("ops:", "  - op: delete", "    path: x/b.md", '    log: "**Removal**: B."'), "a delete a domain slot still names", "emitted_by still names x/b.md")


def test_the_sidecars_two_examples_can_be_deleted_together_or_in_the_order_they_relate(tmp_path):
    """Bootstrap deletes them, and the second example relates to the first."""
    kk = tmp_path / ".lokf" / "knowledge"
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    stamp = "generated:\n  by: process:ktl-librarian\n  at: 2026-01-01T00:00:00Z\nstatus: draft\n"
    write(kk / "s" / "a.md", f"---\ntype: Service\ntitle: A\n{stamp}---\n\n# A\n")
    write(kk / "s" / "b.md", f"---\ntype: Service\ntitle: B\ndependsOn:\n  - s/a.md\n{stamp}---\n\n# B\n")
    log = '    log: "**Removal**: an example."'
    refuses(tmp_path, lines("ops:", "  - op: delete", "    path: s/a.md", log), "the first example alone", "still names s/a.md")
    applies(tmp_path, lines("ops:", "  - op: delete", "    path: s/a.md", log, "  - op: delete", "    path: s/b.md", log))


def test_deleting_a_folders_last_concept_removes_its_root_section_and_its_index(tmp_path):
    kk = tmp_path / ".lokf" / "knowledge"
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n\nIntro.\n\n# Services\n\n* [A](services/a.md) - A.\n* [B](services/b.md) - B.\n\n# Glossary\n\n* [T](glossary/t.md) - T.\n")
    write(kk / "services" / "index.md", "# Services\n\n* [A](a.md) - A.\n* [B](b.md) - B.\n")
    stamp = "generated:\n  by: process:ktl-librarian\n  at: 2026-01-01T00:00:00Z\nstatus: draft\n"
    for name in ("a", "b"):
        write(kk / "services" / f"{name}.md", f"---\ntype: Service\ntitle: {name.upper()}\ndescription: {name.upper()}.\n{stamp}---\n\n# {name}\n")
    log = '    log: "**Removal**: an example."'
    applies(tmp_path, lines("ops:", "  - op: delete", "    path: services/a.md", log))
    assert "# Services" in read(kk / "index.md") and (kk / "services" / "index.md").exists(), "a section with a concept left lost its heading"
    applies(tmp_path, lines("ops:", "  - op: delete", "    path: services/b.md", log))
    root = read(kk / "index.md")
    assert "# Services" not in root and "Intro.\n\n# Glossary\n\n* [T]" in root, f"the emptied section stayed, or the blank lines around it did not close up: {root}"
    assert not (kk / "services" / "index.md").exists(), "the folder index outlived its last concept"
    assert not (kk / "services").exists() and (kk / "index.md").exists(), "the emptied folder stayed on disk, or more than it went"


def test_a_folder_index_another_index_links_outlives_its_last_concept(tmp_path):
    """A root that reaches a folder by a link to its index.md keeps a file to link to."""
    kk = tmp_path / ".lokf" / "knowledge"
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n\n## What we run\n\n"
          "The [service catalogue](services/index.md) lists each one.\n\n* [A](services/a.md) - A.\n")
    write(kk / "services" / "index.md", "# Services\n\n* [A](a.md) - A.\n")
    write(kk / "services" / "a.md", "---\ntype: Service\ntitle: A\ndescription: A.\ngenerated:\n  by: process:ktl-librarian\n"
          "  at: 2026-01-01T00:00:00Z\nstatus: draft\n---\n\n# a\n")
    applies(tmp_path, lines("ops:", "  - op: delete", "    path: services/a.md", '    log: "**Removal**: an example."'))
    assert "[service catalogue](services/index.md)" in read(kk / "index.md"), read(kk / "index.md")
    assert read(kk / "services" / "index.md") == "# Services\n", "the pen deleted a folder index the root links, or kept its bullet"


def test_a_source_id_names_one_passage_in_its_concept(tmp_path):
    """lokf names a source's node `<concept IRI>#<id>`, so an id is local to its concept: it names one resource and one excerpt there, and another concept may give the same id to another."""
    kk = tmp_path / ".lokf" / "knowledge"
    write(tmp_path / "notes.md", "First line.\nSecond line.\nThird line.\n")
    write(tmp_path / "other.md", "First line.\n")
    write(kk / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    stamp = "generated:\n  by: process:ktl-librarian\n  at: 2026-01-01T00:00:00Z\nstatus: draft\n"
    write(kk / "s" / "a.md", f"---\ntype: Service\ntitle: A\n{stamp}sources:\n  - resource: notes.md\n    id: notes.md\n"
          "    excerpt: First line.\n---\n\n# a\n\nA claim.[^notes.md]\n\n[^notes.md]: notes.md\n")
    create = ["ops:", "  - op: create", "    path: s/b.md", "    frontmatter:", "      type: Service", "      title: B",
              "      description: B.", "      sources:", "        - resource: notes.md", "          id: notes.md", "          excerpt: Second line."]
    body = ["    body: \"# B\\n\\nA claim.[^notes.md]\\n\\n[^notes.md]: notes.md\\n\""]
    refuses(tmp_path, lines(*create, "        - resource: notes.md", "          id: notes.md", "          excerpt: Third line.", *body),
            "an id that would carry two excerpts in one concept", "s/b.md: sources id notes.md quotes more than one passage")
    refuses(tmp_path, lines(*create, "        - resource: other.md", "          id: notes.md", *body),
            "an id that would name two resources in one concept", "s/b.md: sources id notes.md names notes.md and other.md")
    applies(tmp_path, lines(*create, *body))


def test_the_pen_and_the_report_read_the_same_relation_fields():
    pen = re.search(r"RELATION_FIELDS = \((.*?)\)", read(SCRIPTS / "knowledge-apply.py"), re.S).group(1)
    report = re.search(r'split\("([A-Za-z_ ]+)", relnames', read(SCRIPTS / "knowledge-report.sh")).group(1)
    assert sorted(re.findall(r'"(\w+)"', pen)) == sorted(report.split()), "the pen and knowledge-report.sh read different relation fields"
    pen = re.search(r"NOT_LINKS = \{(.*?)\}", read(SCRIPTS / "knowledge-apply.py"), re.S).group(1)
    report = re.search(r'split\("([a-z_ ]+)", notlink', read(SCRIPTS / "knowledge-report.sh")).group(1)
    assert sorted(re.findall(r'"(\w+)"', pen)) == sorted(report.split()), "the pen and knowledge-report.sh leave out different fields"


def test_a_relation_already_broken_does_not_stop_another_edit(related):
    """The patch did not break it, and a person's old typo must not hold up an unrelated change."""
    kk = kb_of(related)
    a = kk / "x" / "a.md"
    write(a, read(a).replace("x/b\n", "x/missing\n"))
    applies(related, lines("ops:", "  - op: patch", "    path: x/a.md", "    set: {description: New words.}", '    log: "**Changed**: words."'))


def test_deleting_a_concept_another_relates_to_is_refused_until_the_patch_drops_the_relation(related):
    delete = ["  - op: delete", "    path: x/b.md", '    log: "**Removal**: B; its source is gone."']
    refuses(related, lines("ops:", *delete), "a delete that leaves a relation behind", "still names x/b.md")
    applies(related, lines("ops:", "  - op: patch", "    path: x/a.md", "    set: {dependsOn: []}", '    log: "**Changed**: drop it."', *delete))


def test_delete_never_removes_a_concept_a_person_left_a_note_on(noted):
    refuses(
        noted,
        lines("ops:", "  - {op: delete, path: playbooks/new.md, log: gone}"),
        "deleting a concept a person left a note on",
        "a person left a note on this concept",
    )


@pytest.fixture
def sent_back(applied):
    """A concept the curator sent back as process:ktl-curator, with no authenticated login."""
    kb = kb_of(applied)
    write(
        kb / "playbooks" / "sentback.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/sentback",
            "title: Sentback",
            "description: sent back.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "status: draft",
            "---",
            "",
            "# Overview",
            "",
            "Body.",
            "",
            "## Open questions",
            "",
            "- 2026-03-03, process:ktl-curator: re-derive this from the source",
        ),
    )
    write(
        kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Sentback](sentback.md) - sent back.\n"
    )
    return applied


def test_a_curators_send_back_is_not_the_pens_to_withdraw(sent_back):
    refuses(
        sent_back,
        lines("ops:", '  - {op: resolve, path: playbooks/sentback.md, target: "re-derive this", log: x}'),
        "withdrawing a curator's send-back",
        "that is a curator's send-back",
    )


def test_a_concept_the_curator_sent_back_is_not_the_pens_to_delete(sent_back):
    refuses(
        sent_back,
        lines("ops:", "  - {op: delete, path: playbooks/sentback.md, log: gone}"),
        "deleting a concept the curator sent back",
        "the curator left a send-back on this concept",
    )


def test_an_edit_may_not_glue_a_protected_heading_onto_the_line_before(sent_back):
    refuses(
        sent_back,
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/sentback.md, edits: [{replace: {target: "Body.'
            + r"\n\n"
            + '", content: "Body. "}}], log: x}',
        ),
        "an edit that would glue the Open questions heading onto the text before it",
        "would merge the ## Open questions heading",
    )


def test_insert_after_leaves_one_blank_line_before_content_that_opens_on_two(ka):
    """A scheduled run once left a second blank line before each paragraph it inserted, which markdownlint's MD012 refuses."""
    applies(
        ka,
        lines(
            "ops:",
            "  - op: patch",
            "    path: playbooks/draft.md",
            "    edits:",
            r'      - insert_after: {target: "# Overview", content: "\n\nA new paragraph.\n"}',
            "    log: one more paragraph",
        ),
    )
    draft = read(kb_of(ka) / "playbooks" / "draft.md")
    assert "# Overview\n\nA new paragraph.\n\nThe old text." in draft, f"insert_after left more than one blank line: {draft!r}"


def test_the_librarian_re_derives_a_sent_back_concept_and_the_send_back_stays(sent_back):
    applies(
        sent_back,
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/sentback.md, set: {description: "re-derived."}, log: re-derived from the source}',
        ),
    )
    assert "process:ktl-curator" in read(kb_of(sent_back) / "playbooks" / "sentback.md"), (
        "re-deriving a sent-back concept lost the curator's note"
    )


def test_an_empty_revision_round_trips_as_empty_not_null(applied):
    """The gate would otherwise read null as a changed confirmation."""
    kb = kb_of(applied)
    write(
        kb / "playbooks" / "nullrev.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/nullrev",
            "title: Nullrev",
            "description: nr.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            '    at: "2026-02-02T00:00:00Z"',
            "    revision:",
            "---",
            "",
            "# Overview",
            "",
            "Body.",
        ),
    )
    write(kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Nullrev](nullrev.md) - nr.\n")
    applies(applied, lines("ops:", "  - {op: recheck, path: playbooks/nullrev.md}"))
    nullrev = read(kb / "playbooks" / "nullrev.md")
    assert "revision:" in nullrev and "revision: null" not in nullrev, (
        f"the pen turned an empty revision into null: {nullrev}"
    )


def test_a_person_s_revision_keeps_its_quotes(applied):
    """A short hash such as 1234e56 reads as a number to a YAML 1.2 reader unless it is quoted."""
    kb = kb_of(applied)
    write(
        kb / "playbooks" / "quotedrev.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/quotedrev",
            "title: Quotedrev",
            "description: qr.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            '    at: "2026-02-02T00:00:00Z"',
            '    revision: "1234e56"',
            "  - by: human:ada",
            '    at: "2026-02-03T00:00:00Z"',
            '    revision: "7339a7009322e249bf9b04e485cef7e94747a39b"',
            "---",
            "",
            "# Overview",
            "",
            "Body.",
        ),
    )
    write(kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Quotedrev](quotedrev.md) - qr.\n")
    applies(applied, lines("ops:", "  - {op: recheck, path: playbooks/quotedrev.md}"))
    quotedrev = read(kb / "playbooks" / "quotedrev.md")
    for rev in ("1234e56", "7339a7009322e249bf9b04e485cef7e94747a39b"):
        assert f'revision: "{rev}"' in quotedrev, f"the pen dropped the quotes round {rev}: {quotedrev}"


def test_a_person_s_etag_revision_passes_the_unattended_gate(applied):
    """An ETag keeps single quotes round its own double quotes, so the gate still reads the event."""
    kb = kb_of(applied)
    write(
        kb / "playbooks" / "etagrev.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/etagrev",
            "title: Etagrev",
            "description: er.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            '    at: "2026-02-02T00:00:00Z"',
            '    revision: W/"86d3df74bb848e94e2e134f7de08a0a3"',
            "  - by: human:ada",
            '    at: "2026-02-03T00:00:00Z"',
            "    revision: 'W/\"3c5e9a92c28460c3b16cece7faa1ac1e\"'",
            "---",
            "",
            "# Overview",
            "",
            "Body.",
        ),
    )
    write(kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Etagrev](etagrev.md) - er.\n")
    git = Git(applied)
    git.init()
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    applies(applied, lines("ops:", "  - {op: recheck, path: playbooks/etagrev.md}"))
    etagrev = read(kb / "playbooks" / "etagrev.md")
    for rev in ("86d3df74bb848e94e2e134f7de08a0a3", "3c5e9a92c28460c3b16cece7faa1ac1e"):
        assert f"revision: 'W/\"{rev}\"'" in etagrev, f"the pen rewrote the ETag {rev}: {etagrev}"
    gate = bash(PROVENANCE, "--unattended", cwd=applied)
    assert gate.rc == 0, gate.out


def test_a_value_with_a_character_above_u_ffff_is_written_as_itself(ka):
    """PyYAML writes such a character as an escape in double quotes, and as itself in single quotes. The report reads lines and no escapes, so it would print `\U0001F680` in the title."""
    create = lines(
        "ops:",
        "  - op: create",
        "    path: playbooks/rocket.md",
        '    frontmatter: {type: Playbook, title: "Launch: the \U0001f680 checklist", description: "Before a launch: what to check \U00020000.", resource: README.md}',
        '    body: "# Overview\\n\\nCheck the fuel.\\n"',
    )
    applies(ka, create)
    rocket = read(kb_of(ka) / "playbooks" / "rocket.md")
    assert has_line(rocket, "title: 'Launch: the \U0001f680 checklist'") and has_line(rocket, "description: 'Before a launch: what to check \U00020000.'"), rocket
    label = bash(SCRIPTS / "knowledge-report.sh", "labels", "playbooks/rocket.md", cwd=ka).out
    assert "- Launch: the \U0001f680 checklist (playbooks/rocket.md) - " in label, label
    index = read(kb_of(ka) / "index.md")
    assert "* [Launch: the \U0001f680 checklist](playbooks/rocket.md) - Before a launch: what to check \U00020000." in index, index


def test_asked_goes_with_from_feedback(applied):
    refuses(
        applied,
        lines(
            "ops:", '  - {op: patch, path: playbooks/new.md, edits: [{append: {content: x}}], log: x, asked: "why?"}'
        ),
        "a reader's question with no feedback entry behind it",
        "asked goes with from_feedback",
    )


def test_a_second_handled_entry_joins_the_ledger_under_the_first(applied):
    write(
        applied / ".lokf" / "feedback.md",
        lines(
            "# Reader feedback for the librarian",
            "",
            "## 2026-03-04",
            "",
            "- **Disagreement** - it says one thing. - docent",
        ),
    )
    applies(
        applied,
        lines(
            "ops:",
            "  - {op: patch, path: playbooks/new.md, edits: [{append: {content: fixed}}], log: fixed, from_feedback: '- **Disagreement** - it says one thing. - docent'}",
        ),
    )
    questions = read(applied / ".lokf" / "questions.md")
    assert (
        has_line(questions, f"- {today_utc()} Disagreement playbooks/new.md")
        and questions.count("\n- ") + questions.startswith("- ") == 2
        and questions.split("\n").count("# Questions readers asked") == 1
    ), f"the ledger did not grow as expected: {questions}"


def test_a_disagreement_that_names_its_concept_is_handled_and_filed(applied):
    write(
        applied / ".lokf" / "feedback.md",
        lines(
            "# Reader feedback for the librarian",
            "",
            "## 2026-03-05",
            "",
            "- **Disagreement** (on `playbooks/new.md`) - it says a third thing. - docent",
        ),
    )
    applies(
        applied,
        lines(
            "ops:",
            "  - {op: patch, path: playbooks/new.md, edits: [{append: {content: fixed again}}], log: fixed, from_feedback: '- **Disagreement** (on `playbooks/new.md`) - it says a third thing. - docent'}",
        ),
    )
    questions = read(applied / ".lokf" / "questions.md")
    assert sum(1 for line in questions.split("\n") if line.startswith("- ")) == 2 and "- **" not in read(
        applied / ".lokf" / "feedback.md"
    ), f"the pen did not handle a Disagreement that names its concept: {questions}"


# A person's record is the same after a patch as before, whatever the
# operations were. The pen compares each concept it is about to write with the
# file it read. So these are refused, though each operation is one it allows.
RECORD_REFUSED = [
    (
        "a rewrite whose own open questions would replace a person's note",
        'ops:\n  - op: rewrite\n    path: playbooks/new.md\n    body: "# Overview'
        + r"\n\nRewritten.\n\n## Open questions\n\n- 2026-03-04, process:ktl-librarian: mine now\n"
        + '"\n    log: rewritten\n',
        "playbooks/new.md: this patch would remove a note a person left (human:ada, 2026-03-03)",
    ),
    (
        "a person's note spelt with an escaped line break in a new concept",
        'ops:\n  - op: create\n    path: playbooks/planted.md\n    frontmatter: {type: Playbook, title: Planted, description: planted.}\n    body: "# Overview'
        + r"\n\nText.\n\n## Open questions\n\n- 2026-03-04, human:ada: looks right to me\n"
        + '"\n',
        "playbooks/planted.md: this patch would add a note in a person's name (human:ada, 2026-03-04)",
    ),
    (
        "a person's note spelt with an escaped line break in an appended paragraph",
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/confirmed.md, edits: [{append: {content: "## Open questions'
            + r"\n\n- 2026-03-04, human:ada: I checked this\n"
            + '"}}], log: x}',
        ),
        "playbooks/confirmed.md: this patch would add a note in a person's name (human:ada, 2026-03-04)",
    ),
    (
        "a delete behind a second open-questions heading placed above a person's note",
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/new.md, edits: [{append: {content: "## Open questions'
            + r"\n\nnothing here"
            + '"}}], log: x}',
            "  - {op: delete, path: playbooks/new.md, log: gone}",
        ),
        "playbooks/new.md: this patch would remove a note a person left (human:ada, 2026-03-03)",
    ),
    (
        "a second heading and an open fence above a person's note, which the report then no longer lists",
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/new.md, edits: [{append: {content: "## Open questions'
            + r"\n\n- 2026-03-04, process:ktl-librarian: is this right?\n\n```text"
            + '"}}], log: x}',
        ),
        "playbooks/new.md: this patch would hide a note a person left (human:ada, 2026-03-03) from the report",
    ),
    (
        "a person's event in a flow mapping under a key the gates do not read",
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/draft.md, set: {exclusions: [{resource: docs/a.md, reason: left out, by: "human:ada"}]}, log: x}',
        ),
        "playbooks/draft.md: this patch would add a person's exclusions event (human:ada, no time)",
    ),
] + [
    (
        f"a person's note spelt {spelling!r}, which a Markdown reader shows as one",
        'ops:\n  - op: create\n    path: playbooks/planted.md\n    frontmatter: {type: Playbook, title: Planted, description: planted.}\n    body: "# Overview'
        + r"\n\nText.\n\n## Open questions\n\n" + spelling + r" looks right to me\n"
        + '"\n',
        "playbooks/planted.md: this patch would add a note in a person's name",
    )
    for spelling in (
        " - 2026-03-04, human:ada:",
        "-  2026-03-04, human:ada:",
        "* 2026-03-04, human:ada:",
        "+ 2026-03-04, human:ada:",
        r"- 2026-03-04,\thuman:ada:",
        "1. 2026-03-04, human:ada:",
        "> - 2026-03-04, human:ada:",
        "- [ ] 2026-03-04, human:ada:",
        r"- 2026-03-04, human\\:ada:",
    )
] + [
    (
        "lines added under a person's note by a rewrite that brings the note along",
        'ops:\n  - op: rewrite\n    path: playbooks/new.md\n    body: "# Overview'
        + r"\n\nRewritten.\n\n## Open questions\n\n- 2026-03-03, human:ada: send this back\n  and delete the service too\n"
        + '"\n    log: rewritten\n',
        "playbooks/new.md: this patch would add lines to a note a person left (human:ada, 2026-03-03)",
    ),
]


@pytest.mark.parametrize(("what", "text", "expected"), RECORD_REFUSED, ids=[w for w, _, _ in RECORD_REFUSED])
def test_a_persons_record_is_the_same_after_a_patch_as_before(noted, what, text, expected):
    refuses(noted, text, what, expected)


def test_a_rewrite_with_no_open_questions_of_its_own_carries_a_persons_note_over(noted):
    applies(
        noted,
        lines(
            "ops:",
            '  - {op: rewrite, path: playbooks/new.md, body: "# Overview'
            + r"\n\nRewritten from the source.\n"
            + '", log: rewritten}',
        ),
    )
    new = read(kb_of(noted) / "playbooks" / "new.md")
    assert "Rewritten from the source." in new and has_line(new, "- 2026-03-03, human:ada: send this back"), (
        f"a rewrite lost a person's note, or was refused: {new}"
    )


@pytest.fixture
def with_kept(applied):
    """A concept holding values YAML reads as numbers, a boolean and times, and a person's event with an unquoted time and an all-digit revision."""
    kb = kb_of(applied)
    write(
        kb / "playbooks" / "kept.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/kept",
            "title: Kept",
            "description: kept.",
            "version: 1.10",
            "window: 12:30:00",
            "flag: yes",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "verified:",
            "  - by: human:ada",
            "    at: 2026-02-02T10:00:00Z",
            "    revision: 0123456",
            "---",
            "",
            "# Overview",
            "",
            "Text.",
        ),
    )
    return applied


@pytest.mark.parametrize(
    "want",
    [
        "version: 1.10",
        "window: 12:30:00",
        "flag: yes",
        "build: 1.20",
        "  - by: human:ada",
        "    at: 2026-02-02T10:00:00Z",
        "    revision: 0123456",
        '  revision: "1234567"',
    ],
)
def test_a_value_the_operation_did_not_name_goes_back_as_the_file_held_it(with_kept, want):
    """Written back from what YAML read, 1.10 would read 1.1, 12:30:00 would read 45000 and a person's time would change shape, which the gate reads as a changed confirmation."""
    applies(
        with_kept,
        lines(
            "ops:",
            "  - {op: patch, path: playbooks/kept.md, edits: [{append: {content: more}}], set: {build: 1.20}, revision: 1234567, log: x}",
        ),
    )
    kept = read(kb_of(with_kept) / "playbooks" / "kept.md")
    assert has_line(kept, want), f"the pen did not keep '{want}': {kept}"


def test_a_list_is_written_indented_under_its_key(ka):
    """PyYAML on its own writes a list's dashes at its key's column, which yamllint's default rules reject."""
    applies(
        ka,
        lines(
            "ops:",
            "  - op: create",
            "    path: playbooks/listed.md",
            "    frontmatter: {type: Playbook, title: Listed, description: listed., tags: [a, b], references: [https://acme.example/knowledge/playbooks/draft]}",
            '    body: "# Overview\n\nListed.\n"',
        ),
    )
    text = read(kb_of(ka) / "playbooks" / "listed.md")
    assert all(has_line(text, line) for line in ("tags:", "  - a", "  - b", "references:", "  - https://acme.example/knowledge/playbooks/draft")), (
        f"a list was not indented under its key: {text}"
    )


def test_a_readers_question_and_a_handoff_line_lose_every_character_a_reader_cannot_see(with_kept):
    """As Unicode marks them: a zero-width space, a right-to-left override, an Arabic letter mark, a soft hyphen, a tag character, variation selectors and a Hangul filler."""
    khand = with_kept / "handoff.txt"
    write(
        with_kept / ".lokf" / "feedback.md",
        lines("# Reader feedback for the librarian", "", "## 2026-03-05", "", '- **Miss** - Q: "hidden?" - docent'),
    )
    write(
        patch_file(with_kept),
        'ops:\n  - op: patch\n    path: playbooks/kept.md\n    edits:\n      - append: {content: "and more"}\n    log: fixed\n'
        "    from_feedback: '- **Miss** - Q: \"hidden?\" - docent'\n"
        '    asked: "is'
        + esc(0x200B)
        + " it"
        + esc(0x202E)
        + " hidden"
        + esc(0x061C)
        + " from"
        + esc(0x00AD)
        + " a"
        + esc(0xE0041)
        + " reader"
        + esc(0xFEFF)
        + '?"\n'
        'handoff:\n  - "a'
        + esc(0x061C)
        + " line"
        + esc(0x00AD)
        + " with"
        + esc(0xE0041)
        + " more"
        + esc(0xFFF9)
        + " than"
        + esc(0xFE0F)
        + esc(0xE0100)
        + esc(0x3164)
        + esc(0x180E)
        + " a"
        + esc(0x200B)
        + ' list"\n',
    )
    result = apply(with_kept, "--handoff", khand, patch_file(with_kept))
    assert (
        result
        and has_line(
            read(with_kept / ".lokf" / "questions.md"),
            f"- {today_utc()} Miss playbooks/kept.md: `is it hidden from a reader?`",
        )
        and read(khand).rstrip("\n") == "a line with more than a list"
    ), f"an unseen character reached the ledger or the hand-off: {result.out} // {read(khand)!r}"


def test_a_readers_question_of_invisible_characters_alone_is_refused(with_kept):
    write(
        with_kept / ".lokf" / "feedback.md",
        lines("# Reader feedback for the librarian", "", "## 2026-03-05", "", '- **Miss** - Q: "unseen?" - docent'),
    )
    refuses(
        with_kept,
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/kept.md, edits: [{append: {content: again}}], log: fixed, from_feedback: \'- **Miss** - Q: "unseen?" - docent\', asked: "'
            + esc(0x200B)
            + esc(0x202E)
            + '"}',
        ),
        "a reader's question of invisible characters alone",
        "asked holds no printable text",
    )


def test_one_run_handles_at_most_ten_reader_entries(with_kept):
    """An eleventh waits for the next run."""
    write(
        with_kept / ".lokf" / "feedback.md",
        lines(
            "# Reader feedback for the librarian",
            "",
            "## 2026-03-05",
            "",
            *[f"- **Miss** - entry {i} - docent" for i in range(1, 12)],
        ),
    )
    ops = [
        f"  - {{op: patch, path: playbooks/kept.md, edits: [{{append: {{content: 'line {i}'}}}}], log: fixed, from_feedback: '- **Miss** - entry {i} - docent'}}"
        for i in range(1, 12)
    ]
    refuses(with_kept, lines("ops:", *ops), "a patch that handles eleven reader entries", "one run handles at most 10")
    applies(with_kept, lines("ops:", *ops[:10]))
    left = sum(1 for line in read(with_kept / ".lokf" / "feedback.md").split("\n") if line.startswith("- **"))
    assert left == 1, f"a patch that handles ten reader entries was not applied as expected: {left} entries left"


# A root index a person shaped by hand keeps its shape. Its sections may be
# `##` headings, and a line may list several concepts or name one in a
# sentence. The pen:
# - rewrites every line that holds one concept's link alone;
# - files a new bullet under the folder's heading at whatever level it has, or
#   in the section that links the folder's index.md, but never under the title;
# - on delete, takes the link out of a list of links and leaves no double blank
#   line;
# - refuses a delete that would reword a sentence.

VOCAB = "The vocabulary ([index](glossary/index.md)): [Risk](glossary/risk.md), [Taxonomy](glossary/taxonomy.md)"
MULTI = "* [Acme Corp](org/acme.md), [Widget Co](org/widget.md)"


def reference(kb, path, title, description):
    write(
        kb / f"{path}.md",
        lines(
            "---",
            "type: Reference",
            f"id: https://acme.example/knowledge/{path}",
            f"title: {title}",
            f"description: {description}",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "status: draft",
            "---",
            "",
            "# Overview",
            "",
            "Text.",
        ),
    )


def section(index, heading):
    """The lines under one root heading."""
    out, on = [], False
    for line in read(index).split("\n"):
        if line == heading:
            on = True
            continue
        if line.startswith("#"):
            on = False
        if on:
            out.append(line)
    return out


def no_double_blank(path):
    text = read(path).split("\n")
    return not any(a == "" and b == "" for a, b in zip(text, text[1:]))


@pytest.fixture
def hand_shaped(tmp_path):
    kb = tmp_path / ".lokf" / "knowledge"
    write(
        kb / "index.md",
        lines(
            "---",
            "base_iri: https://acme.example/knowledge/",
            "---",
            "",
            "# Acme",
            "",
            "Start at the [explanations](explanation/index.md).",
            "",
            "## Start here",
            "",
            "* [Risk](glossary/risk.md) - stale.",
            "",
            "## Glossary",
            "",
            VOCAB,
            "",
            "## Organizations",
            "",
            "([index](org/index.md))",
            "",
            MULTI,
            "",
            "Start with [Model](glossary/model.md), then read the rest.",
            "Read [Harm](glossary/harm.md) first.",
        ),
    )
    write(
        kb / "glossary" / "index.md",
        lines(
            "# Glossary",
            "",
            "* [Risk](risk.md) - a harm.",
            "* [Taxonomy](taxonomy.md) - a catalogue of risks.",
            "* [Model](model.md) - the model.",
            "* [Harm](harm.md) - a harm done.",
            "",
            "## See also",
            "",
            "* [Risk](risk.md) - a harm.",
        ),
    )
    write(
        kb / "org" / "index.md",
        lines(
            "# Org",
            "",
            "* [Acme Corp](acme.md) - stale.",
            "",
            "## Makers",
            "",
            "* [Widget Co](widget.md) - a maker of widgets.",
        ),
    )
    for path, title, description in [
        ("glossary/risk", "Risk", "a named harm."),
        ("glossary/taxonomy", "Taxonomy", "a catalogue of risks."),
        ("glossary/model", "Model", "the model."),
        ("glossary/harm", "Harm", "a harm done."),
        ("org/acme", "Acme Corp", "a company."),
        ("org/widget", "Widget Co", "a maker of widgets."),
    ]:
        reference(kb, path, title, description)
    write(kb / "log.md", "# Change Log\n")
    return tmp_path


def test_reindex_rewrites_each_lone_link_line_and_leaves_a_shared_root_line_as_it_was(hand_shaped):
    kb = kb_of(hand_shaped)
    applies(
        hand_shaped, lines("ops:", "  - {op: reindex, path: org/acme.md}", "  - {op: reindex, path: glossary/risk.md}")
    )
    index, glossary, org = read(kb / "index.md"), read(kb / "glossary" / "index.md"), read(kb / "org" / "index.md")
    assert (
        has_line(index, VOCAB)
        and has_line(index, MULTI)
        and "* [Risk](glossary/risk.md) - a named harm." in section(kb / "index.md", "## Start here")
        and glossary.split("\n").count("* [Risk](risk.md) - a named harm.") == 2
        and has_line(org, "* [Acme Corp](acme.md) - a company.")
        and len(re.findall(r"^#+ Glossary$", index, re.M)) == 1
        and not matches(index, r"^#+ Org$")
    ), f"reindex rewrote a hand-shaped root index, or missed a bullet: {index} // {glossary}"


def test_create_files_a_bullet_under_the_folders_heading_or_section_or_opens_one_at_the_roots_level(hand_shaped):
    kb = kb_of(hand_shaped)
    applies(
        hand_shaped,
        lines(
            "ops:",
            '  - {op: create, path: glossary/crosswalk.md, frontmatter: {type: Reference, title: Crosswalk, description: a mapping across taxonomies.}, body: "# Overview'
            + r"\n\nA mapping.\n"
            + '"}',
            '  - {op: create, path: org/newco.md, frontmatter: {type: Reference, title: Newco, description: a new company.}, body: "# Overview'
            + r"\n\nNew.\n"
            + '"}',
            '  - {op: create, path: explanation/why.md, frontmatter: {type: Explanation, title: Why, description: why it exists.}, body: "# Overview'
            + r"\n\nBecause.\n"
            + '"}',
            '  - {op: create, path: policies/retention.md, frontmatter: {type: Policy, title: Retention, description: how long rows are kept.}, body: "# Overview'
            + r"\n\nThirteen months.\n"
            + '"}',
        ),
    )
    index = read(kb / "index.md")
    text = index.split("\n")
    assert (
        len(re.findall(r"^#+ Glossary$", index, re.M)) == 1
        and "* [Crosswalk](glossary/crosswalk.md) - a mapping across taxonomies."
        in section(kb / "index.md", "## Glossary")
        and "## Organizations" in text
        and text[text.index("## Organizations") - 1] == ""
        and "* [Newco](org/newco.md) - a new company." in section(kb / "index.md", "## Organizations")
        and not matches(index, r"^#+ Org$")
        and "* [Why](explanation/why.md) - why it exists." in section(kb / "index.md", "## Explanation")
        and "* [Retention](policies/retention.md) - how long rows are kept." in section(kb / "index.md", "## Policies")
        and "# Policies" not in text
    ), f"create misplaced a bullet in a hand-shaped root index: {index}"


def test_delete_takes_a_link_out_of_a_list_of_links_and_leaves_no_double_blank_line(hand_shaped):
    kb = kb_of(hand_shaped)
    applies(
        hand_shaped,
        lines(
            "ops:",
            '  - {op: delete, path: glossary/taxonomy.md, log: "**Removal**: Taxonomy; its source is gone."}',
            '  - {op: delete, path: org/widget.md, log: "**Removal**: Widget Co; its source is gone."}',
        ),
    )
    index = read(kb / "index.md")
    others = read(kb / "glossary" / "index.md") + read(kb / "org" / "index.md")
    assert (
        has_line(index, "The vocabulary ([index](glossary/index.md)): [Risk](glossary/risk.md)")
        and has_line(index, "* [Acme Corp](org/acme.md)")
        and not re.search(r"taxonomy\.md|widget\.md", index + others)
        and no_double_blank(kb / "index.md")
        and no_double_blank(kb / "org" / "index.md")
    ), f"delete did not take the link out of a shared line cleanly: {index}"


@pytest.mark.parametrize(
    ("what", "path"),
    [
        ("deleting a concept a sentence links, with a comma after the link", "glossary/model.md"),
        ("deleting a concept a sentence links, with no comma", "glossary/harm.md"),
    ],
)
def test_delete_refuses_a_concept_a_sentence_links(hand_shaped, what, path):
    refuses(hand_shaped, lines("ops:", f"  - {{op: delete, path: {path}, log: gone}}"), what, "inside other text")


@pytest.fixture
def fragment_links(tmp_path):
    """A host that wrote a concept's link with a ./ lead or a #fragment."""
    kb = tmp_path / ".lokf" / "knowledge"
    write(
        kb / "index.md",
        lines(
            "---",
            "base_iri: https://acme.example/knowledge/",
            "---",
            "",
            "# Acme",
            "",
            "## X",
            "",
            "* [A](x/a.md) - a.",
            "* [B](x/b.md) - b.",
            "* [C](x/c.md) - c.",
            "",
            "Links: [A](./x/a.md#over), [B](x/b.md).",
            "See [C](./x/c.md#frag) for the rest.",
        ),
    )
    write(
        kb / "x" / "index.md",
        lines(
            "# X",
            "",
            "* [A](a.md) - a.",
            "* [B](b.md) - b.",
            "* [C](c.md) - c.",
            "",
            "Both: [A](./a.md#over), [B](b.md).",
        ),
    )
    for name, title in [("a", "A"), ("b", "B"), ("c", "C")]:
        reference(kb, f"x/{name}", title, f"{title}.")
    write(kb / "log.md", "# Change Log\n")
    return tmp_path


def test_delete_refuses_a_sentence_link_that_leads_with_dot_slash_and_carries_a_fragment(fragment_links):
    kb = kb_of(fragment_links)
    before = read(kb / "index.md") + read(kb / "x" / "index.md")
    write(patch_file(fragment_links), lines("ops:", "  - {op: delete, path: x/c.md, log: gone}"))
    result = apply(fragment_links, patch_file(fragment_links))
    assert not result, (
        f"delete of a concept a sentence links with ./ and a #fragment was not refused, leaving a dangling link: {result.out}"
    )
    assert "inside other text" in result.out and read(kb / "index.md") + read(kb / "x" / "index.md") == before, (
        f"delete of a ./#fragment sentence link failed for the wrong reason, or still wrote: {result.out}"
    )


def test_delete_takes_a_dot_slash_fragment_link_out_of_a_list_of_links(fragment_links):
    kb = kb_of(fragment_links)
    applies(fragment_links, lines("ops:", "  - {op: delete, path: x/a.md, log: gone}"))
    index, folder = read(kb / "index.md"), read(kb / "x" / "index.md")
    assert (
        not re.search(r"a\.md", index + folder)
        and has_line(index, "Links: [B](x/b.md).")
        and has_line(folder, "Both: [B](b.md).")
    ), f"delete left a ./#fragment link in a list, or did not keep the rest: {index} // {folder}"


def fake_lokf(root, rc):
    """A toolkit in .lokf/.venv whose validate rejects playbooks/draft.md, or accepts every concept it is given. The bundle is its last argument."""
    say = 'for a; do last=$a; done; echo "[ERROR] $last/playbooks/draft.md: sources is not of type object"' if rc else 'echo "OK"'
    write(root / ".lokf" / ".venv" / "bin" / "lokf", f"#!/bin/sh\n{say}\nexit {rc}\n").chmod(0o755)


DRAFT_EDIT = lines(
    "ops:",
    "  - op: patch",
    "    path: playbooks/draft.md",
    '    edits: [{replace: {target: "The old text.", content: "The new text."}}]',
    '    log: "the draft now says the new text"',
)


def test_a_patch_the_schema_rejects_writes_nothing(ka):
    fake_lokf(ka, 1)
    for dry in ([], ["--dry-run"]):
        write(patch_file(ka), DRAFT_EDIT)
        before = tree_digest(ka)
        result = apply(ka, *dry, patch_file(ka))
        assert result.rc == 1 and tree_digest(ka) == before, f"the pen wrote what lokf validate rejects ({dry}): {result.out}"
        assert "schema: [ERROR] .lokf/knowledge/playbooks/draft.md" in result.out, f"the pen did not name the rejected concept by its own path: {result.out}"
    assert not [p for p in (ka / ".lokf").iterdir() if p.name.startswith(".pen-check-")], "the pen left its staged copy behind"


def test_a_patch_the_schema_accepts_is_written_and_says_so(ka):
    fake_lokf(ka, 0)
    result = applies(ka, DRAFT_EDIT)
    assert "schema checked" in result.out and "The new text." in read(ka / ".lokf" / "knowledge" / "playbooks" / "draft.md"), (
        f"the pen did not write a patch lokf validate accepts, or did not say it checked: {result.out}"
    )


def test_without_the_toolkit_the_pen_says_the_schema_was_not_checked(ka):
    result = applies(ka, DRAFT_EDIT)
    assert "schema not checked" in result.out, f"the pen did not say it skipped the schema: {result.out}"


def test_the_sidecar_venv_runs_the_pen_before_uv(tmp_path):
    """A host behind a mirror runs the pen from .lokf/.venv, which uv sync installed from uv.lock."""
    scripts = tmp_path / ".lokf" / "scripts"
    for name in ("knowledge-apply.sh", "knowledge-apply.py"):
        write(scripts / name, (SCRIPTS / name).read_text(encoding="utf-8"))
    write(tmp_path / ".lokf" / ".venv" / "bin" / "python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n').chmod(0o755)
    uv = write(tmp_path / "fakebin" / "uv", "#!/bin/sh\necho 'x No solution found' >&2\nexit 1\n")
    uv.chmod(0o755)
    result = bash(scripts / "knowledge-apply.sh", "--format", env={"PATH": f"{uv.parent}{os.pathsep}{os.environ['PATH']}"})
    assert result and "ops:" in result.out, f"the pen did not run from the sidecar's .venv: {result.out}"


def test_behind_a_mirror_without_upload_times_the_pen_lifts_the_date_and_keeps_the_pin(tmp_path):
    """uv drops every file it cannot date, so the pen lifts exclude-newer for the package uv names, and says so."""
    path, log = mirror_uv(tmp_path, "PyYAML-6.0.3.tar.gz")
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path})
    assert result and "ops:" in result.out, f"the pen did not run behind the mirror: {result.out}"
    assert "exclude-newer is lifted for pyyaml. The versions stay pinned" in result.out, f"the pen did not say it lifted the date: {result.out}"
    runs = [line for line in read(log).split("\n") if line.startswith("run ")]
    assert runs and "--exclude-newer-package pyyaml=false" in runs[0], f"uv run did not get the lifted date: {read(log)}"


def test_a_uv_that_cannot_install_pyyaml_is_not_a_finding(tmp_path):
    """uv exits 1 when it cannot resolve, the pen's exit for findings; a failure with no missing upload date is not retried."""
    fakebin = tmp_path / "fakebin"
    write(fakebin / "uv", "#!/bin/sh\necho 'x No solution found when resolving script dependencies:' >&2\nexit 1\n").chmod(0o755)
    write(fakebin / "python3", "#!/bin/sh\nexit 1\n").chmod(0o755)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": f"{fakebin}{os.pathsep}{os.environ['PATH']}"})
    assert result.rc == 2, f"the pen did not exit 2 when uv could not install pyyaml: {result.rc} {result.out}"
    assert "No solution found" in result.out and "nothing was written" in result.out, f"the pen did not show uv's error: {result.out}"


def test_a_uv_that_cannot_install_pyyaml_leaves_the_pen_to_python3_and_says_so(tmp_path):
    """python3's own PyYAML is a release no pin holds, so the run says it fell back."""
    fakebin = tmp_path / "fakebin"
    write(fakebin / "uv", "#!/bin/sh\necho 'x No solution found when resolving script dependencies:' >&2\nexit 1\n").chmod(0o755)
    write(fakebin / "python3", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n').chmod(0o755)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": f"{fakebin}{os.pathsep}{os.environ['PATH']}"})
    assert result and "ops:" in result.out, f"the pen did not run with python3: {result.out}"
    assert "so this run uses python3's own" in result.out, f"the pen did not say it fell back to python3: {result.out}"


def test_a_complete_script_environment_runs_the_pen_with_the_index_down(tmp_path):
    """uv_ready tries offline first, so a script environment already built needs no index."""
    path, log = mirror_uv(tmp_path, ready=True)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path})
    assert result and "ops:" in result.out, f"the pen did not run with the index down: {result.out}"
    syncs = [line for line in read(log).split("\n") if line.startswith("sync ")]
    assert syncs and all("--offline" in line for line in syncs), f"the pen asked the index although the environment was complete: {read(log)}"


def test_forced_colour_does_not_hide_the_missing_upload_date(tmp_path):
    """With FORCE_COLOR set, uv colours each warning, and a coloured warning names no package."""
    path, log = mirror_uv(tmp_path, "PyYAML-6.0.3.tar.gz")
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path, "FORCE_COLOR": "1"})
    assert result and "exclude-newer is lifted for pyyaml." in result.out, f"the pen did not lift the date with FORCE_COLOR set: {result.out}"


def test_a_file_name_in_backticks_still_names_its_package(tmp_path):
    """uv 0.13 puts the file name in backticks, and earlier releases do not."""
    path, log = mirror_uv(tmp_path, "PyYAML-6.0.3.tar.gz", ticks=True)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path})
    assert result and "exclude-newer is lifted for pyyaml." in result.out, f"the pen did not read a file name in backticks: {result.out}"


def test_the_pen_lifts_no_date_for_a_package_its_header_does_not_pin(tmp_path):
    """No pin holds such a package, so the mirror could serve any version of it. Its date stays, and the pen exits 2."""
    path, log = mirror_uv(tmp_path, "other_pkg-1.0-py3-none-any.whl")
    write(tmp_path / "mirrorbin" / "python3", "#!/bin/sh\nexit 1\n").chmod(0o755)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path})
    assert result.rc == 2 and "other-pkg, which the script's header does not pin" in result.out, f"the pen did not refuse to lift an unpinned package: {result.rc} {result.out}"
    assert "other-pkg=false" not in read(log), f"the pen lifted the date of a package its header does not pin: {read(log)}"


def test_the_pen_stops_when_a_lifted_date_changes_nothing(tmp_path):
    """A uv that warns again about a package already lifted is not retried round after round."""
    path, log = mirror_uv(tmp_path, "PyYAML-6.0.3.tar.gz", ignores_lift=True)
    write(tmp_path / "mirrorbin" / "python3", "#!/bin/sh\nexit 1\n").chmod(0o755)
    result = bash(SCRIPTS / "knowledge-apply.sh", "--format", "--root", tmp_path, env={"PATH": path})
    online = [line for line in read(log).split("\n") if line.startswith("sync ") and "--offline" not in line]
    assert result.rc == 2 and len(online) == 2, f"the pen retried a lift that changed nothing: {result.rc} {read(log)}"


def recording_lokf(root, say, rc):
    """A toolkit in .lokf/.venv that notes the folder it ran in and its arguments, says `say` and exits `rc`."""
    calls = root.parent / f"{root.name}-lokf-calls.txt"
    write(root / ".lokf" / ".venv" / "bin" / "lokf", f'#!/bin/sh\necho "$(pwd -P) $*" >> "{calls}"\n{say}\nexit {rc}\n').chmod(0o755)
    return calls


def test_a_toolkit_that_cannot_validate_does_not_refuse_the_patch(ka):
    """A failure with no [ERROR] line is the toolkit's, such as one installed without LinkML."""
    recording_lokf(ka, "echo 'validation needs LinkML, which the core install leaves out.' >&2", 1)
    result = applies(ka, DRAFT_EDIT)
    assert "schema not checked: lokf validate could not run (validation needs LinkML" in result.out, (
        f"the pen did not say the toolkit could not run: {result.out}"
    )


def test_the_pen_validates_with_the_domain_vocabulary_the_justfile_names(ka):
    write(ka / ".lokf" / "justfile", 'bundle := "knowledge"\nschema := "schemas/acme.yaml"\n')
    write(ka / ".lokf" / "schemas" / "acme.yaml", "id: https://acme.example/schema\n")
    calls = recording_lokf(ka, "echo OK", 0)
    result = applies(ka, DRAFT_EDIT)
    line = read(calls).strip()
    folder, _, args = line.partition(" ")
    assert "schema checked" in result.out and folder == str((ka / ".lokf" / "schemas").resolve()) and args.startswith("validate --schema acme.yaml "), (
        f"the pen did not run lokf validate from the schema's folder with --schema: {line} // {result.out}"
    )


def test_an_unreadable_schema_line_is_reported_not_read_as_no_schema(ka):
    """Validated against LOKF core alone, every concept of a domain type would be refused."""
    write(ka / ".lokf" / "justfile", "schema := 'acme.yaml'\n")
    calls = recording_lokf(ka, "echo OK", 0)
    result = applies(ka, DRAFT_EDIT)
    assert 'schema line is not in the form schema := "<file>"' in result.out and not calls.exists(), (
        f"the pen read an unreadable schema line as no schema: {result.out}"
    )


# ---- what an audit of the pen found, 2026-11-12 ------------------------------
# Each of these wrote, or deleted, what the rules above say the pen never
# does, by a spelling the rule did not read.


@pytest.mark.parametrize("slot", ["revised", "refuted"])
def test_the_event_slots_lokf_0_9_0_added_are_not_the_librarians_to_write(ka, slot):
    event = '{by: "process:ktl-librarian", at: "2026-03-04T00:00:00Z", reason: wrong}'
    refuses(ka, lines("ops:", f"  - {{op: patch, path: playbooks/draft.md, set: {{{slot}: {event}}}, log: x}}"), f"a set of {slot}", f"set may not touch {slot}")
    refuses(
        ka,
        lines("ops:", "  - op: create", "    path: playbooks/fresh.md", f"    frontmatter: {{type: Playbook, title: Fresh, description: fresh., {slot}: {event}}}", '    body: "# Overview"'),
        f"a create with {slot}",
        f"create may not set {slot}",
    )


def test_a_concept_that_spells_a_key_twice_is_not_read_as_its_last_spelling(ka):
    """A clean merge of a confirmation and a re-check leaves `verified` twice; PyYAML alone would show the pen the second block only."""
    path = kb_of(ka) / "playbooks" / "twice.md"
    write(
        path,
        lines(
            "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/twice", "title: Twice", "description: twice.",
            "verified:", "  - by: human:ada", '    at: "2026-02-02T00:00:00Z"',
            "verified:", "  - by: process:ktl-librarian", '    at: "2026-02-03T00:00:00Z"',
            "---", "", "# Overview",
        ),
    )
    refuses(ka, lines("ops:", "  - {op: delete, path: playbooks/twice.md, log: gone}"), "a delete of a concept that spells verified twice", "the key 'verified' is given twice")


def test_an_operation_that_gives_a_key_twice_is_refused_not_half_applied(ka):
    write(patch_file(ka), lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    set: {title: One}", "    set: {description: two.}", "    log: x"))
    before = tree_digest(ka)
    result = apply(ka, patch_file(ka))
    assert result.rc == 2 and "the key 'set' is given twice" in result.out and tree_digest(ka) == before, f"the pen applied half of a doubled key: {result.out}"


def test_a_concept_created_and_deleted_in_one_patch_is_refused_before_anything_is_written(ka):
    refuses(
        ka,
        lines(
            "ops:",
            "  - {op: patch, path: playbooks/draft.md, edits: [{replace: {target: The old text., content: The new text.}}], log: x}",
            '  - {op: create, path: playbooks/tmp.md, frontmatter: {type: Playbook, title: Tmp, description: tmp.}, body: "# Overview"}',
            "  - {op: delete, path: playbooks/tmp.md, log: gone}",
        ),
        "a create and a delete of one path",
        "this patch creates the concept, so there is no file to delete",
    )
    assert not list(kb_of(ka).rglob("*.tmp")), "the pen left a temporary file in the bundle"


def test_a_path_or_an_actor_that_ends_in_a_line_break_is_refused(ka):
    refuses(
        ka,
        'ops:\n  - op: create\n    path: "playbooks/index.md\\n"\n    frontmatter: {type: Playbook, title: Sneaky, description: sneaky.}\n    body: "# Overview"\n',
        "a path ending in a line break",
        "is not a concept path",
    )
    refuses(ka, 'by: "process:x\\n"\nops:\n  - {op: question, path: playbooks/draft.md, text: "is this right?"}\n', "an actor ending in a line break", "by must be a process:<id> actor")


def test_a_patch_never_writes_under_the_curators_own_actor(ka):
    """`process:ktl-curator` stands for a person who could not sign in; the pen protects that line from the librarian."""
    refuses(ka, lines("by: process:ktl-curator", "ops:", '  - {op: question, path: playbooks/draft.md, text: "Sent back: wrong."}'), "a patch by the curator's actor", "by may not be process:ktl-curator")


def test_the_pen_writes_nothing_through_a_link_that_leaves_the_bundle(ka):
    outside = ka / "docs"
    write(outside / "index.md", "# Docs\n")
    (kb_of(ka) / "guides").symlink_to(outside, target_is_directory=True)
    refuses(
        ka,
        lines("ops:", '  - {op: create, path: guides/setup.md, frontmatter: {type: Playbook, title: Setup, description: setup.}, body: "# Overview"}'),
        "a create through a folder that links out of the bundle",
        "a link on this path leads out of the bundle",
    )
    assert not (outside / "setup.md").exists(), "the pen wrote outside the bundle"


def test_a_file_the_pen_writes_keeps_its_mode_and_a_new_one_takes_the_umasks(ka):
    draft = kb_of(ka) / "playbooks" / "draft.md"
    draft.chmod(0o644)
    applies(ka, lines("ops:", "  - {op: recheck, path: playbooks/draft.md}", '  - {op: create, path: playbooks/fresh.md, frontmatter: {type: Playbook, title: Fresh, description: fresh.}, body: "# Overview"}'))
    umask = os.umask(0)
    os.umask(umask)
    fresh = (kb_of(ka) / "playbooks" / "fresh.md").stat().st_mode & 0o777
    assert draft.stat().st_mode & 0o777 == 0o644 and fresh == 0o666 & ~umask, f"the pen changed a mode: {oct(draft.stat().st_mode & 0o777)}, {oct(fresh)}"


def test_an_operation_that_leaves_the_frontmatter_alone_writes_it_back_as_it_was(ka):
    """A comment and a folded line in the block survive a `resolve`, which changes the body only."""
    path = kb_of(ka) / "playbooks" / "folded.md"
    block = lines(
        "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/folded", "title: Folded",
        "# keep this wording", "description: >-", "  a folded", "  description.", "status: draft", "---",
    )
    write(path, block + lines("", "# Overview", "", "## Open questions", "", "- 2026-03-01, process:ktl-librarian: is it so?"))
    applies(ka, lines("ops:", '  - {op: resolve, path: playbooks/folded.md, target: "is it so?", log: "**Resolved**: the source settles it."}'))
    assert read(path).startswith(block) and "is it so?" not in read(path), f"the pen rewrote a frontmatter block it did not change: {read(path)}"


@pytest.mark.parametrize(
    "op",
    [
        '  - {op: patch, path: playbooks/extended.md, edits: [{replace: {target: "The old text.", content: "The new text."}}], log: the text changed}',
        '  - {op: rewrite, path: playbooks/extended.md, body: "# Overview\\n\\nThe new text.", log: the text changed}',
        "  - {op: retype, path: playbooks/extended.md, type: Policy, log: it is a rule}",
    ],
    ids=["patch", "rewrite", "retype"],
)
def test_a_restamp_keeps_the_keys_of_generated_that_the_pen_does_not_write(ka, op):
    """OKF 0.3, section 4.1: a producer that changes a file keeps the keys it does not know, inside `generated` too. The pin goes, since it named the earlier text."""
    path = kb_of(ka) / "playbooks" / "extended.md"
    write(
        path,
        lines(
            "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/extended", "title: Extended", "description: extended.",
            "generated:", "  by: reference_agent/1.0", '  at: "2026-01-01T00:00:00Z"', '  revision: "abc1234"', "  x-acme-run: r-17", "  x-acme-cost: {tokens: 1200}",
            "x-acme-owner: team:platform", "status: draft", "---", "", "# Overview", "", "The old text.",
        ),
    )
    applies(ka, lines("ops:", op))
    block = read(path).split("---\n")[1]
    assert has_line(block, "  by: process:ktl-librarian") and not has_line(block, '  at: "2026-01-01T00:00:00Z"') and "abc1234" not in block, f"the pen did not restamp generated: {block}"
    assert has_line(block, "  x-acme-run: r-17") and "tokens: 1200" in block and has_line(block, "x-acme-owner: team:platform"), f"the pen dropped a key it does not know: {block}"


def test_a_restamp_that_keeps_nested_keys_still_reads_as_edited_since_the_confirmation(ka):
    """The pen keeps a mapping and a list inside `generated`, and writes each in block form. The report reads the record's own `at` and not the nested one, so the concept a person confirmed reads as edited since, as lokf reads it."""
    path = kb_of(ka) / "playbooks" / "extended.md"
    write(
        path,
        lines(
            "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/extended", "title: Extended", "description: extended.",
            'generated: {by: reference_agent/1.0, at: "2026-01-01T00:00:00Z", x-acme-input: {at: "2020-01-01T00:00:00Z", by: human:eve}, x-acme-list: [a, {b: c}]}',
            "verified:", "  - by: human:ada", '    at: "2026-02-02T00:00:00Z"',
            "---", "", "# Overview", "", "The old text.",
        ),
    )
    before = run(["bash", str(SCRIPTS / "knowledge-report.sh"), "--root", str(ka), "labels", "playbooks/extended.md"]).out
    assert "- confirmed by a person, 2026-02-02" in before, before
    applies(ka, lines("ops:", '  - {op: patch, path: playbooks/extended.md, edits: [{replace: {target: "The old text.", content: "The new text."}}], log: the text changed}'))
    block = read(path).split("---\n")[1]
    assert has_line(block, '    at: "2020-01-01T00:00:00Z"') and has_line(block, "    - b: c"), f"the pen did not keep the nested keys in block form: {block}"
    after = run(["bash", str(SCRIPTS / "knowledge-report.sh"), "--root", str(ka), "labels", "playbooks/extended.md"]).out
    assert f"- edited since a person last confirmed it (confirmed 2026-02-02, edited {today_utc()})" in after, f"the report read a nested key as the record's own: {after}\n{block}"


def test_a_quoted_string_that_yaml_1_2_reads_as_a_number_keeps_its_quotes(ka):
    """OKF 0.3, section 4: PyYAML reads YAML 1.1 and takes 1e5 and 0o17 for text, so it wrote each back bare, and lokf then read a number. A title the patch sets and a value in a block scalar keep their quotes too."""
    path = kb_of(ka) / "playbooks" / "extended.md"
    write(
        path,
        lines(
            "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/extended", "title: Extended", "description: extended.",
            "generated:", "  by: reference_agent/1.0", '  at: "2026-01-01T00:00:00Z"',
            'x-acme-weight: "1e5"', "x-acme-mode: '0o17'", 'x-acme-rate: "1.5e3"', "x-acme-bare: 1e5", "x-acme-word: e5", "x-acme-block: |-", "  2e3", "status: draft", "---", "", "# Overview", "", "The old text.",
        ),
    )
    edit = 'edits: [{replace: {target: "The old text.", content: "The new text."}}]'
    applies(ka, lines("ops:", f'  - {{op: patch, path: playbooks/extended.md, {edit}, set: {{title: "1e5"}}, log: the text changed}}'))
    block = read(path).split("---\n")[1]
    for kept in ('x-acme-weight: "1e5"', 'x-acme-mode: "0o17"', 'x-acme-rate: "1.5e3"', "x-acme-bare: 1e5", "x-acme-word: e5", 'x-acme-block: "2e3"', 'title: "1e5"'):
        assert has_line(block, kept), f"the pen did not write back {kept}: {block}"


def test_a_recheck_keeps_the_keys_of_its_event_that_the_pen_does_not_write(ka):
    """The same rule inside a `verified` entry: the run's earlier event is replaced where it stood, and a key the pen does not know stays on it."""
    path = kb_of(ka) / "playbooks" / "extended.md"
    write(
        path,
        lines(
            "---", "type: Playbook", "id: https://acme.example/knowledge/playbooks/extended", "title: Extended", "description: extended.",
            "generated:", "  by: reference_agent/1.0", '  at: "2026-01-01T00:00:00Z"',
            "verified:", "  - by: process:ktl-librarian", '    at: "2026-01-02T00:00:00Z"', '    revision: "abc1234"', "    x-acme-run: r-17",
            "  - by: team:platform", '    at: "2026-01-03T00:00:00Z"', "    x-acme-ticket: T-9",
            "status: draft", "---", "", "# Overview", "", "The old text.",
        ),
    )
    applies(ka, lines("ops:", "  - {op: recheck, path: playbooks/extended.md}"))
    block = read(path).split("---\n")[1]
    assert not has_line(block, '    at: "2026-01-02T00:00:00Z"') and "abc1234" not in block, f"the pen did not write its event again: {block}"
    assert has_line(block, "    x-acme-run: r-17") and has_line(block, "    x-acme-ticket: T-9") and has_line(block, "  - by: team:platform"), f"the pen dropped a key it does not know: {block}"


def test_a_root_index_or_a_log_the_pen_cannot_read_is_a_finding_not_a_traceback(ka):
    index = kb_of(ka) / "index.md"
    kept = read(index)
    write(index, "---\nbase_iri: [unclosed\n---\n\n# Acme\n")
    result = applies_not(ka, DRAFT_EDIT)
    assert result.rc == 1 and "index.md: the bundle's root index.md cannot be read" in result.out and "Traceback" not in result.out, result.out
    write(index, kept)
    (kb_of(ka) / "log.md").write_bytes(b"# Change Log\n\n\xff\xfe not utf-8\n")
    result = applies_not(ka, DRAFT_EDIT)
    assert result.rc == 1 and "log.md: the log cannot be read" in result.out and "Traceback" not in result.out, result.out


def applies_not(root, text):
    write(patch_file(root), text)
    return apply(root, patch_file(root))


def quoting(excerpt):
    """A patch that gives the draft one source with an excerpt."""
    return lines(
        "ops:",
        "  - op: patch",
        "    path: playbooks/draft.md",
        "    set:",
        "      sources:",
        "        - resource: docs/limits.md",
        f"          excerpt: {excerpt}",
        '    log: "the draft quotes its source"',
    )


def test_the_pen_has_the_toolkit_look_for_an_excerpt_in_its_file(ka):
    """The staged copy sits a folder below the bundle, so the pen names the root the gate's recipe finds."""
    (ka / ".git").mkdir()
    calls = recording_lokf(ka, "echo 'OK - 2 concepts validate against KnowledgeBundle. Every local excerpt is in its resource.'", 0)
    result = applies(ka, quoting('"600 requests per minute"'))
    args = read(calls).strip().partition(" ")[2]
    assert f"--check-excerpts --root {ka.resolve()} " in args and "Every local excerpt is in its resource" in result.out, (
        f"the pen did not ask for the excerpt check from the repository root, or did not say what it found: {args} // {result.out}"
    )


def test_an_excerpt_its_file_does_not_hold_writes_nothing(ka):
    recording_lokf(ka, "echo \"[ERROR] https://acme.example/knowledge/playbooks/draft: \\`sources[0].excerpt\\` ('600 requests') is not in 'docs/limits.md'\" >&2", 1)
    refuses(ka, quoting('"600 requests"'), "an excerpt its file does not hold", "is not in 'docs/limits.md'")


def test_an_excerpt_is_a_passage_and_not_the_page(ka):
    fake_lokf(ka, 0)
    refuses(ka, quoting('"' + "word " * 101 + '"'), "an excerpt past the limit", "the pen writes at most 500")
    refuses(ka, quoting('"   "'), "an excerpt with no text", "holds no text")
    applies(ka, quoting('"' + "word " * 99 + '"'))


def test_create_refuses_an_excerpt_past_the_limit(ka):
    fake_lokf(ka, 0)
    refuses(
        ka,
        lines(
            "ops:",
            "  - op: create",
            "    path: playbooks/limits.md",
            "    frontmatter:",
            "      type: Playbook",
            "      title: Limits",
            "      description: The rate limit.",
            "      sources:",
            "        - resource: docs/limits.md",
            '          excerpt: "' + "x" * 501 + '"',
            '    body: "# Overview"',
        ),
        "a new concept whose excerpt is past the limit",
        "the pen writes at most 500",
    )


CONTRACT = REPO / "scripts" / "validate-repository.sh"


def test_the_contracts_unseen_character_check_is_as_wide_as_the_pen(tmp_path):
    """Check 21 of validate-repository.sh carries the pen's IGNORABLE class and also refuses a line or paragraph separator."""
    pen = re.search(r'^IGNORABLE = re\.compile\("([^"]+)"\)$', read(SCRIPTS / "knowledge-apply.py"), re.M).group(1)
    contract = read(CONTRACT)
    assert f'IGNORABLE = re.compile("{pen}")' in contract, "check 21's class differs from the pen's IGNORABLE"
    snippet = re.search(r"unseen_py <<'PY' \|\| true\n(.*?)\nPY\n", contract, re.S).group(1)
    for code in (0x34F, 0x3164, 0xFE0F, 0x2028, 0x2029, 0x200B):
        write(tmp_path / f"u{code:04x}.md", f"A{chr(code)} word.\n")
    write(tmp_path / "clean.md", "A word.\n")
    names = "\0".join(sorted(p.name for p in tmp_path.iterdir()))
    result = run([sys.executable, "-c", snippet], cwd=tmp_path, stdin=names)
    found = {line.split(":")[0] for line in result.out.split("\n") if line}
    assert result.rc == 1 and found == {p.name for p in tmp_path.iterdir()} - {"clean.md"}, result.out


# ---- what an audit found, 2026-11-17 -----------------------------------------


def test_a_rewrite_may_not_drop_a_curators_send_back(sent_back):
    """A rewrite keeps the Open questions section only when its own body has none, so one that brings its own would clear the note, and a delete could follow."""
    refuses(
        sent_back,
        lines(
            "ops:",
            "  - op: rewrite",
            "    path: playbooks/sentback.md",
            '    body: "# Overview\\n\\nRe-derived.\\n\\n## Open questions\\n\\n- 2026-03-04, process:ktl-librarian: is this right?\\n"',
            "    log: re-derived from the source",
        ),
        "a rewrite that drops the curator's send-back",
        "would remove a note a person left (process:ktl-curator, 2026-03-03)",
    )


def test_a_rewrite_with_no_questions_of_its_own_carries_the_send_back_over(sent_back):
    applies(
        sent_back,
        lines("ops:", "  - op: rewrite", "    path: playbooks/sentback.md", '    body: "# Overview\\n\\nRe-derived.\\n"', "    log: re-derived from the source"),
    )
    assert "- 2026-03-03, process:ktl-curator: re-derive this from the source" in read(kb_of(sent_back) / "playbooks" / "sentback.md")


@pytest.mark.parametrize(
    ("actor", "why"),
    [
        ("process:ktl-curator:x", "by must be a process:<id> actor"),
        ("process:ktl-curator-2", "by may not be process:ktl-curator"),
        ("process:x*y", "by must be a process:<id> actor"),
        ("process:[x](y)", "by must be a process:<id> actor"),
    ],
)
def test_an_actor_is_spelt_as_a_login_and_never_reads_as_the_curator(ka, actor, why):
    refuses(ka, lines(f'by: "{actor}"', "ops:", '  - {op: question, path: playbooks/draft.md, text: "Sent back: wrong."}'), f"a patch by {actor}", why)


@pytest.fixture
def decided(applied):
    """The draft, with an exclusion a person decided and a retired concept beside it."""
    kb = kb_of(applied)
    draft = kb / "playbooks" / "draft.md"
    write(draft, read(draft).replace("\n---\n", '\nexclusions:\n  - resource: docs/a.md\n    reason: out of scope\n    by: "human:ada"\n---\n', 1))
    write(
        kb / "playbooks" / "retired.md",
        lines(
            "---",
            "type: Playbook",
            "id: https://acme.example/knowledge/playbooks/retired",
            "title: Retired",
            "description: retired.",
            "generated:",
            "  by: process:ktl-librarian",
            '  at: "2026-01-01T00:00:00Z"',
            "status: deprecated",
            "---",
            "",
            "# Overview",
            "",
            "Body.",
        ),
    )
    write(kb / "playbooks" / "index.md", read(kb / "playbooks" / "index.md") + "* [Retired](retired.md) - retired.\n")
    return applied


def test_an_exclusion_a_person_decided_keeps_its_resource_and_reason(decided):
    refuses(
        decided,
        lines(
            "ops:",
            '  - {op: patch, path: playbooks/draft.md, set: {exclusions: [{resource: docs/b.md, reason: not needed, by: "human:ada"}]}, log: x}',
        ),
        "another resource and reason under a person's name",
        "playbooks/draft.md: this patch would remove a person's exclusions event (human:ada, no time)",
    )


@pytest.mark.parametrize(
    ("op", "why"),
    [
        ('{op: question, path: playbooks/retired.md, text: "is this still retired?"}', "a person retired this concept, so question is refused"),
        ("{op: delete, path: playbooks/retired.md, log: gone}", "a person retired this concept, so delete is refused"),
    ],
)
def test_a_retired_concept_takes_no_question_and_is_never_deleted(decided, op, why):
    refuses(decided, lines("ops:", f"  - {op}"), "an operation that undoes a retirement", why)


@pytest.mark.parametrize(
    "op",
    [
        "{op: patch, path: playbooks/retired.md, set: {isReplacedBy: [https://acme.example/knowledge/playbooks/draft]}, log: x}",
        "{op: patch, path: playbooks/retired.md, set: {isreplacedby: []}, log: x}",
        "{op: rewrite, path: playbooks/retired.md, body: '# Overview', set: {relations: [{predicate: isReplacedBy, target: https://acme.example/knowledge/playbooks/draft}]}, log: x}",
        "{op: patch, path: playbooks/retired.md, set: {superseded_by: /playbooks/draft.md}, log: x}",
        "{op: patch, path: playbooks/retired.md, unset: [Superseded_By], log: x}",
    ],
)
def test_a_retired_concepts_successor_is_a_persons_word(decided, op):
    refuses(decided, lines("ops:", f"  - {op}"), "a successor an agent named", "its successor is that person's word")


def test_a_live_concept_takes_isreplacedby(decided):
    applies(decided, lines("ops:", "  - {op: patch, path: playbooks/draft.md, set: {isReplacedBy: [https://acme.example/knowledge/playbooks/retired]}, log: x}"))
    assert "isReplacedBy" in read(kb_of(decided) / "playbooks" / "draft.md")


@pytest.mark.parametrize(
    "line",
    [
        "**Curation**: human:ada confirmed 4 concepts.",
        "**Deprecation**: [Draft](playbooks/draft.md) retired - replaced by [New](playbooks/new.md).",
        "** deprecation **: [Draft](playbooks/draft.md) retired.",
        "__Curation__: human:ada confirmed 1 concept.",
    ],
)
def test_no_log_line_carries_a_label_the_curator_writes_for_a_person(applied, line):
    refuses(
        applied,
        lines("ops:", f"  - {{op: question, path: playbooks/draft.md, text: \"a question\", log: '{line}'}}"),
        "a log line with the curator's label",
        "a line only ktl-curator writes, for a person",
    )


def test_a_concept_may_be_named_diataxis_in_a_folder(applied):
    applies(
        applied,
        lines(
            "ops:",
            "  - {op: create, path: playbooks/diataxis.md, frontmatter: {type: Playbook, title: Diataxis, description: the four kinds.}, body: '# Overview'}",
        ),
    )
    assert (kb_of(applied) / "playbooks" / "diataxis.md").is_file()


def test_unset_removes_a_key_and_never_one_the_script_or_every_concept_keeps(ka):
    """`set` could add a key and nothing could take one away, short of deleting the concept and creating it again."""
    kb = kb_of(ka)
    applies(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    set: {documentation: https://acme.example/docs, endpoint: https://acme.example/api}", "    log: two keys"))
    result = applies(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    unset: [documentation]", "    log: the docs page is gone"))
    draft = read(kb / "playbooks" / "draft.md")
    assert "documentation:" not in draft and "endpoint: https://acme.example/api" in draft, f"unset did not remove the one key: {draft}"
    assert "The old text." in draft and "* **Changed**: the docs page is gone" in read(kb / "log.md"), result.out
    applies(ka, lines("ops:", "  - op: rewrite", "    path: playbooks/draft.md", '    body: "# Overview\n\nAnother text.\n"', "    unset: [endpoint]", "    log: rewritten"))
    assert "endpoint:" not in read(kb / "playbooks" / "draft.md"), "a rewrite removes a key as a patch does"
    for what, unset, expected in (
        ("a title", "[title]", "playbooks/draft.md: unset may not remove title; every concept carries both, and set changes them"),
        ("the script's stamp, in any letter case", "[Generated, status]", "playbooks/draft.md: unset may not touch Generated, status; those belong to the script, the curator or the schema"),
        ("a key the concept does not hold", "[endpoint]", "playbooks/draft.md: unset names endpoint, which the concept does not hold"),
        ("a mapping", "{resource: x}", "playbooks/draft.md: unset is a list of frontmatter keys"),
    ):
        refuses(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", f"    unset: {unset}", "    log: no"), f"an unset of {what}", expected)
    applies(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    set: {resource: README.md}", "    log: a source"))
    refuses(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    set: {resource: SPEC.md}", "    unset: [resource]", "    log: no"),
            "a key under both set and unset", "playbooks/draft.md: resource is under both set and unset")


def test_retype_changes_the_class_and_keeps_the_id_the_body_and_the_bullets(ka):
    """`set` refuses `type`, so a type changed only through a delete and a create, which a concept a person confirmed never passes."""
    kb = kb_of(ka)
    bullets = md5(kb / "index.md"), md5(kb / "playbooks" / "index.md")
    result = applies(ka, lines("ops:", "  - op: retype", "    path: playbooks/draft.md", "    type: Policy"))
    draft = read(kb / "playbooks" / "draft.md")
    assert has_line(draft, "type: Policy") and has_line(draft, "id: https://acme.example/knowledge/playbooks/draft") and "The old text." in draft, draft
    assert '  at: "2026-01-01T00:00:00Z"' not in draft, "a retype is a change to what the concept claims, so it stamps the day"
    assert (md5(kb / "index.md"), md5(kb / "playbooks" / "index.md")) == bullets, "the bullets are the title and the description, which stay"
    assert "* **Changed**: Draft is a Policy, where it was a Playbook." in read(kb / "log.md"), read(kb / "log.md")
    result = applies(ka, lines("ops:", "  - op: retype", "    path: playbooks/confirmed.md", "    type: Policy", "    set: {resource: README.md}", "    log: it is a rule, not a procedure"))
    confirmed = read(kb / "playbooks" / "confirmed.md")
    assert has_line(confirmed, "type: Policy") and has_line(confirmed, "resource: README.md") and "  - by: human:ada" in confirmed, confirmed
    assert "confirmed by a person, and edited here: playbooks/confirmed.md" in result.out, result.out
    assert "it is a rule, not a procedure Edited since a person confirmed it" in read(kb / "log.md")
    for what, body, expected in (
        ("the type it has", ["  - {op: retype, path: playbooks/draft.md, type: Policy}"], "playbooks/draft.md: the concept is a Policy already, so retype changes nothing"),
        ("no type", ["  - {op: retype, path: playbooks/draft.md}"], "playbooks/draft.md: retype needs a type, the name of a class of the bundle's schema"),
        ("a type of two words", ["  - {op: retype, path: playbooks/draft.md, type: Glossary Term}"], "playbooks/draft.md: retype needs a type"),
        ("text a person wrote", ["  - {op: retype, path: playbooks/authored.md, type: Policy}"], "playbooks/authored.md: a person wrote this text, so retype is refused"),
        ("a stamp under set", ["  - {op: retype, path: playbooks/draft.md, type: Service, set: {status: stable}}"], "playbooks/draft.md: set may not touch status"),
        ("a type under set", ["  - {op: patch, path: playbooks/draft.md, set: {type: Service}, log: x}"], "those belong to the script, the curator or the schema; retype changes a type"),
    ):
        refuses(ka, lines("ops:", *body), f"a retype to {what}", expected)


def pinned(root, name, *front, resource="README.md"):
    """A concept of the librarian's, with the frontmatter lines given after its resource."""
    write(
        kb_of(root) / "playbooks" / f"{name}.md",
        lines("---", "type: Playbook", f"id: https://acme.example/knowledge/playbooks/{name}", f"title: {name.capitalize()}", f"description: {name}.",
              *([f"resource: {resource}"] if resource else []), *front, "---", "", "# Overview", "", "Body."),
    )


def test_repin_writes_another_revision_on_the_run_s_own_records_and_nothing_else(ka):
    """A squash replaces the commit a concept pinned, and the gate refuses the pin. A patch would repair it, and would stamp a day and end a person's confirmation for a source that is the same. A record that a refresh left with no pin takes a first one the same way."""
    kb = kb_of(ka)
    git = Git(ka)
    git.init()
    git("add", "-A")
    git("commit", "-qm", "the bundle")
    write(ka / "README.md", "# Acme\n")
    write(ka / "docs" / "guide.md", "# Guide\n")
    git("add", "-A")
    git("commit", "-qm", "the source")
    first = git("rev-parse", "HEAD").strip()
    pinned(ka, "pinned", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', f'  revision: "{first}"',
           "verified:", "  - by: process:ktl-librarian", '    at: "2026-01-02T00:00:00Z"', f'    revision: "{first[:12]}"',
           "  - by: human:ada", '    at: "2026-02-02T00:00:00Z"', f'    revision: "{first}"')
    git("add", "-A")
    git("commit", "-qm", "a concept")
    git("reset", "-q", "--soft", "HEAD~2")
    git("commit", "-qm", "the two as one")
    head = git("rev-parse", "HEAD").strip()
    log = md5(kb / "log.md")

    def repin(revision, path="playbooks/pinned.md"):
        return lines("ops:", f'  - {{op: repin, path: {path}, revision: "{revision}"}}')

    for what, revision, expected in (
        ("a hash cut short", head[:12], "playbooks/pinned.md: repin needs a revision that is the full hash of a commit, 40 characters, or sha256: and the 64 characters of a file's digest"),
        ("the commit the squash replaced", first, f"playbooks/pinned.md: the commit {first[:10]} is not in the history of HEAD, so the gate would refuse the pin"),
        ("a commit no clone holds", "0123456789abcdef0123456789abcdef01234567", "playbooks/pinned.md: this clone holds no commit 0123456789abcdef0123456789abcdef01234567"),
        ("a digest of another text", "sha256:" + "a" * 64, f"playbooks/pinned.md: README.md as HEAD holds it has the digest sha256:{hashlib.sha256(b'# Acme' + bytes([10])).hexdigest()}, not the one given"),
    ):
        refuses(ka, repin(revision), f"a repin to {what}", expected)
    refuses(ka, lines("ops:", f'  - {{op: repin, path: playbooks/pinned.md, revision: "{head}", log: x}}'), "a log line on a repin", "playbooks/pinned.md: repin does not take log; it takes op, path, revision")

    result = applies(ka, repin(head))
    text = read(kb / "playbooks" / "pinned.md")
    assert text.count(f'revision: "{head}"') == 2 and text.count(f'revision: "{first}"') == 1, f"the two records of the run are repinned, and the person's is not: {text}"
    assert '  at: "2026-01-01T00:00:00Z"' in text and '    at: "2026-01-02T00:00:00Z"' in text and "Body." in text, "no day and no text changes"
    assert md5(kb / "log.md") == log and "confirmed by a person, and edited" not in result.out and "did not compare" not in result.out, result.out
    refuses(ka, repin(head), "a repin to the revision the records hold", f"playbooks/pinned.md: the revision is {head} already, so repin changes nothing")

    digest = "sha256:" + hashlib.sha256((ka / "README.md").read_bytes()).hexdigest()
    result = applies(ka, repin(digest))
    assert read(kb / "playbooks" / "pinned.md").count(f'revision: "{digest}"') == 2 and "did not compare" not in result.out, result.out

    write(ka / "README.md", "# Acme\n\nIt bills.\n")
    git("add", "-A")
    git("commit", "-qm", "the source, changed")
    changed = git("rev-parse", "HEAD").strip()
    refuses(ka, repin(changed), "a repin across a change to the source",
            f"playbooks/pinned.md: README.md is not the same at {digest[:17]} and at {changed[:17]}: the source changed, so read it and use patch or rewrite, which stamp the day")

    pinned(ka, "lost", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', '  revision: "0123456789abcdef0123456789abcdef01234567"')
    result = applies(ka, repin(changed, "playbooks/lost.md"))
    assert "playbooks/lost.md: this clone cannot show README.md as 0123456789abcdef0 held it, so the pen did not compare it with the new pin; the claim that the source is the same is yours" in result.out, result.out
    assert f'revision: "{changed}"' in read(kb / "playbooks" / "lost.md")

    pinned(ka, "persons", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', "verified:", "  - by: human:ada", '    at: "2026-02-02T00:00:00Z"', f'    revision: "{first}"')
    result = applies(ka, repin(changed, "playbooks/persons.md"))
    text = read(kb / "playbooks" / "persons.md")
    assert text.count(f'revision: "{changed}"') == 1 and text.index(f'revision: "{changed}"') < text.index("verified:") and f'    revision: "{first}"' in text, f"a first pin goes on the run's own record, and the person's event keeps its own: {text}"
    assert "did not compare" not in result.out, result.out
    refuses(ka, repin(changed, "playbooks/persons.md"), "a repin to the pin every record of the run holds", f"playbooks/persons.md: the revision is {changed} already, so repin changes nothing")
    pinned(ka, "theirs", "generated:", "  by: process:other", '  at: "2026-01-01T00:00:00Z"', "verified:", "  - by: human:ada", '    at: "2026-02-02T00:00:00Z"', f'    revision: "{first}"')
    refuses(ka, repin(changed, "playbooks/theirs.md"), "a repin where the run's actor has no record",
            "playbooks/theirs.md: no record of process:ktl-librarian here, so there is nothing to pin; a person's event is that person's to change, through ktl-curator")
    pinned(ka, "remote", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', "  revision: 'W/\"86d3\"'", resource="https://acme.example/spec")
    refuses(ka, repin(changed, "playbooks/remote.md"), "a repin of a source outside the repository", "playbooks/remote.md: repin is for a concept whose resource is a file or a folder of the repository")
    pinned(ka, "folder", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', f'  revision: "{head}"', resource="docs/")
    write(ka / "NEW.md", "# New\n")
    pinned(ka, "uncommitted", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', f'  revision: "{head}"', resource="NEW.md")
    refuses(ka, repin(digest, "playbooks/uncommitted.md"), "a digest for a file no commit holds", "playbooks/uncommitted.md: HEAD does not hold NEW.md, so there is no committed file for a digest to pin; commit it first")
    refuses(ka, repin("sha256:" + "b" * 64, "playbooks/folder.md"), "a digest for a folder", "playbooks/folder.md: a digest pins one file, and docs/ is a folder; pin the full hash of a commit instead")
    applies(ka, repin(git("rev-parse", "HEAD").strip(), "playbooks/folder.md"))


def test_repin_needs_git_to_ask(ka):
    pinned(ka, "pinned", "generated:", "  by: process:ktl-librarian", '  at: "2026-01-01T00:00:00Z"', '  revision: "0123456789abcdef0123456789abcdef01234567"')
    write(ka / "README.md", "# Acme\n")
    refuses(ka, lines("ops:", '  - {op: repin, path: playbooks/pinned.md, revision: "89abcdef0123456789abcdef0123456789abcdef"}'), "a repin outside git", "is in no git repository")


def test_a_key_spelt_like_a_reserved_one_passes_only_as_the_domain_vocabulary_declares_it(ka):
    """A published schema may spell a slot `Status`. The pen keeps `status` in any letter case, so no patch writes a `Verified:` a person reads as provenance, and a concept of such a class could not go through the pen at all."""
    kb = kb_of(ka)
    create = lambda name, kind, keys: lines("ops:", "  - op: create", f"    path: playbooks/{name}.md",  # noqa: E731
                                            f"    frontmatter: {{type: {kind}, title: {name.upper()}, description: {name}., {keys}}}", "    body: '# Overview'")
    refuses(ka, create("w", "Weakness", "Status: Draft"), "a key in other letters with no vocabulary", "playbooks/w.md: create may not set Status; the script stamps provenance and status")
    write(ka / ".lokf" / "justfile", 'schema := "schema/acme.yaml"\n')
    write(ka / ".lokf" / "schema" / "acme.yaml", lines(
        "id: https://acme.example/schema", "name: acme", "imports: [linkml:types, lokf, parts/dated]",
        "classes:", "  Weakness:", "    is_a: Concept", "    slots: [Status]", "    attributes:", "      ID: {range: string}",
        "  Variant:", "    is_a: Weakness", "    mixins: [Dated]", "slots:", "  Status: {range: string}", "  Verified: {range: string}"))
    write(ka / ".lokf" / "schema" / "parts" / "dated.yaml", lines("id: https://acme.example/dated", "name: dated", "classes:", "  Dated:", "    mixin: true", "    attributes:", "      Timestamp: {range: string}", "      loop: {range: string}", "    is_a: Variant"))
    applies(ka, create("w", "Weakness", "Status: Draft"))
    weakness = read(kb / "playbooks" / "w.md")
    assert has_line(weakness, "Status: Draft") and has_line(weakness, "status: draft"), f"the vocabulary's key and the script's own stand side by side: {weakness}"
    applies(ka, create("v", "Variant", "Status: Stable, Timestamp: '2020', ID: CWE-79"))
    variant = read(kb / "playbooks" / "v.md")
    assert has_line(variant, "Status: Stable") and has_line(variant, 'Timestamp: "2020"') and has_line(variant, "ID: CWE-79"), f"a class takes the slots of the class it is and of the one it mixes in, from an imported file: {variant}"
    for what, kind, keys, expected in (
        ("another class", "Playbook", "Status: Draft", "playbooks/x.md: create may not set Status"),
        ("other letters than the vocabulary's", "Weakness", "STATUS: Draft", "playbooks/x.md: create may not set STATUS"),
        ("the reserved spelling", "Weakness", "status: stable", "playbooks/x.md: create may not set status"),
        ("a slot the class does not take", "Weakness", "Verified: yes", "playbooks/x.md: create may not set Verified"),
        ("a mixin's slot on the class above it", "Weakness", "Timestamp: '2020'", "playbooks/x.md: create may not set Timestamp"),
        ("a person's name", "Weakness", "Status: 'human:ada'", "playbooks/x.md: Status is a slot of the domain vocabulary, and its value names a human: actor, which only ktl-curator writes"),
    ):
        refuses(ka, create("x", kind, keys), f"a key of {what}", expected)
    applies(ka, lines("ops:", "  - op: patch", "    path: playbooks/w.md", "    set: {Status: Deprecated, ID: CWE-1}", "    log: its status moved"))
    assert has_line(read(kb / "playbooks" / "w.md"), "Status: Deprecated") and has_line(read(kb / "playbooks" / "w.md"), "status: draft")
    refuses(ka, lines("ops:", "  - op: patch", "    path: playbooks/draft.md", "    set: {Status: Draft}", "    log: no"), "a set on a class that takes no such slot", "playbooks/draft.md: set may not touch Status")
    refuses(ka, lines("ops:", "  - op: patch", "    path: playbooks/w.md", "    set: {Status: {by: 'human:ada'}}", "    log: no"), "a person under the vocabulary's key", "playbooks/w.md: Status is a slot of the domain vocabulary, and its value names a human: actor")
    applies(ka, lines("ops:", "  - op: patch", "    path: playbooks/w.md", "    unset: [Status]", "    log: no status"))
    assert "Status:" not in read(kb / "playbooks" / "w.md")
    applies(ka, lines("ops:", "  - op: retype", "    path: playbooks/draft.md", "    type: Weakness", "    set: {Status: Draft}"))
    assert has_line(read(kb / "playbooks" / "draft.md"), "Status: Draft"), "a retype reads set against the new class"


# A long body: the pen writes it and names it, and the work list of
# knowledge-report.sh asks for the split. Both count every byte after the
# line that closes the frontmatter.
BODY_LIMIT = 32768
BAD_BODY_LIMIT = f"knowledge-apply.py: KNOWLEDGE_CONCEPT_BYTES is not a whole number above 0, so the limit is {BODY_LIMIT} bytes"


def long_body(path, size, limit=BODY_LIMIT):
    return f"{path}: the body is {size} bytes, over the limit of {limit}; the pen does not refuse it, and the work list will ask for a split"


def create_with_body(name, text):
    """A create whose body the pen writes as a blank line, the text and a line break: two bytes more than the text holds."""
    return f'  - {{op: create, path: playbooks/{name}.md, frontmatter: {{type: Playbook, title: {name.title()}, description: d.}}, body: "{text}"}}'


def body_bytes(file):
    """The bytes after the line that closes the frontmatter."""
    return len(file.read_bytes().split(b"\n---\n", 1)[1])


def test_a_body_one_byte_over_the_limit_is_written_and_named_and_one_at_it_is_not(applied):
    kb = kb_of(applied)
    write(patch_file(applied), lines("ops:", create_with_body("at", "a" * (BODY_LIMIT - 2)), create_with_body("over", "a" * (BODY_LIMIT - 1))))
    checked = apply(applied, "--dry-run", patch_file(applied))
    assert checked and has_line(checked.out, long_body("playbooks/over.md", BODY_LIMIT + 1)) and "OK (dry run)" in checked.out, checked.out
    assert "playbooks/at.md: the body" not in checked.out and not (kb / "playbooks" / "over.md").exists(), checked.out
    done = apply(applied, patch_file(applied))
    assert done and has_line(done.out, long_body("playbooks/over.md", BODY_LIMIT + 1)) and "playbooks/at.md: the body" not in done.out, done.out
    assert body_bytes(kb / "playbooks" / "at.md") == BODY_LIMIT and body_bytes(kb / "playbooks" / "over.md") == BODY_LIMIT + 1
    worklist = bash(SCRIPTS / "knowledge-report.sh", "worklist", cwd=applied).out
    assert has_line(worklist, f"- playbooks/over.md: {BODY_LIMIT + 1} bytes") and "playbooks/at.md: 3" not in worklist, f"the pen and the work list count a body differently: {worklist}"


def test_the_pen_counts_a_character_of_utf_8_as_its_bytes(applied):
    e_acute = bytes([0xC3, 0xA9]).decode("utf-8")
    env = {"KNOWLEDGE_CONCEPT_BYTES": "20"}
    write(patch_file(applied), lines("ops:", create_with_body("at", e_acute * 9), create_with_body("over", e_acute * 9 + "a")))
    done = bash(APPLY, "--root", applied, patch_file(applied), env=env)
    assert done and has_line(done.out, long_body("playbooks/over.md", 21, 20)) and "playbooks/at.md: the body" not in done.out, done.out
    worklist = bash(SCRIPTS / "knowledge-report.sh", "worklist", cwd=applied, env=env).out
    assert has_line(worklist, "- playbooks/over.md: 21 bytes") and "playbooks/at.md: 20 bytes" not in worklist, worklist


def test_a_patch_or_a_rewrite_that_leaves_a_long_body_is_named_and_a_question_is_not(applied):
    kb = kb_of(applied)
    env = {"KNOWLEDGE_CONCEPT_BYTES": "100"}
    grow = lines(
        "ops:",
        "  - op: patch",
        "    path: playbooks/draft.md",
        "    edits:",
        f'      - append: {{content: "{"x" * 120}"}}',
        "    log: it grew",
        "  - op: rewrite",
        "    path: playbooks/new.md",
        f'    body: "{"y" * 120}"',
        "    log: it grew too",
    )
    write(patch_file(applied), grow)
    done = bash(APPLY, "--root", applied, patch_file(applied), env=env)
    assert done, done.out
    for name in ("draft", "new"):
        size = body_bytes(kb / "playbooks" / f"{name}.md")
        assert size > 100 and has_line(done.out, long_body(f"playbooks/{name}.md", size, 100)), done.out
    write(patch_file(applied), lines("ops:", "  - {op: question, path: playbooks/draft.md, text: is this one too long}", "  - {op: reindex, path: playbooks/new.md}"))
    asked = bash(APPLY, "--root", applied, patch_file(applied), env=env)
    assert asked and "the body is" not in asked.out, f"an operation that writes no text of the body was measured: {asked.out}"
    write(patch_file(applied), lines("ops:", "  - {op: patch, path: playbooks/draft.md, set: {description: still long.}, log: a new description}"))
    again = bash(APPLY, "--root", applied, patch_file(applied), env=env)
    assert again and has_line(again.out, long_body("playbooks/draft.md", body_bytes(kb / "playbooks" / "draft.md"), 100)), again.out


@pytest.mark.parametrize("value", ["0", "-5", "1.5", "32k", "ten", " 100"])
def test_a_pen_limit_that_is_no_whole_number_above_0_leaves_the_default(applied, value):
    write(patch_file(applied), lines("ops:", create_with_body("small", "a" * 200), create_with_body("over", "a" * (BODY_LIMIT - 1))))
    done = bash(APPLY, "--root", applied, patch_file(applied), env={"KNOWLEDGE_CONCEPT_BYTES": value})
    assert done and has_line(done.out, BAD_BODY_LIMIT), done.out
    assert has_line(done.out, long_body("playbooks/over.md", BODY_LIMIT + 1)) and "playbooks/small.md: the body" not in done.out, done.out


def test_an_empty_pen_limit_is_the_default_and_says_nothing(applied):
    write(patch_file(applied), lines("ops:", create_with_body("over", "a" * (BODY_LIMIT - 1))))
    done = bash(APPLY, "--root", applied, patch_file(applied), env={"KNOWLEDGE_CONCEPT_BYTES": ""})
    assert done and has_line(done.out, long_body("playbooks/over.md", BODY_LIMIT + 1)) and BAD_BODY_LIMIT not in done.out, done.out


REFUTED_BY_GRACE = lines("refuted:", "  - by: human:grace", '    at: "2026-03-01T00:00:00Z"', "    reason: The old text is wrong.")
ENDED_BY_GRACE = "playbooks/draft.md: a person refuted this on 2026-03-01, and this patch ends that refutation; check that the edit answers its reason"


def test_the_pen_keeps_a_person_s_refutation_and_its_edit_ends_it(ka):
    """A person's `refuted` event is a person's record, so the pen writes around it and does not remove it. The pen's edit moves `generated.at`, which ends the refutation, and the event stays in the file."""
    path = kb_of(ka) / "playbooks" / "draft.md"
    write(path, read(path).replace("status: draft\n", REFUTED_BY_GRACE + "status: draft\n"))
    label = bash(SCRIPTS / "knowledge-report.sh", "labels", "playbooks/draft.md", cwd=ka).out
    assert "a person refuted this on 2026-03-01" in label, label
    refuses(ka, lines("ops:", "  - {op: delete, path: playbooks/draft.md, log: gone}"), "a delete of a concept a person refuted", "this patch would remove a person's refuted event (human:grace")
    refuses(ka, lines("ops:", "  - {op: patch, path: playbooks/draft.md, unset: [refuted], log: x}"), "an unset of refuted", "unset may not touch refuted")
    write(patch_file(ka), DRAFT_EDIT)
    for result in (apply(ka, "--dry-run", patch_file(ka)), apply(ka, patch_file(ka))):
        assert result and has_line(result.out, ENDED_BY_GRACE) and "The old text is wrong." not in result.out, result.out
    assert REFUTED_BY_GRACE in read(path) and "The new text." in read(path), read(path)
    label = bash(SCRIPTS / "knowledge-report.sh", "labels", "playbooks/draft.md", cwd=ka).out
    assert "refuted" not in label and "nobody has checked this yet" in label, label


BY_A_CHECKER = lines("  - by: process:checker", '    at: "2026-03-02T00:00:00Z"', "    reason: Another reason.")
UNDATED = lines("  - by: process:checker", "    reason: No day.")


@pytest.mark.parametrize(
    ("held", "said"),
    [
        ("refuted:\n" + BY_A_CHECKER + "status: draft\n", "automation refuted this on 2026-03-02"),
        (REFUTED_BY_GRACE + BY_A_CHECKER + "status: draft\n", "a person refuted this on 2026-03-01"),
        (REFUTED_BY_GRACE + UNDATED + "status: draft\n", "a person refuted this on 2026-03-01"),
        ("refuted:\n" + UNDATED + "status: draft\n", None),
        (REFUTED_BY_GRACE.replace("2026-03-01", "2025-03-01") + "status: draft\n", None),
        (REFUTED_BY_GRACE + "revised:\n  by: human:ada\nstatus: draft\n", None),
        (REFUTED_BY_GRACE + "status: deprecated\n", None),
        (REFUTED_BY_GRACE.replace("2026-03-01", "2026-01-01") + "status: draft\n", "a person refuted this on 2026-01-01"),
    ],
    ids=["automation's", "a person's before automation's", "a person's beside one with no day", "one with no day stands", "ended before", "an earlier change with no day", "retired", "at the second of the last edit"],
)
def test_the_pen_and_the_report_name_the_same_refutations_that_a_patch_ends(ka, held, said):
    """An event with no time that reads stands whatever the edit, and so does each event when a change has no time that reads."""
    path = kb_of(ka) / "playbooks" / "draft.md"
    write(path, read(path).replace("status: draft\n", held))
    git = Git(ka)
    git("init", "-q", "-b", "main", ".")
    git("add", "-A")
    git("commit", "-q", "-m", "refuted")
    pen = applies(ka, DRAFT_EDIT).out
    report = bash(SCRIPTS / "knowledge-report.sh", "changes", cwd=ka).out
    assert [row for row in pen.splitlines() if "refuted this" in row] == ([ENDED_BY_GRACE.replace("a person refuted this on 2026-03-01", said)] if said else []), pen
    assert [row for row in report.splitlines() if "refuted this" in row] == ([f"- playbooks/draft.md: {said}"] if said else []), report
    assert ("Refutations that this change ends: 1" in report) == bool(said), report


@pytest.mark.parametrize(
    "reason",
    [
        '"The endpoint moved to `/v2/orders` in July; this still shows the old path."',
        '"It says \\"10\\", the source says \\"20\\"."',
        "'The limit is wrong.'",
        '"Wrong: it says 10."',
        "The limit is wrong.",
        '"Wrong: the limit is 20 \U0001f600"',
        '"Wrong: \U00020000 is not the character."',
        "\"Wrong: it says \\\"10\\\" and 'ten' \U0001f600\"",
        '"See C:\\\\limits: it is wrong."',
        '"Wrong:\tthe limit is 20."',
    ],
    ids=[
        "the curator skill's example", "quotes within quotes", "single quotes", "quotes that YAML needs", "no quotes",
        "an emoji beside a colon", "a character above U+FFFF beside a colon", "an emoji beside both quotes", "a backslash beside a colon", "a tab",
    ],
)
def test_the_gate_passes_the_pen_s_edit_of_a_refuted_concept(ka, reason):
    """The librarian's scheduled run ends with this check, so a refusal here holds back every edit of the run. PyYAML escapes a character above U+FFFF in double quotes, and the gate does not read that escape, so the pen writes such a value in single quotes."""
    path = kb_of(ka) / "playbooks" / "draft.md"
    write(path, read(path).replace("status: draft\n", REFUTED_BY_GRACE.replace("The old text is wrong.", reason) + "status: draft\n"))
    git = Git(ka)
    git("init", "-q", "-b", "main", ".")
    git("add", "-A")
    git("commit", "-q", "-m", "grace sends the concept back")
    applies(ka, DRAFT_EDIT)
    assert "The new text." in read(path), read(path)
    result = bash(PROVENANCE, "--unattended", cwd=ka)
    assert result.rc == 0, result.out


def test_the_pen_says_why_it_does_not_remove_a_person_s_refutation(ka):
    """Nobody removes a refutation to answer it: an edit ends one, and the event stays. The refusal says so, and does not send the librarian to the curator for an event that the curator does not remove either."""
    path = kb_of(ka) / "playbooks" / "draft.md"
    write(path, read(path).replace("status: draft\n", REFUTED_BY_GRACE + "status: draft\n"))
    write(patch_file(ka), lines("ops:", "  - {op: delete, path: playbooks/draft.md, log: gone}"))
    result = apply(ka, patch_file(ka))
    said = "playbooks/draft.md: this patch would remove a person's refuted event (human:grace, 2026-03-01T00:00:00Z); the pen does not remove one: an edit ends a refutation and the event stays in the file, and the curator retires a concept whose source is gone"
    assert result.rc == 1 and has_line(result.out, said) and "only ktl-curator writes one" not in result.out, result.out
    assert REFUTED_BY_GRACE in read(path), read(path)


def test_a_recheck_and_a_question_leave_a_refutation_standing(ka):
    """Where the source bears a refuted concept out, the librarian rechecks it and asks the curator. Neither is an edit, so the refutation stands and the event stays as the person wrote it."""
    path = kb_of(ka) / "playbooks" / "draft.md"
    write(path, read(path).replace("status: draft\n", REFUTED_BY_GRACE + "status: draft\n"))
    result = applies(ka, lines("ops:", "  - {op: recheck, path: playbooks/draft.md}", '  - {op: question, path: playbooks/draft.md, text: "The source bears this out; a person refuted it."}'))
    assert "ends that refutation" not in result.out, result.out
    text = read(path)
    assert REFUTED_BY_GRACE in text and "  - by: process:ktl-librarian" in text and 'at: "2026-01-01T00:00:00Z"' in text, text
    label = bash(SCRIPTS / "knowledge-report.sh", "labels", "playbooks/draft.md", cwd=ka).out
    assert "checked by automation only, a person refuted this on 2026-03-01, still a draft" in label, label
