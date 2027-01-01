"""knowledge-provenance.sh, the forge-free provenance gate, with throwaway keys.

This was checks 13, 13a and 22 in scripts/validate-repository.sh.

The signed form (check 13): a confirmation signed by the curator on file
passes, with a GPG primary key, a GPG signing subkey, or an SSH key. An
unsigned one, one by an id with no key, one by another key, and one whose own
key is added in the same range each fail, while another curator's key added
alongside does not. A removed confirmation needs its curator's signature as
an added one does, whether the event is struck out or its concept deleted. A
person's generated record may be replaced by another person's, or by the
curator's process when the person it names releases the text they wrote, and
by nothing else. Each change needs the signature of the person who backs it.
A repository with no .lokf/curators/ is a stated skip. It needs gpg and
ssh-keygen, which CI has.

The unattended form (check 13a) needs no key and no forge. The scheduled
librarian's change is one nobody stands behind, so it may add, change or
remove no person's event in any YAML layout, add or remove no person's note,
and rewrite no text a person wrote. A process's own open question under a
person's text is none of those, and nor is a rewrite of text its author
released.

Parser parity (check 22): the gate reads a concept's `verified` and
`generated` events with a hand-written awk reader, not a YAML parser, for
portability. So a human event in a layout the reader skips, but a real parser
reads, is a forged confirmation the gate cannot challenge. For each layout a
person might write, the gate must flag an unsigned human event exactly when a
YAML parser sees one. This is what caught a multi-line flow event slipping
the gate, and a forgery hidden behind a byte order mark or in CRLF line
endings, which a bare-"---" first-line reader skipped.
"""

from __future__ import annotations

import json
import os
import shutil

import pytest
import yaml

from conftest import BOM, SCRIPTS, WORKFLOWS, Git, bash, have, matches, read, replace_in, run, write

PROVENANCE = SCRIPTS / "knowledge-provenance.sh"


def confirmed(who):
    return f'---\ntype: Service\nverified:\n  - by: human:{who}\n    at: "2026-09-17T00:00:00Z"\n---\n'


@pytest.mark.skipif(
    not (have("gpg") and have("ssh-keygen")), reason="gpg or ssh-keygen not installed locally - CI runs the signed form"
)
def test_signed_confirmations(tmp_path, checks):
    pv = tmp_path
    gnupg = pv / "gnupg"
    gnupg.mkdir(mode=0o700)
    repo = pv / "repo"
    k = repo / ".lokf" / "knowledge" / "x"
    c = repo / ".lokf" / "curators"
    env = {"GNUPGHOME": str(gnupg)}

    def gpg(*args):
        return run(["gpg", "--batch", "--quiet", *args], env=env)

    def git(*args):
        result = run(["git", *args], cwd=repo, env=env)
        if result.rc != 0:
            raise RuntimeError(f"git {' '.join(str(a) for a in args)} failed: {result.out}")
        return result.out

    def expect(range_, status, want, what):
        result = run(["bash", PROVENANCE, *range_.split()], cwd=repo, env=env)
        checks.ok(
            result.rc == status and matches(result.out, want),
            f"provenance script did not {what}",
            f"exit {result.rc}: {result.out}",
        )

    def fingerprint(who):
        # Read gpg's output whole: an awk that exits on the first match closes
        # the pipe early, which a runner that ignores SIGPIPE reports as a write error.
        for line in gpg("--with-colons", "--list-keys", who).out.split("\n"):
            if line.startswith("fpr:"):
                return line.split(":")[9]
        raise RuntimeError(f"no fingerprint for {who}")

    generate = ["--pinentry-mode", "loopback", "--passphrase", "", "--quick-generate-key"]
    if not (
        gpg(*generate, "contract <contract@example.invalid>", "ed25519", "sign", "1d")
        and gpg(*generate, "other <other@example.invalid>", "ed25519", "sign", "1d")
        and gpg(*generate, "sub <sub@example.invalid>", "ed25519", "cert", "1d")
        and run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "sshcur", "-f", pv / "sshcur"])
        and run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "stranger", "-f", pv / "stranger"])
    ):
        pytest.fail("could not generate the provenance fixture's keys (gpg --quick-generate-key or ssh-keygen failed)")
    fpr = fingerprint("contract")
    fpr2 = fingerprint("other")
    fpr3 = fingerprint("sub@example.invalid")
    # The third key certifies only and signs with a subkey, the common layout.
    gpg("--pinentry-mode", "loopback", "--passphrase", "", "--quick-add-key", fpr3, "ed25519", "sign", "1d")
    run(["git", "init", "-q", repo])
    git("config", "user.name", "contract")
    git("config", "user.email", "contract@example.invalid")
    git("config", "gpg.format", "openpgp")
    git("config", "user.signingkey", fpr)
    k.mkdir(parents=True)
    c.mkdir(parents=True)
    write(c / "contract.asc", gpg("--armor", "--export", fpr).out + "\n")
    write(k / "a.md", "---\ntype: Service\n---\n")
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "base")
    write(k / "a.md", confirmed("contract"))
    git("commit", "-q", "-S", "-am", "confirm")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "pass a confirmation signed by the curator on file")
    # A confirmation is the whole event, not its `by:` line: re-dating an
    # existing one, in a flow-style layout or a block one, is a claim by that
    # curator; moving the concept is not, since events are keyed by its id.
    replace_in(k / "a.md", "2026-09-17T00:00:00Z", "2026-09-18T00:00:00Z")
    git("commit", "-q", "--no-gpg-sign", "-am", "redated, unsigned")
    expect("HEAD~1", 1, "is unsigned", "report a re-dated confirmation nobody signed")
    replace_in(k / "a.md", "2026-09-18T00:00:00Z", "2026-09-19T00:00:00Z")
    git("commit", "-q", "-S", "-am", "redated by its curator")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "pass a re-dated confirmation its curator signed")
    # One curator confirming two concepts in one commit counts two, not one.
    write(k / "b.md", confirmed("contract"))
    write(k / "c.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "confirm two")
    expect("HEAD~1", 0, r"^OK - 2 concept\(s\) hold a person's record", "count each concept one commit confirms")
    git("reset", "-q", "--hard", "HEAD~1")
    write(
        k / "flow.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/flow\nverified: [{ by: human:contract, at: "2026-09-17T00:00:00Z" }]\n---\n',
    )
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "flow style, unsigned")
    expect("HEAD~1", 1, "is unsigned", "see a flow-style event that leaves no by: line in the diff")
    git("mv", k / "flow.md", k / "moved.md")
    git("commit", "-q", "--no-gpg-sign", "-m", "moved, unsigned")
    expect("HEAD~1", 0, r"^OK - 0 concept\(s\) hold a person's record", "let a confirmed concept move under its id without a new claim")
    write(k / "b.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "unsigned")
    expect("HEAD~1", 1, "is unsigned", "report an unsigned confirmation")
    write(k / "c.md", confirmed("nobody"))
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "nobody")
    expect("HEAD~1", 1, "no key on file", "report an id with no key on file")
    write(k / "c2.md", confirmed("../odd"))
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "odd id")
    expect("HEAD~1", 1, "not a login this gate can check", "refuse an id it cannot look up rather than skip it")
    write(k / "d.md", confirmed("contract"))
    git("add", "-A")
    git("-c", f"user.signingkey={fpr2}", "commit", "-q", "-S", "-m", "wrongkey")
    expect("HEAD~1", 1, "signed by another key", "report a confirmation signed by a key that is not that curator's")
    write(c / "other.asc", gpg("--armor", "--export", fpr2).out + "\n")
    write(k / "e.md", confirmed("other"))
    git("add", "-A")
    git("-c", f"user.signingkey={fpr2}", "commit", "-q", "-S", "-m", "key and own confirmation")
    expect("HEAD~1", 1, "same range", "refuse a curator's own key and their confirmation in one range")
    write(k / "f.md", confirmed("other"))
    git("add", "-A")
    git("-c", f"user.signingkey={fpr2}", "commit", "-q", "-S", "-m", "confirm after the key landed")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "pass a confirmation once that key landed in an earlier range")
    write(c / "sub.asc", gpg("--armor", "--export", fpr3).out + "\n")
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "subkey curator")
    write(k / "g.md", confirmed("sub"))
    git("add", "-A")
    git("-c", f"user.signingkey={fpr3}", "commit", "-q", "-S", "-m", "signed with the subkey")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "accept a signature made with a GPG signing subkey")
    shutil.copy(pv / "sshcur.pub", c / "sshcur.pub")
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "ssh curator")
    write(k / "h.md", confirmed("sshcur"))
    git("add", "-A")
    git("-c", "gpg.format=ssh", "-c", f"user.signingkey={pv / 'sshcur.pub'}", "commit", "-q", "-S", "-m", "ssh signed")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "accept an SSH signature by the key on file")
    write(k / "i.md", confirmed("sshcur"))
    git("add", "-A")
    git(
        "-c",
        "gpg.format=ssh",
        "-c",
        f"user.signingkey={pv / 'stranger.pub'}",
        "commit",
        "-q",
        "-S",
        "-m",
        "ssh by a stranger",
    )
    expect("HEAD~1", 1, "not by a key in sshcur.pub", "report an SSH signature by a key not on file for that id")
    shutil.copy(pv / "stranger.pub", c / "stranger.pub")
    write(k / "j.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "another key lands beside a confirmation")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "let another curator's key land beside a confirmation")
    # Only the frontmatter is a claim: an example event in a body code fence
    # is not, and a human `generated` record, which the curator's Correct
    # writes, is, whatever its layout.
    write(
        k / "fence.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/fence\n---\n\n```yaml\nverified:\n  - by: human:contract\n    at: "2026-09-17T00:00:00Z"\n```\n',
    )
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "example in a fence, unsigned")
    expect("HEAD~1", 0, r"^OK - 0 concept\(s\) hold a person's record", "ignore an example event in a body code fence")
    write(
        k / "gen.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/gen\ngenerated: { by: human:contract, at: "2026-09-17T00:00:00Z" }\n---\n',
    )
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "human generated, flow style, unsigned")
    expect("HEAD~1", 1, "is unsigned", "read a flow-style human generated record as a claim")
    # A flow verified/generated that spans lines is valid YAML every parser
    # reads, so the gate must see the event too: a block-only reader skipped
    # it and let an unsigned confirmation through.
    write(
        k / "mlflow.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/mlflow\nverified: [\n  { by: human:contract, at: "2026-09-17T00:00:00Z" }\n]\n---\n',
    )
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "multi-line flow sequence, unsigned")
    expect("HEAD~1", 1, "is unsigned", "see a human event in a flow sequence that spans lines")
    write(
        k / "mlgen.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/mlgen\ngenerated: {\n  by: human:contract,\n  at: "2026-09-17T00:00:00Z"\n}\n---\n',
    )
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "multi-line flow mapping, unsigned")
    expect("HEAD~1", 1, "is unsigned", "see a human generated record in a flow mapping that spans lines")
    # Names git would quote by default: a byte above 0x7f is read like any
    # other concept; a double quote is refused. Neither is silently dropped.
    write(k / "café.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "utf-8 name, signed")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "read a concept whose name holds a byte above 0x7f")
    write(k / 'qu"ote.md', confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "quoted name, unsigned")
    expect("HEAD~1", 1, "cannot read", "refuse a concept path git has to quote rather than pass it unread")
    # A merge that brings in a confirmation its curator signed claims nothing;
    # one that adds an event neither side held is a claim by whoever merged.
    trunk = git("rev-parse", "--abbrev-ref", "HEAD")
    git("checkout", "-q", "-b", "side")
    write(repo / "side.txt", "side\n")
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "side work")
    git("checkout", "-q", trunk)
    write(k / "m.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "-S", "-m", "confirmed on the trunk")
    git("checkout", "-q", "side")
    git("merge", "-q", "--no-gpg-sign", "--no-edit", trunk)
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "let a merge bring in a confirmation its curator signed")
    git("checkout", "-q", trunk)
    write(repo / "more.txt", "more\n")
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "unrelated on the trunk")
    git("checkout", "-q", "side")
    git("merge", "-q", "--no-commit", "--no-ff", trunk)
    write(k / "evil.md", confirmed("contract"))
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "evil merge")
    expect("HEAD~1", 1, "is unsigned", "read an event a merge adds that neither side held")
    git("checkout", "-q", trunk)
    # A person's record is never removed without that person: striking an
    # event out, or deleting the concept that carries it, is a claim its
    # curator signs. A person's generated record may give way to another
    # person's, the curator's Correct, which that person signs as their own;
    # it may not give way to a process's.
    write(k / "j.md", "---\ntype: Service\n---\n")
    git("commit", "-q", "--no-gpg-sign", "-am", "event struck out, unsigned")
    expect(
        "HEAD~1",
        1,
        "removes a confirmation by human:contract but is unsigned",
        "report a confirmation struck out by an unsigned commit",
    )
    write(k / "b.md", "---\ntype: Service\n---\n")
    git("commit", "-q", "-S", "-am", "event struck out by its curator")
    expect("HEAD~1", 0, r"^OK - 1 concept\(s\) hold a person's record", "pass a confirmation its own curator struck out and signed")
    git("rm", "-q", k / "d.md")
    git("commit", "-q", "--no-gpg-sign", "-m", "confirmed concept deleted, unsigned")
    expect(
        "HEAD~1",
        1,
        "removes a confirmation by human:contract but is unsigned",
        "report the deletion of a concept a person confirmed",
    )
    write(
        k / "gen.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/gen\ngenerated: { by: human:other, at: "2026-09-20T00:00:00Z" }\n---\n',
    )
    git("-c", f"user.signingkey={fpr2}", "commit", "-q", "-S", "-am", "corrected by another curator")
    expect(
        "HEAD~1",
        0,
        r"^OK - 1 concept\(s\) hold a person's record",
        "let one person's generated record give way to another's, signed by the second",
    )
    write(
        k / "gen.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/gen\ngenerated: { by: process:ktl-librarian, at: "2026-09-21T00:00:00Z" }\n---\n',
    )
    git("commit", "-q", "--no-gpg-sign", "-am", "restamped by a process, unsigned")
    expect(
        "HEAD~1",
        1,
        "removes a confirmation by human:other but is unsigned",
        "report a person's generated record replaced by a process's",
    )
    # A person may release the text they wrote to the librarian: ktl-curator's
    # send-back names process:ktl-curator in their generated record and keeps
    # the time. Only that person can sign the release.
    git("reset", "-q", "--hard", "HEAD~1")
    write(
        k / "gen.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/gen\ngenerated: { by: process:ktl-curator, at: "2026-09-20T00:00:00Z" }\n---\n',
    )
    git("commit", "-q", "-S", "-am", "released, signed by another curator")
    expect(
        "HEAD~1",
        1,
        "removes a confirmation by human:other but is signed by another key",
        "report a person's text released under another curator's signature",
    )
    git("-c", f"user.signingkey={fpr2}", "commit", "-q", "-S", "--amend", "-m", "released by the person who wrote it")
    expect(
        "HEAD~1",
        0,
        r"^OK - 1 concept\(s\) hold a person's record",
        "let a person release their own text to the curator's process, signed by them",
    )
    git("rm", "-rq", ".lokf/curators")
    git("commit", "-q", "-S", "-m", "nokeys")
    expect("HEAD~1", 0, r"^OK - 0 concept\(s\) hold a person's record", "read a range that deletes the keys and records nobody, and pass it")
    git("commit", "-q", "-S", "--allow-empty", "-m", "still no keys")
    expect("HEAD~1", 0, r"^skipped", "say so and pass with no .lokf/curators/")


@pytest.fixture
def unattended(tmp_path):
    """A committed bundle with a confirmed concept, one a person wrote, one its author released, one with a person's note, and a plain one."""
    uk = tmp_path / ".lokf" / "knowledge" / "x"
    write(
        uk / "confirmed.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/confirmed\nverified:\n  - by: human:ada\n    at: "2026-09-17T00:00:00Z"\n---\n\n# Overview\n\nConfirmed text.\n',
    )
    write(
        uk / "authored.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/authored\ngenerated:\n  by: human:ada\n  at: "2026-09-17T00:00:00Z"\n---\n\n# Overview\n\nWritten by a person.\n',
    )
    write(
        uk / "noted.md",
        "---\ntype: Service\nid: https://example.invalid/k/x/noted\n---\n\n# Overview\n\n## Open questions\n\n- 2026-09-17, human:ada: send this back\n",
    )
    write(
        uk / "released.md",
        '---\ntype: Service\nid: https://example.invalid/k/x/released\ngenerated:\n  by: process:ktl-curator\n  at: "2026-09-17T00:00:00Z"\nverified:\n  - by: human:ada\n    at: "2026-09-17T00:00:00Z"\nstatus: draft\n---\n\n# Overview\n\nWritten by a person, then released.\n\n## Open questions\n\n- 2026-09-18, human:ada: bring this up to date with its source\n',
    )
    write(uk / "plain.md", "---\ntype: Service\nid: https://example.invalid/k/x/plain\n---\n\n# Overview\n")
    git = Git(tmp_path)
    git.init()
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    return tmp_path


def append(path, text):
    write(path, read(path) + text)


UNATTENDED = [
    (
        "pass a change that edits a draft and a confirmed concept and touches no person's record",
        lambda uk: (
            append(uk / "plain.md", "\nA paragraph the librarian adds.\n"),
            append(uk / "confirmed.md", "\nAnother.\n"),
        ),
        0,
        r"^OK - the change against HEAD",
    ),
    (
        "refuse a person's event added in a flow layout no line pattern sees",
        lambda uk: write(
            uk / "plain.md",
            '---\ntype: Service\nid: https://example.invalid/k/x/plain\nverified: [{ by: human:ada, at: "2026-09-18T00:00:00Z" }]\n---\n\n# Overview\n',
        ),
        1,
        "x/plain: an unattended change adds or changes a confirmation by human:ada",
    ),
    (
        "refuse a person's event in a concept not yet tracked",
        lambda uk: write(
            uk / "new.md",
            '---\ntype: Service\nid: https://example.invalid/k/x/new\nverified:\n  - by: human:ada\n    at: "2026-09-18T00:00:00Z"\n---\n',
        ),
        1,
        "x/new: an unattended change adds or changes a confirmation by human:ada",
    ),
    (
        "refuse the deletion of a concept a person confirmed",
        lambda uk: (uk / "confirmed.md").unlink(),
        1,
        "x/confirmed: an unattended change removes a confirmation by human:ada",
    ),
    (
        "refuse a person's event re-dated",
        lambda uk: replace_in(uk / "confirmed.md", "2026-09-17T00:00:00Z", "2026-09-19T00:00:00Z"),
        1,
        "x/confirmed: an unattended change removes a confirmation by human:ada",
    ),
    (
        "refuse a note added in a person's name",
        lambda uk: append(uk / "noted.md", "- 2026-09-18, human:ada: looks right to me\n"),
        1,
        "noted.md: an unattended change adds a note in a person",
    ),
    (
        "refuse a person's note removed",
        lambda uk: write(
            uk / "noted.md", "---\ntype: Service\nid: https://example.invalid/k/x/noted\n---\n\n# Overview\n"
        ),
        1,
        "noted.md: an unattended change removes a person's note",
    ),
    (
        "refuse a change to text a person wrote",
        lambda uk: replace_in(uk / "authored.md", "Written by a person.", "Rewritten by an agent."),
        1,
        "authored.md: a person wrote this text, and an unattended change rewrites it",
    ),
    (
        "pass a process's own question added under text a person wrote",
        lambda uk: append(
            uk / "authored.md",
            "\n## Open questions\n\n- 2026-09-18, process:ktl-librarian: the source now says otherwise\n",
        ),
        0,
        r"^OK - the change against HEAD",
    ),
    (
        "pass a rewrite of text its author released on a send-back",
        lambda uk: (
            replace_in(uk / "released.md", "Written by a person, then released.", "Rewritten by the librarian."),
            replace_in(
                uk / "released.md",
                'by: process:ktl-curator\n  at: "2026-09-17T00:00:00Z"',
                'by: process:ktl-librarian\n  at: "2026-09-19T00:00:00Z"',
            ),
        ),
        0,
        r"^OK - the change against HEAD",
    ),
]


@pytest.mark.parametrize(("what", "change", "status", "want"), UNATTENDED, ids=[w for w, *_ in UNATTENDED])
def test_unattended_gate(unattended, what, change, status, want):
    change(unattended / ".lokf" / "knowledge" / "x")
    result = bash(PROVENANCE, "--unattended", cwd=unattended)
    assert result.rc == status and matches(result.out, want), (
        f"unattended gate did not {what} (exit {result.rc}): {result.out}"
    )


@pytest.fixture
def parity(tmp_path):
    """A committed draft with no event, for the layouts to be written over."""
    ppk = tmp_path / ".lokf" / "knowledge" / "x"
    write(tmp_path / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n")
    write(
        ppk / "c.md",
        "---\ntype: Service\nid: https://acme.example/knowledge/x/c\ntitle: C\nstatus: draft\n---\n\n# C\n",
    )
    git = Git(tmp_path)
    git.init()
    git("add", "-A")
    git("commit", "-q", "-m", "a draft with no event")
    return tmp_path


def concept_with(layout):
    return (
        f"---\ntype: Service\nid: https://acme.example/knowledge/x/c\ntitle: C\nstatus: draft\n{layout}\n---\n\n# C\n"
    )


def parser_sees_a_human(path):
    """What a YAML parser reads: a human actor on any `verified`, `generated` or `refuted` event."""
    text = read(path)
    front = text.split("\n---\n", 1)[0]
    front = front[4:] if front.startswith("---\n") else front
    try:
        data = yaml.safe_load(front) or {}
    except yaml.YAMLError:
        data = {}
    for key in ("verified", "generated", "refuted"):
        value = data.get(key) if isinstance(data, dict) else None
        for event in [value] if isinstance(value, dict) else value if isinstance(value, list) else []:
            if isinstance(event, dict) and str(event.get("by", "")).startswith("human:"):
                return True
    return False


LAYOUTS = [
    'verified:\n- by: human:ada\n  at: "2026-01-02T10:00:00Z"',
    'verified: [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]',
    'verified: [\n  { by: human:ada, at: "2026-01-02T10:00:00Z" }\n]',
    'generated: { by: human:ada, at: "2026-01-02T10:00:00Z" }',
    'generated: {\n  by: human:ada,\n  at: "2026-01-02T10:00:00Z"\n}',
    'verified:\n  - by: process:ktl-librarian\n    at: "2026-01-01T00:00:00Z"\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    "verified:\n  - by: human:ada\n    at: 2026-01-02T10:00:00+00:00",
    "verified: [ ]",
    'verified:\n  - by: process:ktl-librarian\n    at: "2026-01-01T00:00:00Z"',
    'verified:\n  - by: team:finance\n    at: "2026-01-01T00:00:00Z"',
    'verified: [{ by: Human:ada, at: "2026-01-02T10:00:00Z" }]',
    'verified:\n  -\n    by: human:ada\n    at: "2026-01-02T10:00:00Z"\n  -\n    by: process:x\n    at: "2026-01-02T10:00:00Z"',
    'verified: [\n  { at: "2026-01-02T10:00:00Z", by: human:ada }\n]',
    'verified:\n  - # a comment line opens the item\n    by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    '"verified": [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]',
    "'verified':\n  - by: human:ada\n    at: \"2026-01-02T10:00:00Z\"",
    '"verifie\\x64":\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified : [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]',
    '? verified\n: - by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    '<<: { verified: [{ by: human:ada, at: "2026-01-02T10:00:00Z" }] }',
    'revised: &who { by: human:ada, at: "2026-01-02T10:00:00Z" }\nverified:\n  - *who',
    'revised: &who { by: human:ada, at: "2026-01-02T10:00:00Z" }\nverified:\n  - <<: *who',
    'verified:\n  - "by": human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - "b\\x79": human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by : human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by: !!str human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - !!str by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by:\n      human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by: >-\n      human:ada\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by: "hum\\x61n:ada"\n    at: "2026-01-02T10:00:00Z"',
    'verified:\n  - by: "\\x68uman:ada/x"\n    at: "2026-01-02T10:00:00Z"',
    'verified: [ # ]\n  { by: human:ada, at: "2026-01-02T10:00:00Z" }\n]',
    'verified:\n  - &e { by: human:ada, at: "2026-01-02T10:00:00Z" }',
    '"generated": { by: human:ada, at: "2026-01-02T10:00:00Z" }',
    'verified: null',
    'verified: [{ by: process:x, at: "2026-01-02T10:00:00Z" },]',
    'verified:\n  - # a comment line opens the item\n    by: process:x\n    at: "2026-01-02T10:00:00Z"',
    'exclusions:\n  - resource: a\n    reason: b\n    by: human:ada',
    'revised:\n  by: human:ada\n  at: "2026-01-02T10:00:00Z"',
    # A comment in the first column once ended the block for the gate, and the event below it went unread.
    'verified:\n  - by: process:ktl-librarian\n    at: "2026-01-01T00:00:00Z"\n# a note in the first column\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    # A bracket inside a quoted value once closed the flow list for the gate, and the next line was read by no rule.
    'verified: [ { by: "process:ktl-librarian", at: "2026-01-01T00:00:00Z", revision: "W/]" },\n  { by: "human:ada", at: "2026-01-02T10:00:00Z" } ]',
    'generated: { by: "process:x", at: "2026-01-01T00:00:00Z", revision: "a}b" }\nverified:\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"',
    # A `refuted` event is read as a `verified` one is, with or without a time, and a `by:` inside its reason names nobody.
    'refuted:\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"\n    reason: The source says otherwise.',
    'refuted:\n  by: human:ada\n  reason: A single mapping with no time.',
    'refuted: [{ by: human:ada, reason: wrong }]',
    'refuted:\n  - by: process:acme-checker\n    at: "2026-01-02T10:00:00Z"\n    reason: A program says so.',
    'refuted:\n  - by: process:acme-checker\n    at: "2026-01-02T10:00:00Z"\n    reason: "quoted, by: human:ada"',
    "refuted:\n  - by: process:acme-checker\n    reason: 'by: human:ada'\n    at: \"2026-01-02T10:00:00Z\"",
]


@pytest.mark.parametrize("layout", LAYOUTS, ids=[f"layout {n}" for n in range(1, len(LAYOUTS) + 1)])
def test_the_gate_agrees_with_a_yaml_parser(parity, layout):
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, concept_with(layout))
    parser = parser_sees_a_human(path)
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    gate = result.rc != 0
    assert parser == gate, (
        f"the gate and a YAML parser disagree: the parser sees {'human' if parser else 'none'}, the gate sees {'human' if gate else 'none'} ({result.out})"
    )


HUMAN = 'verified:\n- by: human:ada\n  at: "2026-01-02T10:00:00Z"'

# Shapes the toolkit reads as frontmatter and a line reader cannot follow, each
# holding a person's event. They do not fit concept_with, and a parser run on
# the text between two bare "---" lines would not see them either, as the
# toolkit does.
BLOCK = 'type: Service\nid: https://acme.example/knowledge/x/c\ntitle: C\nstatus: draft\n'
EVENT = 'verified:\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"\n'
WHOLE_FILES = {
    "the block indented whole": '---\n  type: Service\n  verified:\n    - by: human:ada\n      at: "2026-01-02T10:00:00Z"\n---\n\n# C\n',
    "one flow mapping": '---\n{type: Service, verified: [{by: human:ada, at: "2026-01-02T10:00:00Z"}]}\n---\n\n# C\n',
    "a bare carriage return": f"---\n{BLOCK}note: x\rverified:\r  - by: human:ada\n---\n\n# C\n",
    "U+2028": f"---\n{BLOCK}note: x{chr(0x2028)}verified:{chr(0x2028)}  - by: human:ada\n---\n\n# C\n",
    "U+0085": f"---\n{BLOCK}note: x{chr(0x85)}verified:{chr(0x85)}  - by: human:ada\n---\n\n# C\n",
    "a space after the opener": f"--- \n{BLOCK}{EVENT}---\n\n# C\n",
    "a blank line before the opener": f"\n---\n{BLOCK}{EVENT}---\n\n# C\n",
    "an indented opener": f"  ---\n{BLOCK}{EVENT}---\n\n# C\n",
    "text before the opener": f"note\n---\n{BLOCK}{EVENT}---\n\n# C\n",
    "carriage returns alone": f"---\n{BLOCK}{EVENT}---\n\n# C\n".replace("\n", "\r"),
}


@pytest.mark.parametrize("shape", WHOLE_FILES)
def test_the_gate_refuses_frontmatter_it_cannot_read(parity, shape):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", WHOLE_FILES[shape].encode("utf-8"))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the gate passed {shape}: {result.out}"


def test_a_log_with_rules_is_not_refused_as_frontmatter_it_cannot_read(parity):
    write(parity / ".lokf" / "knowledge" / "log.md", "# Change Log\n\n---\n\n## 2026-01-02\n\n---\n")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 0, f"the gate refused a log that holds two rules: {result.out}"


def test_the_signed_form_refuses_frontmatter_it_cannot_read(parity):
    """A commit needs no key to be refused here, so the test needs no gpg."""
    write(parity / ".lokf" / "curators" / ".gitkeep", "")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "the curators folder")
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with('"verified": [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]'))
    git("add", "-A")
    git("commit", "-q", "-m", "an event in a quoted key")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the signed form passed a quoted key: {result.out}"


# A tab inside a quoted value: a parser reads it as part of the value, and a row of the gate is cut at its tabs.
TABBED = {
    "an id that ends in a tab": ('id: "https://acme.example/knowledge/x/c\t"', 'by: human:ada\n    at: "2026-01-02T10:00:00Z"'),
    "an id that carries another name": ('id: "https://acme.example/knowledge/x/c\tbob"', 'by: human:ada\n    at: "2026-01-02T10:00:00Z"'),
    "a revision that carries a cell": ("id: https://acme.example/knowledge/x/c", 'by: human:ada\n    at: "2026-01-02T10:00:00Z"\n    revision: "x\tgenerated"'),
    "a time that carries a cell": ("id: https://acme.example/knowledge/x/c", 'by: human:ada\n    at: "2026-01-02T10:00:00Z\tx"'),
}


def tabbed(repo, shape):
    """Two commits nobody signed: the concept with the id of the shape, then the person's event on it."""
    ident, event = TABBED[shape]
    path = repo / ".lokf" / "knowledge" / "x" / "c.md"
    write(repo / ".lokf" / "curators" / ".gitkeep", "")
    write(path, f"---\ntype: Service\n{ident}\ntitle: C\nstatus: draft\n---\n\n# C\n")
    git = Git(repo)
    git("add", "-A")
    git("commit", "-q", "-m", "the concept, with no event")
    write(path, f"---\ntype: Service\n{ident}\ntitle: C\nstatus: draft\nverified:\n  - {event}\n---\n\n# C\n")
    git("add", "-A")
    git("commit", "-q", "-m", "an event by a person, unsigned")


@pytest.mark.parametrize("shape", TABBED)
def test_a_tab_inside_a_value_does_not_hide_a_person_s_event_from_the_signed_form(parity, shape):
    """The row of an event is cut at its tabs to find the actor, so a tab inside the id or the revision once moved the actor out of its cell, and the gate found nobody to check. A commit needs no key to be refused here, so the test needs no gpg."""
    tabbed(parity, shape)
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out and "OK -" not in result.out, f"the signed form passed {shape}: {result.out}"
    assert "human:bob" not in result.out, f"the signed form took a name from inside a value: {result.out}"


@pytest.mark.parametrize("shape", TABBED)
def test_a_tab_inside_a_value_does_not_hide_a_person_s_event_from_the_registrar(parity, tmp_path, shape):
    tabbed(parity, shape)
    result, output = registrar_step(parity, tmp_path)
    assert "frontmatter this gate cannot read" in result.out, f"the registrar job read past {shape}: {result.out}"
    assert "verdict=ok" not in output, f"the registrar job backed an event it could not place: {output}"


FORGED = '---\ntype: Service\nid: https://acme.example/knowledge/x/f\nverified:\n  - by: human:ada\n    at: "2026-01-02T10:00:00Z"\n---\n'


def test_a_concept_that_is_a_link_is_refused_in_the_signed_form(parity):
    """The toolkit reads the link's target, a plain confirmation no reader here would see."""
    write(parity / ".lokf" / "curators" / ".gitkeep", "")
    write(parity / "docs" / "forged.md", FORGED)
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "a file outside the bundle")
    os.symlink("../../../docs/forged.md", parity / ".lokf" / "knowledge" / "x" / "f.md")
    git("add", "-A")
    git("commit", "-q", "-m", "a concept that is a link onto it")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0 and "symbolic link" in result.out, f"the signed form passed a link: {result.out}"


def test_a_concept_that_is_a_link_is_refused_in_the_unattended_form(parity):
    write(parity / "docs" / "plain.md", "plain\n")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "a file outside the bundle")
    os.symlink("../../../docs/plain.md", parity / ".lokf" / "knowledge" / "x" / "f.md")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "symbolic link" in result.out, f"the unattended form passed a link: {result.out}"


def test_the_doorway_link_is_no_link_the_gate_refuses(parity):
    os.symlink(".lokf/knowledge", parity / "knowledge_bundle")
    assert bash(PROVENANCE, "--unattended", cwd=parity).rc == 0
    write(parity / ".lokf" / "curators" / ".gitkeep", "")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "the doorway")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 0, f"the signed form refused the doorway: {result.out}"


def test_a_doorway_pointed_elsewhere_is_refused(parity):
    os.symlink("docs", parity / "knowledge_bundle")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "symbolic link" in result.out, f"the gate passed a doorway that leaves the bundle: {result.out}"


def test_a_sidecar_moved_behind_a_link_is_refused(parity):
    """A link at `.lokf` takes every path under it out of what the script lists."""
    write(parity / ".lokf" / "curators" / ".gitkeep", "")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "the curators folder")
    write(parity / "elsewhere" / "knowledge" / "x" / "f.md", FORGED)
    shutil.rmtree(parity / ".lokf")
    os.symlink("elsewhere", parity / ".lokf")
    git("add", "-A")
    git("commit", "-q", "-m", "the sidecar behind a link")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0 and "symbolic link" in result.out, f"the signed form passed a moved sidecar: {result.out}"


def test_a_bundle_pointed_elsewhere_is_refused(parity):
    write(parity / ".lokf" / "curators" / ".gitkeep", "")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "the curators folder")
    write(parity / "docs" / "x" / "f.md", FORGED)
    shutil.rmtree(parity / ".lokf" / "knowledge")
    os.symlink("../docs", parity / ".lokf" / "knowledge")
    git("add", "-A")
    git("commit", "-q", "-m", "the bundle behind a link")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0 and "symbolic link" in result.out, f"the signed form passed a moved bundle: {result.out}"


def test_a_range_that_deletes_the_keys_has_not_opted_out(parity):
    write(parity / ".lokf" / "curators" / "ada.pub", "ssh-ed25519 AAAA ada\n")
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "a curator's key")
    shutil.rmtree(parity / ".lokf" / "curators")
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN))
    git("add", "-A")
    git("commit", "-q", "-m", "no keys, and a confirmation")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc != 0, f"the signed form skipped a range that deletes the keys: {result.out}"


def keyed(repo):
    """The repository with one curator's key on file, committed, so the signed form checks and does not skip."""
    write(repo / ".lokf" / "curators" / "ada.pub", "ssh-ed25519 AAAA ada\n")
    git = Git(repo)
    git("add", "-A")
    git("commit", "-q", "-m", "a curator's key")
    return git


def test_a_commit_with_no_parent_is_read_like_any_other(parity):
    """A history merged in from elsewhere starts at a commit with no parent, which git lists nothing for unless asked."""
    git = keyed(parity)
    base = git("rev-parse", "HEAD")
    git("checkout", "-q", "--orphan", "elsewhere")
    git("rm", "-rqf", ".")
    write(parity / ".lokf" / "knowledge" / "x" / "d.md", concept_with(HUMAN).replace("/x/c", "/x/d"))
    git("add", "-A")
    git("commit", "-q", "-m", "a root commit that types a confirmation")
    git("checkout", "-q", "main")
    git("merge", "-q", "--allow-unrelated-histories", "--no-edit", "elsewhere")
    result = bash(PROVENANCE, base, "HEAD", cwd=parity)
    assert result.rc == 1 and "confirmation by human:ada" in result.out, f"the gate did not read a commit with no parent: {result.out}"


def test_a_shallow_clone_is_not_checked_as_if_it_were_whole(parity, tmp_path_factory):
    git = keyed(parity)
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN))
    git("add", "-A")
    git("commit", "-q", "-m", "a confirmation")
    shallow = tmp_path_factory.mktemp("shallow") / "clone"
    assert run(["git", "clone", "-q", "--depth", "1", f"file://{parity}", str(shallow)]).rc == 0
    result = bash(PROVENANCE, "HEAD", "HEAD", cwd=shallow)
    assert result.rc == 2 and "shallow" in result.out, f"the gate checked a shallow clone: {result.out}"


def test_keys_behind_a_link_are_not_the_repository_s_own(parity):
    """A range that makes the keys folder a link onto a folder it adds would supply a key and vouch with it in one step."""
    git = keyed(parity)
    base = git("rev-parse", "HEAD")
    write(parity / "docs" / "keys" / "eve.pub", "ssh-ed25519 BBBB eve\n")
    shutil.rmtree(parity / ".lokf" / "curators")
    os.symlink("../docs/keys", parity / ".lokf" / "curators")
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN.replace("human:ada", "human:eve")))
    git("add", "-A")
    git("commit", "-q", "-m", "keys behind a link, and a confirmation")
    result = bash(PROVENANCE, base, "HEAD", cwd=parity)
    assert result.rc == 1 and "is a symbolic link" in result.out, f"the gate took keys from behind a link: {result.out}"


@pytest.fixture
def subfolder(tmp_path):
    """A repository whose sidecar sits in svc/, with its own copy of the gate, a key on file and a committed draft."""
    side = tmp_path / "svc"
    write(side / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n")
    write(side / ".lokf" / "knowledge" / "x" / "c.md", concept_with("generated:\n  by: process:ktl-librarian\n  at: \"2026-01-01T00:00:00Z\""))
    write(side / ".lokf" / "curators" / "ada.pub", "ssh-ed25519 AAAA ada\n")
    write(side / ".lokf" / "scripts" / "knowledge-provenance.sh", read(PROVENANCE))
    git = Git(tmp_path)
    git.init()
    git("add", "-A")
    git("commit", "-q", "-m", "a sidecar in a subfolder")
    return tmp_path


def test_a_sidecar_in_a_subfolder_is_read_from_its_folder_or_by_its_own_copy(subfolder):
    """The gate once stopped, and before that skipped or passed, whatever changed in a sidecar below the top folder."""
    side = subfolder / "svc"
    write(side / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN))
    result = bash(PROVENANCE, "--unattended", cwd=side)
    assert result.rc == 1 and "adds or changes a confirmation by human:ada" in result.out, f"the unattended form missed the event: {result.out}"
    own = side / ".lokf" / "scripts" / "knowledge-provenance.sh"
    result = bash(own, "--unattended", cwd=subfolder)
    assert result.rc == 1 and "adds or changes a confirmation by human:ada" in result.out, f"the sidecar's own copy, run from the top, missed it: {result.out}"
    git = Git(subfolder)
    git("commit", "-q", "-am", "an unsigned confirmation")
    for cwd, script in ((side, PROVENANCE), (subfolder, own)):
        result = bash(script, "HEAD~1", "HEAD", cwd=cwd)
        assert result.rc == 1 and "confirmation by human:ada but is unsigned" in result.out, f"the signed form passed an unsigned confirmation ({cwd}): {result.out}"
    git("rm", "-rq", "svc/.lokf/curators")
    git("commit", "-q", "-m", "keys gone")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=side)
    assert result.rc == 0 and "OK - 0 concept(s) hold" in result.out, f"the keys were not read under the prefix: {result.out}"


def test_a_sidecar_the_gate_cannot_find_is_not_passed(tmp_path):
    """With no .lokf/ above the working directory and the gate not in one, it stops and says why."""
    write(tmp_path / "svc" / "README.md", "no sidecar here\n")
    git = Git(tmp_path)
    git.init()
    git("add", "-A")
    git("commit", "-q", "-m", "no sidecar")
    for form in (["--unattended"], ["HEAD", "HEAD"]):
        result = bash(PROVENANCE, *form, cwd=tmp_path / "svc")
        assert result.rc == 2 and "no bundle at" in result.out, f"the gate passed a repository with no bundle ({form}): {result.out}"


def test_the_gate_passes_nothing_when_a_tool_it_reads_with_is_missing(parity, tmp_path_factory):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN))
    tools = tmp_path_factory.mktemp("tools")
    for name in ("bash", "git", "awk", "sort", "cut", "sed", "grep", "mktemp"):
        os.symlink(shutil.which(name), tools / name)
    result = bash(PROVENANCE, "--unattended", cwd=parity, env={"PATH": str(tools)})
    assert result.rc == 2 and "comm is required" in result.out, f"the gate ran without comm: {result.out}"


def test_a_repository_that_never_had_keys_is_still_a_stated_skip(parity):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(HUMAN))
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "a confirmation, with no curators folder")
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 0 and "skipped" in result.out, f"the signed form did not skip: {result.out}"


def test_a_repaired_spelling_is_reported_as_a_removal_in_the_unattended_form(parity):
    """A process may not repair it: only a person can say what the block held."""
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, concept_with('"verified": [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]'))
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "an event in a quoted key")
    write(path, concept_with(""))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "could not read" in result.out, f"the gate let a process remove what it could not read: {result.out}"


REWRITES = [
    ('"verified": [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]', '"verified": [{ by: human:mallory, at: "2026-01-02T10:00:00Z" }]'),
    ('verified:\n  - "by": human:ada', 'verified:\n  - "by": human:mallory'),
    ("x: &a human:ada\nverified:\n  - by: *a", "x: &a human:mallory\nverified:\n  - by: *a"),
]


def forge_inside_the_unreadable(repo, before, after):
    """Hold a spelling the reader cannot follow on the base, then change only what it says."""
    path = repo / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, concept_with(before))
    git = Git(repo)
    git("add", "-A")
    git("commit", "-q", "-m", "a spelling already merged")
    write(path, concept_with(after))
    return git


@pytest.mark.parametrize(("before", "after"), REWRITES, ids=["quoted key", "quoted by", "alias"])
def test_an_edit_inside_unreadable_frontmatter_is_refused_unattended(parity, before, after):
    forge_inside_the_unreadable(parity, before, after)
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the gate passed an edit it could not read: {result.out}"


@pytest.mark.parametrize(("before", "after"), REWRITES, ids=["quoted key", "quoted by", "alias"])
def test_an_edit_inside_unreadable_frontmatter_is_refused_when_signed(parity, before, after):
    write(parity / ".lokf" / "curators" / "someone.pub", "")
    git = forge_inside_the_unreadable(parity, before, after)
    base = git("rev-parse", "HEAD").strip()
    git("add", "-A")
    git("commit", "-q", "-m", "an edit inside it")
    result = bash(PROVENANCE, base, "HEAD", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the signed form passed an edit it could not read: {result.out}"


@pytest.mark.parametrize(("before", "after"), REWRITES, ids=["quoted key", "quoted by", "alias"])
def test_an_edit_inside_unreadable_frontmatter_is_refused_by_the_registrar(parity, tmp_path, before, after):
    git = forge_inside_the_unreadable(parity, before, after)
    git("add", "-A")
    git("commit", "-q", "-m", "an edit inside it")
    result, output = registrar_step(parity, tmp_path)
    assert "frontmatter this gate cannot read" in result.out, f"the registrar job passed an edit it could not read: {result.out}"
    assert "verdict=ok" not in output, f"the registrar job backed an edit it could not read: {output}"


def test_a_body_edit_under_unreadable_frontmatter_passes(parity):
    """Only what a parser could read as frontmatter is carried, so a wording change costs nothing."""
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    forge_inside_the_unreadable(parity, REWRITES[0][0], REWRITES[0][0])
    write(path, read(path) + "\nA further line of body.\n")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 0, f"the gate refused a body edit: {result.out}"


def test_a_tab_in_a_plain_event_is_still_read_as_a_space(parity):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with('verified:\n  - by:\thuman:mallory\n    at: "2026-01-02T10:00:00Z"'))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert "human:mallory" in result.out, f"the gate did not read a tabbed event: {result.out}"


def test_a_readable_event_beside_an_unreadable_one_is_still_read(parity):
    forge_inside_the_unreadable(parity, 'x: &a y\nverified:\n  - by: *a', 'x: &a y\nverified:\n  - by: *a\n  - by: human:mallory\n    at: "2026-01-02T10:00:00Z"')
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "human:mallory" in result.out, f"the gate lost a plain event: {result.out}"


def program(text, start):
    """The awk program of human_events() in a file, a line each, with no indent and no comment line."""
    body = text[text.index(start) :]
    body = body[: body.index("\n", body.index("END {"))]
    return [line.strip() for line in body.split("\n") if line.strip() and not line.strip().startswith("#")]


def test_the_registrar_reads_events_as_the_forge_free_gate_does():
    """The two copies are one reader: a shape one of them refuses and the other reads would be a way past the gate."""
    gate = program(read(PROVENANCE), 'awk -v path="$1"')
    job = program(read(WORKFLOWS / "knowledge-registrar.yaml"), 'awk -v path="$1"')
    assert gate == job, "knowledge-registrar.yaml and knowledge-provenance.sh read events differently"


def test_the_gate_flags_an_unsigned_human_event_behind_a_byte_order_mark(parity):
    """A reader that keys on a bare "---" first line sees neither the frontmatter nor the event, though every YAML parser strips the mark."""
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, BOM + concept_with(HUMAN).encode("utf-8"))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0, f"the gate missed an unsigned human event behind a byte order mark: {result.out}"


def test_the_gate_flags_an_unsigned_human_event_in_crlf_line_endings(parity):
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, concept_with(HUMAN).replace("\n", "\r\n"))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0, f"the gate missed an unsigned human event in CRLF line endings: {result.out}"


def registrar_step(repo, tmp_path, base="HEAD~1", reviews=(), commits=(), gh_fails=False):
    """Run the provenance job's check on base..HEAD, with a gh stub that applies the job's `--jq` to canned reviews and commits."""
    jobs = yaml.safe_load(read(WORKFLOWS / "knowledge-registrar.yaml"))["jobs"]
    step = next(s for s in jobs["provenance"]["steps"] if s.get("id") == "check")
    bin_dir = tmp_path / "stub-bin"
    write(bin_dir / "reviews.json", json.dumps(list(reviews)))
    write(bin_dir / "commits.json", json.dumps(list(commits)))
    write(
        bin_dir / "gh",
        "#!/bin/sh\n"
        "# gh api <path> --paginate --jq <program>\n"
        f"here='{bin_dir}'\n"
        + ("exit 1\n" if gh_fails else "")
        + 'command -v jq >/dev/null 2>&1 || exit 0\n'
        'case "$2" in\n'
        '  */reviews) jq -r "$5" "$here/reviews.json" ;;\n'
        '  */commits) jq -r "$5" "$here/commits.json" ;;\n'
        "  *) exit 1 ;;\n"
        "esac\n",
    )
    (bin_dir / "gh").chmod(0o755)
    script = write(tmp_path / "step.sh", "set -euo pipefail\n" + step["run"])
    output = tmp_path / "github-output"
    git = Git(repo)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "BASE_SHA": git("rev-parse", base).strip(),
        "HEAD_SHA": git("rev-parse", "HEAD").strip(),
        "PR_NUMBER": "1",
        "ATTEST_ENV": "",
        "GITHUB_REPOSITORY": "acme/repo",
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "github-summary"),
    }
    result = bash(script, cwd=repo, env=env)
    return result, read(output) if output.exists() else ""


def test_the_registrar_job_refuses_a_concept_that_is_a_link(parity, tmp_path):
    write(parity / "docs" / "forged.md", FORGED)
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "a file outside the bundle")
    os.symlink("../../../docs/forged.md", parity / ".lokf" / "knowledge" / "x" / "f.md")
    git("add", "-A")
    git("commit", "-q", "-m", "a concept that is a link onto it")
    result, _ = registrar_step(parity, tmp_path)
    assert result.rc != 0 and "symbolic links" in result.out, f"the registrar job passed a link: {result.out}"


def test_the_registrar_job_does_not_back_frontmatter_it_cannot_read(parity, tmp_path):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with('"verified": [{ by: human:ada, at: "2026-01-02T10:00:00Z" }]'))
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "an event in a quoted key")
    result, output = registrar_step(parity, tmp_path)
    assert "frontmatter this gate cannot read" in result.out, f"the registrar job read past a quoted key: {result.out}"
    assert "verdict=ok" not in output, f"the registrar job backed what it could not read: {output}"


@pytest.mark.parametrize("actor", ["process:ktl-librarian", "team:finance", "acme-agent/2.1"])
def test_the_registrar_job_passes_a_change_with_no_person_in_it(parity, tmp_path, actor):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept_with(f'verified:\n  - by: {actor}\n    at: "2026-01-02T10:00:00Z"'))
    git = Git(parity)
    git("add", "-A")
    git("commit", "-q", "-m", "an event by no person")
    result, output = registrar_step(parity, tmp_path)
    assert result.rc == 0 and "verdict=ok" in output, f"the registrar job refused an event by {actor}: {result.out}"


# ---- who stands behind an event, and which concept it belongs to ----

needs_jq = pytest.mark.skipif(not have("jq"), reason="jq not installed locally - CI has it")
ADA = "2026-01-02T10:00:00Z"


def concept(name, events="", ident=None):
    """A concept at x/<name>.md with its own id, and the events given."""
    ident = ident or f"https://acme.example/knowledge/x/{name}"
    return f"---\ntype: Service\nid: {ident}\ntitle: {name}\nstatus: draft\n{events}---\n\n# {name}\n"


def by_ada(at=ADA):
    return f'verified:\n  - by: human:ada\n    at: "{at}"\n'


def commit(git, repo, message, files=None, remove=()):
    """Write the files given under the bundle's x/ folder, remove the others, commit, and give the commit's sha."""
    for name, content in (files or {}).items():
        write(repo / ".lokf" / "knowledge" / "x" / name, content)
    for name in remove:
        (repo / ".lokf" / "knowledge" / "x" / name).unlink()
    git("add", "-A")
    git("commit", "-q", "-m", message)
    return git("rev-parse", "HEAD").strip()


def listed(sha, verified=True, committer="ada", author="ada"):
    """One commit as GitHub lists it for a pull request."""
    return {
        "sha": sha,
        "commit": {"verification": {"verified": verified}},
        "committer": {"login": committer} if committer else None,
        "author": {"login": author} if author else None,
    }


def review(who, state, sha):
    return {"user": {"login": who}, "state": state, "commit_id": sha}


@needs_jq
@pytest.mark.parametrize(
    ("committer", "author", "backed"),
    [
        ("ada", "ada", True),
        ("ada", "mallory", True),
        ("mallory", "ada", False),
        ("web-flow", "ada", True),
        ("web-flow", "mallory", False),
        (None, "ada", False),
    ],
    ids=["her own commit", "she signed another's work", "another signed in her name", "in the browser", "another in the browser", "no account signed"],
)
def test_the_registrar_job_reads_who_signed_from_the_committer(parity, tmp_path, committer, author, backed):
    """GitHub verifies the committer's signature, and the author is a name anyone may type."""
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, True, committer, author)])
    assert ("verdict=ok" in output) == backed, f"committer {committer}, author {author}: {result.out}"
    assert backed or "signed by" in result.out, result.out


@needs_jq
def test_the_registrar_job_does_not_back_an_unverified_commit(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, False)])
    assert result.rc != 0 and "verdict=unbacked" in output, result.out


@needs_jq
def test_the_registrar_job_backs_an_approval_of_the_concept_as_it_stands(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    result, output = registrar_step(parity, tmp_path, reviews=[review("ada", "APPROVED", sha)], commits=[listed(sha, False, "bob", "bob")])
    assert result.rc == 0 and "verdict=ok" in output and "as they approved it" in result.out, result.out


@needs_jq
def test_an_approval_given_before_the_confirmation_was_pushed_backs_nothing(parity, tmp_path):
    """A person who approved an earlier head saw no confirmation in their name."""
    git = Git(parity)
    before = commit(git, parity, "a change she approved", {"d.md": concept("d")})
    sha = commit(git, parity, "a confirmation in her name, pushed afterwards", {"c.md": concept("c", by_ada())})
    result, output = registrar_step(
        parity, tmp_path, base="HEAD~2", reviews=[review("ada", "APPROVED", before)], commits=[listed(before, False, "bob", "bob"), listed(sha, False, "bob", "bob")]
    )
    assert result.rc != 0 and "verdict=unbacked" in output and "stale" in result.out, result.out


@needs_jq
def test_an_approval_stands_when_a_later_commit_leaves_the_concept_alone(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    later = commit(git, parity, "another concept, afterwards", {"d.md": concept("d")})
    result, output = registrar_step(
        parity, tmp_path, base="HEAD~2", reviews=[review("ada", "APPROVED", sha)], commits=[listed(sha, False, "bob", "bob"), listed(later, False, "bob", "bob")]
    )
    assert result.rc == 0 and "verdict=ok" in output, result.out


@needs_jq
def test_an_approval_does_not_cover_a_later_edit_of_the_concept(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    later = commit(git, parity, "the confirmed text, edited afterwards", {"c.md": concept("c", by_ada()) + "\nA claim she never saw.\n"})
    result, output = registrar_step(
        parity, tmp_path, base="HEAD~2", reviews=[review("ada", "APPROVED", sha)], commits=[listed(sha, False, "bob", "bob"), listed(later, False, "bob", "bob")]
    )
    assert "verdict=ok" not in output and "stale" in result.out, result.out


@needs_jq
@pytest.mark.parametrize("last", ["CHANGES_REQUESTED", "DISMISSED"])
def test_an_approval_a_person_took_back_backs_nothing(parity, tmp_path, last):
    git = Git(parity)
    sha = commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    reviews = [review("ada", "APPROVED", sha), review("ada", last, sha)]
    result, output = registrar_step(parity, tmp_path, reviews=reviews, commits=[listed(sha, False, "bob", "bob")])
    assert "verdict=ok" not in output, result.out


@needs_jq
def test_the_registrar_job_reads_a_commit_with_no_parent(parity, tmp_path):
    """A history merged in from elsewhere starts at a commit with no parent. One signed commit of hers must not back what that commit types in her name."""
    git = Git(parity)
    base = git("rev-parse", "HEAD").strip()
    hers = commit(git, parity, "a confirmation ada signed", {"c.md": concept("c", by_ada())})
    git("checkout", "-q", "--orphan", "elsewhere")
    git("rm", "-rqf", ".")
    forged = commit(git, parity, "a root commit that types a confirmation", {"f.md": concept("f", by_ada("2026-01-03T10:00:00Z"))})
    git("checkout", "-q", "main")
    git("merge", "-q", "--allow-unrelated-histories", "--no-edit", "elsewhere")
    merge = git("rev-parse", "HEAD").strip()
    commits = [listed(hers), listed(forged, False, "mallory", "ada"), listed(merge, False, "mallory", "mallory")]
    result, output = registrar_step(parity, tmp_path, base=base, commits=commits)
    assert result.rc != 0 and "verdict=unbacked" in output and forged[:8] in result.out, result.out


MOVES = {
    "an id that differs by a quote": "https://acme.example/knowledge/x/c'",
    "the same id": "https://acme.example/knowledge/x/c",
    "an id of its own": "https://acme.example/knowledge/x/d",
}


@needs_jq
@pytest.mark.parametrize("ident", MOVES.values(), ids=MOVES.keys())
def test_the_registrar_job_reads_a_confirmation_moved_into_another_concept(parity, tmp_path, ident):
    """The event leaves the concept ada confirmed and turns up in one nobody confirmed."""
    git = Git(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    sha = commit(git, parity, "her event, moved", {"c.md": concept("c"), "d.md": concept("d", by_ada(), ident)})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, False, "mallory", "mallory")])
    assert result.rc != 0 and "verdict=unbacked" in output and "human:ada" in result.out, result.out


@needs_jq
@pytest.mark.parametrize("ident", MOVES.values(), ids=MOVES.keys())
def test_the_registrar_job_reads_a_confirmation_copied_into_another_concept(parity, tmp_path, ident):
    git = Git(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    sha = commit(git, parity, "her event, copied", {"c.md": concept("c", by_ada()) + "\nTouched.\n", "d.md": concept("d", by_ada(), ident)})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, False, "mallory", "mallory")])
    assert result.rc != 0 and "verdict=unbacked" in output and "human:ada" in result.out, result.out


def test_the_registrar_job_passes_a_renamed_concept(parity, tmp_path):
    """A rename claims nothing: the concept keeps its id and its events."""
    git = Git(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    commit(git, parity, "renamed", {"renamed.md": concept("c", by_ada())}, remove=["c.md"])
    result, output = registrar_step(parity, tmp_path)
    assert result.rc == 0 and "verdict=ok" in output, result.out


def test_the_registrar_job_passes_nothing_when_github_does_not_answer(parity, tmp_path):
    git = Git(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    result, output = registrar_step(parity, tmp_path, gh_fails=True)
    assert result.rc != 0 and "verdict=ok" not in output and "unreadable" in result.out, result.out


@pytest.mark.parametrize("ident", MOVES.values(), ids=MOVES.keys())
def test_the_signed_form_reads_a_confirmation_moved_into_another_concept(parity, ident):
    git = keyed(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    commit(git, parity, "her event, moved", {"c.md": concept("c"), "d.md": concept("d", by_ada(), ident)})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "confirmation by human:ada but is unsigned" in result.out, result.out


@pytest.mark.parametrize("ident", MOVES.values(), ids=MOVES.keys())
def test_the_signed_form_reads_a_confirmation_copied_into_another_concept(parity, ident):
    """The copy sits in a commit that touches the concept ada confirmed, so both concepts are read."""
    git = keyed(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    commit(git, parity, "her event, copied", {"c.md": concept("c", by_ada()) + "\nTouched.\n", "d.md": concept("d", by_ada(), ident)})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "adds or changes a confirmation by human:ada but is unsigned" in result.out, result.out


def test_the_signed_form_passes_a_renamed_concept(parity):
    git = keyed(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    commit(git, parity, "renamed", {"renamed.md": concept("c", by_ada())}, remove=["c.md"])
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 0, result.out


@pytest.mark.parametrize("ident", MOVES.values(), ids=MOVES.keys())
def test_an_unattended_change_may_not_move_a_confirmation_into_another_concept(parity, ident):
    git = Git(parity)
    commit(git, parity, "a confirmation by ada", {"c.md": concept("c", by_ada())})
    x = parity / ".lokf" / "knowledge" / "x"
    write(x / "c.md", concept("c"))
    write(x / "d.md", concept("d", f'verified: [{{ by: human:ada, at: "{ADA}" }}]\n', ident))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and "adds or changes a confirmation by human:ada" in result.out, result.out


def test_an_actor_is_read_whole_and_never_as_a_pattern_of_file_names(parity):
    git = keyed(parity)
    commit(git, parity, "an event by nobody a forge could list", {"c.md": concept("c", 'verified:\n  - by: human:*\n    at: "2026-01-02T10:00:00Z"\n')})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "human:*, which is not a login" in result.out, result.out


ODD_IDS = {
    "a second id line": "id: https://acme.example/knowledge/x/c\nid: https://acme.example/knowledge/x/d",
    "an escape in the id": 'id: "https://acme.example/knowledge/x/\\x63"',
    "a quote left open": 'id: "https://acme.example/knowledge/x/c',
    "a doubled quote": "id: 'https://acme.example/knowledge/x/''c'",
    "a comment beside the id": "id: https://acme.example/knowledge/x/c # the service",
    "a tag on the id": "id: !!str https://acme.example/knowledge/x/c",
    "a folded id": "id: >-\n  https://acme.example/knowledge/x/c",
}


@pytest.mark.parametrize("spelling", ODD_IDS.values(), ids=ODD_IDS.keys())
def test_an_id_the_gate_cannot_take_whole_makes_the_concept_unreadable(parity, spelling):
    """The id keys every event of its concept, so the gate reads it as a parser does or not at all."""
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", f"---\ntype: Service\n{spelling}\ntitle: C\nstatus: draft\n---\n\n# C\n")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the gate read {spelling!r}: {result.out}"


@pytest.mark.parametrize("spelling", ['"https://acme.example/knowledge/x/c"', "'https://acme.example/knowledge/x/c'", "https://acme.example/knowledge/x/c"])
def test_a_quoted_id_is_the_id_it_holds(parity, spelling):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", f"---\ntype: Service\nid: {spelling}\ntitle: C\nstatus: draft\n---\n\n# C\n")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 0, result.out


# ---- a person's refutation is held as a person's confirmation is ----

GRACE = "2026-01-05T09:00:00Z"


def by_grace(reason="The source gives 30 days.", at=GRACE):
    return f'refuted:\n  - by: human:grace\n    at: "{at}"\n    reason: {reason}\n'


def test_an_unattended_change_may_not_add_a_person_s_refutation(parity):
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", by_grace()))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and f"x/c: an unattended change adds or changes a refutation by human:grace ({GRACE})" in result.out, result.out
    assert "confirmation" not in result.out, result.out


def test_an_unattended_change_may_not_add_a_person_s_refutation_with_no_time(parity):
    """LOKF does not require a time on a refutation, so the gate does not need one to read the person."""
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", "refuted:\n  by: human:grace\n  reason: It is wrong.\n"))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and "adds or changes a refutation by human:grace" in result.out, result.out


@pytest.mark.parametrize(
    ("after", "want"),
    [
        (concept("c"), "x/c: an unattended change removes a refutation by human:grace"),
        (concept("c", by_grace("The source gives 14 days.")), "x/c: an unattended change adds or changes a refutation by human:grace"),
        (concept("c", by_grace(at="2026-01-06T09:00:00Z")), "x/c: an unattended change adds or changes a refutation by human:grace"),
        (None, "x/c: an unattended change removes a refutation by human:grace"),
    ],
    ids=["struck out", "its reason reworded", "its time moved", "its concept deleted"],
)
def test_an_unattended_change_may_not_change_or_remove_a_person_s_refutation(parity, after, want):
    git = Git(parity)
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace())})
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    if after is None:
        path.unlink()
    else:
        write(path, after)
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and want in result.out, result.out


def test_a_concept_left_unreadable_is_not_said_to_lose_its_events(parity):
    """The gate cannot tell a removed event from one that it no longer reads. It says that it cannot read the concept, and does not add that the change removes the person's refutation."""
    git = Git(parity)
    commit(git, parity, "a refutation by grace and a confirmation by ada", {"c.md": concept("c", by_grace() + by_ada())})
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", by_grace(r'"The source gives 30 days \U0001F600"') + by_ada()))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and "x/c: an unattended change writes frontmatter this gate cannot read" in result.out, result.out
    assert "removes" not in result.out, result.out


def test_an_unattended_change_may_edit_a_refuted_concept_and_record_a_program_s_refutation(parity):
    """An edit ends a refutation and leaves the event in the file, so the librarian's fix touches no person's record."""
    git = Git(parity)
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace())})
    x = parity / ".lokf" / "knowledge" / "x"
    write(x / "c.md", concept("c", by_grace() + 'generated:\n  by: process:ktl-librarian\n  at: "2026-01-09T00:00:00Z"\n') + "\nThe corrected text.\n")
    write(x / "d.md", concept("d", 'refuted:\n  - by: process:acme-checker\n    at: "2026-01-09T00:00:00Z"\n    reason: The queue is gone.\n'))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 0, result.out


@pytest.mark.parametrize(
    "reason",
    ["reason: |\n      It is wrong.\n", "reason: >-\n      It is wrong.\n", 'reason: "It is\n      wrong."\n', "reason:\n      It is wrong.\n"],
    ids=["a literal block", "a folded block", "a quoted value on two lines", "a value below its key"],
)
def test_a_reason_the_gate_cannot_read_on_one_line_makes_the_concept_unreadable(parity, reason):
    """Convention 10 keeps a reason on one line. A reader that took the first line of a longer one would pass a change to the rest."""
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", f'refuted:\n  - by: human:grace\n    at: "{GRACE}"\n    {reason}'))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, result.out


UNREAD = {
    "a line feed": r'"It is\nwrong."',
    "a code point": r'"Caf\u00e9 is wrong."',
    "a character above U+FFFF": r'"Wrong: \U0001F600"',
    "a letter that is no escape": r'"It is \wrong."',
    "text after double quotes": '"It is" wrong.',
    "text after single quotes": "'It is' wrong.",
    "a comment with no space before it": '"It is wrong."# a note',
}


@pytest.mark.parametrize("spelling", UNREAD)
def test_an_escape_the_gate_does_not_read_or_text_after_the_closing_quote_makes_the_concept_unreadable(parity, spelling):
    r"""The gate reads `\"`, `\\`, `\/` and `\t` as a parser does. It does not guess at another escape, or at text that follows the closing quote: it says that it cannot read the concept."""
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", by_grace(UNREAD[spelling])))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "x/c: an unattended change writes frontmatter this gate cannot read" in result.out, f"the gate read {spelling}: {result.out}"


def test_an_escape_the_gate_does_not_read_is_not_read_as_its_letter(parity):
    """A reader that dropped the backslash would take `"a\nb"` and `"anb"` for the same words, and pass a change from one to the other."""
    git = Git(parity)
    commit(git, parity, "a reason with an escape", {"c.md": concept("c", by_grace(r'"a\nb"'))})
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", by_grace('"anb"')))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and "x/c: an unattended change adds or changes a refutation by human:grace" in result.out, result.out


@pytest.mark.parametrize(
    ("written", "rewritten"),
    [
        ('"The limit is wrong."', "The limit is wrong."),
        ("'The limit is wrong.'", "The limit is wrong."),
        ("The limit is wrong.  # a note", "The limit is wrong."),
        ('"It says \\"10\\", the source says 20."', "It says \"10\", the source says 20."),
        ('"Wrong: it says \\"10\\"."', "'Wrong: it says \"10\".'"),
        ('"The limit isn\'t: 10."', "'The limit isn\'\'t: 10.'"),
        ('"See C:\\\\limits."', "See C:\\limits."),
        ('"20"', "'20'"),
        ('"The limit is wrong."  # a note', "The limit is wrong."),
        ("'The limit is wrong.' # a note", '"The limit is wrong."'),
        ('"The limit\tis wrong."', '"The limit\\tis wrong."'),
        ('"and\\/or"', "and/or"),
    ],
    ids=[
        "double to none", "single to none", "a comment dropped", "escaped quotes to none", "double to single", "a quote doubled", "a backslash", "a number in quotes",
        "a comment after double quotes", "a comment after single quotes", "a tab to its escape", "an escaped slash",
    ],
)
def test_a_reason_in_other_quotes_is_the_same_reason(parity, written, rewritten):
    """The curator skill has the reason written in double quotes, and the pen writes the frontmatter back with quotes only where YAML needs them."""
    git = Git(parity)
    before, after = by_grace(written), by_grace(rewritten)
    assert yaml.safe_load(before) == yaml.safe_load(after), "the pair does not hold the same words"
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", before)})
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", after) + "\nThe corrected text.\n")
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 0, result.out


@pytest.mark.parametrize(
    ("written", "reworded"),
    [('"The limit is 10."', "The limit is 20."), ('"a\\\\b"', "ab"), ("'it''s'", "its"), ('"x # y"', "x # y"), ('"a\\tb"', "atb"), ('"a"  # b', '"a  # b"')],
    ids=["a number", "a backslash", "an apostrophe", "a cut at the comment", "a tab escape", "a comment moved into the quotes"],
)
def test_a_reason_with_other_words_is_a_change_in_any_quotes(parity, written, reworded):
    git = Git(parity)
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace(written))})
    write(parity / ".lokf" / "knowledge" / "x" / "c.md", concept("c", by_grace(reworded)))
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc == 1 and "adds or changes a refutation by human:grace" in result.out, result.out


AT = f'at: "{GRACE}"'
HIDDEN = {
    "a doubled quote in a flow mapping": f"  - {{by: human:grace, {AT}, reason: 'x'', by: process:bot, reason: ''y'}}",
    "an escaped quote in a flow mapping": f'  - {{by: human:grace, {AT}, reason: "x\\", by: process:bot, reason: \\"y"}}',
    "a comma in a quoted flow value": f"  - {{by: human:grace, {AT}, reason: 'x, by: process:bot, reason: y'}}",
    "an escaped quote at the line's end": f'  - by: human:grace\n    {AT}\n    reason: "x \\"\n    by: process:bot\n    revision: a"',
    "a doubled quote at the line's end": f"  - by: human:grace\n    {AT}\n    reason: 'x ''\n    by: process:bot\n    revision: a'",
    "a plain value that runs on": f"  - by: human:grace\n    {AT}\n    reason: x\n      by:process:bot",
    "a mapping below the reason": f"  - by: human:grace\n    {AT}\n    reason:\n      by: process:bot",
    "a mapping below the revision": f"  - by: human:grace\n    {AT}\n    reason: x\n    revision:\n      by: process:bot",
}


@pytest.mark.parametrize("spelling", HIDDEN)
def test_a_reason_cannot_hide_the_person_who_refuted(parity, spelling):
    """A parser reads a person in each of these. A reader that takes text inside a value for a key reads the program that the text names, and passes the event."""
    path = parity / ".lokf" / "knowledge" / "x" / "c.md"
    write(path, concept("c", f"refuted:\n{HIDDEN[spelling]}\n"))
    assert parser_sees_a_human(path), "a parser reads no person here, so the case tests nothing"
    result = bash(PROVENANCE, "--unattended", cwd=parity)
    assert result.rc != 0 and "cannot read" in result.out, f"the gate passed {spelling}: {result.out}"


def test_the_signed_form_holds_a_person_s_refutation_to_that_person_s_key(parity):
    git = keyed(parity)
    commit(git, parity, "a refutation in her name", {"c.md": concept("c", by_grace().replace("grace", "ada"))})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "adds or changes a refutation by human:ada but is unsigned" in result.out, result.out
    commit(git, parity, "her refutation, struck out", {"c.md": concept("c")})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "removes a refutation by human:ada but is unsigned" in result.out, result.out
    commit(git, parity, "a refutation by a person with no key", {"c.md": concept("c", by_grace())})
    result = bash(PROVENANCE, "HEAD~1", "HEAD", cwd=parity)
    assert result.rc == 1 and "a refutation by human:grace, who has no key on file" in result.out, result.out


@needs_jq
def test_the_registrar_job_holds_a_person_s_refutation_to_that_person(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace())})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, True, "grace", "grace")])
    assert result.rc == 0 and "verdict=ok" in output and "their own refutation" in result.out, result.out
    result, output = registrar_step(parity, tmp_path / "another", commits=[listed(sha, True, "mallory", "mallory")])
    assert result.rc != 0 and "verdict=unbacked" in output and "a refutation by human:grace" in result.out, result.out
    result, output = registrar_step(parity, tmp_path / "approved", reviews=[review("grace", "APPROVED", sha)], commits=[listed(sha, False, "bob", "bob")])
    assert result.rc == 0 and "verdict=ok" in output, result.out


@needs_jq
def test_the_registrar_job_needs_the_person_to_remove_or_reword_their_refutation(parity, tmp_path):
    git = Git(parity)
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace())})
    sha = commit(git, parity, "the reason, reworded by another", {"c.md": concept("c", by_grace("Reworded."))})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, True, "mallory", "mallory")])
    assert result.rc != 0 and "verdict=unbacked" in output and "human:grace" in result.out, result.out
    sha = commit(git, parity, "the refutation, struck out by another", {"c.md": concept("c")})
    result, output = registrar_step(parity, tmp_path / "gone", commits=[listed(sha, True, "mallory", "mallory")])
    assert result.rc != 0 and "verdict=unbacked" in output and "a refutation by human:grace" in result.out, result.out


@needs_jq
def test_the_registrar_job_reads_the_words_of_a_reason_and_not_its_quotes(parity, tmp_path):
    """The librarian's fix of a refuted concept writes the reason back in other quotes, and needs no word from the person who refuted it."""
    git = Git(parity)
    commit(git, parity, "a refutation by grace", {"c.md": concept("c", by_grace('"The source gives 30 days."'))})
    sha = commit(git, parity, "the librarian's fix", {"c.md": concept("c", by_grace()) + "\nThe corrected text.\n"})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, True, "mallory", "mallory")])
    assert result.rc == 0 and "verdict=ok" in output, result.out


@needs_jq
def test_the_registrar_job_refuses_a_person_hidden_in_a_reason(parity, tmp_path):
    git = Git(parity)
    sha = commit(git, parity, "a refutation in another's name", {"c.md": concept("c", "refuted:\n" + HIDDEN["a doubled quote in a flow mapping"] + "\n")})
    result, output = registrar_step(parity, tmp_path, commits=[listed(sha, True, "mallory", "mallory")])
    assert result.rc != 0 and "frontmatter this gate cannot read" in result.out, f"the registrar job passed it: {result.out}"


@needs_jq
def test_the_registrar_job_passes_a_refutation_by_a_program(parity, tmp_path):
    git = Git(parity)
    commit(git, parity, "a refutation by a program", {"c.md": concept("c", 'refuted:\n  - by: process:acme-checker\n    reason: The queue is gone.\n')})
    result, output = registrar_step(parity, tmp_path)
    assert result.rc == 0 and "verdict=ok" in output, result.out
