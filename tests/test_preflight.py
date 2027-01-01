"""knowledge-preflight.sh always ends on its summary line and exits 0, whatever the host lacks.

This was check 12 in scripts/validate-repository.sh. The preflight runs on
this repository, and on a bare directory with no bundle, no git and no skills.
It warns about a CRLF file, counts a bundle reached through a link, and reads
`commit.gpgsign = yes` with no signing key as signing on. It names a sidecar
script that is missing beside its partner, and says when the gate would
install from a lock git does not hold. It warns when git is too old for an
ingest `git` entry, and when neither uv nor python3 can start the pen or the
conventions script, naming only the one that cannot. It warns when the
README's schema link is not at the lokf floor's commit, which the installed
sidecar's template gives where it sets the same floor. Each sidecar script run
under sh stops on one line that names bash.

The rows the sidecar's prerequisites page must carry for each preflight line
stay in the contract script: that is a fact about this repository's own pages.

Stand-ins for gh and curl come first on the PATH of every test here, so a
run asks no forge and no index: gh is logged in as test-person, and every
address answers.
"""

from __future__ import annotations

import os
import re
import shutil

import pytest

from conftest import OLDEST_PYTHON, REPO, SCRIPTS, TEMPLATES, TRACKED_TOOLKITS, WORKFLOWS, Git, bash, commit_the_toolkit, matches, mirror_uv, read, run, write

PREFLIGHT = SCRIPTS / "knowledge-preflight.sh"


@pytest.fixture(scope="module", autouse=True)
def no_network(tmp_path_factory):
    stubs = tmp_path_factory.mktemp("stubs")
    write(stubs / "gh", '#!/bin/sh\ncase "$1 $2" in\n  "auth status") exit 0 ;;\n  "api user") echo test-person ;;\n  *) exit 1 ;;\nesac\n').chmod(0o755)
    write(stubs / "curl", "#!/bin/sh\nexit 0\n").chmod(0o755)
    was = os.environ["PATH"]
    os.environ["PATH"] = f"{stubs}{os.pathsep}{was}"
    yield
    os.environ["PATH"] = was


def preflight(*args, cwd=None, env=None):
    return bash(PREFLIGHT, *args, cwd=cwd, env=env)


def test_runs_on_this_repository_and_ends_on_its_summary_line():
    result = preflight(".", cwd=REPO)
    assert result and matches(result.out, r"^Preflight: "), f"preflight failed on this repository: {result.out}"


def test_copes_with_a_bare_directory(tmp_path):
    result = preflight(cwd=tmp_path)
    assert (
        result
        and matches(result.out, r"^missing bundle")
        and matches(result.out, r"^info    git ")
        and matches(result.out, r"^Preflight: ")
    ), f"preflight misbehaves on a bare directory: {result.out}"


def test_warns_about_crlf_files_in_the_bundle(tmp_path):
    write(tmp_path / ".lokf" / "knowledge" / "x" / "a.md", "---\r\ntype: Service\r\n---\r\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    endings .*CRLF"), (
        f"preflight did not warn about a CRLF file: {result.out}"
    )


def test_names_the_repository_s_own_rules_for_a_commit(tmp_path):
    """A session's own tool may add a trailer to each commit, so the preflight names the files that say how a commit is made here, and says to stop where the two disagree."""

    def warned(out):
        return [line.split()[1] for line in out.splitlines() if line.split()[:1] in (["warn"], ["missing"])]

    write(tmp_path / ".lokf" / "knowledge" / "index.md", "# Acme\n")
    result = preflight(tmp_path)
    assert result and not matches(result.out, r"^\w+ +rules "), f"a repository with no such file has no line: {result.out}"
    before = warned(result.out)
    write(tmp_path / "AI_COVENANT.md", "# AI covenant\n\nNever add a `Co-Authored-By:` trailer that names an AI.\n")
    write(tmp_path / "CONTRIBUTING.md", "# Contributing\n\nOne line a commit.\n")
    write(tmp_path / ".github" / "copilot-instructions.md", "Run the tests.\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    rules        AI_COVENANT\.md, CONTRIBUTING\.md, \.github/copilot-instructions\.md: the rules of this repository for a commit - read them before the first commit; "
                                          r"a co-author trailer or a line a tool adds is spoken of in AI_COVENANT\.md\. Where they and what your session adds to a commit disagree, make no commit: stop, and ask the person to commit$"), result.out
    assert warned(result.out) == before, "the line is no warning: a repository with rules is not at fault"


def test_warns_of_a_revision_that_history_no_longer_holds(tmp_path):
    """A rebase, an amend or a squash replaces a commit, and a revision that named it names nothing, which the gate refuses: the preflight says so before the hand-off does."""
    git = Git(tmp_path)
    git.init()
    write(tmp_path / "docs" / "service.md", "# The service\n")
    git("add", "-A")
    git("commit", "-qm", "the source")
    first = git("rev-parse", "HEAD").strip()
    concept = tmp_path / ".lokf" / "knowledge" / "services" / "billing.md"

    def pinned(revision):
        write(concept, f"---\nid: services/billing\ngenerated:\n  by: process:ktl-librarian\n  at: 2026-12-09T10:00:00Z\n  revision: {revision}\nverified:\n  - by: human:ana\n    revision: \"{first[:12]}\"\n---\n\n"
              "# Billing\n\nrevision: 0123456789abcdef0123456789abcdef01234567\n")
        git("add", "-A")
        git("commit", "-qm", "a concept")

    def line():
        result = preflight(tmp_path)
        assert result, result.out
        return next((line for line in result.out.splitlines() if line.split()[1:2] == ["revisions"]), "")

    pinned(first)
    assert line() == "", f"a revision the history holds, whole or cut short, and a line of the body, are no warning: {line()}"
    pinned("sha256:" + "a" * 64)
    assert line() == "", "a digest is no commit"
    write(tmp_path / "docs" / "service.md", "# The service\n\nIt bills.\n")
    git("add", "-A")
    git("commit", "-qm", "the source, changed")
    second = git("rev-parse", "HEAD").strip()
    pinned(second)
    assert line() == ""
    git("reset", "-q", "--soft", "HEAD~2")
    git("commit", "-qm", "the two as one")
    assert git("cat-file", "-t", second).strip() == "commit", "the clone still holds the commit the squash replaced"
    assert re.match(rf"warn +revisions +1 revision value\(s\) name a commit that is not in the history of HEAD \({second[:10]}\), as after a rebase, an amend or a squash - the gate refuses each; "
                    r"knowledge-conventions\.sh names the concepts, and ktl-librarian repins them", line()), line()
    pinned("0123456789abcdef0123456789abcdef01234567")
    assert "(0123456789)" in line(), f"a commit no clone holds is named too: {line()}"


def test_counts_a_bundle_reached_through_a_link(tmp_path):
    write(tmp_path / "knowledge_bundle" / "x" / "a.md", "---\r\ntype: Service\r\n---\r\n")
    (tmp_path / ".lokf").mkdir()
    os.symlink("../knowledge_bundle", tmp_path / ".lokf" / "knowledge")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      bundle .*, 1 concepts"), (
        f"preflight did not read a linked bundle: {result.out}"
    )


def test_reads_gpgsign_yes_with_no_signing_key_as_signing_on(tmp_path):
    run(["git", "init", "-q", tmp_path])
    run(
        [
            "git",
            "-C",
            tmp_path,
            "-c",
            "user.name=c",
            "-c",
            "user.email=c@example.invalid",
            "commit",
            "-q",
            "--allow-empty",
            "--no-gpg-sign",
            "-m",
            "x",
        ]
    )
    run(["git", "-C", tmp_path, "config", "commit.gpgsign", "yes"])
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      signing .*by committer email"), (
        f"preflight misread commit.gpgsign = yes: {result.out}"
    )


@pytest.fixture
def half_installed(tmp_path):
    """A host with a bundle, holding the conventions script without its Python half, and no feedback recorder."""
    write(tmp_path / ".lokf" / "knowledge" / "x" / "a.md", "---\ntype: Service\n---\n")
    scripts = tmp_path / ".lokf" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(SCRIPTS / "knowledge-conventions.sh", scripts)
    return tmp_path


def test_warns_when_the_conventions_parser_is_missing_beside_the_shell_half(half_installed):
    """On such a host the gate fails, so the preflight says so even with no sidecar installed."""
    result = preflight(half_installed)
    assert result and matches(result.out, r"^warn    copies .*knowledge-conventions\.py missing"), (
        f"preflight did not report the missing knowledge-conventions.py: {result.out}"
    )


def test_names_a_missing_feedback_recorder_until_it_is_there(half_installed):
    """A scripts/ directory with no knowledge-feedback.sh sends ktl-docent back to editing feedback.md by hand."""
    result = preflight(half_installed)
    assert result and matches(result.out, r"^warn    copies .*knowledge-feedback\.sh missing"), (
        f"preflight did not report the missing knowledge-feedback.sh: {result.out}"
    )
    shutil.copy(SCRIPTS / "knowledge-feedback.sh", half_installed / ".lokf" / "scripts")
    result = preflight(half_installed)
    assert result and "knowledge-feedback.sh missing" not in result.out, (
        f"preflight still reports knowledge-feedback.sh as missing after it was laid down: {result.out}"
    )


@pytest.fixture
def scripted(tmp_path):
    """A host with a bundle, the pen and the conventions script, and no .venv."""
    write(tmp_path / ".lokf" / "knowledge" / "x" / "a.md", "---\ntype: Service\n---\n")
    scripts = tmp_path / ".lokf" / "scripts"
    scripts.mkdir(parents=True)
    for name in ("knowledge-apply.sh", "knowledge-apply.py", "knowledge-conventions.sh", "knowledge-conventions.py"):
        shutil.copy(SCRIPTS / name, scripts)
    return tmp_path


def failing_uv(tmp_path, python3_has_yaml=False):
    """A PATH whose uv prints its informational line, then an error, and whose python3 has pyyaml or not."""
    fakebin = tmp_path / "fakebin"
    write(fakebin / "uv", "#!/bin/sh\necho 'Using script environment at: /cache/env' >&2\necho 'x No solution found when resolving script dependencies:' >&2\nexit 1\n").chmod(0o755)
    write(fakebin / "python3", f"#!/bin/sh\nexit {0 if python3_has_yaml else 1}\n").chmod(0o755)
    return f"{fakebin}{os.pathsep}{os.environ['PATH']}"


def test_says_when_uv_lifts_the_date_for_the_scripts_behind_a_mirror(scripted, tmp_path):
    """Behind an index with no upload times, the scripts still run, as their own uv_ready lifts the date; the line says so."""
    path, log = mirror_uv(tmp_path, "PyYAML-6.0.3.tar.gz")
    result = preflight(scripted, env={"PATH": path})
    assert result and matches(result.out, r"^ok      scripts .*exclude-newer is lifted"), f"preflight did not report the lifted date: {result.out}"
    assert "--exclude-newer-package pyyaml=false" in log.read_text(), f"preflight did not install as the scripts do: {log.read_text()}"


def test_reports_scripts_uv_cannot_install_as_missing(scripted, tmp_path):
    """A host whose index uv cannot install from looked ready while the pen and the gate could not start. The line quotes uv's error, not the line before it."""
    result = preflight(scripted, env={"PATH": failing_uv(tmp_path)})
    assert result and matches(result.out, r"^missing scripts .*knowledge-apply\.py and knowledge-conventions\.py \(x No solution found"), (
        f"preflight did not report the scripts uv could not install: {result.out}"
    )
    assert "Using script environment" not in result.out, f"preflight quoted uv's informational line: {result.out}"
    assert matches(result.out, r"^Preflight: [1-9]"), f"preflight did not count the scripts as missing: {result.out}"


def test_names_only_the_conventions_check_when_the_pen_runs_on_python3(scripted, tmp_path):
    """The pen falls back to python3's pyyaml, so the line says the gate fails and not that ktl-librarian cannot write."""
    result = preflight(scripted, env={"PATH": failing_uv(tmp_path, python3_has_yaml=True)})
    assert result and matches(result.out, r"^missing scripts .*packages of knowledge-conventions\.py \(x No solution found.*the pen runs on python3"), (
        f"preflight did not single out the conventions script: {result.out}"
    )
    assert "ktl-librarian writes nothing" not in result.out, f"preflight blamed the pen, which runs on python3: {result.out}"


def test_reports_a_pen_with_no_python_to_start_on(scripted, tmp_path):
    """No .venv, no uv and no python3 with pyyaml: the pen cannot start, and the preflight says so."""
    fakebin = tmp_path / "fakebin"
    write(fakebin / "python3", "#!/bin/sh\nexit 1\n").chmod(0o755)
    dirs = [d for d in os.environ["PATH"].split(os.pathsep) if d and not os.access(os.path.join(d, "uv"), os.X_OK)]
    result = preflight(scripted, env={"PATH": os.pathsep.join([str(fakebin), *dirs])})
    assert result and matches(result.out, r"^missing scripts .*no uv, and no python3"), f"preflight said nothing of a pen that cannot start: {result.out}"


@pytest.fixture
def with_toolkit(scripted, tmp_path_factory):
    """The scripted host with an ingest manifest and a .lokf/.venv, whose python and lokf each write a line when started."""
    started = tmp_path_factory.mktemp("started") / "log"
    venv = scripted / ".lokf" / ".venv"
    for name in ("python", "lokf"):
        write(venv / "bin" / name, f'#!/bin/sh\necho "{name} $*" >> "{started}"\n').chmod(0o755)
    write(venv / "pyvenv.cfg", "home = /usr/bin\nversion_info = 3.12.0\n")
    # uv reads the project before it asks the toolkit's python, and refuses the template's placeholder name.
    write(scripted / ".lokf" / "pyproject.toml", (TEMPLATES / "pyproject.toml").read_text().replace("<PROJ_SLUG>", "acme"))
    write(scripted / ".lokf" / "ingest.yaml", "version: 1\nentries: []\n")
    for name in ("knowledge-ingest.sh", "knowledge-ingest.py"):
        shutil.copy(SCRIPTS / name, scripted / ".lokf" / "scripts")
    Git(scripted).init()
    return scripted, started


@pytest.mark.parametrize("how", TRACKED_TOOLKITS)
def test_does_not_start_a_program_of_a_toolkit_that_git_tracks(with_toolkit, how):
    """`uv sync` writes .lokf/.venv and git ignores it, so one that git tracks came with a commit. The sidecar skill runs its own preflight on a host before anyone has read it."""
    host, started = with_toolkit
    commit_the_toolkit(host, how)
    result = preflight(host)
    assert result and not started.exists(), f"the preflight started a program that a commit brought: {read(started)}"
    assert matches(result.out, r"^missing toolkit +git tracks \.lokf/\.venv, and a toolkit that a commit brings is not run"), f"preflight did not name the tracked toolkit: {result.out}"
    assert matches(result.out, r"^info    scripts +not probed, since git tracks") and matches(result.out, r"^info    ingest .*its status was not read, since git tracks"), (
        f"preflight did not say what it left alone: {result.out}"
    )
    assert matches(result.out, r"^Preflight: 1 missing, .*Missing disables: every step that looks in \.lokf/\.venv for its program"), f"preflight did not count the tracked toolkit: {result.out}"


def test_starts_the_toolkit_that_git_ignores(with_toolkit):
    """The toolkit that `uv sync` installed on this machine is the one the pen runs on, and the preflight asks it."""
    host, started = with_toolkit
    write(host / ".lokf" / ".gitignore", ".venv/\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-q", "-m", "a host whose toolkit git ignores")
    result = preflight(host)
    assert result and matches(result.out, r"^ok      scripts +the pen and the conventions script run on \.lokf/\.venv$") and "git tracks" not in result.out, (
        f"preflight did not ask the toolkit that git ignores: {result.out}"
    )
    assert "python -c import sys" in read(started), f"preflight did not start the ignored toolkit's python: {read(started)}"


def test_warns_when_the_gate_has_no_lock_in_git(tmp_path):
    """`uv sync --locked` fails when git holds no lock, so a host with the gate hears so before its next pull request does."""
    git = Git(tmp_path)
    git.init()
    write(
        tmp_path / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n"
    )
    shutil.copy(TEMPLATES / "pyproject.toml", tmp_path / ".lokf" / "pyproject.toml")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    shutil.copy(WORKFLOWS / "knowledge-registrar.yaml", tmp_path / ".github" / "workflows")
    git("add", "-A")
    git("commit", "-q", "-m", "a host with the gate and no lock")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    toolkit .*uv\.lock is not in git"), (
        f"preflight did not report the missing .lokf/uv.lock: {result.out}"
    )
    write(tmp_path / ".lokf" / "uv.lock", "version = 1\n")
    git("add", "-A")
    git("commit", "-q", "-m", "the lock is committed")
    result = preflight(tmp_path)
    assert result and "uv.lock is not in git" not in result.out, (
        f"preflight still reports .lokf/uv.lock as missing after it was committed: {result.out}"
    )


@pytest.mark.parametrize(
    "script",
    [
        "knowledge-preflight.sh",
        "knowledge-conventions.sh",
        "knowledge-provenance.sh",
        "knowledge-feedback.sh",
        "knowledge-apply.sh",
        "knowledge-report.sh",
    ],
)
def test_run_under_sh_stops_and_names_bash(script):
    result = run(["sh", SCRIPTS / script, "x"])
    assert not result, f"{script} run under sh did not stop: {result.out}"
    assert matches(result.out, r"^run this with bash"), f"{script} run under sh failed some other way: {result.out}"


# The last Python the scripts do not run on.
BEFORE_OLDEST = f"3.{int(OLDEST_PYTHON.split('.')[1]) - 1}"


@pytest.mark.parametrize("version, warned", [("2.7", True), ("3.6", True), (BEFORE_OLDEST, True), (OLDEST_PYTHON, False), ("3.20", False)])
def test_warns_about_a_python3_older_than_the_scripts_need(tmp_path, version, warned):
    fake = write(tmp_path / "fakebin" / "python3", f"#!/bin/sh\necho {version}\n")
    fake.chmod(0o755)
    result = preflight(tmp_path / "fakebin", env={"PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}"})
    warning = matches(result.out, rf"^warn    python +python3 is {re.escape(version)} .*uv run")
    assert result and bool(warning) == warned, f"python3 {version}: {result.out}"


@pytest.mark.parametrize("top, url, version, warning", [
    ("", "https://git.acme.example/wiki.git", "2.36.6", r"this git is 2\.36, and a git entry that names a host needs 2\.37 or later: wiki"),
    ("allow_private_addresses: true\n", "http://git.lan/wiki.git", "2.30.9", r"this git is 2\.30, and every git entry needs 2\.31 or later: wiki"),
], ids=["a host name needs 2.37", "any entry needs 2.31"])
def test_warns_when_git_is_too_old_for_an_ingest_git_entry(tmp_path, top, url, version, warning):
    """The ingest refuses a git entry with a git older than it needs, 2.31 for any and 2.37 for one held to a host's address, so the preflight warns first."""
    write(tmp_path / ".lokf" / "ingest.yaml", f'ingest_version: "1"\n{top}entries:\n  - id: wiki\n    kind: git\n    url: {url}\n    ref: main\n')
    scripts = tmp_path / ".lokf" / "scripts"
    scripts.mkdir(parents=True)
    for name in ("knowledge-ingest.sh", "knowledge-ingest.py"):
        shutil.copy(SCRIPTS / name, scripts)
    fake = write(tmp_path / "fakebin" / "git", f'#!/bin/sh\n[ "$1" = "--version" ] && {{ echo "git version {version}"; exit 0; }}\nexec {shutil.which("git")} "$@"\n')
    fake.chmod(0o755)
    # Through a proxy that resolves names, git gets no pin and needs no 2.37, so the run names no proxy.
    unproxied = {name: "" for name in ("https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY")}
    result = preflight(tmp_path, env={"PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}", **unproxied})
    assert result and matches(result.out, r"^warn    ingest +.*" + warning), f"preflight did not warn about git {version}: {result.out}"


def test_warns_when_it_screens_the_sidecar_skill_itself(tmp_path):
    """A skill installed for one user sits outside every repository, so run from its folder the preflight screens that folder."""
    skill = tmp_path / "ktl-sidecar"
    write(skill / "SKILL.md", "---\nname: ktl-sidecar\n---\n")
    shutil.copy(PREFLIGHT, write(skill / "templates" / "scripts" / "knowledge-preflight.sh", ""))
    result = bash(skill / "templates" / "scripts" / "knowledge-preflight.sh", cwd=skill)
    assert result and matches(result.out, r"^warn    root .*skill's own folder"), (
        f"preflight screened the ktl-sidecar skill as if it were the host: {result.out}"
    )


def test_names_skills_installed_for_one_user(tmp_path):
    home = tmp_path / "home"
    write(home / ".copilot" / "skills" / "ktl-prose" / "SKILL.md", "---\nname: ktl-prose\n---\n")
    result = preflight(tmp_path, env={"HOME": home})
    assert result and matches(result.out, r"^info    skills +user scope: ~/\.copilot/skills: prose; the scheduled librarian"), (
        f"preflight did not name a skill installed for one user: {result.out}"
    )


# A SKILL.md as the release holds it, and as `gh skill install` leaves it:
# the keys sorted, a quote YAML does not need dropped, a metadata block that
# names the source, and no blank line after the frontmatter.
RELEASED_SKILL_MD = """---
name: ktl-docent
description: 'Answer from the bundle. Use when: a question comes. Keywords: OKF, trust ladder.'
compatibility: 'Reads files; a label runs the skill''s own bash script.'
---

# Docent

Answer from the bundle first.
"""
GH_SKILL_MD = """---
compatibility: Reads files; a label runs the skill's own bash script.
description: 'Answer from the bundle. Use when: a question comes. Keywords: OKF, trust ladder.'
metadata:
    github-path: skills/ktl-docent
    github-ref: refs/tags/v1.0.0
    github-repo: https://github.com/acme/skills
    github-tree-sha: 0123456789abcdef0123456789abcdef01234567
name: ktl-docent
---
# Docent

Answer from the bundle first.
"""


@pytest.mark.parametrize(
    ("installed", "warns"),
    [
        (GH_SKILL_MD, False),
        (GH_SKILL_MD.replace("first.", "first, and say so."), True),
        (GH_SKILL_MD.replace("own bash script", "own script"), True),
    ],
    ids=["gh's rewrite of one release", "a changed body", "a changed value"],
)
def test_reads_a_copy_gh_rewrote_as_the_release_it_came_from(tmp_path, installed, warns):
    for folder, skill_md in ((".claude", RELEASED_SKILL_MD), (".agents", installed)):
        write(tmp_path / folder / "skills" / "ktl-docent" / "SKILL.md", skill_md)
        write(tmp_path / folder / "skills" / "ktl-docent" / "references" / "answering.md", "# Answering\n")
    result = preflight(tmp_path, env={"HOME": tmp_path / "home"})
    said = matches(result.out, r"^warn    skills +two copies of ktl-docent differ: \.claude/skills/ktl-docent and \.agents/skills/ktl-docent")
    assert result and bool(said) == warns, result.out


@pytest.mark.parametrize("markers", [("0.76.0\n", None), ("0.76.0\n", "0.75.0\n")], ids=["in one copy", "of two releases"])
def test_passes_over_the_release_file_ktl_leaves_in_a_copy(tmp_path, markers):
    """`ktl skills install` names its release in each copy, and a skill two releases hold alike is one skill."""
    for folder, marker in zip((".claude", ".agents"), markers):
        write(tmp_path / folder / "skills" / "ktl-docent" / "SKILL.md", RELEASED_SKILL_MD)
        if marker:
            write(tmp_path / folder / "skills" / "ktl-docent" / ".ktl-release", marker)
    result = preflight(tmp_path, env={"HOME": tmp_path / "home"})
    assert result and "two copies of ktl-docent differ" not in result.out, result.out


def test_warns_when_run_from_a_folder_inside_the_sidecar_skill(tmp_path):
    skill = tmp_path / "ktl-sidecar"
    write(skill / "SKILL.md", "---\nname: ktl-sidecar\n---\n")
    script = write(skill / "templates" / "scripts" / "knowledge-preflight.sh", "")
    shutil.copy(PREFLIGHT, script)
    result = bash(script, cwd=script.parent)
    assert result and matches(result.out, r"^warn    root .*skill's own folder"), (
        f"preflight screened a folder inside the ktl-sidecar skill as if it were the host: {result.out}"
    )


def test_a_repository_that_holds_the_skill_is_not_the_skill():
    result = preflight(".", cwd=REPO)
    assert result and not matches(result.out, r"^warn    root "), f"preflight took the skills repository for the skill: {result.out}"


def test_warns_when_the_lock_was_made_against_another_index(tmp_path):
    host = tmp_path / "host"
    write(host / ".lokf" / "uv.lock", '[[package]]\nname = "lokf"\nsource = { registry = "https://pypi.org/simple" }\n')
    # uv's settings come from the environment and a user uv.toml, so the test
    # runs with neither, and with an empty configuration folder.
    clean = {"unset": ("UV_DEFAULT_INDEX", "UV_INDEX_URL")}
    config = {"XDG_CONFIG_HOME": tmp_path / "config"}
    result = run(["bash", PREFLIGHT, host], env={**config, "UV_DEFAULT_INDEX": "https://reader:s3cret@nexus.example/repository/pypi/simple"}, **clean)
    assert result and matches(result.out, r"^warn    lock         \.lokf/uv\.lock was made against pypi\.org, and uv here reads nexus\.example "), (
        f"preflight did not say the lock names another index than uv reads: {result.out}"
    )
    assert "s3cret" not in result.out and "reader" not in result.out, f"preflight printed an index URL's credentials: {result.out}"
    write(tmp_path / "config" / "uv" / "uv.toml", '[[index]]\nname = "corp"\nurl = "https://pypi.org/simple"\ndefault = true\n')
    result = run(["bash", PREFLIGHT, host], env=config, **clean)
    assert result and not matches(result.out, r"^warn    lock"), f"preflight warned about a lock made against the index uv reads: {result.out}"


@pytest.mark.skipif(shutil.which("uv") is None, reason="the toolkit lines need uv")
def test_reads_a_floor_whose_extras_hold_a_space(tmp_path):
    write(tmp_path / ".lokf" / "pyproject.toml", re.sub(r"lokf\[[a-z,]+\]>=[\d.]+", "lokf[build, shacl]>=0.11.0", (TEMPLATES / "pyproject.toml").read_text()))
    result = preflight(tmp_path)
    assert result and "(floor >=0.11.0)" in result.out, f"preflight did not read a floor whose extras hold a space: {result.out}"


# The README template's link to LOKF's schema, at the commit tagged with the
# floor, and an older floor's.
LINK = next(line for line in (TEMPLATES / "README.md").read_text().split("\n") if re.search(r"nicholsn/lokf/.+/lokf\.yaml", line))
OLD_LINK = "- LOKF schema, from the commit tagged `v0.9.0`: <https://github.com/nicholsn/lokf/blob/eab5fe35b99e154bec9aabc03656446b891311f8/lokf.yaml>"


@pytest.mark.parametrize("lokf, link, why", [
    (None, LINK, None),
    (None, OLD_LINK, "on a line that does not name v{floor}"),
    (None, "- LOKF schema: <https://github.com/nicholsn/lokf/blob/v{floor}/lokf.yaml>", "at v{floor}, a tag or branch rather than a commit"),
    ('"lokf>=0.13.0"', LINK, "on a line that does not name v0.13.0"),
    ('"lokf>=0.12"', OLD_LINK, None),
], ids=["the floor's commit", "an older floor's commit", "the floor's tag", "a floor with no extras", "a floor no tag can name"])
def test_warns_when_the_readmes_schema_link_is_not_the_floors_commit(tmp_path, lokf, link, why):
    """With no sidecar installed to give the commit, the preflight reads what the link names."""
    text = (TEMPLATES / "pyproject.toml").read_text()
    floor = re.search(r'"lokf\[[a-z,]+\]>=([\d.]+)"', text).group(1)
    if lokf:
        text = re.sub(r'"lokf\[[a-z,]+\]>=[\d.]+"', lokf, text)
    write(tmp_path / ".lokf" / "pyproject.toml", text)
    write(tmp_path / ".lokf" / "README.md", f"# Acme\n\n{link.replace('{floor}', floor)}\n")
    result = preflight(tmp_path)
    found = re.search(r"^warn    readme +\.lokf/README\.md links LOKF's schema (.+) - move the link to the commit tagged v", result.out, re.M)
    want = why.replace("{floor}", floor) if why else None
    assert result and (found.group(1) if found else None) == want, f"preflight did not say {want!r} of the README's link: {result.out}"


def test_reads_the_floors_commit_from_the_installed_sidecars_template(tmp_path):
    """Where the installed sidecar sets the host's floor, its template's link gives the commit, so a link at another commit that names the floor is still found."""
    for name in ("README.md", "pyproject.toml"):
        write(tmp_path / "skills" / "ktl-sidecar" / "templates" / name, (TEMPLATES / name).read_text())
    write(tmp_path / ".lokf" / "pyproject.toml", (TEMPLATES / "pyproject.toml").read_text())
    ref = re.search(r"blob/([0-9a-f]{40})/", LINK).group(1)
    for link, warned in ((LINK, False), (LINK.replace(ref, "0" * 40), True)):
        write(tmp_path / ".lokf" / "README.md", f"# Acme\n\n{link}\n")
        result = preflight(tmp_path)
        found = matches(result.out, rf"^warn    readme +\.lokf/README\.md links LOKF's schema at 000000000000, where the installed sidecar's template links {ref[:12]} - ")
        assert result and found == warned, f"preflight {'did not warn' if warned else 'warned'} about a link at {link[-60:]}: {result.out}"


@pytest.mark.skipif(shutil.which("uv") is None, reason="the toolkit lines need uv")
@pytest.mark.parametrize("copy, locked, stale", [
    ("0.8.0", "0.9.0", True),
    ("0.9.0", "0.9.0", False),
    ("0.9.1", "0.9.1", False),
    ("0.9.0", "0.9.1", True),
    (None, "0.9.0", False),
], ids=["an older copy", "the locked release's copy", "a lock above the floor", "a copy behind the lock", "no copy"])
@pytest.mark.parametrize("where", [".lokf/schema", ".lokf"], ids=["in the schema folder", "at the root of .lokf"])
def test_warns_when_the_pinned_core_schema_is_not_the_locked_lokfs(tmp_path, copy, locked, stale, where):
    """A domain vocabulary imports the copy of lokf.yaml beside it, and the gate runs the lokf that uv.lock pins. Under lokf 0.9.0 a bare-date stale_after is a datetime, which 0.8.0's copy rejects.

    The floor is the template's in every case and plays no part, so a lock on 0.9.1 with a copy to match gives no warning.
    """
    write(tmp_path / ".lokf" / "pyproject.toml", (TEMPLATES / "pyproject.toml").read_text())
    write(tmp_path / ".lokf" / "uv.lock", f'version = 1\n\n[[package]]\nname = "lokf"\nversion = "{locked}"\nsource = {{ registry = "https://pypi.org/simple" }}\n')
    if copy:
        write(tmp_path / where / "lokf.yaml", f"id: https://w3id.org/lokf/schema\nname: lokf\nversion: {copy}\n")
    result = preflight(tmp_path)
    found = matches(result.out, rf"^warn    core +{re.escape(where)}/lokf\.yaml is lokf {re.escape(str(copy))}'s schema and the toolkit is lokf {re.escape(locked)} ")
    assert result and found == stale, f"preflight {'did not warn' if stale else 'warned'} about a {copy} copy under a lock on {locked}: {result.out}"


@pytest.mark.skipif(shutil.which("uv") is None, reason="the toolkit lines need uv")
@pytest.mark.parametrize("extra", [True, False], ids=["with the shacl extra", "without it"])
def test_warns_when_the_lock_holds_no_pyshacl(tmp_path, extra):
    """The gate's recipe checks LOKF's SHACL shapes only where uv.lock holds pyshacl."""
    write(tmp_path / ".lokf" / "pyproject.toml", (TEMPLATES / "pyproject.toml").read_text())
    shacl = '\n[[package]]\nname = "pyshacl"\nversion = "0.30.1"\nsource = { registry = "https://pypi.org/simple" }\n' if extra else ""
    write(tmp_path / ".lokf" / "uv.lock", f'version = 1\n\n[[package]]\nname = "lokf"\nversion = "0.10.0"\nsource = {{ registry = "https://pypi.org/simple" }}\n{shacl}')
    result = preflight(tmp_path)
    warned = matches(result.out, r"^warn    toolkit +uv\.lock holds no pyshacl")
    assert result and warned != extra, f"preflight {'warned' if extra else 'did not warn'} about pyshacl: {result.out}"


def test_checks_each_copy_of_the_core_schema(tmp_path):
    """An older linkml-sidecar imports the copy at the root of .lokf/ by its path, so a current copy in .lokf/schema/ does not stand for it."""
    write(tmp_path / ".lokf" / "pyproject.toml", (TEMPLATES / "pyproject.toml").read_text())
    write(tmp_path / ".lokf" / "uv.lock", 'version = 1\n\n[[package]]\nname = "lokf"\nversion = "0.9.1"\nsource = { registry = "https://pypi.org/simple" }\n')
    write(tmp_path / ".lokf" / "schema" / "lokf.yaml", "id: https://w3id.org/lokf/schema\nname: lokf\nversion: 0.9.1\n")
    write(tmp_path / ".lokf" / "lokf.yaml", "id: https://w3id.org/lokf/schema\nname: lokf\nversion: 0.8.0\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    core +\.lokf/lokf\.yaml is lokf 0\.8\.0's schema"), f"preflight checked only one copy: {result.out}"
    assert not matches(result.out, r"^warn    core +\.lokf/schema/"), f"preflight warned about the current copy: {result.out}"


SCHEMA_FILE = "id: https://acme.example/schema/{0}\nname: {0}\nimports:\n  - linkml:types\n  - lokf\n"


@pytest.mark.parametrize("files, line, want", [
    ({".lokf/acme.yaml": "acme", ".lokf/lokf.yaml": "lokf"}, "acme.yaml", r"^info    schema +schema files at the root of \.lokf/: acme\.yaml lokf\.yaml - git mv them into \.lokf/schema/"),
    ({".lokf/schema/acme.yaml": "acme", ".lokf/schema/lokf.yaml": "lokf"}, "schema/acme.yaml", None),
    ({".lokf/schema/catalogue.yaml": "domain", ".lokf/catalogue.yaml": "domain"}, "catalogue.yaml", r"^warn    schema +both \.lokf/ and \.lokf/schema/ hold catalogue\.yaml - keep the copy in schema/, git rm the other"),
    ({".lokf/schema/catalogue.yaml": "domain", ".lokf/catalogue.yaml": "domain", ".lokf/acme.yaml": "acme"}, "schema/catalogue.yaml", r"^info    schema +schema files at the root of \.lokf/: acme\.yaml - git mv"),
    ({".lokf/lokf.yaml": "lokf"}, "../.linkml/src/acme/schema/acme.yaml", None),
    ({".lokf/lokf.yaml": "lokf", ".lokf/schema/lokf.yaml": "lokf"}, "../.linkml/src/acme/schema/acme.yaml", None),
], ids=["at the root", "in the folder", "a copy left behind", "a stray file beside a copy left behind", "a linkml-sidecar schema", "a linkml-sidecar schema beside a copy in the folder"])
def test_names_schema_files_outside_the_schema_folder(tmp_path, files, line, want):
    """Schema files belong in .lokf/schema/. One left at the root beside a namesake there is the copy the sync no longer keeps current; an older linkml-sidecar schema imports the root copy by its path, so its move is not suggested."""
    write(tmp_path / ".lokf" / "justfile", f'bundle := "knowledge"\nschema := "{line}"\n')
    write(tmp_path / ".lokf" / "ingest.yaml", "entries: []\n")
    for path, name in files.items():
        write(tmp_path / path, SCHEMA_FILE.format(name))
    result = preflight(tmp_path)
    lines = [l for l in result.out.split("\n") if re.match(r"^(info|warn) +schema ", l)]
    if want is None:
        assert result and not lines, f"preflight named schema files it should leave alone: {lines}"
    else:
        assert result and matches(result.out, want), f"preflight did not say {want}: {lines}"
        assert not any("ingest.yaml" in l for l in lines), f"preflight read the ingest manifest as a schema file: {lines}"


@pytest.mark.parametrize("held, moved, federates, told", [("schema/domain.yaml", False, True, True), ("domain.yaml", False, True, True), ("schema/domain.yaml", True, True, False), ("schema/domain.yaml", False, False, False)],
                         ids=["in schema/", "at the root of .lokf/", "beside catalogue.yaml", "a host that federates nothing"])
def test_tells_a_domain_host_that_holds_domain_yaml_and_names_no_vocabulary(tmp_path, held, moved, federates, told):
    """A domain host may hold the vocabulary under its earlier name while its justfile names none. The sync gives it no catalogue.yaml beside that file, so the preflight says the move is the host's own."""
    write(tmp_path / ".lokf" / "justfile", 'bundle := "knowledge"\nschema := ""\n')
    write(tmp_path / ".lokf" / held, SCHEMA_FILE.format("domain"))
    if moved:
        write(tmp_path / ".lokf" / "schema" / "catalogue.yaml", SCHEMA_FILE.format("catalogue"))
    if federates:
        write(tmp_path / ".github" / "workflows" / "knowledge-federation.yaml", "name: federation\n")
    result = preflight(tmp_path)
    said = matches(result.out, rf"^info    schema +\.lokf/{re.escape(held)} is catalogue\.yaml under the name it had before - a sync adds no second vocabulary beside it; move to catalogue\.yaml by hand")
    assert result and bool(said) == told, f"preflight {'did not name' if told else 'named'} the earlier name: {result.out}"


@pytest.mark.parametrize("line, federates, told", [("schema/domain.yaml", True, True), ("domain.yaml", True, True), ("schema/domain.yaml", False, False), ("schema/catalogue.yaml", True, False)],
                         ids=["a domain host on the earlier name", "at the root of .lokf/", "a host that federates nothing", "a domain host on catalogue.yaml"])
def test_tells_a_domain_host_that_domain_yaml_is_the_earlier_name(tmp_path, line, federates, told):
    """The sync adds no second vocabulary beside the one the justfile names, so a domain host still on domain.yaml is told the move is its own."""
    write(tmp_path / ".lokf" / "justfile", f'bundle := "knowledge"\nschema := "{line}"\n')
    write(tmp_path / ".lokf" / line, SCHEMA_FILE.format("domain"))
    if federates:
        write(tmp_path / ".github" / "workflows" / "knowledge-federation.yaml", "name: federation\n")
    result = preflight(tmp_path)
    said = matches(result.out, rf"^info    schema +the justfile's schema line names {re.escape(line)}, the name catalogue\.yaml had before - a sync adds no second vocabulary beside it; move to catalogue\.yaml by hand")
    assert result and bool(said) == told, f"preflight {'did not name' if told else 'named'} the earlier name: {result.out}"


@pytest.mark.parametrize("line, table, warning", [
    ("", 'schema = "acme.yaml"', r"the justfile's schema line is empty - the recipes check against it, the release and the librarian do not"),
    ("other.yaml", "schema = 'acme.yaml'", r"the justfile's schema line is other\.yaml - the recipes check against the line"),
    ("acme.yaml", 'schema = "./acme.yaml"  # beside the bundle', None),
], ids=["the line is empty", "the two differ", "one file, spelt two ways"])
def test_warns_when_tool_lokf_names_another_schema_than_the_justfile(tmp_path, line, table, warning):
    """A lokf command given no --schema reads `[tool.lokf] schema`; the release and the librarian read only the justfile's line."""
    write(tmp_path / ".lokf" / "justfile", f'bundle := "knowledge"\nschema := "{line}"\n')
    write(tmp_path / ".lokf" / "pyproject.toml", f'[project]\nname = "x"\n\n[tool.lokf]\n{table}\n\n[tool.other]\nschema = "z.yaml"\n')
    result = preflight(tmp_path)
    if warning is None:
        assert result and not matches(result.out, r"^warn    schema"), f"preflight warned about one schema file: {result.out}"
    else:
        assert result and matches(result.out, r"^warn    schema +\[tool\.lokf\] schema in \.lokf/pyproject\.toml is acme\.yaml and " + warning), (
            f"preflight did not warn about the two schema settings: {result.out}"
        )


@pytest.mark.parametrize("form", ["key::", "~/"])
def test_an_ssh_signing_key_given_as_the_key_or_under_the_home_folder_is_found_on_file(tmp_path, form):
    """git documents both forms. Read as a file name, each made the preflight warn that the key was not on file."""
    key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPreflightFixtureKeyAda0000000000000000000000 ada"
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "ada.pub").write_text(key + "\n", encoding="utf-8")
    (repo / ".lokf" / "curators").mkdir(parents=True)
    (repo / ".lokf" / "curators" / "ada.pub").write_text(key + "\n", encoding="utf-8")
    (repo / ".lokf" / "knowledge").mkdir()
    (repo / ".lokf" / "knowledge" / "index.md").write_text("# Acme\n", encoding="utf-8")
    run(["git", "init", "-q", repo])
    for name, value in (("gpg.format", "ssh"), ("commit.gpgsign", "true"), ("user.signingkey", f"key::{key}" if form == "key::" else "~/.ssh/ada.pub")):
        run(["git", "-C", repo, "config", name, value])
    result = preflight(".", cwd=repo, env={"HOME": str(home)})
    assert matches(result.out, r"^ok +curators .*yours is on file"), f"preflight did not find a key given as {form}: {result.out}"
