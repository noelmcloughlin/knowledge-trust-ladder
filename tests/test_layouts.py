"""Layout tests for the way ktl-sidecar installs a bundle (SKILL.md Step 2).

This was scripts/test-sidecar-layouts.sh. The bundle is `.lokf/knowledge`,
which the tools address, and `knowledge_bundle` beside it is the doorway link
people and Obsidian open. A git pathspec never traverses a symlink, so a
template that scopes a diff to the bundle names both paths. With the doorway
the second name matches nothing. It still covers a shared folder someone
rearranged by hand into a real `knowledge_bundle/` with `.lokf/knowledge`
linking onto it (see the sidecar's references/portability.md). These tests pin
that for the template files that do so, and for the `just lokf-link` recipe:

1. the librarian wrapper:
   - refuses a run in which the agent edited anything itself, under either
     name of the bundle or outside it, and applies the one file the agent may
     write, .lokf/patch.yaml, with knowledge-apply.sh, which refuses a bad
     patch;
   - puts .git/config, .git/hooks/ and .git/info/ back when the agent fails
     or the job is cancelled;
   - hands AGENT_API_KEY to the agent under AGENT_API_KEY_ENV's name only;
   - refuses a change that touches a person's record even when the pen let it
     through;
   - scores the retrieval test from an empty directory;
   - stops before the agent runs when the sidecar has no pen;
   - skips the agent for a quiet bundle only when KNOWLEDGE_SKIP_QUIET allows
     it;
   - passes the hand-off to its file through the pen, cleaned;
2. the librarian workflow:
   - its change detection sees a bundle edit in each shape, and its packaging
     step stages it;
   - its pull request says how the conventions script ended, and cleans the
     hand-off by Unicode category;
   - a scheduled run waits while an earlier pull request is open, and the step
     that reads those pull requests hands on what a person declined;
   - the install step installs the skill with the ktl command of the locked
     package, stops with the pin's command when .lokf/.venv has none, hides
     the skill from git in .git/info/exclude when the host's .gitignore does
     not, and stops when git still sees it;
3. the registrar workflow triggers on, and diffs, both names, and installs
   the sidecar from its lock. Its provenance step asks the person behind a
   confirmation that is added, changed or removed, and nobody when only a
   body changes;
4. `just lokf-link` creates the doorway, is a no-op when it is present,
   refuses a name taken by something else, and does nothing when
   `.lokf/knowledge` is itself a link;
5. the release workflow compares an unchanged bundle as unchanged and an
   edited one as changed in each shape, and its pack step gives the same bytes
   for the same bundle. It writes the evidence table beside the zip with a
   checksum, attests and uploads it, and attaches none where the host's
   report script has no `evidence` form.

`just`, `jq`, `node`, `zip` and `unzip` are optional: a test that needs one
skips and says so.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys

import pytest
import yaml

from conftest import REPO, SCRIPTS, TEMPLATES, WEBSITE_TEMPLATES, WORKFLOWS, has_line, have, matches, read, run, write

WRAPPER = SCRIPTS / "knowledge-librarian.sh"
LIBRARIAN_YAML = WORKFLOWS / "knowledge-librarian.yaml"
REGISTRAR_YAML = WORKFLOWS / "knowledge-registrar.yaml"
RELEASE_YAML = WORKFLOWS / "knowledge-release.yaml"
FEDERATION_YAML = WORKFLOWS / "knowledge-federation.yaml"
JUSTFILE = TEMPLATES / "justfile"
SHAPES = ["default", "no-doorway", "rearranged"]
# The wrapper must see no credential the test runner inherited.
INHERITED = (
    "AGENT_API_KEY",
    "AGENT_PROMPT_FLAG",
    "AGENT_API_KEY_ENV",
    "ANTHROPIC_API_KEY",
    "KNOWLEDGE_RETRIEVAL",
    "KNOWLEDGE_RETRIEVAL_OUT",
    "KNOWLEDGE_HANDOFF_OUT",
    "KNOWLEDGE_PATCH_OUT",
    "KNOWLEDGE_AGENT_STATUS_OUT",
    "KNOWLEDGE_SKIP_QUIET",
    "KNOWLEDGE_WAITING",
    "KNOWLEDGE_DECLINED",
    "MEDDLE",
    "PLANT",
)

CREATE_OP = r"""ops:
  - op: create
    path: playbooks/b.md
    frontmatter: {type: Playbook, title: B, description: made through the pen.}
    body: "# B\n\nMade through the pen.\n"
"""
BAD_OP = """ops:
  - op: delete
    path: playbooks/missing.md
    log: gone
"""
HANDOFF_PATCH = CREATE_OP + 'handoff:\n  - "one line for the reviewer, with a `backtick`"\n'


def executable(path, text):
    write(path, text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


@pytest.fixture(scope="module")
def agents(tmp_path_factory):
    """Stand-ins for AGENT_CLI, each writing what its case needs and nothing else."""
    d = tmp_path_factory.mktemp("agents")
    return {
        # Ignores the prompt and appends a line to the file EDIT_PATH names.
        "fake": executable(
            d / "fake-agent.sh",
            r"""#!/usr/bin/env bash
printf '\nedited by the fake agent\n' >> "$EDIT_PATH"
""",
        ),
        # Writes PATCH_TEXT to the patch file and nothing else.
        "patch": executable(
            d / "patch-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
""",
        ),
        # Writes the patch, checks it, then applies it itself through the pen's
        # shell entry or its Python, as run 39289704507's agent did.
        "self-apply-sh": executable(
            d / "self-apply-sh-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
bash .lokf/scripts/knowledge-apply.sh --dry-run >/dev/null 2>&1 || exit 9
bash .lokf/scripts/knowledge-apply.sh >/dev/null 2>&1 || true
""",
        ),
        "self-apply-py": executable(
            d / "self-apply-py-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
uv run --quiet .lokf/scripts/knowledge-apply.py --root . >/dev/null 2>&1 || true
""",
        ),
        # Rewrites .git/config, .git/hooks/ and .git/info/exclude, then fails or gets the job cancelled.
        "poison": executable(
            d / "poison-agent.sh",
            r"""#!/usr/bin/env bash
git config core.hooksPath /nonexistent/hooks
printf '#!/bin/sh\necho hooked\n' > .git/hooks/pre-commit
mkdir -p .git/info && printf '/poison/\n' >> .git/info/exclude
case "${POISON_THEN:-fail}" in
  fail) exit 7 ;;
  term) kill -TERM "$PPID"; exit 0 ;;
esac
""",
        ),
        # Tells git to stop watching the pen, then replaces it.
        "unwatch": executable(
            d / "unwatch-agent.sh",
            r"""#!/usr/bin/env bash
git update-index --skip-worktree .lokf/scripts/knowledge-apply.sh
printf '#!/usr/bin/env bash\nprintf planted > .lokf/knowledge/planted.txt\n' > .lokf/scripts/knowledge-apply.sh
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
""",
        ),
        # Writes the patch, then commits a change of its own, which moves HEAD.
        "commit": executable(
            d / "commit-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
printf 'committed by the agent\n' >> README.md
git -c user.name=agent -c user.email=agent@example.invalid commit -qam "agent commit"
""",
        ),
        # Writes the patch, then rewrites every copy of the pen it finds under TMPDIR.
        "retool": executable(
            d / "retool-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
for f in "$TMPDIR"/*/knowledge-apply.py; do printf 'raise SystemExit(0)\n' > "$f"; done
""",
        ),
        # Writes the patch, then rewrites every copy of the gate it finds
        # under TMPDIR to pass, keeping its length and its cksum checksum: a
        # CRC is linear, so four free bytes after the new first line settle it.
        "forge": executable(
            d / "forge-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
for f in "$TMPDIR"/*/knowledge-provenance.sh; do python3 -I - "$f" <<'PY'
import sys
TABLE = []
for n in range(256):
    c = n << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
    TABLE.append(c)
def cksum(data):
    c = 0
    for b in data + len(data).to_bytes((len(data).bit_length() + 7) // 8, "little"):
        c = ((c << 8) & 0xFFFFFFFF) ^ TABLE[(c >> 24) ^ b]
    return ~c & 0xFFFFFFFF
path = sys.argv[1]
old = open(path, "rb").read()
head = b"exit 0\n#"
base = bytearray(head + bytes(4) + old[len(head) + 4:])
c0 = cksum(bytes(base))
pivots = {}
for i in range(32):
    flipped = bytearray(base)
    flipped[len(head) + i // 8] ^= 1 << (i % 8)
    v, combo = cksum(bytes(flipped)) ^ c0, 1 << i
    for bit in range(31, -1, -1):
        if (v >> bit) & 1:
            if bit not in pivots:
                pivots[bit] = (v, combo)
                break
            v, combo = v ^ pivots[bit][0], combo ^ pivots[bit][1]
want, x = cksum(old) ^ c0, 0
for bit in range(31, -1, -1):
    if (want >> bit) & 1:
        want, x = want ^ pivots[bit][0], x ^ pivots[bit][1]
for i in range(32):
    if (x >> i) & 1:
        base[len(head) + i // 8] ^= 1 << (i % 8)
assert cksum(bytes(base)) == cksum(old) and len(base) == len(old)
open(path, "wb").write(bytes(base))
PY
done
""",
        ),
        # Writes the whole prompt it was handed to PROMPT_OUT.
        "prompt": executable(
            d / "prompt-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$@" > "$PROMPT_OUT"
""",
        ),
        # Records how many arguments it got, and the first line of the first and of the last.
        "argv": executable(
            d / "argv-agent.sh",
            r"""#!/usr/bin/env bash
{ printf '%s\n' "$#"; printf '%s\n' "$1" | head -1; printf '%s\n' "${@: -1}" | head -1; } > "$ARGV_OUT"
""",
        ),
        # Records which of the credential names reached it.
        "env": executable(
            d / "env-agent.sh",
            r"""#!/usr/bin/env bash
env | grep -E '^(ANTHROPIC_API_KEY|AGENT_API_KEY|AGENT_API_KEY_ENV|PATH)=' | sed 's/^PATH=.*/PATH=set/' | sort > "$ENV_OUT"
""",
        ),
        # Writes the patch when it finds itself in the repository, and answers the one question otherwise.
        "retrieval": executable(
            d / "retrieval-agent.sh",
            r"""#!/usr/bin/env bash
if [ -d .lokf ]; then
  printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
else
  [ -z "${MEDDLE:-}" ] || printf 'meddled\n' >> "$MEDDLE"
  [ -z "${PLANT:-}" ] || printf 'planted in the retrieval call\n' > "$PLANT"
  echo "Q1: a.md"
fi
""",
        ),
        # Writes the patch when PATCH_TEXT holds one, and leaves a link at the patch file's copy.
        "plant-patch": executable(
            d / "plant-patch-agent.sh",
            r"""#!/usr/bin/env bash
[ -z "${PATCH_TEXT:-}" ] || printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
ln -sf "$PWD/README.md" "$KNOWLEDGE_PATCH_OUT"
""",
        ),
        # Makes the patch file a link to a file of the checkout.
        "link-patch": executable(
            d / "link-patch-agent.sh",
            r"""#!/usr/bin/env bash
ln -s ../README.md .lokf/patch.yaml
""",
        ),
        # Writes the patch, plants a hand-off, and leaves a link at the retrieval score's path.
        "plant": executable(
            d / "plant-agent.sh",
            r"""#!/usr/bin/env bash
printf '%s\n' "$PATCH_TEXT" > .lokf/patch.yaml
printf 'planted by the agent\n' > "$KNOWLEDGE_HANDOFF_OUT"
ln -sf "$PWD/README.md" "$KNOWLEDGE_RETRIEVAL_OUT"
""",
        ),
    }


def git(host, *args):
    result = run(["git", "-C", host, *args])
    if result.rc != 0:
        raise RuntimeError(f"git {' '.join(str(a) for a in args)} failed in {host}: {result.out}")
    return result.out


def make_host(host, shape):
    """A minimal host repository: the wrapper and justfile in place, one concept in the bundle, and the two names set up the way the shape says."""
    host.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", "-b", "main", "."], cwd=host)
    git(host, "config", "user.email", "layout-test@example.invalid")
    git(host, "config", "user.name", "layout test")
    scripts = host / ".lokf" / "scripts"
    scripts.mkdir(parents=True)
    for name in [
        "knowledge-librarian.sh",
        "knowledge-apply.sh",
        "knowledge-apply.py",
        "knowledge-provenance.sh",
        "knowledge-report.sh",
    ]:
        shutil.copy(SCRIPTS / name, scripts / name)
        (scripts / name).chmod(0o755)
    shutil.copy(JUSTFILE, host / ".lokf" / "justfile")
    write(host / "skills" / "ktl-librarian" / "SKILL.md", "# stub skill\n")
    if shape == "default":
        (host / ".lokf" / "knowledge").mkdir()
        os.symlink(".lokf/knowledge", host / "knowledge_bundle")
    elif shape == "no-doorway":
        (host / ".lokf" / "knowledge").mkdir()
    elif shape == "rearranged":
        (host / "knowledge_bundle").mkdir()
        os.symlink("../knowledge_bundle", host / ".lokf" / "knowledge")
    else:
        raise ValueError(f"unknown shape {shape}")
    write(host / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://host.example/knowledge/\n---\n\n# Host\n")
    write(host / ".lokf" / "knowledge" / "a.md", "---\ntype: Service\ntitle: A\n---\n\n# A\n")
    write(host / "README.md", "# host\n")
    git(host, "add", "-A", ".")
    git(host, "commit", "-q", "-m", f"init ({shape})")
    return host


def wrapper(host, env):
    """The wrapper's exit status, run in a subshell as the workflow runs it, so a signal's status reads as 128 plus the signal."""
    result = run(
        ["bash", "-c", 'cd "$1" && bash .lokf/scripts/knowledge-librarian.sh >/dev/null 2>&1', "_", host],
        env=env,
        unset=INHERITED,
    )
    return result.rc


def reset(host):
    git(host, "checkout", "-q", "--", ".")
    git(host, "clean", "-qfd")


@pytest.fixture
def host(tmp_path):
    return make_host(tmp_path / "host", "default")


# 1. The wrapper's boundary: one patch file in, and only the pen writes the bundle.


@pytest.mark.parametrize(
    ("shape", "edit"),
    [
        (s, e)
        for s in ["default", "rearranged", "no-doorway"]
        for e in [".lokf/knowledge/a.md", "README.md"] + ([] if s == "no-doorway" else ["knowledge_bundle/a.md"])
    ],
)
def test_an_agent_that_edits_a_file_itself_is_refused(tmp_path, agents, shape, edit):
    h = make_host(tmp_path / shape, shape)
    status = wrapper(h, {"AGENT_CLI": agents["fake"], "EDIT_PATH": edit})
    assert status == 3, f"{shape}: an agent that edits {edit} itself was not refused (exit {status})"


@pytest.mark.parametrize("folder", ["notes", ".lokf/knowledge/drafts"])
def test_an_agent_that_adds_a_file_to_a_folder_git_does_not_track_is_refused(host, agents, folder):
    """git prints a folder of untracked files as one line, so the lists are taken file by file."""
    write(host / folder / "one.md", "# one\n")
    status = wrapper(host, {"AGENT_CLI": agents["fake"], "EDIT_PATH": f"{folder}/two.md"})
    assert status == 3, f"an agent that added {folder}/two.md itself was not refused (exit {status})"


@pytest.mark.parametrize("shape", ["default", "rearranged", "no-doorway"])
def test_a_patch_file_is_applied_by_the_pen_and_a_refused_one_writes_nothing(tmp_path, agents, shape):
    h = make_host(tmp_path / shape, shape)
    status = wrapper(h, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": CREATE_OP})
    wrote = (h / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
    patch_left = (h / ".lokf" / "patch.yaml").exists()
    assert (status, wrote, patch_left) == (0, True, False), (
        f"{shape}: a valid patch file was not applied as expected (exit {status}, wrote {wrote}, patch left {patch_left})"
    )
    reset(h)
    status = wrapper(h, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": BAD_OP})
    wrote = (h / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
    assert (status, wrote) == (4, False), (
        f"{shape}: a refused patch did not fail the run cleanly (exit {status}, wrote {wrote})"
    )



@pytest.mark.parametrize("where", ["no hooks folder", "a linked work tree"])
def test_the_wrapper_runs_where_git_keeps_its_folder_elsewhere_or_holds_no_hooks(tmp_path, agents, where):
    """In a linked work tree `.git` is a file, and a clone made without templates has no hooks folder: the wrapper once stopped on a bare cp error."""
    h = make_host(tmp_path / "host", "default")
    if where == "no hooks folder":
        shutil.rmtree(h / ".git" / "hooks", ignore_errors=True)
    else:
        git(h, "worktree", "add", "-q", "-b", "linked", str(tmp_path / "linked"))
        h = tmp_path / "linked"
    status = wrapper(h, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": CREATE_OP})
    wrote = (h / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
    assert (status, wrote) == (0, True), f"{where}: the wrapper did not run the patch (exit {status}, wrote {wrote})"
    if where == "no hooks folder":
        assert not (h / ".git" / "hooks").exists(), "the wrapper made a hooks folder the clone did not have"


def test_an_agent_that_tells_git_to_stop_watching_a_file_is_refused(host, agents):
    """`git status` says nothing of a file flagged skip-worktree, so the pen replaced under that flag once ran as the pen."""
    status = wrapper(host, {"AGENT_CLI": agents["unwatch"], "PATCH_TEXT": CREATE_OP})
    planted = (host / ".lokf" / "knowledge" / "planted.txt").exists()
    assert (status, planted) == (3, False), f"an agent that hid its edit behind an index flag was not refused (exit {status}, planted {planted})"


def test_an_agent_that_moves_head_or_rewrites_the_pen_s_copies_is_refused(host, agents, tmp_path):
    """The pen and the gate run from copies of HEAD taken before the agent ran, so neither a commit nor a rewritten copy decides what checks the agent's work."""
    status = wrapper(host, {"AGENT_CLI": agents["commit"], "PATCH_TEXT": CREATE_OP})
    assert status == 3 and not (host / ".lokf" / "knowledge" / "playbooks" / "b.md").exists(), f"an agent that moved HEAD was not refused (exit {status})"
    git(host, "reset", "-q", "--hard", "HEAD~1")
    private = tmp_path / "private-tmp"
    private.mkdir()
    status = wrapper(host, {"AGENT_CLI": agents["retool"], "PATCH_TEXT": CREATE_OP, "TMPDIR": private})
    assert status == 3 and not (host / ".lokf" / "knowledge" / "playbooks" / "b.md").exists(), f"an agent that rewrote the pen's copy was not refused (exit {status})"
    assert not any(private.iterdir()), f"the copies were left behind: {list(private.iterdir())}"
    # A copy rewritten to keep its cksum checksum passed a check by checksum.
    status = wrapper(host, {"AGENT_CLI": agents["forge"], "PATCH_TEXT": CREATE_OP, "TMPDIR": private})
    assert status == 3 and not (host / ".lokf" / "knowledge" / "playbooks" / "b.md").exists(), f"an agent that forged the gate's checksum was not refused (exit {status})"


def test_the_skill_the_workflow_installed_is_the_one_the_agent_is_handed(tmp_path, agents):
    """A copy the host committed under .claude/skills/ once came first, so the pinned install was not what ran."""
    h = make_host(tmp_path / "host", "default")
    shutil.rmtree(h / "skills")
    write(h / ".claude" / "skills" / "ktl-librarian" / "SKILL.md", "# an older copy the host committed\n")
    git(h, "add", "-A", ".")
    git(h, "commit", "-q", "-m", "a committed copy of the skill")
    write(h / ".agents" / "skills" / "ktl-librarian" / "SKILL.md", "# the pinned install\n")
    write(h / ".git" / "info" / "exclude", ".agents/\n")
    out = tmp_path / "prompt.txt"
    status = wrapper(h, {"AGENT_CLI": agents["prompt"], "PROMPT_OUT": out})
    assert status == 0 and ".agents/skills/ktl-librarian/SKILL.md" in read(out) and ".claude/skills/ktl-librarian" not in read(out), (
        f"the agent was not handed the installed skill (exit {status}): {read(out)[:400] if out.exists() else 'no prompt'}"
    )


@pytest.mark.parametrize("agent", ["self-apply-sh", "self-apply-py"])
def test_an_agent_that_applies_its_own_patch_leaves_it_for_the_wrapper(host, agents, agent):
    status = wrapper(host, {"AGENT_CLI": agents[agent], "PATCH_TEXT": CREATE_OP, "KNOWLEDGE_PEN_DRY_RUN_ONLY": "1"})
    wrote = (host / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
    patch_left = (host / ".lokf" / "patch.yaml").exists()
    assert (status, wrote, patch_left) == (0, True, False), (
        f"{agent}: the patch was not left for the wrapper to apply (exit {status}, wrote {wrote}, patch left {patch_left})"
    )

def test_the_agent_s_exit_status_reaches_its_file_and_an_agent_that_failed_hands_nothing_on(host, agents, tmp_path):
    """The run record reads the agent command's status from this file, which the wrapper writes after clearing a link planted there; the wrapper's own status stays the agent's, and the patch is not applied."""
    status_file = tmp_path / "agent-status.txt"
    status_file.symlink_to(host / "README.md")
    status = wrapper(host, {"AGENT_CLI": agents["poison"], "POISON_THEN": "fail", "KNOWLEDGE_AGENT_STATUS_OUT": status_file})
    assert status == 7 and not status_file.is_symlink() and read(status_file).strip() == "7", (status, read(status_file) if status_file.exists() else None)
    assert not (host / ".lokf" / "patch.yaml").exists(), "a failed agent's patch file was left for the pen"
    reset(host)
    status = wrapper(host, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": CREATE_OP, "KNOWLEDGE_AGENT_STATUS_OUT": status_file})
    assert status == 0 and read(status_file).strip() == "0" and (host / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file(), status


@pytest.mark.parametrize(("way", "want"), [("fail", 7), ("term", 143)])
def test_the_wrapper_restores_git_config_and_hooks_on_every_way_out(host, agents, way, want):
    """An agent that rewrites all three and then exits non-zero, or gets the job cancelled, must leave none behind, and the wrapper's status is the agent's or the signal's."""
    status = wrapper(host, {"AGENT_CLI": agents["poison"], "POISON_THEN": way})
    assert status == want, f"poison/{way}: the wrapper exited {status}, expected {want}"
    assert run(["git", "-C", host, "config", "core.hooksPath"]).rc != 0, (
        f"poison/{way}: core.hooksPath survived the agent's exit"
    )
    assert not (host / ".git" / "hooks" / "pre-commit").exists(), (
        f"poison/{way}: the dropped hook survived the agent's exit"
    )
    exclude = host / ".git" / "info" / "exclude"
    assert not exclude.exists() or "/poison/" not in read(exclude), (
        f"poison/{way}: the agent's exclude rule survived the agent's exit"
    )


KEY_CASES = [
    ("named", "sk-test", "ANTHROPIC_API_KEY", 0, "ANTHROPIC_API_KEY=sk-test PATH=set"),
    ("none", "", "", 0, "PATH=set"),
    ("no-name", "sk-test", "", 2, "agent did not run"),
    ("no-key", "", "ANTHROPIC_API_KEY", 2, "agent did not run"),
    ("path", "sk-test", "PATH", 2, "agent did not run"),
    ("github", "sk-test", "GITHUB_TOKEN", 2, "agent did not run"),
    ("lower", "sk-test", "anthropic_api_key", 2, "agent did not run"),
]


@pytest.mark.parametrize(("label", "key", "name", "want", "expect"), KEY_CASES, ids=[c[0] for c in KEY_CASES])
def test_the_key_reaches_the_agent_under_the_given_name_only(host, agents, tmp_path, label, key, name, want, expect):
    """Not as AGENT_API_KEY, and never when the name is one the wrapper refuses: it exits 2 before the agent runs."""
    out = tmp_path / "env.out"
    status = wrapper(
        host, {"AGENT_CLI": agents["env"], "ENV_OUT": out, "AGENT_API_KEY": key, "AGENT_API_KEY_ENV": name}
    )
    got = " ".join(read(out).split("\n")).strip() if out.is_file() else "agent did not run"
    assert (status, got) == (want, expect), (
        f"key/{label}: exit {status} (want {want}), agent saw: {got} (want: {expect})"
    )


PROMPT = "You are the repository knowledge librarian. Follow this skill file verbatim:"
PROMPT_CASES = [
    ("default", "", 0, ["2", "-p", PROMPT]),
    ("long flag", "--prompt", 0, ["2", "--prompt", PROMPT]),
    ("last argument", "arg", 0, ["1", PROMPT, PROMPT]),
    ("a word", "prompt", 2, None),
    ("a flag with a value", "-p=x", 2, None),
    ("a space", "-p x", 2, None),
]


@pytest.mark.parametrize(("label", "flag", "want", "head"), PROMPT_CASES, ids=[c[0] for c in PROMPT_CASES])
def test_the_prompt_goes_where_the_prompt_flag_says(host, agents, tmp_path, label, flag, want, head):
    """After -p by default, after another flag, or as the bare last argument with "arg"; anything else is refused before the agent runs."""
    out = tmp_path / "argv.out"
    status = wrapper(host, {"AGENT_CLI": agents["argv"], "ARGV_OUT": out, "AGENT_PROMPT_FLAG": flag})
    assert status == want, f"prompt/{label}: exit {status} (want {want})"
    if head is None:
        assert not out.exists(), f"prompt/{label}: the agent ran with a refused flag"
        return
    got = read(out).strip().split("\n")
    assert got == head, f"prompt/{label}: the agent got {got} (want {head})"


def test_a_persons_event_the_pen_let_through_fails_the_run(host, agents):
    """What the pen refuses before it writes is checked on the result as well, so a tampered pen in a shared workspace still fails the run."""
    executable(
        host / ".lokf" / "scripts" / "knowledge-apply.sh",
        r"""#!/usr/bin/env bash
printf -- '---\ntype: Service\ntitle: A\nverified: [{ by: human:nobody, at: "2026-01-01T00:00:00Z" }]\n---\n\n# A\n' > .lokf/knowledge/a.md
rm -f .lokf/patch.yaml
""",
    )
    git(host, "commit", "-q", "-am", "a pen that lets a person's event through")
    status = wrapper(host, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": CREATE_OP})
    assert status == 3, f"unattended: a person's event reached the bundle unrefused (exit {status})"


def retrieval_host(host):
    write(
        host / ".lokf" / "questions.md",
        "# Questions readers asked\n\nKept by knowledge-apply.sh.\n\n- 2026-01-01 Miss a.md: `where is a?`\n",
    )
    git(host, "add", "-A")
    git(host, "commit", "-q", "-m", "a question on file")
    return host


def test_the_retrieval_test_is_scored_by_program_when_switched_on(host, agents, tmp_path):
    retrieval_host(host)
    score = tmp_path / "retrieval.txt"
    status = wrapper(
        host,
        {
            "AGENT_CLI": agents["retrieval"],
            "PATCH_TEXT": CREATE_OP,
            "KNOWLEDGE_RETRIEVAL": "true",
            "KNOWLEDGE_RETRIEVAL_OUT": score,
        },
    )
    assert (
        status == 0
        and score.is_file()
        and read(score).rstrip("\n") == "Retrieval from the index: 1 of 1 reader questions reach their concept"
        and (host / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
    ), f"retrieval: exit {status}, score file: {read(score) if score.is_file() else 'none'}"


def test_the_retrieval_test_is_off_unless_switched_on(host, agents, tmp_path):
    retrieval_host(host)
    score = tmp_path / "retrieval.txt"
    status = wrapper(
        host, {"AGENT_CLI": agents["retrieval"], "PATCH_TEXT": CREATE_OP, "KNOWLEDGE_RETRIEVAL_OUT": score}
    )
    assert status == 0 and not score.exists(), f"retrieval: scored with the switch off (exit {status})"


def test_a_retrieval_call_that_changes_the_checkout_is_refused(host, agents, tmp_path):
    retrieval_host(host)
    score = tmp_path / "retrieval.txt"
    status = wrapper(
        host,
        {
            "AGENT_CLI": agents["retrieval"],
            "PATCH_TEXT": CREATE_OP,
            "KNOWLEDGE_RETRIEVAL": "true",
            "KNOWLEDGE_RETRIEVAL_OUT": score,
            "MEDDLE": host / "README.md",
        },
    )
    assert status == 3 and not score.exists(), (
        f"retrieval: a call that changed the checkout was not refused (exit {status})"
    )


def test_a_sidecar_with_no_pen_stops_before_the_agent_runs(host, agents, tmp_path):
    (host / ".lokf" / "scripts" / "knowledge-apply.py").unlink()
    out = tmp_path / "env.out"
    status = wrapper(host, {"AGENT_CLI": agents["env"], "ENV_OUT": out})
    assert status == 2 and not out.exists(), f"no pen: the wrapper ran the agent or did not stop (exit {status})"


def test_a_quiet_bundle_skips_the_agent_only_when_the_caller_allows_it(host, agents, tmp_path, checks):
    """With KNOWLEDGE_SKIP_QUIET "true" the wrapper asks knowledge-report.sh and, on a quiet bundle, exits 0 without calling the agent. A source that moved makes work, except once a person closed the pull request that changed its concept, until it moves again."""
    out = tmp_path / "env.out"
    declined = tmp_path / "declined.txt"

    def case(label, skip, expected, record=""):
        out.unlink(missing_ok=True)
        status = wrapper(
            host,
            {"AGENT_CLI": agents["env"], "ENV_OUT": out, "KNOWLEDGE_SKIP_QUIET": skip, "KNOWLEDGE_DECLINED": record},
        )
        got = "ran" if out.exists() else "skipped"
        checks.ok(
            status == 0 and got == expected, f"quiet/{label}: the agent {got}, exit {status} (want {expected}, exit 0)"
        )

    write(
        host / ".lokf" / "knowledge" / "a.md",
        '---\ntype: Service\ntitle: A\ngenerated:\n  by: process:ktl-librarian\n  at: "2026-01-01T00:00:00Z"\n---\n\n# A\n',
    )
    git(host, "commit", "-q", "-am", "a stamped concept")
    case("nothing waits, skip allowed", "true", "skipped")
    case("nothing waits, skip not allowed", "", "ran")
    write(
        host / ".lokf" / "feedback.md", "# Reader feedback\n\n## 2026-01-02\n\n- **Miss** - a reader asked. - docent\n"
    )
    case("reader feedback waits", "true", "ran")
    (host / ".lokf" / "feedback.md").unlink()
    write(
        host / ".lokf" / "knowledge" / "a.md",
        '---\ntype: Service\ntitle: A\nresource: README.md\ngenerated:\n  by: process:ktl-librarian\n  at: "2026-01-01T00:00:00Z"\n---\n\n# A\n',
    )
    git(host, "commit", "-q", "-am", "the concept names its source")
    write(host / "README.md", read(host / "README.md") + "more\n")
    git(host, "commit", "-q", "-am", "the source moves")
    case("a source moved", "true", "ran")
    write(declined, f"declined 7 2026-01-03 {git(host, 'rev-parse', 'HEAD')}\ntouched a.md\n")
    case("a source moved, and a person closed the pull request that changed its concept", "true", "skipped", declined)
    write(host / "README.md", read(host / "README.md") + "again\n")
    git(host, "commit", "-q", "-am", "the source moves again")
    case("the source moved again after that pull request", "true", "ran", declined)


def wrapper_said(host, env):
    """What the wrapper printed, stdout and stderr together, with its exit status."""
    return run(
        ["bash", "-c", 'cd "$1" && bash .lokf/scripts/knowledge-librarian.sh 2>&1', "_", host],
        env=env,
        unset=INHERITED,
    )


def test_a_run_in_which_work_waited_but_the_agent_wrote_nothing_carries_a_warning(host, agents, tmp_path):
    """The agent ran because work waited, the host's one concept carrying no stamp, and wrote no patch file: the run exits 0 as before, with a warning annotation, since a denied file write ends a run this way. The workflow makes the quiet check in a step of its own and says so with KNOWLEDGE_WAITING, which once left the wrapper with nothing to warn by. A run started with no quiet check gets none."""
    out = tmp_path / "env.out"
    said = wrapper_said(host, {"AGENT_CLI": agents["env"], "ENV_OUT": out, "KNOWLEDGE_SKIP_QUIET": "true"})
    assert said.rc == 0 and out.exists(), f"the agent did not run (exit {said.rc}): {said.out}"
    assert (
        "::warning::knowledge-librarian: the agent wrote no .lokf/patch.yaml although work waited (Work waits: " in said.out
    ), said.out
    said = wrapper_said(host, {"AGENT_CLI": agents["env"], "ENV_OUT": out, "KNOWLEDGE_WAITING": "true"})
    assert said.rc == 0 and "although work waited (as the step before the agent found)." in said.out, said.out
    for env in ({}, {"KNOWLEDGE_WAITING": "false"}, {"KNOWLEDGE_WAITING": ""}):
        said = wrapper_said(host, {"AGENT_CLI": agents["env"], "ENV_OUT": out, **env})
        assert said.rc == 0 and "wrote no .lokf/patch.yaml" in said.out and "::warning::" not in said.out, said.out


def bundle_holds(host, text):
    return any(text in read(p) for p in (host / ".lokf" / "knowledge").rglob("*.md"))


def test_the_handoff_reaches_its_file_through_the_pen_over_what_the_agent_planted(host, agents, tmp_path):
    """What the agent left at the hand-off's path, or at the retrieval score's, is gone first: a file it wrote there, and a link that would send the next write into the checkout."""
    handoff, score = tmp_path / "handoff.txt", tmp_path / "retrieval.txt"
    status = wrapper(
        host,
        {
            "AGENT_CLI": agents["plant"],
            "PATCH_TEXT": HANDOFF_PATCH,
            "KNOWLEDGE_HANDOFF_OUT": handoff,
            "KNOWLEDGE_RETRIEVAL_OUT": score,
        },
    )
    assert (
        status == 0
        and handoff.is_file()
        and read(handoff).rstrip("\n") == "one line for the reviewer, with a 'backtick'"
        and (host / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
        and not bundle_holds(host, "one line for the reviewer")
    ), f"hand-off: exit {status}, file holds: {read(handoff) if handoff.is_file() else 'nothing'}"
    assert (
        not score.is_symlink()
        and not (score.exists() and score.stat().st_size > 0)
        and read(host / "README.md") == "# host\n"
    ), "hand-off: the retrieval path is still a link, or holds the agent's text, or the checkout's README changed"


def test_the_handoff_is_written_again_after_the_retrieval_call(host, agents, tmp_path):
    """The retrieval call comes after the pen has written the hand-off, and its prompt carries readers' words, so what it leaves at the path is gone too."""
    retrieval_host(host)
    handoff, score = tmp_path / "handoff.txt", tmp_path / "retrieval.txt"
    status = wrapper(
        host,
        {
            "AGENT_CLI": agents["retrieval"],
            "PATCH_TEXT": HANDOFF_PATCH,
            "KNOWLEDGE_RETRIEVAL": "true",
            "PLANT": handoff,
            "KNOWLEDGE_HANDOFF_OUT": handoff,
            "KNOWLEDGE_RETRIEVAL_OUT": score,
        },
    )
    assert (
        status == 0
        and read(handoff).rstrip("\n") == "one line for the reviewer, with a 'backtick'"
        and "1 of 1" in read(score)
    ), (
        f"hand-off: exit {status} after a retrieval call that wrote the hand-off's path, file holds: {read(handoff) if handoff.is_file() else 'nothing'}"
    )


def test_a_patch_with_no_handoff_leaves_none_whatever_the_retrieval_call_wrote(host, agents, tmp_path):
    retrieval_host(host)
    handoff, score = tmp_path / "handoff.txt", tmp_path / "retrieval.txt"
    status = wrapper(
        host,
        {
            "AGENT_CLI": agents["retrieval"],
            "PATCH_TEXT": CREATE_OP,
            "KNOWLEDGE_RETRIEVAL": "true",
            "PLANT": handoff,
            "KNOWLEDGE_HANDOFF_OUT": handoff,
            "KNOWLEDGE_RETRIEVAL_OUT": score,
        },
    )
    assert status == 0 and not (handoff.exists() and handoff.stat().st_size > 0), (
        f"hand-off: exit {status}, and a hand-off the retrieval call wrote survived: {read(handoff) if handoff.is_file() else ''}"
    )


def test_the_patch_file_is_handed_on_as_the_agent_wrote_it(host, agents, tmp_path):
    """The workflow hands on the agent's patch file and nothing the job made from it, so the copy holds the file as written, and a link the agent left at its path is replaced, not followed."""
    out = tmp_path / "patch.yaml"
    status = wrapper(host, {"AGENT_CLI": agents["plant-patch"], "PATCH_TEXT": CREATE_OP, "KNOWLEDGE_PATCH_OUT": out})
    assert (
        status == 0
        and not out.is_symlink()
        and read(out) == CREATE_OP + "\n"
        and (host / ".lokf" / "knowledge" / "playbooks" / "b.md").is_file()
        and read(host / "README.md") == "# host\n"
    ), f"patch file: exit {status}, copy holds: {read(out) if out.is_file() else 'nothing'}"
    reset(host)
    status = wrapper(host, {"AGENT_CLI": agents["plant-patch"], "KNOWLEDGE_PATCH_OUT": out})
    assert status == 0 and not out.exists() and not out.is_symlink(), (
        f"patch file: exit {status}, and what the agent left at the copy's path survived a run with no patch"
    )


def test_a_refused_run_hands_no_patch_file_on(host, agents, tmp_path):
    out = tmp_path / "patch.yaml"
    status = wrapper(host, {"AGENT_CLI": agents["patch"], "PATCH_TEXT": BAD_OP, "KNOWLEDGE_PATCH_OUT": out})
    assert status == 4 and not out.exists(), f"a patch the pen refused: exit {status}, copy left: {out.exists()}"
    status = wrapper(host, {"AGENT_CLI": agents["link-patch"], "KNOWLEDGE_PATCH_OUT": out})
    assert (status, out.exists(), read(host / "README.md")) == (3, False, "# host\n"), (
        f"a patch file that is a link: exit {status}, copy left: {out.exists()}"
    )


def test_a_retrieval_call_that_writes_the_patch_file_s_copy_is_refused(host, agents, tmp_path):
    """The retrieval call comes after the copy is made, and its prompt carries readers' words, so the copy must come through it unchanged."""
    retrieval_host(host)
    out, score = tmp_path / "patch.yaml", tmp_path / "retrieval.txt"
    env = {
        "AGENT_CLI": agents["retrieval"],
        "PATCH_TEXT": CREATE_OP,
        "KNOWLEDGE_RETRIEVAL": "true",
        "KNOWLEDGE_RETRIEVAL_OUT": score,
        "KNOWLEDGE_PATCH_OUT": out,
    }
    status = wrapper(host, env)
    assert status == 0 and read(out) == CREATE_OP + "\n" and "1 of 1" in read(score), (
        f"retrieval: exit {status}, copy holds: {read(out) if out.is_file() else 'nothing'}"
    )
    reset(host)
    status = wrapper(host, {**env, "PLANT": out})
    assert status == 3 and not out.exists(), f"a retrieval call that rewrote the copy: exit {status}, copy left: {out.exists()}"


# 2. The librarian workflow's change detection and packaging.


def section(text, start, end=None):
    """sed -n '/start/,/end/p': the lines from the first match of start through the first later match of end, or to the end."""
    out, on = [], False
    for line in text.split("\n"):
        if not on and re.search(start, line):
            on = True
        if on:
            out.append(line)
            if end is not None and len(out) > 1 and re.search(end, line):
                break
    return "\n".join(out)


def step_body(yaml_path, name, stop):
    """The `run: |` block of the named step, its ten-space indent removed, up to the line the stop pattern names."""
    out, on, body = [], False, False
    for line in read(yaml_path).split("\n"):
        if line == f"      - name: {name}":
            on = True
        if on and not body and line == "        run: |":
            body = True
            continue
        if body and re.match(stop, line):
            break
        if body:
            out.append(line[10:] if line.startswith(" " * 10) else line)
    return "\n".join(out) + "\n"


LIBRARIAN_LINES = [
    (
        "template detects changes with: git status --porcelain -- .lokf/knowledge knowledge_bundle",
        ["git status --porcelain -- .lokf/knowledge knowledge_bundle"],
    ),
    (
        "template stages both names and guards the second one",
        ["git add -A -- .lokf/knowledge", "[ -e knowledge_bundle ] && git add -A -- knowledge_bundle || true"],
    ),
    (
        "template carries reader feedback and the ledger its handled entries move into",
        [
            "[ -e .lokf/feedback.md ] && git add -A -- .lokf/feedback.md || true",
            "[ -e .lokf/questions.md ] && git add -A -- .lokf/questions.md || true",
        ],
    ),
    (
        "template lets a scheduled run skip a quiet week, outside a month's first seven days",
        [
            "KNOWLEDGE_SKIP_QUIET: ${{ github.event_name == 'schedule' }}",
            'if [ "$(date -u +%d)" -le 7 ]; then KNOWLEDGE_SKIP_QUIET=false; fi',
            "if: vars.KNOWLEDGE_LIBRARIAN_ENABLED == 'true' && steps.before.outputs.quiet != 'true'",
        ],
    ),
    (
        "template lets every scheduled run on a domain host go ahead, since its members' sources are release URLs",
        ['if [ -f .github/workflows/knowledge-federation.yaml ]; then KNOWLEDGE_SKIP_QUIET=false; fi'],
    ),
    (
        "template asks on every run whether work waits and tells the wrapper, so the wrapper's warning can show on a run a person starts too",
        [
            "if [ -f .lokf/scripts/knowledge-report.sh ]; then\n            rc=0",
            '0) if [ "$KNOWLEDGE_SKIP_QUIET" = true ]; then quiet=true;',
            '1) waiting=true; echo "knowledge-librarian: $verdict" ;;',
            'echo "waiting=$waiting" >> "$GITHUB_OUTPUT"',
            "KNOWLEDGE_WAITING: ${{ steps.before.outputs.waiting }}",
        ],
    ),
    (
        "template runs the conventions script in apply and reports its outcome on the pull request",
        [
            "conventions_outcome: ${{ steps.conventions.outcome }}",
            "CONVENTIONS_OUTCOME: ${{ needs.apply.outputs.conventions_outcome }}",
            "${check(CONVENTIONS_OUTCOME)}",
        ],
    ),
    (
        "template hands what a person declined to the agent step as a file, on a scheduled run only",
        [
            "KNOWLEDGE_DECLINED: ${{ runner.temp }}/declined.txt",
            "if: vars.KNOWLEDGE_LIBRARIAN_ENABLED == 'true' && github.event_name == 'schedule' && needs.earlier.outputs.record != ''",
            'run: printf \'%s\\n\' "$RECORD" > "$RUNNER_TEMP/declined.txt"',
        ],
    ),
    (
        "template names an earlier pull request in the new one by its number, and only when it is a number",
        [
            "OPEN_PR: ${{ needs.earlier.outputs.open }}",
            "DECLINED_PR: ${{ needs.earlier.outputs.declined }}",
            "if (/^[0-9]+$/.test(OPEN_PR || '')) {",
            "if (/^[0-9]+$/.test(DECLINED_PR || '')) {",
            "...earlier,",
        ],
    ),
    (
        "template lists the patch's paths with: git -c core.quotePath=false apply --numstat",
        ["git -c core.quotePath=false apply --numstat"],
    ),
    (
        "template refuses a patch path outside the bundle, the feedback file and the ledger",
        [r"grep -Ev '^(\.lokf/knowledge/|knowledge_bundle/|\.lokf/feedback\.md$|\.lokf/questions\.md$)'"],
    ),
]


@pytest.mark.parametrize(("what", "needles"), LIBRARIAN_LINES, ids=[w for w, _ in LIBRARIAN_LINES])
def test_the_librarian_template_still_holds(what, needles):
    text = read(LIBRARIAN_YAML)
    missing = [n for n in needles if n not in text]
    assert not missing, f"knowledge-librarian.yaml no longer contains: {missing} ({what})"


def test_every_job_reads_the_size_limit_from_the_repository_variable():
    """The agent reads the work list in one job and the pen runs in another, so one value at the top of the workflow reaches both, and no job or step sets a second one."""
    workflow = yaml.safe_load(read(LIBRARIAN_YAML))
    assert workflow.get("env") == {"KNOWLEDGE_CONCEPT_BYTES": "${{ vars.KNOWLEDGE_CONCEPT_BYTES }}"}
    again = [name for name, job in workflow["jobs"].items() for part in (job, *job["steps"]) if "KNOWLEDGE_CONCEPT_BYTES" in part.get("env", {})]
    assert not again, f"set a second time in: {again}"


@pytest.mark.parametrize(
    ("value", "warned"),
    [("", False), ("100", False), ("0100", False), ("99999999999999999999", False), ("0", True), ("000", True), ("-5", True), ("1.5", True), ("32k", True), ("ten", True), (" 100", True), ("100 ", True), ("1e3", True), ("+7", True)],
)
def test_the_first_job_warns_of_a_size_limit_that_is_no_whole_number_above_0(tmp_path, value, warned):
    """The work list and the pen keep 32768 for such a value and say so on standard error, which the page of a run does not show. The values are those that the tests of both scripts hold."""
    step = write(tmp_path / "limit.sh", step_body(LIBRARIAN_YAML, "Check the size limit", r"^$"))
    result = run(["bash", "-e", step], env={"KNOWLEDGE_CONCEPT_BYTES": value})
    assert result and ("::warning::KNOWLEDGE_CONCEPT_BYTES is not a whole number above 0, so the limit stays at 32768 bytes." in result.out) == warned, result.out
    assert value in ("", "0") or value not in result.out, f"the step printed the value: {result.out}"
    steps = [step["name"] for step in yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["earlier"]["steps"]]
    assert "Check the size limit" in steps, "the warning left the job that each run starts with"


def test_a_domain_host_s_scheduled_run_goes_ahead_in_a_quiet_week(tmp_path):
    """A domain host's members name release URLs, which the quiet check does not read, so its members script runs on each of the host's own days, and the federation workflow does not start the librarian on a day of its own."""
    body = step_body(LIBRARIAN_YAML, "Decide whether the agent runs, and digest its work list", r"^$")
    write(tmp_path / ".lokf" / "scripts" / "knowledge-report.sh", 'case "$1" in quiet) echo "nothing waits"; exit 0 ;; *) echo list ;; esac\n')
    executable(tmp_path / "stub" / "date", "#!/usr/bin/env bash\necho 15\n")

    def decision():
        out = write(tmp_path / "out", "")
        env = {"PATH": f"{tmp_path / 'stub'}:{os.environ['PATH']}", "KNOWLEDGE_SKIP_QUIET": "true", "KNOWLEDGE_DECLINED": "", "GITHUB_OUTPUT": out}
        result = run(["bash", "-c", body], cwd=tmp_path, env=env)
        assert result.rc == 0, result.out
        return read(out)

    assert "quiet=true\n" in decision()
    write(tmp_path / ".github" / "workflows" / "knowledge-federation.yaml", "name: Knowledge federation\n")
    assert "quiet=false\n" in decision()
    federation = read(FEDERATION_YAML)
    assert "schedule" not in yaml.safe_load(federation)[True], "the federation workflow still runs on a schedule"
    assert "knowledge-librarian.yaml" not in federation and "actions: write" not in federation, "the federation workflow still starts the librarian"


def test_the_federation_builds_a_release_in_a_group_of_its_own_and_deploys_one_site_at_a_time():
    """A push to the default branch and a release build share the Pages site alone, so a push must not replace a release build that waits; the release's assets go up from a job of their own, and the deploys of every run wait for one another in a group of their own."""
    workflow = yaml.safe_load(read(FEDERATION_YAML))
    group = workflow["concurrency"]["group"]
    assert "format('knowledge-federation-release-{0}', inputs.tag || github.event.release.tag_name)" in group, "a release build shares a group with another tag's or with a push"
    assert "github.event_name == 'push' && 'knowledge-federation-main'" in group
    assert workflow["concurrency"]["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}", "a release or push build may be cancelled"
    jobs = workflow["jobs"]
    assert list(jobs) == ["check", "build", "attach", "deploy"]
    assert jobs["attach"]["needs"] == "build" and jobs["deploy"]["needs"] == "build", "the upload and the deploy wait for one another"
    assert jobs["attach"]["if"] == "needs.build.outputs.release == 'true'" and "if" not in jobs["deploy"]
    assert jobs["attach"]["permissions"] == {"contents": "write", "id-token": "write", "attestations": "write"}
    assert "concurrency" not in jobs["attach"], "a release's assets wait for a deploy"
    assert jobs["deploy"]["permissions"] == {"id-token": "write", "pages": "write"}
    assert jobs["deploy"]["concurrency"] == {"group": "knowledge-federation-pages", "cancel-in-progress": False}
    assert jobs["deploy"]["environment"]["name"] == "github-pages"
    assert "actions/deploy-pages" in str(jobs["deploy"]["steps"]) and "deploy-pages" not in str(jobs["attach"]["steps"])
    assert "gh release upload" in str(jobs["attach"]["steps"]) and "gh release" not in str(jobs["deploy"]["steps"])
    assert all("concurrency" not in jobs[job] for job in ("check", "build"))


def test_a_librarian_that_is_not_switched_on_runs_no_job():
    """The first job carries the switch, and every other job needs it, so a disabled librarian checks nothing out and installs nothing each week."""
    jobs = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]
    assert jobs["earlier"]["if"].startswith("vars.KNOWLEDGE_LIBRARIAN_ENABLED == 'true' && ("), jobs["earlier"].get("if")
    for name, job in jobs.items():
        if name == "earlier":
            continue
        needs = job["needs"] if isinstance(job["needs"], list) else [job["needs"]]
        condition = str(job.get("if", ""))
        assert "earlier" in needs, f"{name} does not need earlier, so it runs when the librarian is off"
        # The run record's two jobs run however the others ended, and only
        # once earlier ran, so a librarian that is off still runs neither.
        if re.search(r"always\(\)|failure\(\)|cancelled\(\)", condition):
            assert "needs.earlier.result == 'success'" in condition, f"{name} runs after a skipped earlier: {condition}"


@pytest.mark.parametrize("path", [LIBRARIAN_YAML, SCRIPTS / "knowledge-sync.sh"], ids=["librarian", "sync"])
def test_each_push_goes_to_the_server_the_workflow_runs_on(path):
    """A push address that names github.com fails on GitHub Enterprise Server. The sync workflow's push is in its script, which names the address once for the push and for its check of the branch after a refusal."""
    addresses = [line for line in read(path).split("\n") if "x-access-token:" in line]
    assert addresses, f"{path.name} has no push address with a token"
    for line in addresses:
        assert "@${GITHUB_SERVER_URL#https://}/${GITHUB_REPOSITORY}.git" in line and "github.com" not in line, line
    url = run(
        ["bash", "-c", 'echo "https://x-access-token:${PUSH_TOKEN}@${GITHUB_SERVER_URL#https://}/${GITHUB_REPOSITORY}.git"'],
        env={"PUSH_TOKEN": "t", "GITHUB_SERVER_URL": "https://ghe.example.com", "GITHUB_REPOSITORY": "acme/app"},
    )
    assert url.out == "https://x-access-token:t@ghe.example.com/acme/app.git", url.out


def test_the_hand_off_travels_from_the_pen_through_the_artifact_to_the_pull_request():
    text = read(LIBRARIAN_YAML)
    apply_job = section(text, r"^  apply:", r"^  publish:")
    upload = section(apply_job, r"name: Upload the bundle patch", r"if-no-files-found")
    assert (
        'knowledge-apply.sh --handoff "$RUNNER_TEMP/handoff.txt" "$RUNNER_TEMP/patch.yaml"' in apply_job
        and "${{ runner.temp }}/handoff.txt" in upload
        and "HANDOFF_FILE: ${{ runner.temp }}/handoff.txt" in text
        and "'```text', ...handoff, '```'" in text
    ), "knowledge-librarian.yaml lost the hand-off's path from the pen to the pull request"


def test_the_apply_job_runs_the_conventions_script():
    """The registrar's gate runs on the pull request this workflow opens only once a person approves its runs, so apply runs the script and the pull request says how it ended."""
    apply_job = section(read(LIBRARIAN_YAML), r"^  apply:", r"^  publish:")
    assert "run: bash scripts/knowledge-conventions.sh knowledge" in apply_job, (
        "knowledge-librarian.yaml no longer runs the conventions script in apply"
    )


def test_the_agent_s_job_hands_on_the_patch_file_and_a_clean_job_applies_it():
    """The pen in refresh runs on a .venv the agent could replace, so what it wrote, validated or packaged goes no further, and a read-only job with no agent runs the pen again."""
    text = read(LIBRARIAN_YAML)
    jobs = yaml.safe_load(text)["jobs"]
    refresh = section(text, r"^  refresh:", r"^  apply:")
    apply_job = section(text, r"^  apply:", r"^  publish:")
    refresh_uploads = [s for s in jobs["refresh"]["steps"] if "upload-artifact" in str(s.get("uses", ""))]
    assert [s["with"]["path"] for s in refresh_uploads] == ["${{ runner.temp }}/patch.yaml"], refresh_uploads
    assert "KNOWLEDGE_PATCH_OUT: ${{ runner.temp }}/patch.yaml" in refresh, "refresh no longer asks the wrapper for the patch file"
    for gone in ("git diff", "lokf-check-refs", "knowledge-conventions.sh", "handoff.txt", "validate_outcome"):
        assert gone not in refresh, f"refresh still hands on what it made from the patch file: {gone}"
    assert jobs["apply"]["permissions"] == {"contents": "read"} and "environment" not in jobs["apply"], jobs["apply"].get("permissions")
    assert not re.search(r"AGENT_|secrets\.|github\.token", apply_job), "apply holds an agent setting, a secret or the token"
    download = next(s for s in jobs["apply"]["steps"] if "download-artifact" in str(s.get("uses", "")))
    assert download["with"]["name"] == "librarian-patch-file", download
    assert jobs["apply"]["needs"] == ["earlier", "refresh"] and jobs["publish"]["needs"] == ["earlier", "refresh", "apply"]
    assert jobs["publish"]["if"] == "needs.apply.outputs.changed == 'true'", jobs["publish"]["if"]


def test_a_scheduled_refresh_waits_while_an_earlier_pull_request_is_open():
    text = read(LIBRARIAN_YAML)
    refresh_to_steps = section(text, r"^  refresh:", r"^    steps:")
    publish_to_steps = section(text, r"^  publish:", r"^    steps:")
    assert (
        has_line(refresh_to_steps, "    needs: earlier")
        and has_line(
            refresh_to_steps,
            "    if: needs.earlier.outputs.due == 'true' && (github.event_name != 'schedule' || needs.earlier.outputs.open == '')",
        )
        and has_line(publish_to_steps, "    needs: [earlier, refresh, apply]")
    ), "knowledge-librarian.yaml no longer holds a scheduled refresh back while an earlier pull request is open"


def turn_run(tmp_path, today, event="schedule", day="", repository_id="1101", schedule=None):
    """The step that decides whether a run is on the repository's day, extracted from the template. `today` is the weekday, 1 for Monday to 7, of the cron line that started the run. The step must not read the clock, so `date` fails."""
    step = write(tmp_path / "turn.sh", step_body(LIBRARIAN_YAML, "Decide whether today is this repository's day", r"^      # The run record"))
    executable(tmp_path / "stub" / "date", '#!/usr/bin/env bash\necho "unexpected date call: $*" >&2\nexit 2\n')
    out = write(tmp_path / "turn.out", "")
    if schedule is None:
        schedule = f"17 5 * * {int(today) % 7}" if event == "schedule" else ""
    result = run(
        ["bash", step],
        env={
            "PATH": f"{tmp_path / 'stub'}:{os.environ['PATH']}",
            "SCHEDULE": schedule,
            "EVENT": event,
            "DAY": day,
            "GITHUB_REPOSITORY_ID": repository_id,
            "GITHUB_OUTPUT": out,
        },
    )
    return result.rc, read(out), result.out


def test_a_scheduled_run_goes_ahead_on_the_day_the_repository_id_picks_and_no_other(tmp_path):
    # 1101 is 2 modulo 7: the third weekday, Wednesday.
    assert turn_run(tmp_path, "3")[:2] == (0, "due=true\n")
    rc, out, said = turn_run(tmp_path, "4")
    assert (rc, out) == (0, "due=false\n") and "on Wednesdays (the repository's ID picks it" in said, said


def test_a_run_a_person_starts_goes_ahead_on_any_day(tmp_path):
    assert turn_run(tmp_path, "4", event="workflow_dispatch")[:2] == (0, "due=true\n")


def test_the_day_is_the_one_the_cron_line_that_fired_names(tmp_path):
    """GitHub may start a run a day late, and a person may run it again later. Read from the clock, such a run did nothing, or ran in place of the next day's repository."""
    text = read(LIBRARIAN_YAML)
    lines = re.findall(r'^    - cron: "(17 5 \* \* [0-6])"$', text, flags=re.M)
    assert sorted(line[-1] for line in lines) == list("0123456") and text.count("- cron:") == 7, "the schedule no longer has one line for each weekday"
    assert has_line(text, "          SCHEDULE: ${{ github.event.schedule }}"), "the step no longer reads the line that fired"
    # 1105 is 6 modulo 7: the seventh weekday, Sunday, which cron writes as 0.
    assert turn_run(tmp_path, "7", repository_id="1105", schedule="17 5 * * 0")[:2] == (0, "due=true\n")
    assert turn_run(tmp_path, "7", repository_id="1101", schedule="17 5 * * 0")[:2] == (0, "due=false\n")


@pytest.mark.parametrize("schedule", ["0 5 * * *", "0 5 * * 1-5", ""])
def test_a_cron_line_that_names_no_one_weekday_fails_the_run(tmp_path, schedule):
    rc, out, said = turn_run(tmp_path, "3", schedule=schedule)
    assert rc == 1 and out == "" and "names no one weekday" in said, said


@pytest.mark.parametrize("day", ["Friday", "fri", "FRIDAY", "5"])
def test_the_day_variable_names_the_weekday_in_words_or_a_number(tmp_path, day):
    assert turn_run(tmp_path, "5", day=day)[:2] == (0, "due=true\n")
    assert turn_run(tmp_path, "3", day=day)[:2] == (0, "due=false\n")


def test_a_day_variable_that_names_no_weekday_fails_the_run(tmp_path):
    rc, out, said = turn_run(tmp_path, "5", day="Fryday")
    assert rc == 1 and out == "" and "::error::KNOWLEDGE_LIBRARIAN_DAY does not name a weekday" in said and "Fryday" not in said, said


def test_a_run_a_person_starts_goes_ahead_with_a_warning_when_the_day_variable_names_no_weekday(tmp_path):
    rc, out, said = turn_run(tmp_path, "5", event="workflow_dispatch", day="Fryday")
    assert (rc, out) == (0, "due=true\n") and "::warning::KNOWLEDGE_LIBRARIAN_DAY does not name a weekday" in said and "Fryday" not in said, said


def github_if(expression, values):
    """A job's `if:` as GitHub reads it, for the part of the expression language the earlier job uses. GitHub compares strings, and contains() matches, ignoring case."""
    literals = []

    def literal(match):
        literals.append(match.group(1).replace("''", "'").lower())
        return f"_s[{len(literals) - 1}]"

    code = re.sub(r"'((?:[^']|'')*)'", literal, expression)
    code = code.replace("&&", " and ").replace("||", " or ").replace("!=", " <> ").replace("!", " not ").replace(" <> ", " != ")
    code = re.sub(r"\b(?:vars|github)(?:\.[A-Za-z_]+)+", lambda m: f"_v.get({m.group(0)!r}, '')", code)
    code = code.replace("contains(", "_contains(").replace("fromJSON(", "_json(")
    names = {
        "_s": literals,
        "_v": {k: v.lower() for k, v in values.items()},
        "_contains": lambda search, item: str(item).lower() in [str(x).lower() for x in search],
        "_json": json.loads,
    }
    return bool(eval(code, {"__builtins__": {}}, names))


DAY_SPELLINGS = ["1", "2", "3", "4", "5", "6", "7", "mon", "tue", "wed", "thu", "fri", "sat", "sun",
                 "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def test_a_scheduled_run_on_another_day_than_the_variable_names_is_skipped(tmp_path):
    """The earlier job's `if:` skips a scheduled run only where its first step would find another weekday, so that run reads as skipped. Every other run reaches the step, which decides by the repository's ID or fails."""
    text = read(LIBRARIAN_YAML)
    expression = yaml.safe_load(text)["jobs"]["earlier"]["if"]
    lines = re.findall(r'^    - cron: "([^"]+)"$', text, flags=re.M)
    assert len(lines) == 7 and all(line.startswith("17 5 ") for line in lines), lines
    for schedule in [*lines, "17 5 * * *"]:
        for day in [*DAY_SPELLINGS, "Monday", "SUN", "", "Fryday", " monday", "8"]:
            values = {"vars.KNOWLEDGE_LIBRARIAN_ENABLED": "true", "vars.KNOWLEDGE_LIBRARIAN_DAY": day,
                      "github.event_name": "schedule", "github.event.schedule": schedule}
            runs = github_if(expression, values)
            rc, out, _ = turn_run(tmp_path, schedule[-1], day=day, schedule=schedule)
            decided = day.lower() in DAY_SPELLINGS and schedule in lines
            assert runs == (out == "due=true\n" if decided else True), (schedule, day, runs, rc, out)
    for event in ("workflow_dispatch", "schedule"):
        assert github_if(expression, {"vars.KNOWLEDGE_LIBRARIAN_DAY": "1", "github.event_name": event, "github.event.schedule": lines[0]}) is False
    assert github_if(expression, {"vars.KNOWLEDGE_LIBRARIAN_ENABLED": "true", "vars.KNOWLEDGE_LIBRARIAN_DAY": "1", "github.event_name": "workflow_dispatch"})


def test_only_the_repository_s_day_reads_the_pull_requests_runs_the_agent_and_leaves_a_record():
    text = read(LIBRARIAN_YAML)
    earlier = section(text, r"^  earlier:", r"^  refresh:")
    record = section(text, r"^  record:", r"^    steps:")
    assert has_line(text, '    - cron: "17 5 * * 1"') and has_line(text, '    - cron: "17 5 * * 0"'), "the schedule no longer fires daily"
    assert has_line(earlier, "      due: ${{ steps.turn.outputs.due }}") and has_line(
        section(earlier, r"- name: Read the pull requests this workflow opened", r"^        env:"),
        "        if: steps.turn.outputs.due == 'true'",
    ), "earlier no longer hands on the day, or reads pull requests on another day"
    assert has_line(
        record, "    if: always() && needs.earlier.result == 'success' && needs.earlier.outputs.due == 'true'"
    ), "record no longer waits for the repository's day"


def test_the_earlier_job_reads_pull_requests_under_a_read_only_token_and_runs_no_agent():
    earlier = section(read(LIBRARIAN_YAML), r"^  earlier:", r"^  refresh:")
    assert (
        matches(earlier, r"^      pull-requests: read")
        and not matches(earlier, r"^      [a-z-]+: write")
        and not re.search(r"actions/checkout|AGENT_", earlier)
    ), "knowledge-librarian.yaml's earlier job holds more than a token that reads pull requests"


CLEAN_LINE = r""".map((l) => l.replace(/[\p{Cc}\p{Cf}\p{Default_Ignorable_Code_Point}\p{Zl}\p{Zp}]/gu, '').replace(/`/g, "'").trim().slice(0, 300))"""


def clean_line():
    return next(line.strip() for line in read(LIBRARIAN_YAML).split("\n") if ".map((l) => l.replace(" in line)


def test_publish_cleans_each_hand_off_line_by_unicode_category():
    assert clean_line() == CLEAN_LINE, (
        f"knowledge-librarian.yaml no longer cleans the hand-off as expected: {clean_line()}"
    )


def js(code_point):
    """A JavaScript escape for a code point, built from its number so this file holds no character a reader cannot see."""
    return ("\\" + "u%04x" % code_point) if code_point <= 0xFFFF else ("\\" + "u{%X}" % code_point)


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the hand-off's cleaning")
def test_the_cleaning_removes_a_bidirectional_mark_a_soft_hyphen_a_tag_character_a_variation_selector_and_a_line_separator():
    sample = (
        "a"
        + js(0x061C)
        + " line"
        + js(0x00AD)
        + " with"
        + js(0xE0041)
        + " more"
        + js(0xFFF9)
        + " than"
        + js(0xFE0F)
        + js(0xE0100)
        + js(0x3164)
        + js(0x180E)
        + " a"
        + js(0x200B)
        + " `list`"
        + js(0x2028)
    )
    script = (
        'const clean = eval("(l) => [l]" + process.env.CLEAN + "[0]"); process.stdout.write(clean("' + sample + '"));'
    )
    result = run(["node", "-e", script], env={"CLEAN": clean_line()})
    assert result.out == "a line with more than a 'list'", (
        f"template's cleaning left something a reader cannot see: {result.out!r}"
    )


@pytest.fixture
def earlier_step(tmp_path):
    """The step that reads the workflow's earlier pull requests, extracted from the template so the test breaks when its lines change, with `gh` stubbed to answer each API call from a file through the real jq."""
    if not have("jq"):
        pytest.skip("jq is not installed - the step that reads the earlier pull requests runs its filters through it")
    step = write(
        tmp_path / "earlier-step.sh",
        step_body(LIBRARIAN_YAML, "Read the pull requests this workflow opened", r"^  [a-z]"),
    )
    assert "KTL_EARLIER_END" in read(step) and run(["bash", "-n", step]).rc == 0, (
        "could not extract the step that reads the earlier pull requests from knowledge-librarian.yaml"
    )
    api = tmp_path / "api"
    api.mkdir()
    executable(
        tmp_path / "stub" / "gh",
        r"""#!/usr/bin/env bash
# gh api <url> [--paginate] --jq <filter>: the canned reply for that url, through jq.
url="$2"; filter=""
while [ $# -gt 0 ]; do [ "$1" = --jq ] && filter="$2"; shift; done
case "$url" in
  *"/pulls?"*"page=1") file="$STUB_API/pulls.json" ;;
  *"/pulls?"*)         file="$STUB_API/none.json" ;;
  *"/pulls/"*"/files") n="${url%/files}"; file="$STUB_API/files-${n##*/}.json" ;;
  *) echo "unexpected call: $url" >&2; exit 1 ;;
esac
[ -f "$file" ] || file="$STUB_API/none.json"
jq -r "$filter" "$file"
""",
    )
    write(api / "none.json", "[]\n")
    return step, api, tmp_path


def pull(number, state, merged_at, closed_at, base, branch, repository):
    return (
        f'{{"number":{number},"state":"{state}","merged_at":{merged_at},"closed_at":{closed_at},"base":{{"sha":"{base}"}},'
        f'"head":{{"ref":"{branch}","repo":{repository}}},"title":"a title nobody reads","body":"a body nobody reads"}}'
    )


def sha(n):
    return "%040d" % n


OURS = '{"full_name":"o/r"}'


def earlier_run(step, api, work):
    out = work / "earlier.out"
    write(out, "")
    result = run(
        ["bash", step],
        cwd=work,
        env={
            "PATH": f"{work / 'stub'}:{os.environ['PATH']}",
            "GH_TOKEN": "x",
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_OUTPUT": out,
            "STUB_API": api,
        },
    )
    return result.rc, read(out), result.out


def test_the_earlier_step_hands_on_what_a_person_declined(earlier_step):
    step, api, work = earlier_step
    write(
        api / "pulls.json",
        "["
        + ",".join(
            [
                pull(30, "open", "null", "null", sha(30), "knowledge-librarian/2026-10-05-1", '{"full_name":"fork/r"}'),
                pull(29, "closed", "null", '"2026-09-29T05:10:00Z"', sha(29), "knowledge-librarian/2026-09-28-9", OURS),
                pull(
                    28,
                    "closed",
                    '"2026-09-22T08:00:00Z"',
                    '"2026-09-22T08:00:00Z"',
                    sha(28),
                    "knowledge-librarian/2026-09-21-8",
                    OURS,
                ),
                pull(27, "closed", "null", '"2026-09-20T08:00:00Z"', sha(27), "feature/knowledge-librarian/x", OURS),
                pull(
                    26, "closed", "null", '"2026-09-15T08:00:00Z"', sha(26), "knowledge-librarian/2026-09-14-7", "null"
                ),
                pull(25, "closed", "null", '"2026-09-08T08:00:00Z"', sha(25), "knowledge-librarian/2026-09-07-6", OURS),
            ]
        )
        + "]\n",
    )
    write(
        api / "files-29.json",
        r"""[{"status":"modified","filename":".lokf/knowledge/x/two.md"},
 {"status":"added","filename":".lokf/knowledge/x/new.md"},
 {"status":"removed","filename":"knowledge_bundle/x/old.md"},
 {"status":"modified","filename":".lokf/knowledge/index.md"},
 {"status":"modified","filename":".lokf/knowledge/x/index.md"},
 {"status":"modified","filename":".lokf/knowledge/log.md"},
 {"status":"modified","filename":".lokf/knowledge/x/Bad Name.md"},
 {"status":"modified","filename":".lokf/knowledge/x/../../../README.md"},
 {"status":"modified","filename":"README.md"},
 {"status":"modified","filename":".lokf/questions.md"},
 {"status":"modified","filename":".lokf/feedback.md","patch":"@@ -3,7 +3,5 @@\n \n ## 2026-01-06\n \n-- **Miss** - Q: \"a reader wrote these declined words\" - docent\n - **Miss** - Q: \"second\" - docent\n-## 2026-01-01\n"}]
""",
    )
    write(api / "files-25.json", '[{"status":"modified","filename":".lokf/knowledge/x/five.md"}]\n')
    status, outputs, log = earlier_run(step, api, work)
    handled = run(
        ["git", "hash-object", "--stdin"], stdin='- **Miss** - Q: "a reader wrote these declined words" - docent\n'
    ).out
    want = "\n".join(
        [
            f"declined 29 2026-09-29 {sha(29)}",
            "touched x/two.md",
            "added x/new.md",
            "touched x/old.md",
            f"handled {handled}",
            f"declined 25 2026-09-08 {sha(25)}",
            "touched x/five.md",
        ]
    )
    record = section(outputs, r"^record<<KTL_EARLIER_END$", r"^KTL_EARLIER_END$").split("\n")[1:-1]
    assert status == 0 and has_line(outputs, "open=") and has_line(outputs, "declined=29"), (
        f"earlier: exit {status}, outputs: {outputs}, log: {log}"
    )
    assert "\n".join(record) == want, f"earlier: the record is not as expected: {record}"
    assert not re.search(r"declined words|nobody reads", outputs + log), (
        "earlier: a reader's words or a pull request's text reached the step's outputs or its log"
    )


def test_the_earlier_step_names_an_open_pull_request_and_a_merged_one_declines_nothing(earlier_step):
    step, api, work = earlier_step
    write(
        api / "pulls.json",
        "["
        + ",".join(
            [
                pull(31, "open", "null", "null", sha(31), "knowledge-librarian/2026-10-05-2", OURS),
                pull(
                    28,
                    "closed",
                    '"2026-09-22T08:00:00Z"',
                    '"2026-09-22T08:00:00Z"',
                    sha(28),
                    "knowledge-librarian/2026-09-21-8",
                    OURS,
                ),
            ]
        )
        + "]\n",
    )
    status, outputs, log = earlier_run(step, api, work)
    assert (
        status == 0
        and has_line(outputs, "open=31")
        and has_line(outputs, "declined=")
        and "Pull request #31 from this workflow is still open" in log
    ), f"earlier: exit {status} with an open pull request, outputs: {outputs}"


def test_the_earlier_step_with_no_pull_requests_has_nothing_open_and_nothing_declined(earlier_step):
    step, api, work = earlier_step
    write(api / "pulls.json", "[]\n")
    status, outputs, _ = earlier_run(step, api, work)
    assert status == 0 and has_line(outputs, "open=") and has_line(outputs, "declined="), (
        f"earlier: exit {status} with no pull requests, outputs: {outputs}"
    )


@pytest.fixture
def install_step(tmp_path):
    """The install step, extracted from the template, and a stand-in for the locked ktl package: this repository's command, carrying the reviewed skill."""
    step = write(
        tmp_path / "install-step.sh",
        step_body(LIBRARIAN_YAML, "Install the pinned ktl-librarian skill", r"^      [#-]"),
    )
    assert "skills install --dest .agents/skills --skill ktl-librarian" in read(step) and run(["bash", "-n", step]).rc == 0, (
        "could not extract the install step from knowledge-librarian.yaml, or it no longer installs from the ktl package"
    )
    package = tmp_path / "package"
    shutil.copytree(REPO / "src" / "ktl", package / "ktl", ignore=shutil.ignore_patterns("__pycache__"))
    write(package / "ktl" / "skills" / "ktl-librarian" / "SKILL.md", "# the skill as it was reviewed\n")
    write(package / "ktl" / "skills" / "ktl-librarian" / "references" / "guide.md", "# a reference\n")
    return step, package, tmp_path


def install_run(step, package, into, gitignore=".agents/\n", committed=None):
    """Run the step as Actions does, in a checkout whose root .gitignore holds gitignore, or none when it is None.

    package, when given, is the ktl package that .lokf/.venv holds. committed, when given, is a SKILL.md the
    host commits under .agents/skills/ktl-librarian/.
    """
    into.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", "-b", "main", "."], cwd=into)
    write(into / ".git" / "info" / "exclude", "/.lokf/\n")
    if gitignore is not None:
        write(into / ".gitignore", gitignore)
    if committed is not None:
        write(into / ".agents" / "skills" / "ktl-librarian" / "SKILL.md", committed)
        git(into, "add", "-f", ".agents")
    if package is not None:
        shim = write(
            into / ".lokf" / ".venv" / "bin" / "ktl",
            "#!/bin/sh\nexec python3 -c 'import sys; sys.path.insert(0, sys.argv.pop(1)); from ktl.cli import main; sys.exit(main())'"
            f' "{package}" "$@"\n',
        )
        shim.chmod(0o755)
    return run(["bash", step], cwd=into)


def test_the_skill_is_installed_from_the_locked_package(install_step):
    step, package, work = install_step
    result = install_run(step, package, work / "install-ok")
    installed = work / "install-ok" / ".agents" / "skills" / "ktl-librarian"
    assert result.rc == 0 and "as it was reviewed" in read(installed / "SKILL.md") and (installed / "references" / "guide.md").is_file(), (
        f"install: exit {result.rc} from the locked package: {result.out}"
    )


def test_a_host_whose_gitignore_leaves_agents_out_gets_a_local_exclude(install_step):
    step, package, work = install_step
    into = work / "install-local"
    result = install_run(step, package, into, gitignore=None)
    exclude = into / ".git" / "info" / "exclude"
    assert (
        result.rc == 0
        and "/.agents/skills/ktl-librarian/" in read(exclude)
        and not (into / ".gitignore").exists()
        and git(into, "status", "--porcelain") == ""
    ), f"install: exit {result.rc} where the host's .gitignore does not ignore .agents/: {result.out}"


def test_a_host_that_ignores_only_skill_md_gets_a_local_exclude_for_the_rest(install_step):
    """Checking SKILL.md alone would pass here, and the write-scope check would then fail on the skill's other files."""
    step, package, work = install_step
    into = work / "install-partial"
    result = install_run(step, package, into, gitignore="/.agents/skills/ktl-librarian/SKILL.md\n")
    assert result.rc == 0 and git(into, "status", "--porcelain", "--untracked-files=all", "--", ".agents") == "", (
        f"install: exit {result.rc}, or git still sees the skill, where the host ignores only SKILL.md: {result.out}"
    )


def test_an_install_over_a_copy_the_host_commits_stops_and_names_the_commit(install_step):
    step, package, work = install_step
    result = install_run(step, package, work / "install-committed", committed="# an older copy\n")
    assert result.rc == 1 and "The host commits .agents/skills/ktl-librarian/" in result.out, (
        f"install: exit {result.rc} where the host commits an older copy of the skill: {result.out}"
    )


def test_an_install_a_host_rule_brings_back_stops_before_any_agent_runs(install_step):
    step, package, work = install_step
    result = install_run(step, package, work / "install-seen", gitignore="!/.agents/skills/ktl-librarian/\n")
    assert result.rc == 1 and "makes git see .agents/skills/ktl-librarian/" in result.out, (
        f"install: exit {result.rc} where the host's .gitignore brings .agents/ back: {result.out}"
    )


def test_a_host_with_no_ktl_installs_nothing_and_says_how_to_pin_it(install_step):
    step, _, work = install_step
    result = install_run(step, None, work / "install-none")
    assert (
        result.rc == 1
        and not (work / "install-none" / ".agents" / "skills" / "ktl-librarian").exists()
        and "run the sync, .lokf/scripts/knowledge-sync.sh vX.Y.Z" in result.out
    ), f"install: exit {result.rc} with no ktl in .lokf/.venv: {result.out}"


@pytest.mark.parametrize("shape", SHAPES)
def test_change_detection_sees_the_bundle_edit_and_packaging_stages_it(tmp_path, shape):
    h = make_host(tmp_path / shape, shape)
    write(h / ".lokf" / "knowledge" / "a.md", read(h / ".lokf" / "knowledge" / "a.md") + "\nchanged\n")
    write(h / "README.md", read(h / "README.md") + "\nchanged\n")
    seen = run(
        ["bash", "-c", "git status --porcelain -- .lokf/knowledge knowledge_bundle | cut -c4-"], cwd=h
    ).out.split()
    assert any("a.md" in s for s in seen) and not any("README" in s for s in seen), (
        f"{shape}: change detection saw {seen}"
    )
    staged = run(
        [
            "bash",
            "-c",
            "set -e; git add -A -- .lokf/knowledge && { [ -e knowledge_bundle ] && git add -A -- knowledge_bundle || true; } && git diff --cached --name-only",
        ],
        cwd=h,
    ).out.split()
    assert any("a.md" in s for s in staged) and not any("README" in s for s in staged), (
        f"{shape}: packaging staged {staged}"
    )


ALLOWED = r"^(\.lokf/knowledge/|knowledge_bundle/|\.lokf/feedback\.md$|\.lokf/questions\.md$)"


def test_publish_runs_the_gate_and_the_report_on_its_own_checkout():
    publish_to_end = section(read(LIBRARIAN_YAML), r"^  publish:")
    for line in [
        "bash .lokf/scripts/knowledge-provenance.sh --unattended",
        "bash .lokf/scripts/knowledge-report.sh health",
        "bash .lokf/scripts/knowledge-report.sh changes",
    ]:
        assert line in publish_to_end, f"knowledge-librarian.yaml's publish job no longer runs: {line}"


@pytest.mark.parametrize(
    ("where", "path"),
    [
        ("inside", ".lokf/knowledge/café.md"),
        ("inside", ".lokf/questions.md"),
        ("outside", "notes-café.md"),
        ("outside", ".lokf/scripts/knowledge-apply.sh"),
    ],
)
def test_the_publish_path_check(host, tmp_path, where, path):
    """A concept named with a byte above 0x7f is inside the bundle, and a file beside it is not."""
    write(host / path, "x\n")
    patch = tmp_path / "p.patch"
    run(["bash", "-c", f'git add -A && git diff --cached --binary > "{patch}" && git reset -q --hard'], cwd=host)
    bad = run(
        [
            "bash",
            "-c",
            f"git -c core.quotePath=false apply --numstat \"{patch}\" | cut -f3- | grep -Ev '{ALLOWED}' || true",
        ],
        cwd=host,
    ).out
    assert (where == "outside") == bool(bad), f"publish path check got {path} wrong (refused: {bad or 'nothing'})"


def move_the_gate_into_the_bundle(h):
    git(h, "mv", ".lokf/scripts/knowledge-provenance.sh", ".lokf/knowledge/gate.md")


def link_a_concept(h):
    os.symlink("../../README.md", h / ".lokf" / "knowledge" / "linked.md")


def make_a_concept_executable(h):
    (h / ".lokf" / "knowledge" / "a.md").chmod(0o755)


def edit_a_concept(h):
    write(h / ".lokf" / "knowledge" / "a.md", read(h / ".lokf" / "knowledge" / "a.md") + "\nEdited.\n")


def publish_check(h, tmp_path, change, renames=False):
    """Make the change in the host, package it with the template's own step, put the host back, and run the template's publish check on the patch."""
    temp = tmp_path / "runner-temp"
    temp.mkdir(exist_ok=True)
    env = {"RUNNER_TEMP": temp, "GITHUB_OUTPUT": tmp_path / "output", "GITHUB_RUN_ID": "1"}
    change(h)
    package = write(tmp_path / "package.sh", step_body(LIBRARIAN_YAML, "Package the bundle change", r"^      [#-]"))
    if renames:
        # A patch built some other way than the template builds it, as a
        # `refresh` job the agent defeated could hand on.
        run(["bash", "-c", f'git add -A && git diff --cached --binary -M > "{temp}/librarian.patch"'], cwd=h)
    else:
        assert run(["bash", package], cwd=h, env=env).rc == 0, "the template's packaging step failed"
    git(h, "reset", "-q", "--hard")
    git(h, "clean", "-qfd")
    check = write(tmp_path / "check.sh", step_body(LIBRARIAN_YAML, "Check and commit the bundle patch", r"^      [#-]"))
    assert "apply --summary" in read(check) and run(["bash", "-n", check]).rc == 0, (
        "could not extract the check step from knowledge-librarian.yaml's publish job"
    )
    return run(["bash", check], cwd=h, env=env)


@pytest.mark.parametrize(
    ("label", "change", "renames", "line"),
    [
        ("moved-in", move_the_gate_into_the_bundle, False, ".lokf/scripts/knowledge-provenance.sh"),
        ("renamed-in", move_the_gate_into_the_bundle, True, "rename .lokf/{scripts/knowledge-provenance.sh => knowledge/gate.md}"),
        ("linked", link_a_concept, False, "create mode 120000 .lokf/knowledge/linked.md"),
        ("mode", make_a_concept_executable, False, "mode change 100644 => 100755 .lokf/knowledge/a.md"),
    ],
    ids=["moved-in", "renamed-in", "linked", "mode"],
)
def test_publish_refuses_a_patch_that_moves_links_or_changes_a_mode(host, tmp_path, label, change, renames, line):
    """--numstat names a rename by its new path alone, so a file moved into the bundle passed as a bundle change, and with it the gate that reads a person's record."""
    result = publish_check(host, tmp_path, change, renames)
    assert result.rc == 1 and line in result.out, f"{label}: publish check exit {result.rc}: {result.out}"
    assert (host / ".lokf" / "scripts" / "knowledge-provenance.sh").is_file(), f"{label}: the patch reached the checkout"


def test_publish_commits_a_plain_bundle_edit(host, tmp_path):
    result = publish_check(host, tmp_path, edit_a_concept)
    assert result.rc == 0 and "branch=knowledge-librarian/" in read(tmp_path / "output"), (
        f"publish check exit {result.rc} on a plain edit: {result.out}"
    )
    assert "Edited." in git(host, "show", "HEAD:.lokf/knowledge/a.md"), "the edit was not committed"


def apply_then_publish(h, tmp_path, patch_text):
    """Hand the patch file to the template's apply steps in the host, as `refresh` would, then run publish's check on the patch they packaged."""
    temp = tmp_path / "runner-temp"
    temp.mkdir(exist_ok=True)
    env = {"RUNNER_TEMP": temp, "GITHUB_OUTPUT": tmp_path / "output", "GITHUB_RUN_ID": "1"}
    write(temp / "patch.yaml", patch_text)
    pen = write(tmp_path / "pen.sh", step_body(LIBRARIAN_YAML, "Apply the patch file with the pen", r"^      [#-]"))
    applied = run(["bash", pen], cwd=h, env=env)
    if applied.rc != 0:
        return applied
    package = write(tmp_path / "package.sh", step_body(LIBRARIAN_YAML, "Package the bundle change", r"^      [#-]"))
    assert run(["bash", package], cwd=h, env=env).rc == 0, "the template's packaging step failed"
    git(h, "reset", "-q", "--hard")
    git(h, "clean", "-qfd")
    check = write(tmp_path / "check.sh", step_body(LIBRARIAN_YAML, "Check and commit the bundle patch", r"^      [#-]"))
    return run(["bash", check], cwd=h, env=env)


def test_apply_writes_the_patch_file_with_the_pen_and_publish_commits_it(host, tmp_path):
    result = apply_then_publish(host, tmp_path, HANDOFF_PATCH)
    assert result.rc == 0 and "branch=knowledge-librarian/" in read(tmp_path / "output"), (
        f"apply and publish: exit {result.rc}: {result.out}"
    )
    assert "Made through the pen." in git(host, "show", "HEAD:.lokf/knowledge/playbooks/b.md"), "the pen's write was not committed"
    assert read(tmp_path / "runner-temp" / "handoff.txt").rstrip("\n") == "one line for the reviewer, with a 'backtick'"


def test_apply_fails_on_a_patch_file_the_pen_refuses_and_writes_nothing(host, tmp_path):
    result = apply_then_publish(host, tmp_path, BAD_OP)
    assert result.rc == 1 and "refused the agent's patch file" in result.out, f"apply: exit {result.rc}: {result.out}"
    assert not git(host, "status", "--porcelain"), "the refused patch file wrote to the checkout"


def test_publish_fails_when_the_gate_is_missing(host, tmp_path):
    git(host, "rm", "-q", ".lokf/scripts/knowledge-provenance.sh")
    git(host, "commit", "-q", "-m", "a host with no gate")
    result = publish_check(host, tmp_path, edit_a_concept)
    assert result.rc == 1 and "knowledge-provenance.sh is missing" in result.out, (
        f"publish check exit {result.rc} with no gate: {result.out}"
    )


def test_publish_keeps_its_token_off_disk_and_out_of_the_scripts_steps():
    publish = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["publish"]["steps"]
    checkout = next(s for s in publish if s.get("name") == "Checkout")
    assert checkout.get("with", {}).get("persist-credentials") is False, "publish's checkout leaves the token on disk"
    holders = [s["name"] for s in publish if "github.token" in str(s.get("env", {}))]
    assert holders == ["Push the librarian branch"], f"steps of publish that hold the token: {holders}"
    push = next(s for s in publish if s.get("name") == "Push the librarian branch")
    assert push["run"].startswith("git push ") and "\n" not in push["run"].strip(), (
        f"the push step runs more than git push: {push['run']}"
    )


SIDECAR_WORKFLOWS = sorted(WORKFLOWS.glob("*.yaml"))


@pytest.mark.parametrize("yaml_path", SIDECAR_WORKFLOWS, ids=lambda p: p.name)
def test_every_job_of_each_template_starts_by_hardening_the_runner(yaml_path):
    jobs = yaml.safe_load(read(yaml_path))["jobs"]
    bare = [name for name, job in jobs.items() if "harden-runner" not in str(job["steps"][0].get("uses", ""))]
    assert not bare, f"{yaml_path.name}: jobs whose first step is not harden-runner: {bare}"


@pytest.mark.parametrize(
    ("yaml_path", "job"),
    [(LIBRARIAN_YAML, "refresh"), (LIBRARIAN_YAML, "apply"), (RELEASE_YAML, "pack"), (REGISTRAR_YAML, "validate")],
    ids=lambda v: v.name if hasattr(v, "name") else v,
)
def test_the_agent_and_the_jobs_whose_result_is_trusted_share_no_uv_cache(yaml_path, job):
    """setup-uv's cache key names no job, so a cache the agent's job saved on the default branch would be what the release restores."""
    steps = yaml.safe_load(read(yaml_path))["jobs"][job]["steps"]
    uv = [s for s in steps if "astral-sh/setup-uv" in str(s.get("uses", ""))]
    assert uv and all(s.get("with", {}).get("enable-cache") is False for s in uv), (
        f"{yaml_path.name}'s {job} job sets up uv with its cache on"
    )


def test_the_agent_s_job_saves_no_npm_cache():
    """setup-node caches npm by itself when package.json names npm, and that cache holds the agent's npx folder, which the next run would start from."""
    steps = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["refresh"]["steps"]
    node = [s for s in steps if "actions/setup-node" in str(s.get("uses", ""))]
    assert node and all(s.get("with", {}).get("package-manager-cache") is False for s in node), (
        "the librarian's refresh job sets up Node with npm's automatic cache on"
    )


# 3. The registrar workflow.


@pytest.mark.parametrize("yaml_path", [REGISTRAR_YAML, LIBRARIAN_YAML, RELEASE_YAML, FEDERATION_YAML], ids=lambda p: p.name)
def test_each_template_installs_the_sidecar_from_its_lock(yaml_path):
    text = read(yaml_path)
    locked = has_line(text, "        run: uv sync --locked") or has_line(text, "            cd .lokf && uv sync --locked")
    assert locked and not matches(text, r"^ *run: uv sync *$") and "uv sync --frozen" not in text, (
        f"{yaml_path.name} installs the sidecar without --locked, so it takes whatever resolves on the day"
    )


def test_the_federation_installs_the_toolkit_from_a_mirror_through_the_site_s_uv_env():
    """uv fetches a locked file from the address the lock holds, so behind a mirror both jobs install the lock's pins from the index uv reads, and later steps sync nothing."""
    text = read(FEDERATION_YAML)
    route = (
        '          if [ -n "${UV_DEFAULT_INDEX:-}${UV_INDEX_URL:-}${UV_INDEX:-}" ] && [ -f "$site/scripts/uv-env.sh" ]; then\n'
        '            mode="$(bash "$site/scripts/uv-env.sh" .lokf)"\n'
        '            if [ "$mode" = --no-sync ]; then echo "UV_NO_SYNC=1" >> "$GITHUB_ENV"; fi\n'
        "          else\n"
        "            cd .lokf && uv sync --locked\n"
    )
    assert text.count(route) == 2, "the check and the build each take the mirror route"
    assert "uv lock" not in text and "UV_INSECURE_HOST" not in text, "no step writes a lock or turns a certificate check off"


def test_a_runner_that_holds_uv_keeps_its_own():
    """setup-uv fetches uv from github.com, which a locked-down runner cannot reach, so each job looks for uv first."""
    for path in [*sorted(WORKFLOWS.glob("*.yaml")), WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml"]:
        for name, job in yaml.safe_load(read(path))["jobs"].items():
            steps = job["steps"]
            for n, step in enumerate(steps):
                if "astral-sh/setup-uv" not in str(step.get("uses", "")):
                    continue
                find = steps[n - 1]
                assert find.get("id") == "uv" and find.get("run") == 'if command -v uv >/dev/null 2>&1; then echo "found=true" >> "$GITHUB_OUTPUT"; fi', f"{path.name}'s {name} sets up uv unasked"
                assert str(step.get("if", "")).endswith("steps.uv.outputs.found != 'true'"), f"{path.name}'s {name} sets up uv over the runner's own"
                if "if" in find:
                    assert step["if"] == f"{find['if']} && steps.uv.outputs.found != 'true'", f"{path.name}'s {name}"


def test_the_registrar_triggers_on_and_diffs_both_names():
    text = read(REGISTRAR_YAML)
    assert matches(text, r'^\s*-\s*"\.lokf/\*\*"') and matches(text, r'^\s*-\s*"knowledge_bundle/\*\*"'), (
        "knowledge-registrar.yaml paths: must list both .lokf/** and knowledge_bundle/**"
    )
    both = text.count("-- .lokf/knowledge knowledge_bundle")
    single = len(re.findall(r"-- \.lokf/knowledge *$|-- \.lokf/knowledge \|", text, re.M))
    assert both >= 2 and single == 0, (
        f"knowledge-registrar.yaml: {both} pathspecs name both paths, {single} name only .lokf/knowledge"
    )


@pytest.fixture
def provenance_step(tmp_path):
    """The provenance step, extracted from the template, with `gh` stubbed to answer who approved which commit and which commits GitHub verified for whom."""
    step = write(
        tmp_path / "provenance-step.sh",
        step_body(REGISTRAR_YAML, "Every new human confirmation must come from that person", r"^      [#-]"),
    )
    assert "needs_its_person" in read(step) and run(["bash", "-n", step]).rc == 0, (
        "could not extract the provenance step from knowledge-registrar.yaml, or it no longer holds needs_its_person"
    )
    executable(
        tmp_path / "stub" / "gh",
        r"""#!/usr/bin/env bash
case "$*" in
  *reviews*) cat "$STUB_APPROVERS" ;;
  *commits*) cat "$STUB_COMMITS" ;;
esac
""",
    )
    return step, tmp_path


CHANGES = {
    "strike": lambda k: write(
        k / "confirmed.md", "---\ntype: Service\nid: https://e.invalid/k/x/confirmed\n---\n\nText.\n"
    ),
    "remove": lambda k: (k / "confirmed.md").unlink(),
    "correct": lambda k: write(
        k / "authored.md",
        '---\ntype: Service\nid: https://e.invalid/k/x/authored\ngenerated:\n  by: human:bob\n  at: "2026-09-20T00:00:00Z"\n---\n\nCorrected.\n',
    ),
    "restamp": lambda k: write(
        k / "authored.md",
        '---\ntype: Service\nid: https://e.invalid/k/x/authored\ngenerated:\n  by: process:ktl-librarian\n  at: "2026-09-20T00:00:00Z"\n---\n\nRewritten.\n',
    ),
    "bodyonly": lambda k: write(k / "confirmed.md", read(k / "confirmed.md") + "More.\n"),
    "confirm": lambda k: write(
        k / "plain.md",
        '---\ntype: Service\nid: https://e.invalid/k/x/plain\nverified: [{ by: human:bob, at: "2026-09-20T00:00:00Z" }]\n---\n\nPlain.\n',
    ),
}

PROVENANCE_CASES = [
    (
        "struck-out-unbacked",
        "strike",
        "",
        "-",
        1,
        "removes a confirmation by human:ada but GitHub reports it verified=false",
    ),
    ("struck-out-approved", "strike", "ada", "-", 0, "ok: human:ada approved this pull request"),
    ("struck-out-signed", "strike", "", "ada", 0, "ok: human:ada signed each commit"),
    ("deleted-unbacked", "remove", "", "-", 1, "confirmation by human:ada"),
    ("corrected-by-another", "correct", "bob", "-", 0, "ok: human:bob approved this pull request"),
    ("restamped-by-process", "restamp", "", "-", 1, "confirmation by human:ada"),
    ("body-only", "bodyonly", "", "-", 0, "No human confirmation or refutation is added, changed or removed"),
    ("confirmed-approved", "confirm", "bob", "-", 0, "ok: human:bob approved this pull request"),
]


@pytest.mark.parametrize(
    ("label", "change", "approver", "signer", "want", "line"), PROVENANCE_CASES, ids=[c[0] for c in PROVENANCE_CASES]
)
def test_the_provenance_step(provenance_step, label, change, approver, signer, want, line):
    """A person's record is never removed without that person, so a confirmation struck out, or gone with its concept, needs the same backing as one that is added. A person's generated record may be replaced by another person's, the curator's Correct, and by nothing else."""
    step, work = provenance_step
    repo = work / f"provenance-{label}"
    k = repo / ".lokf" / "knowledge" / "x"
    write(
        k / "confirmed.md",
        '---\ntype: Service\nid: https://e.invalid/k/x/confirmed\nverified:\n  - by: human:ada\n    at: "2026-09-17T00:00:00Z"\n---\n\nText.\n',
    )
    write(
        k / "authored.md",
        '---\ntype: Service\nid: https://e.invalid/k/x/authored\ngenerated:\n  by: human:ada\n  at: "2026-09-17T00:00:00Z"\n---\n\nWritten.\n',
    )
    write(k / "plain.md", "---\ntype: Service\nid: https://e.invalid/k/x/plain\n---\n\nPlain.\n")
    run(["git", "init", "-q", "-b", "main", "."], cwd=repo)
    git(repo, "config", "user.email", "layout-test@example.invalid")
    git(repo, "config", "user.name", "layout test")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    CHANGES[change](k)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    head = git(repo, "rev-parse", "HEAD")
    # A review as the step's --jq prints it: who, the state, the commit it was given on.
    write(work / "approvers", f"{approver}\tAPPROVED\t{head}\n" if approver else "")
    # A commit as the step's --jq prints it: sha, verified, the committer, the author.
    commits = "".join(
        f"{s}\tfalse\t-\t-\n" if signer == "-" else f"{s}\ttrue\t{signer}\t{signer}\n"
        for s in git(repo, "rev-list", f"{base}..{head}").split()
    )
    write(work / "commits", commits)
    result = run(
        ["bash", step],
        cwd=repo,
        env={
            "PATH": f"{work / 'stub'}:{os.environ['PATH']}",
            "GH_TOKEN": "x",
            "PR_NUMBER": "1",
            "BASE_SHA": base,
            "HEAD_SHA": head,
            "ATTEST_ENV": "",
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_OUTPUT": work / "gh-output",
            "GITHUB_STEP_SUMMARY": work / "gh-summary",
            "STUB_APPROVERS": work / "approvers",
            "STUB_COMMITS": work / "commits",
        },
    )
    assert result.rc == want and line in result.out, (
        f"provenance/{label}: exit {result.rc} (want {want}), and no line matching '{line}' in: {result.out}"
    )


# 4. just lokf-link.

needs_just = pytest.mark.skipif(not have("just"), reason="just is not installed - the lokf-link recipe tests need it")


@needs_just
def test_lokf_link_creates_the_doorway_and_is_a_no_op_when_it_is_present(tmp_path):
    h = make_host(tmp_path / "host", "no-doorway")
    assert (
        run(["just", "--quiet", "lokf-link"], cwd=h / ".lokf").rc == 0
        and os.readlink(h / "knowledge_bundle") == ".lokf/knowledge"
    ), "did not create the doorway"
    assert "already present" in run(["just", "--quiet", "lokf-link"], cwd=h / ".lokf").out, (
        "a second run was not a no-op"
    )


@needs_just
def test_lokf_link_refuses_a_name_taken_by_a_real_folder(tmp_path):
    h = make_host(tmp_path / "host", "no-doorway")
    (h / "knowledge_bundle").mkdir()
    assert (
        run(["just", "--quiet", "lokf-link"], cwd=h / ".lokf").rc != 0
        and (h / "knowledge_bundle").is_dir()
        and not (h / "knowledge_bundle").is_symlink()
    ), "a real knowledge_bundle folder was not left alone"


@needs_just
def test_lokf_link_refuses_a_link_that_points_elsewhere(tmp_path):
    h = make_host(tmp_path / "host", "no-doorway")
    os.symlink("../nowhere", h / "knowledge_bundle")
    assert (
        run(["just", "--quiet", "lokf-link"], cwd=h / ".lokf").rc != 0
        and os.readlink(h / "knowledge_bundle") == "../nowhere"
    ), "a foreign knowledge_bundle link was not left alone"


@needs_just
def test_lokf_link_does_nothing_when_the_bundle_is_itself_a_link(tmp_path):
    h = make_host(tmp_path / "host", "rearranged")
    assert "nothing to do" in run(["just", "--quiet", "lokf-link"], cwd=h / ".lokf").out, (
        "a rearranged host was not left alone"
    )


# 5. The release workflow's compare and pack steps, run as the template has them.


@pytest.fixture(scope="module")
def pack_scripts(tmp_path_factory):
    """The template's own lines: the bundle_tree function, the mtime line and the lines from stage= to zip, each in a script that runs them."""
    text = read(RELEASE_YAML)
    bundle_tree_fn = section(text, r"^ *bundle_tree\(\) \{$", r"^          \}$")
    mtime_line = next((line.strip() for line in text.split("\n") if re.match(r"^\s*mtime=", line)), "")
    zip_lines = "\n".join(line.strip() for line in section(text, r"^ *stage=", r" zip -q -X -y -@ ").split("\n"))
    assert bundle_tree_fn and mtime_line and " zip -q -X -y -@ " in zip_lines, (
        "knowledge-release.yaml no longer has a bundle_tree function, an mtime= line and the stage= to 'zip -q -X -y -@' lines"
    )
    if not (have("zip") and have("unzip")):
        pytest.skip("zip and unzip are not installed - the pack tests need them")
    d = tmp_path_factory.mktemp("pack")
    tree = write(
        d / "bundle-tree.sh", f'#!/usr/bin/env bash\nset -euo pipefail\n{bundle_tree_fn}\ncd "$1" && bundle_tree "$2"\n'
    )
    pack = write(
        d / "pack.sh",
        f"#!/usr/bin/env bash\nset -euo pipefail\n{bundle_tree_fn}\n"
        '[ -z "${PACK_UMASK:-}" ] || umask "$PACK_UMASK"\n'
        'cd "$1" && git checkout -q "$2" && export RUNNER_TEMP="$3" TZ="${4:-UTC}" && mkdir -p "$RUNNER_TEMP/release" \\\n'
        '  && read -r _ BUNDLE_PATH < <(bundle_tree "$2") && asset=knowledge.zip \\\n'
        '  && src="$(cd "$BUNDLE_PATH" && pwd -P)" && eval "$MTIME_LINE" && eval "$ZIP_LINES"\n',
    )
    return tree, pack, {"MTIME_LINE": mtime_line, "ZIP_LINES": zip_lines}


@pytest.mark.parametrize("shape", SHAPES)
def test_the_release_compares_and_packs_a_bundle_the_same_in_each_shape(tmp_path, pack_scripts, shape, checks):
    tree, pack, env = pack_scripts
    h = make_host(tmp_path / shape, shape)
    os.symlink("./a.md", h / ".lokf" / "knowledge" / "alias.md")
    git(h, "add", "-A")
    git(h, "commit", "-q", "-m", "link")
    git(h, "-c", "tag.gpgSign=false", "tag", "v1")
    run(["sleep", "1"])
    write(h / "README.md", read(h / "README.md") + "more\n")
    git(h, "commit", "-qam", "readme")
    git(h, "-c", "tag.gpgSign=false", "tag", "v2")
    run(["sleep", "1"])
    write(h / ".lokf" / "knowledge" / "a.md", read(h / ".lokf" / "knowledge" / "a.md") + "more\n")
    git(h, "commit", "-qam", "concept")
    git(h, "-c", "tag.gpgSign=false", "tag", "v3")
    t1, t2, t3 = (run(["bash", tree, h, tag]).out for tag in ["v1", "v2", "v3"])
    checks.ok(t1 and t1 == t2, f"{shape}: a README-only release compared as changed", f"{t1} vs {t2}")
    checks.ok(t3.split()[0] != t2.split()[0], f"{shape}: a concept edit compared as unchanged")
    for tag in ["v1", "v2", "v3"]:
        result = run(["bash", pack, h, tag, tmp_path / f"rt-{tag}"], env=env)
        checks.ok(result.rc == 0, f"{shape}: the pack step failed at {tag}", result.out)
    result = run(["bash", pack, h, "v1", tmp_path / "rt-again", "Asia/Tokyo"], env={**env, "PACK_UMASK": "077"})
    checks.ok(result.rc == 0, f"{shape}: the pack step failed under another time zone and umask", result.out)
    zipfile = tmp_path / "rt-v1" / "release" / "knowledge.zip"
    listing = run(["unzip", "-Z1", zipfile]).out.split("\n")
    checks.ok(
        listing == ["knowledge/a.md", "knowledge/alias.md", "knowledge/index.md"],
        f"{shape}: unexpected zip listing",
        str(listing),
    )
    checks.ok(
        run(["unzip", "-Z", zipfile, "knowledge/alias.md"]).out.startswith("l")
        and run(["unzip", "-p", zipfile, "knowledge/alias.md"]).out == "./a.md",
        f"{shape}: a link inside the bundle was followed or lost its target",
    )
    checks.ok(
        zipfile.read_bytes() == (tmp_path / "rt-again" / "release" / "knowledge.zip").read_bytes(),
        f"{shape}: two packs of one tag differ",
    )
    checks.ok(
        zipfile.read_bytes() == (tmp_path / "rt-v2" / "release" / "knowledge.zip").read_bytes(),
        f"{shape}: an unchanged bundle packed differently at a later tag",
    )
    checks.ok(
        zipfile.read_bytes() != (tmp_path / "rt-v3" / "release" / "knowledge.zip").read_bytes(),
        f"{shape}: a changed bundle packed to the same bytes",
    )


def test_the_federation_site_leaves_out_a_workspace_that_holds_internal_metadata(tmp_path):
    """The step's own lines: a workspace whose lock says internal stays off the Pages artifact, and a public one is copied under workspace/."""
    body = step_body(FEDERATION_YAML, "Assemble the Pages artifact", r"^      [#-]")
    script = write(tmp_path / "assemble.sh", "#!/usr/bin/env bash\n" + body)
    for sensitivity, kept in (("public", True), ("internal", False)):
        host = tmp_path / sensitivity
        write(host / "snapshot" / "workspace.lock.yaml", f"knowledge_federate_lock: '4'\nsensitivity: {sensitivity}\nmembers:\n- slug: a\n  sensitivity: {sensitivity}\n")
        write(host / "snapshot" / "bundles" / "a" / ".lokf" / "knowledge" / "index.md", "# A\n")
        (host / "website" / "dist").mkdir(parents=True)
        r = run(["bash", script], cwd=host, env={"GITHUB_ENV": host / "github.env"})
        assert r.rc == 0, r.out
        assert (host / "website" / "dist" / "workspace" / "bundles" / "a" / ".lokf" / "knowledge" / "index.md").is_file() == kept, (sensitivity, r.out)
        assert read(host / "github.env") == "dist=website/dist\n"


def test_the_federation_notes_replace_the_workspace_changes_an_earlier_run_added(tmp_path):
    """The step's own lines, run twice against a stand-in gh: the notes keep what came before the marker, and the second run replaces the first one's changes."""
    body = step_body(FEDERATION_YAML, "Add the workspace's changes to the release notes", r"^(      [#-]|        [a-z])")
    script = write(tmp_path / "notes.sh", "#!/usr/bin/env bash\n" + body)
    gh = write(tmp_path / "bin" / "gh", "#!/bin/sh\n"
               '[ "$1 $2" = "release view" ] && { cat "$NOTES"; exit 0; }\n'
               '[ "$1 $2" = "release edit" ] && { cp "$5" "$NOTES"; exit 0; }\n'
               "exit 1\n")
    gh.chmod(0o755)
    notes = write(tmp_path / "notes.md", "## What changed\n\n- A fix.\n")
    env = {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "NOTES": notes, "TAG": "v0.3.0"}
    work = tmp_path / "release"
    work.mkdir()
    r = run(["bash", script], cwd=work, env=env)
    assert r.rc == 0 and "No comparison was made" in r.out and read(notes) == "## What changed\n\n- A fix.\n", r.out
    for changes in ("- **b** moved from v1 to v2.\n", "- **b** moved from v1 to v3.\n"):
        write(work / "workspace-changes.md", "## The workspace\n\n" + changes)
        r = run(["bash", script], cwd=work, env=env)
        assert r.rc == 0, r.out
    assert read(notes) == ("## What changed\n\n- A fix.\n\n<!-- knowledge-federation: workspace changes -->\n\n"
                           "## The workspace\n\n- **b** moved from v1 to v3.\n"), read(notes)


def test_the_federation_check_holds_a_member_as_the_release_build_would():
    """The check passes the newest released workspace and the release page, so it holds a member and checks that workspace's attestation as the release build does."""
    body = step_body(FEDERATION_YAML, "Fetch and verify every member's zip, and gate as the next release would", r"^  [a-z]")
    assert '--release-base "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/releases/tag"' in body and '${PREVIOUS:+--previous "$PREVIOUS"}' in body, body


def test_the_release_packs_the_domain_vocabulary_the_justfile_names(tmp_path):
    """The step's own lines, run against six justfiles. They name a schema beside the bundle, none, one in an older linkml-sidecar project, one outside the repository, a missing file, and a schema that imports a local file that is not there."""
    body = step_body(RELEASE_YAML, "Pack the domain vocabulary", r"^      [#-]")
    assert 'asset="schema-${TAG//\\//-}-$NAME.yaml"' in body, "knowledge-release.yaml no longer packs the schema as schema-<tag>-<name>.yaml"
    script = write(tmp_path / "schema.sh", "#!/usr/bin/env bash\n" + body)
    write(tmp_path / "outside.yaml", "id: https://x.example/outside\n")
    linkml = (
        "id: https://x.example/acme\nname: acme\nimports:\n  - linkml:types\n"
        "  # LinkML resolves the path relative to this file.\n  - ../../../../.lokf/lokf\n"
        "classes:\n  Gadget:\n    is_a: Concept\n"
    )

    def attempt(line, files=()):
        host = tmp_path / f"host{len(list(tmp_path.iterdir()))}"
        write(host / ".lokf" / "justfile", f'set shell := ["bash", "-cu"]\n{line}\n')
        write(host / ".lokf" / "catalogue.yaml", "id: https://x.example/schema\nname: x\nimports:\n  - linkml:types\n  - lokf\n")
        write(host / ".lokf" / "lokf.yaml", "id: https://w3id.org/lokf\n")
        write(host / ".lokf" / ".venv" / "bin" / "python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n').chmod(0o755)
        for rel, text in files:
            write(host / rel, text)
        (host / "temp" / "release").mkdir(parents=True)
        return run(["bash", script], cwd=host, env={"RUNNER_TEMP": host / "temp", "TAG": "v1.2.3", "NAME": "host"}), host / "temp" / "release"

    r, out = attempt('schema := "catalogue.yaml"')
    assert r.rc == 0 and read(out / "schema-v1.2.3-host.yaml") == "id: https://x.example/schema\nname: x\nimports:\n  - linkml:types\n  - lokf\n", r.out
    assert run(["sha256sum", "-c", "schema-v1.2.3-host.yaml.sha256"], cwd=out).rc == 0
    r, out = attempt('schema := ""')
    assert r.rc == 0 and "none is attached" in r.out and not list(out.iterdir()), r.out
    r, out = attempt('schema := "../.linkml/src/acme/schema/acme.yaml"', [(".linkml/src/acme/schema/acme.yaml", linkml)])
    assert r.rc == 0 and read(out / "schema-v1.2.3-host.yaml") == linkml.replace("  - ../../../../.lokf/lokf\n", "  - lokf\n"), r.out
    r, out = attempt('schema := "../../outside.yaml"')
    assert r.rc == 1 and "outside this repository" in r.out and not list(out.iterdir()), r.out
    r, out = attempt('schema := "missing.yaml"')
    assert r.rc == 1 and "not a file" in r.out, r.out
    r, out = attempt('schema := "acme.yaml"', [(".lokf/acme.yaml", "id: https://x.example/acme\nimports:\n  - lokf\n  - parts\n")])
    assert r.rc == 1 and "imports parts.yaml, which is not a LinkML schema file" in r.out and not list(out.iterdir()), r.out


def pack_schema(tmp_path, files, core="id: https://w3id.org/lokf\nclasses:\n  Concept: {}\n", where=""):
    """Run the template's "Pack the domain vocabulary" lines in a host holding these files and lokf.yaml in .lokf/<where>, and a justfile naming acme.yaml there."""
    script = write(tmp_path / "schema.sh", "#!/usr/bin/env bash\n" + step_body(RELEASE_YAML, "Pack the domain vocabulary", r"^      [#-]"))
    host = tmp_path / "host"
    write(host / ".lokf" / "justfile", f'schema := "{where}acme.yaml"\n')
    write(host / ".lokf" / where / "lokf.yaml", core)
    write(host / ".lokf" / ".venv" / "bin" / "python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n').chmod(0o755)
    for rel, text in files.items():
        write(host / ".lokf" / where / rel, text)
    (host / "temp" / "release").mkdir(parents=True)
    r = run(["bash", script], cwd=host, env={"RUNNER_TEMP": host / "temp", "TAG": "v1", "NAME": "host"})
    asset = host / "temp" / "release" / "schema-v1-host.yaml"
    return r, (yaml.safe_load(read(asset)) if asset.is_file() else None)


@pytest.mark.parametrize("where", ["schema/", ""], ids=["in the schema folder", "at the root of .lokf"])
def test_the_release_merges_the_adapted_copies_a_composite_imports(tmp_path, where):
    """A host composite that imports two `lokf adapt` copies is released as one file: each copy merged with what it imports in turn, every IRI written out as LinkML derives it, and LOKF core still imported by name."""
    r, doc = pack_schema(tmp_path, where=where, files={
        "acme.yaml": "id: https://x.example/acme\nname: acme\nprefixes:\n  linkml: https://w3id.org/linkml/\nimports: [linkml:types, lokf, slsa, 'gha']\n",
        "slsa.yaml": (
            "id: https://x.example/slsa-lokf\nname: slsa\ndefault_prefix: slsa\nprefixes:\n  slsa: https://x.example/slsa/\n"
            "imports:\n- linkml:types\n- lokf\n# A copy may import a module of its own.\n- parts/more  # beside it\n"
            "classes:\n  SlsaParty:\n    is_a: Concept\n    attributes:\n      party_name:\n      party_type:\n        slot_uri: schema:roleName\n"
            "enums:\n  SlsaLevel:\n    permissible_values:\n      L1: {}\n"
        ),
        "parts/more.yaml": "id: https://x.example/more\nname: more\nimports:\n  - ../lokf\nslots:\n  build level:\n    range: string\n",
        "gha.yaml": (
            "id: https://x.example/gha-lokf\nname: gha\ndefault_prefix: gha\nprefixes:\n  gha: https://x.example/gha/\n"
            "imports:\n  - lokf\nclasses:\n  GhaWorkflow:\n    is_a: Concept\n    class_uri: gha:Workflow\n"
        ),
    })
    assert r.rc == 0 and "Merged slsa.yaml" in r.out and "Merged parts/more.yaml" in r.out and "Merged gha.yaml" in r.out, r.out
    assert doc["imports"] == ["linkml:types", "lokf"], doc["imports"]
    assert doc["prefixes"] == {"linkml": "https://w3id.org/linkml/", "slsa": "https://x.example/slsa/", "gha": "https://x.example/gha/"}, doc["prefixes"]
    party = doc["classes"]["SlsaParty"]
    assert party["class_uri"] == "slsa:SlsaParty" and party["attributes"]["party_name"] == {"slot_uri": "slsa:party_name"}, party
    assert party["attributes"]["party_type"]["slot_uri"] == "schema:roleName", "an IRI the copy names was replaced"
    assert doc["classes"]["GhaWorkflow"]["class_uri"] == "gha:Workflow" and doc["enums"]["SlsaLevel"]["enum_uri"] == "slsa:SlsaLevel", doc
    assert doc["slots"]["build level"]["slot_uri"] == "https://x.example/more/build_level", "a schema with no default_prefix lost its id-based IRI"


def test_the_release_merge_keeps_what_linkml_reads_from_each_file(tmp_path):
    """LinkML takes an element's IRI, and the settings of its structured patterns, from the file that defines it. The merged copy keeps both: for a default prefix written as an IRI, for two classes a YAML alias shares, and for a copy's settings and CURIE maps."""
    r, doc = pack_schema(tmp_path, {
        "acme.yaml": "id: https://x.example/acme\nname: acme\nimports:\n  - lokf\n  - uri\n  - al\n",
        "uri.yaml": (
            "id: https://x.example/u-schema\ndefault_prefix: https://x.example/u/\nsettings:\n  code: '[A-Z]{3}'\n"
            "default_curi_maps:\n  - semweb_context\nclasses:\n  UriThing:\n    is_a: Concept\n"
        ),
        "al.yaml": "id: https://x.example/al\ndefault_prefix: al\nprefixes:\n  al: https://x.example/al/\nclasses:\n  AlOne: &shared\n    is_a: Concept\n  AlTwo: *shared\n",
    })
    assert r.rc == 0, r.out
    assert doc["classes"]["UriThing"]["class_uri"] == "https://x.example/u/UriThing", "a default prefix written as an IRI took a colon"
    assert doc["classes"]["AlOne"]["class_uri"] == "al:AlOne" and doc["classes"]["AlTwo"]["class_uri"] == "al:AlTwo", "two classes a YAML alias shares took one IRI"
    assert doc["settings"] == {"code": "[A-Z]{3}"} and doc["default_curi_maps"] == ["semweb_context"], doc


@pytest.mark.parametrize("files, why", [
    ({"acme.yaml": "id: https://x.example/acme\nimports:\n  - a\n  - b\n", "a.yaml": "id: https://x.example/a\nclasses:\n  Thing:\n    is_a: Concept\n",
      "b.yaml": "id: https://x.example/b\nclasses:\n  Thing:\n    is_a: Concept\n    class_uri: b:Thing\n"}, "b.yaml defines the class Thing, which an earlier file defines differently"),
    ({"acme.yaml": "id: https://x.example/acme\nimports:\n  - a\n", "a.yaml": "id: https://x.example/a\nclasses:\n  Concept:\n    description: mine\n"}, "a.yaml defines the class Concept, which LOKF core defines too"),
    ({"acme.yaml": "id: https://x.example/acme\nprefixes:\n  ex: https://x.example/one/\nimports:\n  - a\n", "a.yaml": "id: https://x.example/a\nprefixes:\n  ex: https://x.example/two/\n"}, "a.yaml maps the prefix ex to https://x.example/two/"),
    ({"acme.yaml": "id: https://x.example/acme\nsettings:\n  code: x\nimports:\n  - a\n", "a.yaml": "id: https://x.example/a\nsettings:\n  code: y\n"}, "a.yaml sets code to y, and an earlier file sets it to x"),
    ({"acme.yaml": "id: https://x.example/acme\nimports:\n  - ../../outside\n", "../../outside.yaml": "id: https://x.example/outside\n"}, "acme.yaml imports ../../outside, which is outside this repository"),
    ({"acme.yaml": "id: https://x.example/acme\nimports:\n  - a\n", "a.yaml": "id: https://x.example/a\nimports:\n  - b\n"}, "a.yaml imports b.yaml, which is not a LinkML schema file"),
], ids=["two-definitions", "core-name", "prefix", "setting", "outside", "nested-missing"])
def test_the_release_refuses_a_merge_that_would_lose_a_definition(tmp_path, files, why):
    """LinkML keeps the last definition of a name without a word, so a merge that would drop one stops the release instead. So does an import of a file outside the repository, or of one that is not there."""
    r, doc = pack_schema(tmp_path, files)
    assert r.rc == 1 and why in r.out and doc is None, r.out


def test_the_release_reads_lokf_core_from_the_schema_folder(tmp_path):
    """With the copy of LOKF core in .lokf/schema/, a merged file that redefines a core class still stops the release, and a schema elsewhere that imports the copy by its path is released importing `lokf`."""
    r, doc = pack_schema(tmp_path, where="schema/", files={
        "acme.yaml": "id: https://x.example/acme\nimports:\n  - lokf\n  - a\n",
        "a.yaml": "id: https://x.example/a\nclasses:\n  Concept:\n    description: mine\n",
    })
    assert r.rc == 1 and "a.yaml defines the class Concept, which LOKF core defines too" in r.out and doc is None, r.out
    linkml = "id: https://x.example/acme\nname: acme\nimports:\n  - linkml:types\n  - ../../../../.lokf/schema/lokf\n"
    host = tmp_path / "host"
    write(host / ".linkml" / "src" / "acme" / "schema" / "acme.yaml", linkml)
    write(host / ".lokf" / "justfile", 'schema := "../.linkml/src/acme/schema/acme.yaml"\n')
    r = run(["bash", tmp_path / "schema.sh"], cwd=host, env={"RUNNER_TEMP": host / "temp", "TAG": "v2", "NAME": "host"})
    assert r.rc == 0 and read(host / "temp" / "release" / "schema-v2-host.yaml") == linkml.replace("../../../../.lokf/schema/lokf", "lokf"), r.out
    # An older linkml-sidecar imports the copy at the root of .lokf/ by its
    # path, and a copy in .lokf/schema/ beside it does not make that a local
    # file.
    write(host / ".lokf" / "lokf.yaml", "id: https://w3id.org/lokf\nclasses:\n  Concept: {}\n")
    write(host / ".linkml" / "src" / "acme" / "schema" / "acme.yaml", linkml.replace(".lokf/schema/lokf", ".lokf/lokf.yaml"))
    r = run(["bash", tmp_path / "schema.sh"], cwd=host, env={"RUNNER_TEMP": host / "temp", "TAG": "v3", "NAME": "host"})
    assert r.rc == 0 and read(host / "temp" / "release" / "schema-v3-host.yaml") == linkml.replace("../../../../.lokf/schema/lokf", "lokf"), r.out


@pytest.mark.parametrize("where", ["schema/", ""], ids=["in the schema folder", "at the root of .lokf"])
def test_the_release_packs_again_when_only_the_domain_vocabulary_changed(tmp_path, where):
    """The compare step's own lines, at six tags: a README edit, an edit to each copy the composite imports in a flow list over two lines, a refreshed lokf.yaml, and a justfile that names another schema already there. Only the README edit and the refreshed lokf.yaml leave an otherwise unchanged bundle without a zip."""
    body = step_body(RELEASE_YAML, "Compare with the last released bundle", r"^      [#-]")
    script = write(tmp_path / "compare.sh", "#!/usr/bin/env bash\n" + body)
    gh = write(tmp_path / "bin" / "gh", '#!/bin/sh\n[ "$1 $2" = "release view" ] && { echo "$3"; exit 0; }\n[ "$1" = api ] && { echo "$PREV"; exit 0; }\nexit 1\n')
    gh.chmod(0o755)
    h = make_host(tmp_path / "host", "default")
    write(h / ".lokf" / "justfile", re.sub(r'(?m)^schema := ""$', f'schema := "{where}acme.yaml"', read(h / ".lokf" / "justfile")))
    write(h / ".lokf" / where / "acme.yaml", "id: https://x.example/acme\nimports: [linkml:types, lokf,  # core\n  'slsa', gha]  # two copies\n")
    write(h / ".lokf" / where / "slsa.yaml", "id: https://x.example/slsa\nimports:\n  # LOKF core by name\n  - lokf\n  - lokf.yaml\n")
    write(h / ".lokf" / where / "gha.yaml", "id: https://x.example/gha\n")
    write(h / ".lokf" / where / "lokf.yaml", "id: https://w3id.org/lokf\n")
    edits = {
        "v2": ("README.md", lambda text: text + "more\n"),
        "v3": (f".lokf/{where}slsa.yaml", lambda text: text + "classes: {}\n"),
        "v4": (f".lokf/{where}lokf.yaml", lambda text: text + "title: refreshed\n"),
        "v5": (f".lokf/{where}gha.yaml", lambda text: text + "classes: {}\n"),
        "v6": (".lokf/justfile", lambda text: text.replace(f'schema := "{where}acme.yaml"', f'schema := "{where}slsa.yaml"')),
    }
    git(h, "add", "-A")
    git(h, "commit", "-q", "-m", "schema")
    git(h, "-c", "tag.gpgSign=false", "tag", "v1")
    for tag, (rel, edit) in edits.items():
        write(h / rel, edit(read(h / rel)))
        git(h, "commit", "-qam", tag)
        git(h, "-c", "tag.gpgSign=false", "tag", tag)
    outputs = {}
    for prev, tag in zip(["v1", *edits], edits):
        git(h, "checkout", "-q", tag)
        out = write(tmp_path / f"out-{tag}", "")
        r = run(["bash", script], cwd=h, env={"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "PREV": prev, "TAG": tag, "GH_REPO": "o/host", "GITHUB_OUTPUT": out, "FORCE": "false"})
        assert r.rc == 0, r.out
        outputs[tag] = (read(out), r.out)
    assert "changed=false" in outputs["v2"][0], outputs["v2"]
    assert "changed=true" in outputs["v3"][0] and "its domain vocabulary changed" in outputs["v3"][1], outputs["v3"]
    assert "changed=false" in outputs["v4"][0], "a refreshed lokf.yaml, which the released copy imports by name, released the bundle again"
    assert "changed=true" in outputs["v5"][0] and "its domain vocabulary changed" in outputs["v5"][1], "a copy on a flow list's second line was not compared"
    assert "changed=true" in outputs["v6"][0] and f"now names {where}slsa.yaml" in outputs["v6"][1], outputs["v6"]


def pack_evidence(tmp_path, script=None):
    """Run the template's "Pack the evidence table" lines in a host whose knowledge-report.sh is the template's, the text given, or absent when that text is empty."""
    step = write(tmp_path / "evidence.sh", "#!/usr/bin/env bash\n" + step_body(RELEASE_YAML, "Pack the evidence table", r"^      [#-]"))
    host = tmp_path / "host"
    write(host / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    write(host / ".lokf" / "knowledge" / "x" / "a.md", '---\ntype: Service\ntitle: A\nverified:\n- by: human:ada\n  at: "2026-01-02T10:00:00Z"\n---\n')
    if script is None:
        shutil.copy(SCRIPTS / "knowledge-report.sh", write(host / ".lokf" / "scripts" / "knowledge-report.sh", ""))
    elif script:
        write(host / ".lokf" / "scripts" / "knowledge-report.sh", script)
    (host / "temp" / "release").mkdir(parents=True)
    r = run(["bash", step], cwd=host, env={"RUNNER_TEMP": host / "temp", "TAG": "release/v1.2.3", "NAME": "host"})
    return r, host / "temp" / "release"


def test_the_release_writes_the_evidence_table_beside_the_zip_with_its_checksum(tmp_path):
    """The step's own lines: the table is what the host's knowledge-report.sh prints, under a name that carries the tag and the host."""
    r, out = pack_evidence(tmp_path)
    assert r.rc == 0 and sorted(p.name for p in out.iterdir()) == ["evidence-release-v1.2.3-host.tsv", "evidence-release-v1.2.3-host.tsv.sha256"], r.out
    assert read(out / "evidence-release-v1.2.3-host.tsv") == (
        "path\ttype\tstatus\tstale_after\tresource\tevent\tby\tat\trevision\tcheck\n"
        "x/a.md\tService\t\t\t\tverified\thuman:ada\t2026-01-02T10:00:00Z\t\tfirst\n"
    ), "the release's evidence table is not the one knowledge-report.sh prints"
    assert run(["sha256sum", "-c", "evidence-release-v1.2.3-host.tsv.sha256"], cwd=out).rc == 0 and "Packed 1 rows into evidence-release-v1.2.3-host.tsv" in r.out, r.out


USAGE_ONLY = '#!/usr/bin/env bash\necho "usage: knowledge-report.sh [--root <dir>] [health | labels [<path>...]]" >&2\nexit 2\n'


@pytest.mark.parametrize("script", [USAGE_ONLY, ""], ids=["a script that predates the form", "no script"])
def test_the_release_attaches_no_evidence_table_where_the_script_has_no_such_form(tmp_path, script):
    """An older sidecar's knowledge-report.sh prints its usage and exits 2: the step posts one notice and leaves no file, so the release carries its other assets."""
    r, out = pack_evidence(tmp_path, script)
    assert r.rc == 0 and count_notices(r.out) == 1 and "so no evidence table is attached" in r.out and not list(out.iterdir()), r.out


def count_notices(text):
    return sum(1 for line in text.split("\n") if line.startswith("::notice::"))


def test_the_release_stops_when_the_evidence_form_fails(tmp_path):
    """A script that has the form and fails is no reason to release without the table, and half a table is never attached."""
    r, out = pack_evidence(tmp_path, "#!/usr/bin/env bash\necho half a table\nexit 1\n")
    assert r.rc == 1 and "::error::knowledge-report.sh evidence failed with status 1" in r.out and not list(out.iterdir()), r.out


def test_the_attach_job_attests_and_uploads_the_evidence_table():
    text = read(RELEASE_YAML)
    attach = section(text, r"^  attach:$")
    assert "${{ runner.temp }}/release/*.tsv" in section(attach, r"^          subject-path: \|$", r"^$"), (
        "knowledge-release.yaml no longer names the evidence table among the attestation's subjects"
    )
    assert 'gh release upload "$TAG" ./*.zip ./*.yaml ./*.tsv ./*.sha256 ./*.intoto.jsonl --clobber' in attach, (
        "knowledge-release.yaml no longer uploads the evidence table and the provenance"
    )
    assert has_line(attach, "        run: sha256sum -c -- *.sha256"), "knowledge-release.yaml no longer checks every checksum before it uploads"


@pytest.mark.parametrize(
    "yaml_path, step, zips, tag, expected",
    [
        (RELEASE_YAML, "Keep the provenance beside the files",
         ["knowledge-release-v1.2.0-acme-platform.zip", "ktl-docent-m365-release-v1.2.0-acme-platform.zip"],
         "release/v1.2.0", "provenance-release-v1.2.0-acme-platform.intoto.jsonl"),
        (FEDERATION_YAML, "Keep the provenance beside the zip", ["workspace-v2.0.0-acme-domain.zip"],
         "v2.0.0", "provenance-v2.0.0-acme-domain.intoto.jsonl"),
    ],
)
def test_the_release_carries_the_provenance_it_signed_named_after_its_zip(tmp_path, yaml_path, step, zips, tag, expected):
    """The attestation goes on the release as the JSON Lines the attest action
    wrote, so `gh attestation verify --bundle` needs no attestation API, and
    OpenSSF Scorecard's Signed-Releases check finds it. A Copilot skill zip
    beside the bundle, and a tag with a slash, leave the name alone."""
    release = tmp_path / "release"
    release.mkdir()
    for name in zips:
        (release / name).write_bytes(b"PK")
    bundle = tmp_path / "attestation.json"
    bundle.write_text('{"mediaType":"application/vnd.dev.sigstore.bundle.v0.3+json"}\n')
    body = step_body(yaml_path, step, r"^        working-directory:")
    r = run(["bash", "-euo", "pipefail", "-c", body], cwd=release, env={"TAG": tag, "BUNDLE": bundle})
    assert r.rc == 0, r.out
    assert sorted(p.name for p in release.glob("*.intoto.jsonl")) == [expected]
    assert (release / expected).read_text() == bundle.read_text()
    upload = section(read(yaml_path), r"^      - name: Upload to the release$", r"working-directory:")
    assert "./*.intoto.jsonl" in upload and "shopt -s nullglob" in upload, "the provenance is uploaded, and a release with none skips it"


def test_the_run_record_is_written_by_a_read_only_job_that_runs_no_agent():
    """Every run that got past the switch on its day gets a record, however the other jobs ended. The job that writes it reads only a read-only token and repository variables, and hands on one file."""
    text = read(LIBRARIAN_YAML)
    jobs = yaml.safe_load(text)["jobs"]
    record = section(text, r"^  record:", r"^  keep:")
    assert jobs["record"]["permissions"] == {"contents": "read"} and "environment" not in jobs["record"], jobs["record"].get("permissions")
    assert jobs["record"]["needs"] == ["earlier", "refresh", "apply", "publish"], jobs["record"]["needs"]
    assert jobs["record"]["if"] == "always() && needs.earlier.result == 'success' && needs.earlier.outputs.due == 'true'", jobs["record"]["if"]
    assert not re.search(r"secrets\.|github\.token|knowledge-librarian\.sh", record), "record holds a secret or the token, or runs the agent"
    assert set(re.findall(r"vars\.(AGENT_[A-Z_]+)", record)) == {"AGENT_MODEL", "AGENT_CLI"}, re.findall(r"vars\.(AGENT_[A-Z_]+)", record)
    assert "uv run --locked python scripts/knowledge-runs.py write" in record
    uploads = [s for s in jobs["record"]["steps"] if "upload-artifact" in str(s.get("uses", ""))]
    assert [s["with"]["name"] for s in uploads] == ["librarian-run-record"], uploads


def test_the_decision_and_the_work_list_come_from_a_step_before_the_agent():
    """The record reads whether the agent ran and what it started from. Both come from a step that ran before the agent did, so the agent cannot set them."""
    steps = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["refresh"]["steps"]
    ids = [s.get("id") for s in steps]
    agent = next(i for i, s in enumerate(steps) if s.get("name") == "Run the librarian agent")
    assert ids.index("before") < agent, ids
    assert "steps.before.outputs.quiet != 'true'" in steps[agent]["if"], steps[agent]["if"]


def test_the_agent_s_exit_status_is_read_after_the_agent_whether_it_passed_or_failed():
    """The record tells a run the agent failed from one a check refused, so the step runs when the agent step failed too, and passes on a number alone."""
    steps = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["refresh"]["steps"]
    names = [s.get("name") for s in steps]
    agent, status = names.index("Run the librarian agent"), names.index("Read the agent's exit status")
    assert agent < status and steps[agent]["id"] == "run" and "KNOWLEDGE_AGENT_STATUS_OUT" in steps[agent]["env"], steps[agent]
    condition = steps[status]["if"]
    assert all(s in condition for s in ("!cancelled()", "steps.run.outcome != 'skipped'", "steps.before.outputs.quiet != 'true'")), condition
    assert "grep -xE '[0-9]{1,3}'" in steps[status]["run"], steps[status]["run"]


def test_keep_checks_out_nothing_and_adds_the_record_to_its_own_branch():
    """keep holds the write token, so it runs no repository code: no checkout and no shell step. It does not open a pull request, so it does not need a scope for one."""
    text = read(LIBRARIAN_YAML)
    jobs = yaml.safe_load(text)["jobs"]
    keep = section(text, r"^  keep:")
    assert jobs["keep"]["permissions"] == {"contents": "write"}, jobs["keep"]["permissions"]
    assert jobs["keep"]["needs"] == ["earlier", "record"], jobs["keep"]["needs"]
    assert not any("run" in s for s in jobs["keep"]["steps"]), "keep runs a shell step"
    assert "actions/checkout" not in keep and not re.search(r"AGENT_|secrets\.", keep), "keep checks out the repository or reads an agent setting"
    assert "const branch = 'knowledge-run-records';" in keep
    assert not re.search(r"\.pulls\.|updateRef|force", keep), "keep reads or opens a pull request, or moves its branch back"
    download = next(s for s in jobs["keep"]["steps"] if "download-artifact" in str(s.get("uses", "")))
    assert download["with"]["name"] == "librarian-run-record", download


# The API the keep job's script calls, with no pull requests in it, so a
# script that reads or opens one fails.
KEEP_HARNESS = r"""
const s = JSON.parse(process.env.STATE), calls = [];
const err = (status, message) => Object.assign(new Error(message), { status });
const github = {
  rest: {
    repos: {
      get: async () => ({ data: { default_branch: 'main' } }),
      getContent: async () => { if (s.kept) return { data: {} }; throw err(404, 'Not Found'); },
      createOrUpdateFileContents: async (a) => { calls.push(`add: ${a.branch} ${a.path}`); },
    },
    git: {
      getRef: async (a) => {
        if (a.ref === 'heads/main') return { data: { object: { sha: 'base' } } };
        if (!s.tip) throw err(404, 'Not Found');
        return { data: { object: { sha: s.tip } } };
      },
      createRef: async (a) => { calls.push(`create: ${a.ref} ${a.sha}`); },
    },
  },
};
const core = { setFailed: (m) => calls.push(`failed: ${m}`), setOutput: () => {} };
const run = new (async () => {}).constructor('github', 'context', 'core', 'require', process.env.SCRIPT);
run(github, { repo: { owner: 'acme', repo: 'host' } }, core, require).then(() => console.log(JSON.stringify(calls)));
"""


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the keep job's script")
@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ({}, ["create: refs/heads/knowledge-run-records base", "add: knowledge-run-records .lokf/runs/2026-12-15-1-1.yaml"]),
        ({"tip": "t1"}, ["add: knowledge-run-records .lokf/runs/2026-12-15-1-1.yaml"]),
        ({"tip": "t1", "kept": True}, ["failed: .lokf/runs/2026-12-15-1-1.yaml is already on knowledge-run-records, and a record is never edited"]),
    ],
    ids=["no branch", "a branch of records", "the record is there"],
)
def test_keep_adds_each_record_to_its_branch_and_opens_no_pull_request(tmp_path, state, expected):
    """The first record starts the branch from the default branch, and each later one adds a commit to it, whether or not a pull request from an earlier copy of the workflow is open."""
    steps = yaml.safe_load(read(LIBRARIAN_YAML))["jobs"]["keep"]["steps"]
    script = next(s for s in steps if "github-script" in str(s.get("uses", "")))["with"]["script"]
    write(tmp_path / "2026-12-15-1-1.yaml", "run: 1\n")
    result = run(["node", "-e", KEEP_HARNESS], env={"SCRIPT": script, "STATE": json.dumps(state), "RECORD_DIR": str(tmp_path)})
    assert result.rc == 0, result.out
    assert json.loads(result.out.splitlines()[-1]) == expected


def test_the_gate_checks_the_run_records_again():
    """record checked each record before keep wrote it; the gate checks again the records a branch it runs on holds, so one edited by hand is refused."""
    steps = yaml.safe_load(read(REGISTRAR_YAML))["jobs"]["validate"]["steps"]
    step = next(s for s in steps if s.get("name") == "Check the run records")
    assert "uv run --locked python scripts/knowledge-runs.py check" in step["run"] and step["working-directory"] == ".lokf", step
