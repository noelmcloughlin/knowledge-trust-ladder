"""The `ktl` package on PyPI carries the skills unchanged, installs them, and checks them.

pyproject.toml builds a wheel that holds skills/ and .claude-plugin/ beside
the `ktl` command (src/ktl/cli.py), and alias/pyproject.toml builds
`knowledge-trust-ladder`, which holds no code and installs ktl at its own
version. A person at a site that reaches only a package index installs the
skills with that command, so it has to earn the trust the other installers
have:

- every file of every skill, and nothing else, byte for byte, with each
  script's executable bit;
- the folder each agent reads, at each scope, the project's being the
  repository's top folder, and a folder given by hand;
- one skill or all six, and a refusal of a name the package does not carry;
- a line that says which agent it served, one that names another agent
  whose settings the home folder holds where the default agent's are not,
  and one for the other agents' copies it left at another release;
- the same install lines on every page that gives them, one for each agent
  the command knows, and no line on those pages the command refuses;
- an earlier copy replaced whole, so a file the new release dropped is gone,
  and left whole when a copy fails;
- a plain message, not a traceback, when a folder cannot be written;
- a status that tells this package's copy from a changed one, and reads a
  copy `gh skill install` rewrote as the same release;
- an update that replaces the KTL skills in each folder that holds them,
  whichever agent reads it, adds no skill, gives a script its executable
  bit back, and leaves a copy `gh skill install` wrote, a link, and a skill
  the package does not carry, each with a line that says so;
- a file in each copy an installed package writes that names its release,
  which a comparison passes over, and by which an update leaves a copy a
  later release installed;
- the standard library alone, on the oldest Python the package claims, which
  pypi.yml tries each release on;
- a build on the Python pypi.yml names, from the hashes
  .pypi/requirements.txt holds, that makes the same bytes twice, into a
  folder holding the two files pypi.yml expects.

The command tests run the command from this checkout, where it finds the
skills in the repository. The wheel tests build the packages with uv, and
are skipped where uv is missing.
"""

from __future__ import annotations

import ast
import filecmp
import importlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

from conftest import OLDEST_PYTHON, REPO

SRC = REPO / "src"
SKILLS = sorted(p.parent.name for p in (REPO / "skills").glob("*/SKILL.md"))
CONSTRAINTS = REPO / ".pypi" / "requirements.txt"
PYPI = REPO / ".github" / "workflows" / "pypi.yml"


def ktl(*args: str, cwd: Path | None = None, home: Path | None = None, python: list[str] | None = None):
    env = dict(os.environ, PYTHONPATH=str(SRC))
    if home is not None:
        env["HOME"] = str(home)
        env["USERPROFILE"] = str(home)
    return subprocess.run(
        [*(python or [sys.executable]), "-m", "ktl", *args],
        cwd=cwd or REPO,
        env=env,
        capture_output=True,
        text=True,
    )


def tracked(*paths: str) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-s", *paths], cwd=REPO, capture_output=True, text=True, check=True)
    return [line for line in out.stdout.splitlines() if line]


def tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def as_gh_installs(skill_md: str, ref: str) -> str:
    """A SKILL.md as `gh skill install` leaves it: the keys sorted, a quote
    YAML does not need dropped, a metadata block naming the source, and no
    blank line after the frontmatter."""
    lines = skill_md.splitlines()
    end = lines.index("---", 1)
    head = {}
    for line in lines[1:end]:
        key, value = line.split(":", 1)
        value = value.strip()
        if value.startswith("'") and ": " not in value and "#" not in value:
            value = value[1:-1].replace("''", "'")
        head[key] = value
    head["metadata"] = f"\n    github-path: skills/x\n    github-ref: {ref}\n    github-tree-sha: {'0' * 40}"
    rows = [f"{key}:{value}" if key == "metadata" else f"{key}: {value}" for key, value in sorted(head.items())]
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return "\n".join(["---", *rows, "---", body]) + "\n"


def test_the_six_skills_are_what_the_package_carries():
    assert SKILLS == [
        "ktl-curator",
        "ktl-docent",
        "ktl-librarian",
        "ktl-prose",
        "ktl-sidecar",
        "ktl-website",
    ]


def test_list_names_each_skill_with_its_first_sentence():
    run = ktl("skills", "list")
    assert run.returncode == 0, run.stderr
    rows = [line.split("\t") for line in run.stdout.splitlines()]
    assert [name for name, _ in rows] == SKILLS
    for name, summary in rows:
        assert summary.endswith("."), (name, summary)
        assert "''" not in summary, (name, summary)


def test_skills_with_no_action_lists_them_as_lokf_skills_does():
    run = ktl("skills")
    assert run.returncode == 0, run.stderr
    assert run.stdout == ktl("skills", "list").stdout


def test_path_prints_the_skills_and_the_marketplace():
    assert ktl("skills", "path").stdout.strip() == str(REPO / "skills")
    marketplace = Path(ktl("skills", "path", "--marketplace").stdout.strip())
    assert (marketplace / ".claude-plugin" / "marketplace.json").is_file()
    assert (marketplace / "skills" / "ktl-docent" / "SKILL.md").is_file()


def test_install_copies_every_skill_byte_for_byte_with_its_modes(tmp_path):
    dest = tmp_path / "skills"
    run = ktl("skills", "install", "--dest", str(dest))
    assert run.returncode == 0, run.stderr
    assert "Installed 6 skills" in run.stdout
    expected = {}
    for line in tracked("skills"):
        mode, _, _, path = line.split(maxsplit=3)
        expected[path[len("skills/") :]] = mode
    assert sorted(tree(dest)) == sorted(expected)
    for rel, mode in expected.items():
        assert (dest / rel).read_bytes() == (REPO / "skills" / rel).read_bytes(), rel
        executable = bool((dest / rel).stat().st_mode & stat.S_IXUSR)
        assert executable == (mode == "100755"), rel


def test_install_replaces_an_earlier_copy_whole(tmp_path):
    dest = tmp_path / "skills"
    stale = dest / "ktl-docent" / "scripts" / "dropped-in-a-later-release.sh"
    stale.parent.mkdir(parents=True)
    stale.write_text("echo old\n")
    assert ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent").returncode == 0
    assert not stale.exists()
    assert (dest / "ktl-docent" / "SKILL.md").is_file()
    assert sorted(p.name for p in dest.iterdir()) == ["ktl-docent"], "no staging folder is left behind"


def test_a_failed_copy_leaves_the_earlier_release_whole(tmp_path, monkeypatch):
    """Every skill is copied before any old one is swapped out, so a copy that fails part way changes nothing."""
    monkeypatch.syspath_prepend(str(SRC))
    cli = importlib.import_module("ktl.cli")
    dest = tmp_path / "skills"
    for name in ("ktl-curator", "ktl-docent"):
        (dest / name).mkdir(parents=True)
        (dest / name / "SKILL.md").write_text("an earlier release\n")
    copytree = shutil.copytree

    def copy_until_the_second_skill(source, target, *args, **kwargs):
        if Path(target).name == "ktl-docent":
            raise OSError(28, "No space left on device", str(target))
        return copytree(source, target, *args, **kwargs)

    monkeypatch.setattr(cli.shutil, "copytree", copy_until_the_second_skill)
    with pytest.raises(OSError):
        cli.install(["ktl-curator", "ktl-docent"], dest)
    for name in ("ktl-curator", "ktl-docent"):
        assert (dest / name / "SKILL.md").read_text() == "an earlier release\n", name
    assert sorted(p.name for p in dest.iterdir()) == ["ktl-curator", "ktl-docent"], "the staging folder is removed"


def test_install_follows_no_link_out_of_the_folder(tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "keep.txt").write_text("mine\n")
    dest = tmp_path / "skills"
    dest.mkdir()
    (dest / "ktl-docent").symlink_to(outside, target_is_directory=True)
    assert ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent").returncode == 0
    assert (outside / "keep.txt").read_text() == "mine\n"
    assert not (dest / "ktl-docent").is_symlink()
    assert (dest / "ktl-docent" / "SKILL.md").is_file()


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs a folder the user cannot write")
def test_install_says_plainly_when_it_cannot_write_the_folder(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        run = ktl("skills", "install", "--dest", str(locked / "skills"))
    finally:
        locked.chmod(0o700)
    assert run.returncode == 1
    assert run.stderr.startswith("ktl: Permission denied: "), run.stderr
    assert "Traceback" not in run.stderr


@pytest.mark.parametrize(
    ("agent", "scope", "folder"),
    [
        ("claude-code", "user", "home/.claude/skills"),
        ("claude-code", "project", "project/.claude/skills"),
        ("codex", "user", "home/.agents/skills"),
        ("codex", "project", "project/.agents/skills"),
        ("github-copilot", "user", "home/.copilot/skills"),
        ("github-copilot", "project", "project/.agents/skills"),
    ],
)
def test_install_finds_each_agents_folder(tmp_path, agent, scope, folder):
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    run = ktl("skills", "install", "--agent", agent, "--scope", scope, "--skill", "ktl-prose", cwd=project, home=home)
    assert run.returncode == 0, run.stderr
    assert (tmp_path / folder / "ktl-prose" / "SKILL.md").is_file()
    assert [p for p in tmp_path.rglob("SKILL.md")] == [tmp_path / folder / "ktl-prose" / "SKILL.md"]


@pytest.mark.parametrize("marker", ["folder", "file"], ids=["a clone", "a worktree"])
def test_project_scope_is_the_repository_top_folder_from_any_folder_in_it(tmp_path, marker):
    project = tmp_path / "project"
    deeper = project / "docs" / "guides"
    deeper.mkdir(parents=True)
    if marker == "folder":
        (project / ".git").mkdir()
    else:
        (project / ".git").write_text("gitdir: /elsewhere/.git/worktrees/project\n")
    run = ktl("skills", "install", "--agent", "claude-code", "--scope", "project", "--skill", "ktl-prose", cwd=deeper, home=tmp_path)
    assert run.returncode == 0, run.stderr
    assert [p for p in tmp_path.rglob("SKILL.md")] == [project / ".claude" / "skills" / "ktl-prose" / "SKILL.md"]


@pytest.mark.parametrize(("scope", "folder"), [("user", "home/.copilot/skills"), ("project", "project/.agents/skills")])
def test_install_with_no_agent_named_serves_github_copilot(tmp_path, scope, folder):
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    run = ktl("skills", "install", "--scope", scope, "--skill", "ktl-docent", cwd=project, home=home)
    assert run.returncode == 0, run.stderr
    assert [p for p in tmp_path.rglob("SKILL.md")] == [tmp_path / folder / "ktl-docent" / "SKILL.md"]
    assert f" for github-copilot into {tmp_path / folder}: ktl-docent\n" in run.stdout, run.stdout
    said = "No --agent was named, so github-copilot is the agent. For another agent, add --agent claude-code or --agent codex.\n"
    assert run.stdout.endswith(said), run.stdout


def test_install_says_which_agent_it_served_and_no_more_when_one_was_named(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    named = ktl("skills", "install", "--scope", "user", "--agent", "claude-code", "--skill", "ktl-docent", cwd=tmp_path, home=home)
    assert named.returncode == 0, named.stderr
    assert named.stdout.startswith("Installed 1 skill from ktl "), named.stdout
    assert named.stdout.endswith(f" for claude-code into {home / '.claude' / 'skills'}: ktl-docent\n"), named.stdout
    assert named.stdout.count("\n") == 1, named.stdout
    dest = tmp_path / "skills"
    given = ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent", cwd=tmp_path, home=home)
    assert given.returncode == 0, given.stderr
    assert given.stdout.endswith(f" into {dest}: ktl-docent\n") and "github-copilot" not in given.stdout, given.stdout
    assert given.stdout.count("\n") == 1, "a folder given by hand is no agent's, and no other folder is looked at"


def test_install_names_another_agents_copy_it_left_at_another_release(tmp_path):
    """A person who updates one agent's copy and uses another agent is told of the copy left behind."""
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    (project / ".git").mkdir(parents=True)

    def install(*args: str) -> str:
        run = ktl("skills", "install", "--skill", "ktl-docent", *args, cwd=project, home=home)
        assert run.returncode == 0, run.stderr
        return run.stdout

    install("--scope", "user", "--agent", "claude-code")
    assert "also holds" not in install("--scope", "user"), "a copy of this release is no news"
    with (home / ".claude" / "skills" / "ktl-docent" / "SKILL.md").open("a", encoding="utf-8") as earlier:
        earlier.write("A line an earlier release held.\n")
    said = install("--scope", "user")
    assert said.endswith(
        "~/.claude/skills also holds KTL skills, and they differ from this package's. "
        "To replace them, run ktl skills update --scope user.\n"
    ), said
    assert "also holds" not in install("--scope", "project"), "the note is about the scope the install wrote"
    assert "also holds" not in install("--scope", "user", "--agent", "claude-code")
    assert "also holds" not in install("--scope", "user"), "the copy it named is now this release's"


def test_install_names_each_project_folder_whose_copy_differs_and_update_replaces_them(tmp_path):
    """The command the line gives reaches `.github/skills` too, which `install` writes only by --dest."""
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    (project / ".git").mkdir(parents=True)
    for folder in (".agents/skills", ".github/skills"):
        (project / folder / "ktl-docent").mkdir(parents=True)
        (project / folder / "ktl-docent" / "SKILL.md").write_text("an earlier release\n")
    run = ktl("skills", "install", "--scope", "project", "--agent", "claude-code", "--skill", "ktl-docent", cwd=project, home=home)
    assert run.returncode == 0, run.stderr
    assert run.stdout.endswith(
        f"{project / '.agents' / 'skills'} and {project / '.github' / 'skills'} also hold KTL skills, "
        "and they differ from this package's. To replace them, run ktl skills update --scope project.\n"
    ), run.stdout
    assert ktl("skills", "update", "--scope", "project", cwd=project, home=home).returncode == 0
    assert ktl("skills", "status", cwd=project, home=home).returncode == 0


def test_install_with_no_agent_named_says_whose_settings_the_home_folder_holds(tmp_path):
    """A person who uses Claude Code alone pastes the line that names no agent, and is told so."""
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".codex").mkdir()
    hint = "The home folder held ~/.claude and ~/.codex and no ~/.copilot, so your agent may be claude-code or codex.\n"
    run = ktl("skills", "install", "--scope", "user", "--skill", "ktl-docent", cwd=tmp_path, home=home)
    assert run.returncode == 0 and run.stdout.endswith(hint), run.stdout
    run = ktl("skills", "install", "--scope", "user", "--skill", "ktl-docent", cwd=tmp_path, home=home)
    assert "may be" not in run.stdout, "the first install made ~/.copilot, so the folder says no more"


def test_install_refuses_an_agent_it_does_not_know_and_names_dest(tmp_path):
    run = ktl("skills", "install", "--scope", "user", "--agent", "cursor", cwd=tmp_path, home=tmp_path)
    assert run.returncode == 2
    assert "no agent named cursor; --agent takes claude-code, codex or github-copilot. For any other agent, give the folder it reads with --dest" in run.stderr, run.stderr
    assert list(tmp_path.iterdir()) == []
    assert "--agent {claude-code,codex,github-copilot}" in ktl("skills", "install", "--help").stdout


@pytest.mark.parametrize(
    ("args", "says"),
    [
        (["--skill", "ktl-nonesuch", "--dest", "x"], "no skill named ktl-nonesuch"),
        (["--agent", "codex"], "name the scope"),
        (["--agent", "codex", "--scope", "user", "--dest", "x"], "not both"),
        (["--scope", "user", "--dest", "x"], "not both"),
        ([], "name the scope"),
    ],
)
def test_install_refuses_what_it_cannot_do_and_writes_nothing(tmp_path, args, says):
    run = ktl("skills", "install", *args, cwd=tmp_path, home=tmp_path)
    assert run.returncode == 2
    assert says in run.stderr
    assert list(tmp_path.iterdir()) == []


def test_status_says_a_fresh_install_is_this_packages(tmp_path):
    dest = tmp_path / "skills"
    assert ktl("skills", "install", "--dest", str(dest)).returncode == 0
    run = ktl("skills", "status", "--dest", str(dest))
    assert run.returncode == 0, run.stdout + run.stderr
    for name in SKILLS:
        assert f"  {name:<14} same as this package\n" in run.stdout, run.stdout
    assert "not here" not in run.stdout


def test_status_names_what_changed_and_exits_1(tmp_path):
    dest = tmp_path / "skills"
    assert ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent").returncode == 0
    (dest / "ktl-docent" / "references" / "added-by-hand.md").write_text("mine\n")
    run = ktl("skills", "status", "--dest", str(dest))
    assert run.returncode == 1
    assert "ktl-docent     differs from this package in 1 file (references/added-by-hand.md)" in run.stdout, run.stdout
    assert run.stdout.endswith(f"To replace the copies that differ, run ktl skills update --dest {dest}.\n"), run.stdout


def test_status_reads_a_copy_gh_rewrote_as_the_same_release(tmp_path):
    dest = tmp_path / "skills"
    assert ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent").returncode == 0
    skill_md = dest / "ktl-docent" / "SKILL.md"
    skill_md.write_text(as_gh_installs(skill_md.read_text(encoding="utf-8"), "refs/tags/v9.9.9"), encoding="utf-8")
    script = next((dest / "ktl-docent" / "scripts").glob("*.sh"))
    script.chmod(0o644)
    run = ktl("skills", "status", "--dest", str(dest))
    assert run.returncode == 0, run.stdout
    assert (
        "ktl-docent     same as this package, though 1 script lost the executable bit; installed by gh skill from v9.9.9"
        in run.stdout
    ), run.stdout
    skill_md.write_text(skill_md.read_text(encoding="utf-8") + "A line the release does not hold.\n", encoding="utf-8")
    run = ktl("skills", "status", "--dest", str(dest))
    assert run.returncode == 1
    assert "differs from this package in 1 file (SKILL.md); installed by gh skill from v9.9.9" in run.stdout, run.stdout


def test_status_checks_each_agents_folder_at_both_scopes_and_names_the_empty_ones(tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    (project / ".git").mkdir(parents=True)
    assert ktl("skills", "install", "--agent", "claude-code", "--scope", "project", cwd=project, home=home).returncode == 0
    assert ktl("skills", "install", "--scope", "user", "--skill", "ktl-docent", cwd=project, home=home).returncode == 0
    run = ktl("skills", "status", cwd=project, home=home)
    assert run.returncode == 0, run.stdout
    assert f"{project / '.claude' / 'skills'} (read by claude-code, project)" in run.stdout, run.stdout
    assert "~/.copilot/skills (read by github-copilot, user)" in run.stdout, run.stdout
    assert "  not here       ktl-curator, ktl-librarian, ktl-prose, ktl-sidecar, ktl-website" in run.stdout, run.stdout
    assert "No KTL skill in " in run.stdout and "~/.agents/skills" in run.stdout, run.stdout


def stale(skill: Path) -> None:
    with (skill / "SKILL.md").open("a", encoding="utf-8") as earlier:
        earlier.write("A line an earlier release held.\n")


def test_update_replaces_each_agents_earlier_copy_and_adds_no_skill(tmp_path):
    """A person who upgrades names no agent, and each folder that holds KTL skills is brought to this release."""
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    (project / ".git").mkdir(parents=True)
    for agent in (["--agent", "claude-code"], ["--agent", "codex"], []):
        run = ktl("skills", "install", "--scope", "user", "--skill", "ktl-docent", *agent, cwd=project, home=home)
        assert run.returncode == 0, run.stderr
    assert ktl("skills", "install", "--scope", "project", "--skill", "ktl-prose", cwd=project, home=home).returncode == 0
    stale(home / ".claude" / "skills" / "ktl-docent")
    stale(home / ".agents" / "skills" / "ktl-docent")
    version = ktl("--version").stdout.strip()
    run = ktl("skills", "update", cwd=project, home=home)
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == [
        f"Nothing to update from {version} for codex, github-copilot in {project / '.agents' / 'skills'}.",
        f"Updated 1 skill from {version} for claude-code in ~/.claude/skills: ktl-docent",
        f"Updated 1 skill from {version} for codex in ~/.agents/skills: ktl-docent",
        f"Nothing to update from {version} for github-copilot in ~/.copilot/skills.",
    ], run.stdout
    assert ktl("skills", "status", cwd=project, home=home).returncode == 0
    assert [p.name for p in (home / ".claude" / "skills").iterdir()] == ["ktl-docent"], "update adds no skill"
    stale(home / ".claude" / "skills" / "ktl-docent")
    run = ktl("skills", "update", "--scope", "project", cwd=project, home=home)
    assert run.stdout == f"Nothing to update from {version} for codex, github-copilot in {project / '.agents' / 'skills'}.\n", run.stdout
    assert ktl("skills", "status", "--dest", str(home / ".claude" / "skills")).returncode == 1, "--scope narrows"


def test_update_leaves_a_gh_copy_a_link_and_a_skill_the_package_does_not_carry(tmp_path):
    dest, checkout = tmp_path / "skills", tmp_path / "checkout"
    for folder in (dest, checkout):
        assert ktl("skills", "install", "--dest", str(folder), "--skill", "ktl-docent", "--skill", "ktl-prose").returncode == 0
    skill_md = dest / "ktl-docent" / "SKILL.md"
    gh_copy = as_gh_installs(skill_md.read_text(encoding="utf-8"), "refs/tags/v0.1.0")
    skill_md.write_text(gh_copy + "A line an earlier release held.\n", encoding="utf-8")
    shutil.rmtree(dest / "ktl-prose")
    (dest / "ktl-prose").symlink_to(checkout / "ktl-prose", target_is_directory=True)
    stale(checkout / "ktl-prose")
    (dest / "ktl-retired").mkdir()
    (dest / "ktl-retired" / "SKILL.md").write_text("---\nname: ktl-retired\n---\n", encoding="utf-8")
    before = tree(tmp_path)
    run = ktl("skills", "update", "--dest", str(dest), home=tmp_path / "home")
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == [
        f"Left ktl-docent in {dest}: gh skill installed it. To update it, run gh skill update --dir {dest} ktl-docent.",
        f"Left ktl-retired in {dest}: this package does not carry it.",
        f"Left ktl-prose in {dest}: it is a link to {checkout}, and update replaces no link.",
    ], run.stdout
    assert tree(tmp_path) == before
    assert (dest / "ktl-prose").is_symlink()


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no executable bit")
def test_update_gives_a_script_its_executable_bit_back_whoever_installed_the_copy(tmp_path):
    dest = tmp_path / "skills"
    assert ktl("skills", "install", "--dest", str(dest), "--skill", "ktl-docent", "--skill", "ktl-prose").returncode == 0
    skill_md = dest / "ktl-docent" / "SKILL.md"
    skill_md.write_text(as_gh_installs(skill_md.read_text(encoding="utf-8"), "refs/tags/v9.9.9"), encoding="utf-8")
    scripts = [dest / "ktl-docent" / "scripts" / "knowledge-report.sh", dest / "ktl-prose" / "scripts" / "prose-check.py"]
    for script in scripts:
        script.chmod(0o640)
    before = tree(dest)
    run = ktl("skills", "update", "--dest", str(dest), home=tmp_path / "home")
    assert run.returncode == 0, run.stderr
    assert run.stdout == f"Marked the scripts executable again in {dest}: ktl-docent, ktl-prose\n", run.stdout
    assert [stat.S_IMODE(script.stat().st_mode) for script in scripts] == [0o750, 0o750], "for whoever may read it"
    assert tree(dest) == before, "gh's own SKILL.md is kept"
    assert "lost the executable bit" not in ktl("skills", "status", "--dest", str(dest)).stdout


@pytest.fixture
def released(monkeypatch, tmp_path, capsys):
    """Run the command as release 1.2.0 would: a checkout has no version, and writes no marker."""
    monkeypatch.syspath_prepend(str(SRC))
    cli = importlib.import_module("ktl.cli")
    monkeypatch.setattr(cli, "release", lambda: "1.2.0")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))

    def run(*args: str) -> tuple[int, str]:
        code = cli.main(list(args))
        return code, capsys.readouterr().out

    return run


def test_install_names_its_release_in_each_copy_and_a_comparison_passes_over_it(released, tmp_path):
    dest = tmp_path / "skills"
    assert released("skills", "install", "--dest", str(dest), "--skill", "ktl-docent")[0] == 0
    assert (dest / "ktl-docent" / ".ktl-release").read_text(encoding="utf-8") == "1.2.0\n"
    code, said = released("skills", "status", "--dest", str(dest))
    assert code == 0 and "  ktl-docent     same as this package\n" in said, said
    checkout = tmp_path / "checkout"
    assert ktl("skills", "install", "--dest", str(checkout), "--skill", "ktl-docent").returncode == 0
    assert not (checkout / "ktl-docent" / ".ktl-release").exists(), "a checkout has no release to name"


@pytest.mark.parametrize(
    ("marker", "left"),
    [("1.3.0\n", True), ("1.10.0", True), ("2.0.0rc1\n", True), ("1.2.0\n", False), ("1.1.9\n", False), (None, False), ("later\n", False)],
    ids=["a later patch", "ten after two", "a later release candidate", "this release", "an earlier one", "no marker", "no version"],
)
def test_update_leaves_a_copy_a_later_release_installed(released, tmp_path, marker, left):
    """An earlier package, still installed somewhere, must not take a copy back to its own release unasked."""
    dest = tmp_path / "skills"
    assert released("skills", "install", "--dest", str(dest), "--skill", "ktl-docent")[0] == 0
    stale(dest / "ktl-docent")
    file = dest / "ktl-docent" / ".ktl-release"
    file.unlink() if marker is None else file.write_text(marker, encoding="utf-8")
    before = tree(dest)
    code, said = released("skills", "update", "--dest", str(dest))
    assert code == 0, said
    if left:
        named = marker.strip()
        assert said == (
            f"Left ktl-docent in {dest}: ktl {named} installed it, and this is the earlier ktl 1.2.0. "
            "Only ktl skills install replaces a later release's copy.\n"
        ), said
        assert tree(dest) == before
        code, said = released("skills", "status", "--dest", str(dest))
        assert code == 1 and f"(SKILL.md); installed from ktl {named}\n" in said, said
        code, said = released("skills", "install", "--dest", str(dest), "--skill", "ktl-docent")
        assert code == 0 and said.endswith(f"ktl {named}, a later release, had installed ktl-docent there.\n"), said
    else:
        assert said == f"Updated 1 skill from ktl 1.2.0 in {dest}: ktl-docent\n", said
    assert file.read_text(encoding="utf-8") == "1.2.0\n", "the copy this release wrote names it"
    assert released("skills", "status", "--dest", str(dest))[0] == 0


def test_update_keeps_a_link_and_says_the_copy_it_leads_to_was_replaced(tmp_path):
    """`npx skills add` links each agent's folder to one shared copy, which update replaces in its own folder."""
    home = tmp_path / "home"
    home.mkdir()
    run = ktl("skills", "install", "--scope", "user", "--agent", "codex", "--skill", "ktl-docent", cwd=tmp_path, home=home)
    assert run.returncode == 0, run.stderr
    shared = home / ".agents" / "skills"
    stale(shared / "ktl-docent")
    (home / ".claude" / "skills").mkdir(parents=True)
    (home / ".claude" / "skills" / "ktl-docent").symlink_to(Path("../../.agents/skills/ktl-docent"), target_is_directory=True)
    run = ktl("skills", "update", "--scope", "user", cwd=tmp_path, home=home)
    assert run.returncode == 0, run.stderr
    assert " for codex in ~/.agents/skills: ktl-docent\n" in run.stdout, run.stdout
    said = "~/.claude/skills links ktl-docent to ~/.agents/skills, so claude-code reads the copy updated there.\n"
    assert run.stdout.endswith(said), run.stdout
    assert (home / ".claude" / "skills" / "ktl-docent").is_symlink()
    assert ktl("skills", "status", "--dest", str(shared)).returncode == 0


def test_update_says_when_it_finds_no_skill_and_writes_nothing(tmp_path):
    run = ktl("skills", "update", cwd=tmp_path, home=tmp_path)
    assert run.returncode == 1
    assert run.stdout.startswith("No KTL skill in ~/.claude/skills, "), run.stdout
    said = (
        ". To install them, run ktl skills install --scope user --agent NAME, where NAME is claude-code, codex or "
        "github-copilot. For a folder another agent reads, give --dest to install and to update.\n"
    )
    assert run.stdout.endswith(said), run.stdout
    given = ktl("skills", "update", "--dest", "skills", cwd=tmp_path, home=tmp_path)
    assert given.returncode == 1
    assert given.stdout == "No KTL skill in skills. To install them, run ktl skills install --dest skills.\n", given.stdout
    both = ktl("skills", "update", "--scope", "user", "--dest", "x", cwd=tmp_path, home=tmp_path)
    assert both.returncode == 2 and "not both" in both.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs a folder the user cannot write")
def test_update_goes_past_a_folder_it_cannot_write_and_exits_1(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    for agent in ("claude-code", "codex"):
        run = ktl("skills", "install", "--scope", "user", "--agent", agent, "--skill", "ktl-docent", cwd=tmp_path, home=home)
        assert run.returncode == 0, run.stderr
    stale(home / ".claude" / "skills" / "ktl-docent")
    stale(home / ".agents" / "skills" / "ktl-docent")
    locked = home / ".claude" / "skills"
    locked.chmod(0o500)
    try:
        run = ktl("skills", "update", "--scope", "user", cwd=tmp_path, home=home)
    finally:
        locked.chmod(0o700)
    assert run.returncode == 1
    assert run.stderr.startswith("ktl: Permission denied: "), run.stderr
    assert "Traceback" not in run.stderr
    assert run.stdout.endswith(" for codex in ~/.agents/skills: ktl-docent\n"), run.stdout
    assert ktl("skills", "status", "--dest", str(locked)).returncode == 1, "the copy it could not replace is left whole"


INSTALL_PAGES = ("README.md", "docs/install.md", "docs/first-bundle.md", "src/ktl/README.md", "alias/README.md")


def install_lines(page: str) -> list[str]:
    """The lines of the page's first code block that runs `skills install`,
    with the alias package's command read as `ktl`."""
    text = (REPO / page).read_text(encoding="utf-8").replace("uvx knowledge-trust-ladder ", "uvx ktl ")
    blocks = re.findall(r"^```bash\n(.*?)^```$", text, flags=re.M | re.S)
    return next(block for block in blocks if "ktl skills install" in block).splitlines()


def test_each_page_gives_one_install_line_for_each_agent_the_command_knows(monkeypatch):
    """A page that gave one line would give the default agent's, and a reader who uses another agent would paste it."""
    monkeypatch.syspath_prepend(str(SRC))
    cli = importlib.import_module("ktl.cli")
    lines = install_lines("README.md")
    for page in INSTALL_PAGES:
        assert install_lines(page) == lines, f"{page} gives the lines README.md gives"
    commands = [line.split("#")[0].split() for line in lines]
    for words in commands:
        assert words[:2] == ["uvx", "ktl"], words
        assert cli.build_parser().parse_args(words[2:]).action == "install", words
    named = [words[words.index("--agent") + 1] for words in commands if "--agent" in words]
    assert sorted([*named, cli.DEFAULT_AGENT]) == sorted(cli.AGENTS), "one line for each agent, and the default agent's names none"
    default = [line for line, words in zip(lines, commands) if "--scope" in words and "--agent" not in words]
    assert len(default) == 1 and default[0].endswith("the default"), "the line that names no agent says whose it is"
    assert sum("--dest" in words for words in commands) == 1, "one line serves any other agent, by its folder"


def test_each_ktl_skills_command_a_page_gives_is_one_the_command_takes(monkeypatch):
    """A page that tells a pipx reader to swap `uvx ktl` for another command must still give lines that run."""
    monkeypatch.syspath_prepend(str(SRC))
    parser = importlib.import_module("ktl.cli").build_parser()
    seen = set()
    for page in INSTALL_PAGES:
        text = (REPO / page).read_text(encoding="utf-8")
        for words in re.findall(r"^uvx ktl(?:@latest)? (skills [^#\n]*)", text, flags=re.M):
            seen.add(parser.parse_args(words.split()).action)
        assert "ktl@latest skills install" not in text, f"{page}: an upgrade is `skills update`, which names no agent"
        if "pipx" in text and "ktl@latest" in text:
            assert "pipx run --no-cache ktl" in text, f"{page}: pipx takes no @latest, and keeps a release it ran before"
    assert seen == {"install", "update"}


def test_the_command_imports_the_standard_library_alone():
    imported = set()
    for module in sorted((SRC / "ktl").glob("*.py")):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module != "__future__":
                imported.add(node.module.split(".")[0])
    imported.discard("ktl")
    assert imported, "the walk found the imports"
    assert imported <= set(sys.stdlib_module_names), imported - set(sys.stdlib_module_names)


def test_the_other_package_and_the_release_name_the_same_oldest_python():
    """pypi.yml installs the wheels on that Python once the tag exists, too late to find that the two files disagree."""
    assert f'requires-python = ">={OLDEST_PYTHON}"' in (REPO / "alias" / "pyproject.toml").read_text(encoding="utf-8")
    assert f"uv venv -q --python {OLDEST_PYTHON} " in PYPI.read_text(encoding="utf-8")


def test_a_letter_goes_before_the_commit_hash_in_a_version():
    """Without it, a hash such as 0718759 is read as a number and loses its zero, and the alias asks for another version of ktl."""
    for file in ("pyproject.toml", "alias/pyproject.toml"):
        settings = tomllib.loads((REPO / file).read_text(encoding="utf-8"))["tool"]["uv-dynamic-versioning"]
        assert settings["commit-prefix"] == "g", file


uv = shutil.which("uv")
needs_uv = pytest.mark.skipif(uv is None, reason="uv is not installed")


def build(out: Path, source: Path) -> None:
    """Build as pypi.yml does: on the Python it names, from the build backend at the hashes .pypi/requirements.txt holds."""
    # With no Python named, uv picks one for each build, and the second may
    # get one that another test has just downloaded.
    named = re.search(r"uv build --python (\S+)", PYPI.read_text(encoding="utf-8"))
    assert named, "pypi.yml names no Python to build on"
    subprocess.run(
        [uv, "build", "--quiet", "--python", named[1], "--build-constraints", str(CONSTRAINTS), "--require-hashes", "--out-dir", str(out), str(source)],
        check=True,
    )


@needs_uv
def test_the_command_runs_on_the_oldest_python_the_package_claims(tmp_path):
    run = ktl(
        "skills",
        "install",
        "--dest",
        str(tmp_path / "skills"),
        python=[uv, "run", "--no-project", "--python", OLDEST_PYTHON, "python"],
    )
    assert run.returncode == 0, run.stderr
    assert sorted(p.name for p in (tmp_path / "skills").iterdir()) == SKILLS


@pytest.fixture(scope="module")
def dist(tmp_path_factory) -> Path:
    if uv is None:
        pytest.skip("uv is not installed")
    out = tmp_path_factory.mktemp("dist")
    build(out / "ktl", REPO)
    build(out / "alias", REPO / "alias")
    return out


@pytest.fixture(scope="module")
def wheel(dist) -> Path:
    (built,) = (dist / "ktl").glob("ktl-*-py3-none-any.whl")
    return built


@needs_uv
def test_each_build_folder_holds_the_two_files_pypi_yml_expects(dist):
    (wheel_file,) = (dist / "ktl").glob("*.whl")
    version = wheel_file.name.split("-")[1]
    shown = {folder: sorted(p.name for p in (dist / folder).iterdir() if not p.name.startswith(".")) for folder in ("ktl", "alias")}
    assert shown == {
        "ktl": [f"ktl-{version}-py3-none-any.whl", f"ktl-{version}.tar.gz"],
        "alias": [f"knowledge_trust_ladder-{version}-py3-none-any.whl", f"knowledge_trust_ladder-{version}.tar.gz"],
    }


@needs_uv
def test_a_second_build_makes_the_same_bytes(dist, tmp_path):
    build(tmp_path / "ktl", REPO)
    build(tmp_path / "alias", REPO / "alias")
    for folder in ("ktl", "alias"):
        for file in (dist / folder).iterdir():
            if not file.name.startswith("."):
                assert filecmp.cmp(file, tmp_path / folder / file.name, shallow=False), file.name


@needs_uv
def test_the_wheel_carries_the_skills_and_plugin_and_nothing_else(wheel):
    with zipfile.ZipFile(wheel) as z:
        members = {i.filename: i for i in z.infolist() if not i.filename.endswith("/")}
    carried = {name for name in members if name.startswith(("ktl/skills/", "ktl/.claude-plugin/"))}
    expected = {}
    for line in tracked("skills", ".claude-plugin"):
        mode, _, _, path = line.split(maxsplit=3)
        expected["ktl/" + path] = mode
    assert carried == set(expected)
    for name, mode in expected.items():
        wheel_mode = (members[name].external_attr >> 16) & 0o777
        assert bool(wheel_mode & stat.S_IXUSR) == (mode == "100755"), name
    code = {name for name in members if name.startswith("ktl/") and name not in carried}
    assert code == {"ktl/README.md", "ktl/__init__.py", "ktl/__main__.py", "ktl/cli.py", "ktl/gh.py"}


@needs_uv
def test_the_alias_holds_no_code_and_needs_ktl_at_its_own_version(dist):
    (alias_wheel,) = (dist / "alias").glob("*.whl")
    version = alias_wheel.name.split("-")[1]
    with zipfile.ZipFile(alias_wheel) as z:
        assert all(".dist-info/" in name for name in z.namelist()), z.namelist()
        info = f"knowledge_trust_ladder-{version}.dist-info"
        metadata = z.read(f"{info}/METADATA").decode()
        entry_points = z.read(f"{info}/entry_points.txt").decode()
    assert "Name: knowledge-trust-ladder" in metadata
    assert [line for line in metadata.splitlines() if line.startswith("Requires-Dist:")] == [f"Requires-Dist: ktl=={version}"]
    assert "knowledge-trust-ladder = ktl.cli:main" in entry_points


@needs_uv
def test_the_installed_wheels_install_the_skills(dist, tmp_path):
    venv = tmp_path / "venv"
    subprocess.run([uv, "venv", "--quiet", "--python", OLDEST_PYTHON, str(venv)], check=True)
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    wheels = [str(p) for p in sorted(dist.glob("*/*.whl"))]
    subprocess.run([uv, "pip", "install", "--quiet", "--no-index", "--python", str(python), *wheels], check=True)
    dest = tmp_path / "skills"
    command = bin_dir / ("knowledge-trust-ladder.exe" if os.name == "nt" else "knowledge-trust-ladder")
    run = subprocess.run([str(command), "skills", "install", "--dest", str(dest)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    paths = [line.split(maxsplit=3)[3][len("skills/") :] for line in tracked("skills")]
    markers = {f"{name}/.ktl-release" for name in SKILLS}
    assert sorted(tree(dest)) == sorted([*paths, *markers])
    for rel in paths:
        assert (dest / rel).read_bytes() == (REPO / "skills" / rel).read_bytes(), rel
    version = sorted(dist.glob("ktl/*.whl"))[0].name.split("-")[1]
    assert {(dest / rel).read_text(encoding="utf-8") for rel in markers} == {version + "\n"}
    status = subprocess.run([str(bin_dir / "ktl"), "skills", "status", "--dest", str(dest)], capture_output=True, text=True)
    assert status.returncode == 0, status.stdout + status.stderr
