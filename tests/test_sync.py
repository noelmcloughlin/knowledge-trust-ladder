"""The sidecar's sync script brings a host to one release of the ktl package.

knowledge-sync.sh is the template every host carries as
.lokf/scripts/knowledge-sync.sh. These tests release the real templates as
two ktl wheels on a local file:// index, and run the script on a host whose
.lokf/pyproject.toml pins the first:

1. it moves the pin and relocks, copies the templates the release changed,
   adds a template a file the host carries needs, reports one ktl-sidecar's
   Step 5 decides, and writes the changelog entry under "## [Unreleased]"
   and "### Changed";
2. a host at the release has nothing to sync, and the entry is written once;
3. the entry joins a Changed section the changelog already has, at its end,
   and a section is added last when there is none. It names the release in
   one sentence, and replaces what earlier syncs wrote under Unreleased,
   linking from the first one's start; a line a person reworded
   or added to stays;
4. the host's justfile keeps its own first line and `schema :=` line;
5. --commit works on sync-<tag> from origin's default branch. A dirty tree, a
   branch that exists, a tag that is not a release and a release the index
   lacks are each refused, and a refused release leaves the pin and the lock
   as they were; a host with no pin, from before the sidecar had one, gets
   the pin added;
5a. the manifest's pinned rule raises pyproject.toml's floor and its lokf
   and rust-just lines to the release's, leaves a line written another
   way alone, and the lock is written again; --dry-run writes nothing in
   the host; a host with no git or a gitignored .lokf/ is synced in
   place, and --in-place does so beside other work in the tree, with the
   diff in a file and what a diff cannot carry kept beside it; every
   target is checked before the first is written;
5b. the index and the release are read for the oldest Python the host's
   requires-python allows, not for the machine's own, and a release that
   needs a later one is refused with the reason;
6. the host's own copy reads the release from its own index, or from a
   --source folder of wheels, and reports a manifest rule it does not know;
7. a manifest that names a copy path outside the host, or inside a .git
   folder, is refused;
8. a run that copies a longer script over its own file stops when main
   returns, and so does a copy that ends with a bare `main "$@"`;
9. --apply takes the pin's line at the run's tag, the pinned rule's other
   lines where they rise, and a lock uv writes the same from the index,
   and holds every workflow change. Every path a sync writes passes the
   path check in this script, and every path a rule of the last release's
   copy writes passes that copy's check, which hosts still run;
9a. the manifest's core rule writes the lokf.yaml of the lokf release the
   lock pins over a host's copy of LOKF core, adds none, and names a copy
   at that release's version that differs as a local edit;
9b. the manifest's floored rule points the README's link to LOKF's schema
   at the commit tagged with the lokf floor, over a list item of its own,
   keeps the host's own lines and endings, and reports a link it leaves;
   --apply takes that line alone, in that shape;
10. --workflow runs the steps of knowledge-sync.yaml: read picks the
    release, sync writes the patch, apply holds the workflow changes, and
    publish pushes the branch and opens or refreshes the pull request.

Every run skips the sidecar's checks (--no-checks): the preflight, the
toolkit and the conventions script have modules of their own.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

import pytest
import yaml

from conftest import OLDEST_PYTHON, REPO, SCRIPTS, TEMPLATES, WEBSITE_TEMPLATES, WORKFLOWS, Git, has_line, have, matches, read, run, write

SYNC = SCRIPTS / "knowledge-sync.sh"
LIBRARIAN = ".github/workflows/knowledge-librarian.yaml"
PYPROJECT = ".lokf/pyproject.toml"
LOCK = ".lokf/uv.lock"
COPIES = {
    "scripts/knowledge-librarian.sh": ".lokf/scripts/knowledge-librarian.sh",
    "scripts/knowledge-conventions.sh": ".lokf/scripts/knowledge-conventions.sh",
    "scripts/knowledge-conventions.py": ".lokf/scripts/knowledge-conventions.py",
    "scripts/knowledge-preflight.sh": ".lokf/scripts/knowledge-preflight.sh",
    "scripts/knowledge-provenance.sh": ".lokf/scripts/knowledge-provenance.sh",
    "scripts/knowledge-feedback.sh": ".lokf/scripts/knowledge-feedback.sh",
    "scripts/knowledge-apply.sh": ".lokf/scripts/knowledge-apply.sh",
    "scripts/knowledge-apply.py": ".lokf/scripts/knowledge-apply.py",
    "scripts/knowledge-report.sh": ".lokf/scripts/knowledge-report.sh",
    "scripts/knowledge-sync.sh": ".lokf/scripts/knowledge-sync.sh",
    "m365/knowledge-m365.sh": ".lokf/m365/knowledge-m365.sh",
    "m365/ktl-docent-m365.md": ".lokf/m365/ktl-docent-m365.md",
    "gitattributes": ".lokf/.gitattributes",
    "gitignore": ".lokf/.gitignore",
    "github/knowledge-registrar.yaml": ".github/workflows/knowledge-registrar.yaml",
    "github/knowledge-librarian.yaml": LIBRARIAN,
    "github/knowledge-release.yaml": ".github/workflows/knowledge-release.yaml",
}
CORE = ".lokf/schema/lokf.yaml"
# LOKF core as the lokf wheel the releases' index serves carries it, and an
# older release's copy a host may hold.
CORE_TEXT = "id: https://w3id.org/lokf/schema\nname: lokf\nversion: 0.12.0\n"
CORE_OLD = "id: https://w3id.org/lokf/schema\nname: lokf\nversion: 0.9.0\n"
CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n\n### Added\n\n- The thing.\n"
ENTRY_START = "- The sidecar copies and the skills pin are at Knowledge Trust Ladder [v1.1.0]("
KTL_URL = "https://github.com/noelmcloughlin/knowledge-trust-ladder"
# Git reads the committer from these when no config names one, so no run looks
# the machine's name up to build one, which can wait on DNS for seconds.
IDENT = {
    "GIT_AUTHOR_NAME": "contract",
    "GIT_AUTHOR_EMAIL": "contract@example.invalid",
    "GIT_COMMITTER_NAME": "contract",
    "GIT_COMMITTER_EMAIL": "contract@example.invalid",
}


def bare_main(text):
    """The sync script as copies ended before the exit after main: a bare `main "$@"` and nothing below it."""
    return text[: text.rindex("\n}\n") + 3] + '\nmain "$@"\n'


def bare(path):
    run(["git", "init", "-q", "--bare", path], env=IDENT)
    return path


def wheel(repo, version, into, needs):
    """A ktl wheel of repo's skills/, laid out as hatchling builds it (ktl/skills/...), each file's mode kept, that needs Python <needs> or later."""
    files = []
    for path in sorted((repo / "skills").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            files.append((f"ktl/{path.relative_to(repo).as_posix()}", path.read_bytes(), path.stat().st_mode))
    return build_wheel("ktl", version, files, into, needs)


def stub_wheel(name, version, into):
    """An empty wheel of one package, for a dependency the sync's pinned rule writes and the lock must then resolve."""
    return build_wheel(name, version, [], into)


def build_wheel(name, version, files, into, needs=None):
    module = name.replace("-", "_")
    python = f"Requires-Python: >={needs}\n" if needs else ""
    meta = f"{module}-{version}.dist-info"
    files = list(files) + [
        (f"{module}/__init__.py", b"", 0o644),
        (f"{meta}/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n{python}".encode(), 0o644),
        (f"{meta}/WHEEL", b"Wheel-Version: 1.0\nGenerator: tests\nRoot-Is-Purelib: true\nTag: py3-none-any\n", 0o644),
    ]
    digest = lambda data: base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()  # noqa: E731
    record = [f"{name},sha256={digest(data)},{len(data)}" for name, data, _ in files] + [f"{meta}/RECORD,,"]
    files.append((f"{meta}/RECORD", ("\n".join(record) + "\n").encode(), 0o644))
    path = into / f"{module}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as z:
        for name, data, mode in files:
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.external_attr = ((mode & 0o777) | 0o100000) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return path


class Releases:
    """The skills repository, each release of it as a ktl wheel, and a file:// index that serves them."""

    def __init__(self, root):
        self.repo = root / "skills"
        self.wheels = root / "wheels"
        self.index = root / "index"
        self.needs = {}
        self.env = {**IDENT, "UV_CACHE_DIR": str(root / "uv-cache"), "UV_NO_PROGRESS": "1", "UV_PYTHON_DOWNLOADS": "never"}

    def __fspath__(self):
        return str(self.repo)

    def __str__(self):
        return str(self.repo)

    def __truediv__(self, other):
        return self.repo / other

    def release(self, version, needs="3.11"):
        """Commit and tag the tree as v<version>, and put its wheel, which needs Python <needs> or later, on the index."""
        git = Git(self.repo)
        git("add", "-A")
        git("commit", "--allow-empty", "-qm", f"v{version}")
        git("tag", f"v{version}")
        self.wheels.mkdir(exist_ok=True)
        built = wheel(self.repo, version, self.wheels, needs)
        self.needs[built.name] = f' data-requires-python="&gt;={needs}"'
        # The packages the template's pyproject.toml names, which the lock
        # resolves once the pinned rule has written them into the host's.
        # lokf carries LOKF core, which the core rule reads.
        for name, pinned in (("lokf", "0.12.0"), ("rust-just", "1.47.0")):
            if not (self.wheels / f"{name.replace('-', '_')}-{pinned}-py3-none-any.whl").exists():
                files = [("lokf/data/lokf.yaml", CORE_TEXT.encode(), 0o644)] if name == "lokf" else []
                build_wheel(name, pinned, files, self.wheels)
        self.serve()

    def serve(self):
        """Write the index again, from the wheels the folder holds. A link says which Python a ktl wheel needs, as PyPI's do, and uv reads it there."""
        for name in ("ktl", "lokf", "rust-just"):
            links = "".join(
                f'<a href="../../wheels/{w.name}#sha256={hashlib.sha256(w.read_bytes()).hexdigest()}"{self.needs.get(w.name, "")}>{w.name}</a>\n'
                for w in sorted(self.wheels.glob(f"{name.replace('-', '_')}-*.whl"))
            )
            write(self.index / name / "index.html", f"<!DOCTYPE html>\n<html><body>\n{links}</body></html>\n")

    def hash(self, version):
        return hashlib.sha256((self.wheels / f"ktl-{version}-py3-none-any.whl").read_bytes()).hexdigest()


@pytest.fixture
def skills(tmp_path):
    """The skills repository: the real templates released as v1.0.0, then as v1.1.0 changing four of them and the manifest, with an origin that holds both tags."""
    releases = Releases(tmp_path)
    repo = releases.repo
    repo.mkdir()
    git = Git(repo)
    git.init()
    shutil.copytree(TEMPLATES, repo / "skills" / "ktl-sidecar" / "templates", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(WEBSITE_TEMPLATES, repo / "skills" / "ktl-website" / "templates")
    write(repo / "skills" / "ktl-librarian" / "SKILL.md", "# skill\n")
    releases.release("1.0.0")
    templates = repo / "skills" / "ktl-sidecar" / "templates"
    with (templates / "scripts" / "knowledge-report.sh").open("a") as f:
        f.write("\n# a line the next release adds\n")
    # The new line goes under the first, not at the end, so the old copy's
    # end falls in the middle of the new one's code, as it does in a release.
    sync_script = templates / "scripts" / "knowledge-sync.sh"
    first, rest = sync_script.read_text().split("\n", 1)
    sync_script.write_text(f"{first}\n# a line the next release adds to the sync script\n{rest}")
    with (templates / "justfile").open("a") as f:
        f.write("\n# a recipe comment the next release adds\n")
    with (templates / "knowledge-sync.manifest").open("a") as f:
        f.write("mirror docs/example.md .lokf/example.md\n")
    minimum = read(templates / "pyproject.toml")
    assert 'requires-python = ">=3.11"' in minimum
    write(templates / "pyproject.toml", minimum.replace('requires-python = ">=3.11"', 'requires-python = ">=3.12"'))
    releases.release("1.1.0")
    git("remote", "add", "origin", str(bare(tmp_path / "skills-origin.git")))
    git("push", "-q", "origin", "main", "--tags")
    return releases


def pyproject(skills, version="1.0.0", index=True):
    """A host's .lokf/pyproject.toml that pins ktl, and names the releases' index as `knowledge` unless index is False."""
    text = (
        '[project]\nname = "acme-knowledge"\nversion = "0.1.0"\nrequires-python = ">=3.11"\n'
        f'dependencies = [\n    "ktl=={version}",\n]\n\n[tool.uv]\npackage = false\n'
    )
    if index:
        text += f'\n[[tool.uv.index]]\nname = "knowledge"\nurl = "{skills.index.as_uri()}"\ndefault = true\n'
    return text


def make_host(tmp_path, skills, name="host", changelog=CHANGELOG, index=True):
    """A host at v1.0.0: the copies, a titled justfile with its own schema line, the ktl pin and its lock, a changelog and an origin."""
    host = tmp_path / name
    host.mkdir()
    git = Git(host)
    git.init()
    src = Git(skills.repo)
    for template, copy in COPIES.items():
        write(host / copy, src("show", f"v1.0.0:skills/ktl-sidecar/templates/{template}") + "\n")
        if copy.endswith((".sh", ".py")):
            (host / copy).chmod(0o755)
    justfile = src("show", "v1.0.0:skills/ktl-sidecar/templates/justfile").split("\n")[1:]
    justfile = [line if not line.startswith("schema := ") else 'schema := "acme.yaml"' for line in justfile]
    write(host / ".lokf" / "justfile", "# LOKF knowledge-bundle recipes for Acme.\n" + "\n".join(justfile) + "\n")
    write(host / PYPROJECT, pyproject(skills, index=index))
    where = [] if index else ["--no-index", "--find-links", skills.wheels]
    locked = run(["uv", "lock", "--quiet", *where], cwd=host / ".lokf", env=skills.env)
    assert locked.rc == 0, locked.out
    write(host / "CHANGELOG.md", changelog)
    write(host / ".lokf" / "knowledge" / "index.md", "# Acme\n")
    git("add", "-A")
    git("commit", "-qm", "host at v1.0.0")
    git("remote", "add", "origin", str(bare(tmp_path / f"{name}-origin.git")))
    git("push", "-q", "-u", "origin", "main")
    return host


def sync(host, skills, *args, cwd=None):
    return run(["bash", SYNC, "--host", host, "--no-checks", *args, "v1.1.0"], cwd=cwd or host, env=skills.env)


def test_a_sync_copies_adds_reports_pins_and_writes_the_entry(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    changed = tmp_path / "changed.txt"
    report = tmp_path / "report.md"
    result = sync(host, skills, "--changed", changed, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    out = result.out
    checks.ok(has_line(out, "   copied   .lokf/scripts/knowledge-report.sh"), "the changed template is copied", out)
    checks.ok(has_line(out, "   copied   .lokf/scripts/knowledge-sync.sh"), "the sync script's own copy is copied", out)
    checks.ok(matches(out, r"^   added    \.github/workflows/knowledge-sync\.yaml \(\.github/workflows/knowledge-librarian\.yaml installs the skill from the ktl pin"), "the sync workflow is added beside the librarian", out)
    checks.ok(matches(out, r"^   added    \.github/PULL_REQUEST_TEMPLATE/knowledge-sync\.md \(\.github/workflows/knowledge-sync\.yaml opens"), "the pull request template is added beside the workflow", out)
    checks.ok(matches(out, r"^   absent   \.lokf/schema/catalogue\.yaml \(never installed here"), "a domain host's file is reported, not added", out)
    checks.ok(matches(out, r"^   unknown  mirror docs/example\.md: a manifest rule this copy of knowledge-sync\.sh does not know"), "a rule the script does not know is reported", out)
    checks.ok(not (host / ".lokf" / "example.md").exists(), "and nothing is done for it")
    checks.ok(has_line(out, "   same     .github/workflows/knowledge-registrar.yaml"), "an unchanged copy is left alone", out)
    checks.ok(has_line(out, "   locking  ktl==1.1.0") and has_line(out, "   pin      v1.0.0 to v1.1.0"), "the pin moves to the release", out)
    checks.ok('"ktl==1.1.0"' in read(host / PYPROJECT) and '"ktl==1.0.0"' not in read(host / PYPROJECT), "pyproject.toml pins the release")
    checks.ok(f"sha256:{skills.hash('1.1.0')}" in read(host / LOCK), "the lock holds the release's hash from the index")
    checks.ok(has_line(out, "   pyproject requires-python: >=3.12 (was >=3.11)"), "the release's floor is written, since the host's was lower", out)
    checks.ok(has_line(out, '   pyproject lokf: "lokf[build,shacl]>=0.12.0" (added)') and has_line(out, '   pyproject rust-just: "rust-just==1.47.0" (added)'), "the release's lokf and rust-just lines are added", out)
    checks.ok(has_line(out, f"   locking  again, for the lines the release writes into {PYPROJECT}"), "and the lock is written again for them", out)
    text = read(host / PYPROJECT)
    checks.ok('requires-python = ">=3.12"' in text and '">=3.11"' not in text, "pyproject.toml carries the floor", text)
    checks.ok('    "lokf[build,shacl]>=0.12.0",\n    "rust-just==1.47.0",\n' in text and text.index('"ktl==1.1.0"') < text.index('"lokf['), "the lines are added after the host's own, indented as they are", text)
    checks.ok('name = "lokf"' in read(host / LOCK) and 'name = "rust-just"' in read(host / LOCK), "the lock resolves the packages the release names")
    checks.ok("The release also writes these lines into `.lokf/pyproject.toml`" in read(report), "the report lists the lines", read(report))
    checks.ok("a line the next release adds" in read(host / ".lokf" / "scripts" / "knowledge-report.sh"), "the copy carries the release's bytes")
    changelog = read(host / "CHANGELOG.md")
    checks.ok("## [Unreleased]\n\n### Changed\n\n" + ENTRY_START in changelog, "the entry sits under Unreleased and Changed", changelog)
    checks.ok(has_line(changelog, f"{ENTRY_START}{KTL_URL}/compare/v1.0.0...v1.1.0)."), "the entry is one sentence, which links the comparison between the two pins and says nothing of the files or a plugin", changelog)
    listed = read(changed).split("\n")
    checks.ok(len(listed) == len(set(listed)), "each changed path is listed once", str(listed))
    for path in (".lokf/scripts/knowledge-report.sh", ".github/workflows/knowledge-sync.yaml", PYPROJECT, LOCK, "CHANGELOG.md"):
        checks.ok(path in listed, f"{path} is listed as changed", str(listed))
    body = read(report)
    checks.ok(body.startswith("Brings the sidecar copies and the skills pin of this repository to Knowledge Trust Ladder [v1.1.0]("), "the report opens with the release", body)
    checks.ok("- `.lokf/scripts/knowledge-report.sh`" in body and "skipped (--no-checks)" in body, "the report lists the copies and the checks", body)
    checks.ok("does not know their rule:\n\n- `mirror docs/example.md`" in body, "the report names the rule the script does not know, so the pull request shows it", body)
    checks.ok(matches(out, r"^   git commit -m \"chore\(sidecar\): sync copies and skills pin from v1\.1\.0\"$"), "the commit command is printed", out)
    checks.ok((host / ".lokf" / "scripts" / "knowledge-sync.sh").stat().st_mode & 0o111, "an added script is executable")


def test_a_folder_of_wheels_stands_in_for_the_index(tmp_path, skills, checks):
    """A host with no index syncs from --source, a folder that holds every package its lock names."""
    host = make_host(tmp_path, skills, index=False)
    result = sync(host, skills, "--source", skills.wheels)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   pin      v1.0.0 to v1.1.0") and has_line(result.out, "   copied   .lokf/scripts/knowledge-report.sh"), "the pin moves and the copies follow", result.out)
    text = read(host / PYPROJECT)
    checks.ok('"ktl==1.1.0"' in text and "[[tool.uv.index]]" not in text, "the pin moves, and no index is written into pyproject.toml", text)


def test_a_host_at_the_release_has_nothing_to_sync(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    sync(host, skills)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "synced")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   nothing to sync") and has_line(result.out, "   pin      already v1.1.0"), "nothing to sync", result.out)
    checks.ok(not git("status", "--porcelain"), "the tree is left clean")
    checks.ok(read(host / "CHANGELOG.md").count(ENTRY_START) == 1, "the entry is written once")


@pytest.mark.parametrize(
    "folder, other",
    [("website", None), ("ktl-website", "index.html"), ("ktl-website", "site.toml")],
    ids=["website", "ktl-website", "ktl-website beside another site's site.toml"],
)
def test_a_host_with_a_site_gets_the_site_templates_in_whichever_folder_holds_it(tmp_path, skills, checks, folder, other):
    """The site is in website/, or in ktl-website/ where website/ was another site's, which the sync then leaves alone."""
    host = make_host(tmp_path, skills)
    write(host / folder / "site.toml", 'title = "Acme"\n')
    if other:
        write(host / "website" / other, "another site's file\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a site")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    adapter = "content/docs/_content.gotmpl"
    checks.ok(has_line(result.out, f"   added    {folder}/{adapter} (the site cannot build without it)"), "a template the site lacks is added", result.out)
    checks.ok(read(host / folder / adapter) == read(WEBSITE_TEMPLATES / "website" / adapter), "with the template's bytes")
    checks.ok((host / folder / ".gitignore").is_file() and not (host / folder / "gitignore").exists(), "the gitignore gets its dot")
    checks.ok(read(host / folder / "site.toml") == 'title = "Acme"\n', "the site file the host owns is left alone")
    if other:
        checks.ok(sorted(p.name for p in (host / "website").iterdir()) == [other], "another site's website/ is left alone")


def test_the_entry_joins_an_existing_changed_section_at_its_end(tmp_path, skills, checks):
    changelog = "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Something.\n\n### Changed\n\n- Earlier line.\n\n## [1.0.0] - 2026-01-01\n"
    host = make_host(tmp_path, skills, changelog=changelog)
    sync(host, skills)
    text = read(host / "CHANGELOG.md")
    checks.ok("- Earlier line.\n" + ENTRY_START in text, "the entry follows the section's last line", text)
    checks.ok(text.count("### Changed") == 1, "no second Changed section", text)
    checks.ok(text.endswith("\n\n## [1.0.0] - 2026-01-01\n"), "the released section is untouched", text)


def test_a_changed_section_is_added_last_in_unreleased(tmp_path, skills, checks):
    changelog = "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Something.\n\n## [1.0.0] - 2026-01-01\n"
    host = make_host(tmp_path, skills, changelog=changelog)
    sync(host, skills)
    text = read(host / "CHANGELOG.md")
    checks.ok("- Something.\n\n### Changed\n\n" + ENTRY_START in text, "the section follows the last line of Unreleased", text)
    checks.ok(text.endswith("\n\n## [1.0.0] - 2026-01-01\n"), "one blank line before the next release heading", text)


def sync_entry(release, start=None, then="", mark=""):
    """An entry as a sync writes it for <release>, linking the comparison from <start>, or the release's changelog without one, and <then> after it. Earlier syncs put <mark> `**` around its first sentence."""
    link = f"{KTL_URL}/compare/{start}...{release}" if start else f"{KTL_URL}/blob/{release}/CHANGELOG.md"
    return f"- {mark}The sidecar copies and the skills pin are at Knowledge Trust Ladder [{release}]({link}).{mark}{then}"


@pytest.mark.parametrize("mark", ["", "**"], ids=["plain", "bold"])
@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["LF", "CRLF"])
def test_the_entry_replaces_what_earlier_syncs_wrote_under_unreleased(tmp_path, skills, checks, eol, mark):
    """Unreleased keeps one entry of the sync's, which links every release since the first one there. A line a person reworded, added to or carried on to an indented line, next or after a blank line, is theirs, and an entry under a release stays."""
    first = sync_entry("v0.9.0", "v0.8.0", " The release changed `.lokf/justfile`, `.lokf/.gitignore` and `.lokf/uv.lock` here. No plugin change.", mark)
    second = (f"- {mark}The skills pin is at Knowledge Trust Ladder [v1.0.0]({KTL_URL}/compare/v0.9.0...v1.0.0).{mark} None of the sidecar copies this repository carries changed."
              " The sync also wrote the template over a local edit of `.lokf/justfile`. `.lokf/schema/lokf.yaml` is LOKF core from lokf 0.12.0, the release `.lokf/uv.lock` pins."
              " The copy here differed from that release's file, a local edit.")
    theirs = [
        sync_entry("v0.8.0", "v0.7.0", mark=mark).removesuffix(f".{mark}") + f", which brings the new site.{mark}",
        sync_entry("v0.8.0", "v0.7.0", " Run `just setup` after it.", mark),
        sync_entry("v0.8.0", "v0.7.0", mark=mark),
        "  The release changed `.lokf/justfile` here.",
        sync_entry("v0.8.1", "v0.8.0", mark=mark),
        "",
        "  We ran the curator after this sync.",
    ]
    released = sync_entry("v0.7.0", "v0.6.0", " The release changed `.lokf/justfile` here.")

    def changelog(*unreleased):
        return eol.join(["# Changelog", "", "## [Unreleased]", "", "### Changed", "", "- Our own change.", *unreleased, "", "## [1.0.0] - 2026-01-01", "", "### Changed", "", released, ""])

    host = make_host(tmp_path, skills, changelog=changelog(*theirs, first, second))
    result = sync(host, skills)
    checks.ok(result.rc == 0 and has_line(result.out, "   entry    CHANGELOG.md has the entry under its Unreleased heading, where it replaces what earlier syncs wrote."), "the run says so", result.out)
    checks.ok((host / "CHANGELOG.md").read_bytes() == changelog(*theirs, sync_entry("v1.1.0", "v0.8.0")).encode(),
              "one entry, at the first one's line and from its start; the person's lines and the released section stay", read(host / "CHANGELOG.md"))


def test_an_earlier_entry_that_links_the_changelog_alone_passes_that_on(tmp_path, skills, checks):
    """A sync that added the pin had no earlier pin to compare, so its entry linked the release's changelog, and the entry that replaces it does too."""
    def changelog(entry):
        return CHANGELOG.replace("## [Unreleased]\n", f"## [Unreleased]\n\n### Changed\n\n{entry}\n")

    host = make_host(tmp_path, skills, changelog=changelog(sync_entry("v1.0.0")))
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / "CHANGELOG.md") == changelog(sync_entry("v1.1.0")), "the entry links the release's changelog", read(host / "CHANGELOG.md"))


def test_a_changelog_without_unreleased_gets_the_entry_printed(tmp_path, skills, checks):
    host = make_host(tmp_path, skills, changelog="# Changelog\n\n## [1.0.0] - 2026-01-01\n")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   entry    CHANGELOG\.md has no Unreleased heading, so add the entry by hand:$"), "the person is asked", result.out)
    checks.ok(ENTRY_START in result.out, "the entry is printed", result.out)
    checks.ok(read(host / "CHANGELOG.md") == "# Changelog\n\n## [1.0.0] - 2026-01-01\n", "the file is left alone")


UPSTREAM_CHANGELOG = "# Changelog\n\n## 2.0.0\n\n- Upstream's own line.\n"


def make_fork(tmp_path, skills, source='source = ".linkml"', name="host"):
    """A former fork: the root changelog is upstream's, and the site reads the sidecar's own from the folder site.toml names."""
    host = make_host(tmp_path, skills, name=name, changelog=UPSTREAM_CHANGELOG)
    write(host / "website" / "site.toml", f'title = "Acme"\n\n[params]\nrepo = "https://example.org/acme"\n{source}\n')
    write(host / ".linkml" / "CHANGELOG.md", CHANGELOG)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a fork's site")
    git("push", "-q")
    return host


@pytest.mark.parametrize(
    "source",
    ['source = ".linkml"', "\"source\" = './.linkml/'", 'Source = ".linkml" # the sidecar', '# note = """\nsource = ".linkml"'],
    ids=["plain", "a quoted key and path", "a capital and a comment", "after a comment that opens no string"],
)
def test_the_entry_goes_to_the_changelog_the_site_shows(tmp_path, skills, checks, source):
    host = make_fork(tmp_path, skills, source=source)
    changed = tmp_path / "changed.txt"
    result = sync(host, skills, "--changed", changed)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   entry    .linkml/CHANGELOG.md has the entry, under its Unreleased heading and Changed."), "the entry is reported in the source folder's changelog", result.out)
    checks.ok("## [Unreleased]\n\n### Changed\n\n" + ENTRY_START in read(host / ".linkml" / "CHANGELOG.md"), "it sits under Unreleased and Changed there")
    checks.ok(read(host / "CHANGELOG.md") == UPSTREAM_CHANGELOG, "upstream's changelog at the root is left alone")
    listed = read(changed).split("\n")
    checks.ok(".linkml/CHANGELOG.md" in listed and "CHANGELOG.md" not in listed, "the source folder's changelog is listed as changed", str(listed))


@pytest.mark.parametrize(
    "source",
    [
        'source = "../elsewhere"',
        'source = ".git"',
        'source = "/etc"',
        '# source = ".linkml"',
        'source = "a b"',
        "[params.other]\nsource = \".linkml\"",
        'description = """\nsource = ".linkml"\n"""',
    ],
    ids=["outside the host", "a git folder", "an absolute path", "a comment", "not a plain path", "another table", "inside a multi-line string"],
)
def test_a_source_that_is_not_a_plain_folder_inside_the_host_means_the_root(tmp_path, skills, checks, source):
    host = make_fork(tmp_path, skills, source=source)
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   entry    CHANGELOG\.md has no Unreleased heading, so add the entry by hand:$"), "the root changelog is the one asked for", result.out)
    checks.ok(read(host / ".linkml" / "CHANGELOG.md") == CHANGELOG, "the folder's changelog is left alone")


def test_the_hosts_justfile_keeps_its_first_line_and_schema_line(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    result = sync(host, skills)
    checks.ok(has_line(result.out, "   copied   .lokf/justfile"), "the justfile is copied", result.out)
    text = read(host / ".lokf" / "justfile")
    checks.ok(text.startswith("# LOKF knowledge-bundle recipes for Acme.\n"), "the first line is the host's", text)
    checks.ok('schema := "acme.yaml"' in text and 'schema := ""' not in text, "the schema line is the host's", text)
    checks.ok("a recipe comment the next release adds" in text, "the rest is the release's", text)


def test_commit_mode_works_on_its_own_branch(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    git = Git(host)
    before = git("rev-parse", "main")
    result = sync(host, skills, "--commit")
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   branch   sync-v1.1.0, from origin/main"), "the branch starts from origin's default branch", result.out)
    checks.ok(git("branch", "--show-current") == "sync-v1.1.0", "the host is on the sync branch")
    checks.ok(git("log", "-1", "--format=%s") == "chore(sidecar): sync copies and skills pin from v1.1.0", "the commit carries a subject that releases nothing")
    checks.ok(git("rev-list", "--count", "main..sync-v1.1.0") == "1", "one commit on the branch")
    checks.ok(git("rev-parse", "main") == before, "main is where it was")
    checks.ok(not git("status", "--porcelain"), "the tree is clean after the commit")
    checks.ok((host / ".git" / "knowledge-sync-body.md").is_file(), "the pull request body is kept under .git/")
    again = sync(host, skills, "--commit")
    checks.ok(again.rc == 1 and "sync-v1.1.0 already exists" in again.out, "a branch that exists is refused", again.out)


def test_what_is_refused(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    with (host / "CHANGELOG.md").open("a") as f:
        f.write("\n- a change nobody committed\n")
    dirty = sync(host, skills, "--branch")
    checks.ok(dirty.rc == 1 and "uncommitted changes" in dirty.out, "a dirty tree is refused", dirty.out)
    Git(host)("checkout", "--", "CHANGELOG.md")
    not_a_tag = run(["bash", SYNC, "--host", host, "--no-checks", "main"], cwd=host, env=skills.env)
    checks.ok(not_a_tag.rc == 2 and "is not a release tag" in not_a_tag.out, "a branch name is refused", not_a_tag.out)
    missing = run(["bash", SYNC, "--host", host, "--no-checks", "v9.9.9"], cwd=host, env=skills.env)
    checks.ok(missing.rc == 2 and "no release v9.9.9 of ktl on the index" in missing.out, "a release the index lacks is refused", missing.out)
    checks.ok(not Git(host)("status", "--porcelain"), "and the pin and the lock are as they were")
    nowhere = run(["bash", SYNC, "--host", tmp_path, "--no-checks", "v1.1.0"], cwd=tmp_path, env=skills.env)
    checks.ok(nowhere.rc == 1 and "no .lokf/" in nowhere.out, "a directory with no sidecar is skipped", nowhere.out)
    nogit = tmp_path / "nogit"
    shutil.copytree(host, nogit, ignore=shutil.ignore_patterns(".git"))
    plain = run(["bash", SYNC, "--host", nogit, "--no-checks", "--branch", "v1.1.0"], cwd=nogit, env=skills.env)
    checks.ok(plain.rc == 1 and f"{nogit} is not a git work tree, so a branch would show none of the sync" in plain.out, "a branch on a host with no git is refused", plain.out)
    for flags in (["--apply", tmp_path / "x.patch", "--held", tmp_path / "held.patch"], ["--workflow", "sync"]):
        plain = run(["bash", SYNC, "--host", nogit, *flags, "v1.1.0"], cwd=nogit, env=skills.env)
        checks.ok(plain.rc == 1 and "--workflow and --apply work on a checkout" in plain.out, f"{flags[0]} on a host with no git is refused", plain.out)
    both = run(["bash", SYNC, "--host", host, "--no-checks", "--in-place", "--branch", "v1.1.0"], cwd=host, env=skills.env)
    checks.ok(both.rc == 2 and "--in-place and --dry-run do not" in both.out, "--in-place and --branch together are refused", both.out)


def test_a_sidecar_from_before_the_pin_gets_one(tmp_path, skills, checks):
    """A host whose pyproject.toml names no ktl, from before the sidecar pinned it, is not sent away: the pin is added at the release, last in the list."""
    host = make_host(tmp_path, skills)
    write(host / PYPROJECT, read(host / PYPROJECT).replace('    "ktl==1.0.0",\n', '    "lokf[build,shacl]>=0.12.0",  # the host\'s own\n'))
    run(["uv", "lock", "--quiet"], cwd=host / ".lokf", env=skills.env)
    Git(host)("commit", "-qam", "no pin")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, f"   pin      none in {PYPROJECT}, so the sidecar predates the pin; this sync adds it at v1.1.0"), "the host is told the pin is added", result.out)
    checks.ok(has_line(result.out, f"   pin      added at v1.1.0; {PYPROJECT} pinned no release before"), "the pin line says it was added", result.out)
    checks.ok(has_line(result.out, "   skill    no release was pinned before, so each changed copy is reported as the release's"), "no old release is read", result.out)
    text = read(host / PYPROJECT)
    checks.ok('    "lokf[build,shacl]>=0.12.0",  # the host\'s own\n    "ktl==1.1.0",\n' in text, "the pin is added after the host's own line, indented alike", text)
    checks.ok(f"sha256:{skills.hash('1.1.0')}" in read(host / LOCK), "the lock holds the release's hash")
    checks.ok("is added at v1.1.0, since the file pinned no release before" in read(report), "the report says so", read(report))
    checks.ok("compare/" not in read(host / "CHANGELOG.md") and "blob/v1.1.0/CHANGELOG.md" in read(host / "CHANGELOG.md"), "the entry links the release, having no earlier pin to compare")


def test_a_dry_run_reports_what_a_sync_would_do_and_writes_nothing(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    diff = tmp_path / "sync.diff"
    report = tmp_path / "report.md"
    result = sync(host, skills, "--dry-run", "--diff", diff, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   copied   .lokf/scripts/knowledge-report.sh") and has_line(result.out, "   pin      v1.0.0 to v1.1.0"), "the report is the sync's", result.out)
    checks.ok(has_line(result.out, "   pyproject requires-python: >=3.12 (was >=3.11)"), "down to the lines the release writes", result.out)
    checks.ok(has_line(result.out, "   dry run  nothing was written in " + str(host) + ": the lines above are what a sync to v1.1.0 would do"), "and says it wrote nothing", result.out)
    checks.ok(has_line(result.out, "   check    skipped (--dry-run)"), "the checks are skipped", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the host is as it was")
    checks.ok('"ktl==1.0.0"' in read(host / PYPROJECT) and "a line the next release adds" not in read(host / ".lokf" / "scripts" / "knowledge-report.sh"), "nothing was written")
    checks.ok(not (host / ".lokf" / "uv.lock.sync-bak").exists() and not (host / ".lokf" / ".cache").exists(), "and no file was added")
    text = read(diff)
    checks.ok("+++ b/.lokf/scripts/knowledge-report.sh" in text and "+# a line the next release adds" in text, "the diff shows the copy", text[:2000])
    checks.ok("+++ b/CHANGELOG.md" in text and "+++ b/.lokf/pyproject.toml" in text and '+    "ktl==1.1.0",' in text, "the changelog entry and the pin", text[:3000])
    checks.ok("--- /dev/null\n+++ b/.github/workflows/knowledge-sync.yaml" in text, "and an added file as new", text[:3000])
    checks.ok(not re.search(r"^(---|\+\+\+) [ab]/\.lokf/uv\.lock$", text, re.M), "uv.lock is left out of the diff", text[:3000])
    checks.ok("skipped (--dry-run" in read(report), "the report is written")


def ignore_sidecar(host, rule=".lokf/\n"):
    """Take .lokf/ out of the host's repository, by a rule in its .gitignore."""
    git = Git(host)
    write(host / ".gitignore", rule)
    git("rm", "-rq", "--cached", ".lokf")
    git("add", "-A")
    git("commit", "-qm", "the sidecar is gitignored")
    return git


def tree(host):
    """Every file of the host outside .git and the sync's own record, with its bytes."""
    return {str(f.relative_to(host)): f.read_bytes() for f in sorted(host.rglob("*")) if f.is_file() and not {".git", ".cache"} & set(f.relative_to(host).parts)}


@pytest.mark.parametrize("rule", [".lokf/\n", ".lokf/*\n", ".lokf/**\n"], ids=["the folder", "its contents", "everything below it"])
def test_a_gitignored_sidecar_is_synced_in_place_with_its_diff_in_a_file(tmp_path, skills, checks, rule):
    """git shows no diff of an ignored .lokf/, so the sync works in place and writes the diff where a person can read it. git calls the folder itself not ignored when the rule names its contents."""
    host = make_host(tmp_path, skills)
    git = ignore_sidecar(host, rule)
    for flag in ("--branch", "--commit"):
        branch = sync(host, skills, flag)
        checks.ok(branch.rc == 1 and "a branch would show none of the sync: run with --in-place" in branch.out, f"{flag} is refused", branch.out)
        checks.ok(git("branch", "--show-current") == "main" and not git("status", "--porcelain"), "and the host is left on its branch, as it was")
    before = tree(host)
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, f"   in place .lokf/ is gitignored in {host}, so git shows no diff of the sync; the diff goes to a file"), "the sync says it works in place", result.out)
    diff = host / ".lokf" / ".cache" / "knowledge-sync-v1.1.0.diff"
    checks.ok(has_line(result.out, f"   diff     {diff}: the sync's change, which patch -R -p1 undoes from {host}"), "and where the diff is", result.out)
    checks.ok(has_line(result.out, f"   diff     {diff}.before/{LOCK}: {LOCK} as it was, which a diff cannot carry; copy it back to undo it"), "and where the lock as it was is", result.out)
    checks.ok(has_line(result.out, "   The files are synced where they are. Read the diff above; the report names what changed."), "no commit is asked for", result.out)
    checks.ok("git add" not in result.out, "and no git add is printed", result.out)
    checks.ok('"ktl==1.1.0"' in read(host / PYPROJECT) and "a line the next release adds" in read(host / ".lokf" / "scripts" / "knowledge-report.sh"), "the files are synced")
    checks.ok(has_line(result.out, "   entry    CHANGELOG.md gets no entry: .lokf/ is gitignored, so the repository does not hold the sidecar the entry is about."), "the changelog gets no entry for files the repository does not hold", result.out)
    checks.ok(matches(result.out, r"^   absent   \.github/workflows/knowledge-sync\.yaml \(not added: \.lokf/ is gitignored, and a workflow needs the bundle on a remote branch"), "no workflow is added beside the librarian's", result.out)
    checks.ok("Not added, since `.lokf/` is gitignored here" in read(report) and "- `.github/workflows/knowledge-sync.yaml`" in read(report), "and the report says so", read(report))
    checks.ok(not git("status", "--porcelain"), f"git sees no change: {git('status', '--porcelain')!r}")
    checks.ok(not (host / ".git" / "knowledge-sync-body.md").exists(), "no pull request body is kept, since no pull request can show the sync")
    undo = run(["patch", "-R", "-p1", "-s", "-i", diff], cwd=host)
    checks.ok(undo.rc == 0, "the diff is a patch that undoes the sync", undo.out)
    shutil.copy(f"{diff}.before/{LOCK}", host / LOCK)
    checks.ok(tree(host) == before, "and with the lock copied back, every file is as it was", str(sorted(k for k in set(tree(host)) | set(before) if tree(host).get(k) != before.get(k))))
    again = sync(host, skills)
    second = host / ".lokf" / ".cache" / "knowledge-sync-v1.1.0-2.diff"
    checks.ok(again.rc == 0 and second.is_file() and "+++ b/.lokf/pyproject.toml" in read(diff), "a second sync writes a diff of its own and keeps the first", again.out)
    third = sync(host, skills, "--diff", diff)
    checks.ok(third.rc == 0 and has_line(third.out, "   nothing to sync") and "+++ b/.lokf/pyproject.toml" in read(diff), "a run with nothing to sync leaves --diff's file as it is", third.out)


def test_beside_a_gitignored_sidecar_the_sync_names_the_files_git_shows(tmp_path, skills, checks):
    """The site is the repository's own, so its synced copies are named with the command that commits them; a local edit is restored from the diff, git having no history of it."""
    host = make_host(tmp_path, skills)
    write(host / "website" / "site.toml", 'title = "Acme"\n')
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "a site")
    git = ignore_sidecar(host)
    copy = host / ".lokf" / "scripts" / "knowledge-feedback.sh"
    write(copy, read(copy) + "# a line the host added\n")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, f"   The sync also wrote files outside .lokf/, which git shows. Commit them, from {host}, on the current branch:"), "the files git shows are announced", result.out)
    checks.ok(matches(result.out, r"^   git add website/") and ".lokf/" not in result.out.split("Commit them, from")[1], "with a git add of the site's files and none under .lokf/", result.out)
    status = git("status", "--porcelain", "--untracked-files=all").split("\n")
    named = re.findall(r"^   (?:git add |  )(\S+)", result.out.split("Commit them, from")[1], re.M)
    checks.ok(status and sorted(line[3:] for line in status) == sorted(named), "the files named are the ones git sees changed", f"{sorted(named)[:5]} against {status[:5]}")
    checks.ok("Restore it from the sync's diff if it should stay" in read(report), "a local edit is restored from the diff", read(report))
    checks.ok("# a line the host added" in read(host / ".lokf" / ".cache" / "knowledge-sync-v1.1.0.diff"), "which holds the edit")


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes into a read-only folder")
def test_a_link_stops_the_sync_before_it_writes_and_a_later_stop_leaves_the_diff(tmp_path, skills, checks):
    """Every target is checked before the first is written, in a dry run too. A stop the checks cannot foresee leaves the diff of what was written."""
    host = make_host(tmp_path, skills)
    git = ignore_sidecar(host)
    justfile = host / ".lokf" / "justfile"
    (host / ".lokf" / "justfile.real").write_text(read(justfile))
    justfile.unlink()
    justfile.symlink_to("justfile.real")
    before = tree(host)
    for flags in ([], ["--dry-run"]):
        result = sync(host, skills, *flags)
        checks.ok(result.rc == 2 and f"{justfile} is a link, and the sync writes plain files alone" in result.out, f"the link stops the sync {' '.join(flags)}".strip(), result.out)
        checks.ok(tree(host) == before and justfile.is_symlink(), "and nothing was written: the pin, the lock and every copy are as they were")
        checks.ok(not (host / ".lokf" / ".cache").exists(), "so there is no diff to leave")
    justfile.unlink()
    (host / ".lokf" / "justfile.real").rename(justfile)
    # A folder that takes no new file stops the sync at the first file it adds there.
    before = tree(host)
    m365 = host / ".lokf" / "m365"
    (m365 / "ktl-docent-m365.md").unlink()
    m365.chmod(0o555)
    try:
        result = sync(host, skills)
    finally:
        m365.chmod(0o755)
    diff = host / ".lokf" / ".cache" / "knowledge-sync-v1.1.0.diff"
    checks.ok(result.rc not in (0, 2) and "   stopped  part-way: some of the host's files are synced, and the rest are as they were" in result.out, "the stop is said", result.out)
    checks.ok(has_line(result.out, f"   diff     {diff}: the sync's change, which patch -R -p1 undoes from {host}"), "and the diff is left", result.out)
    text = read(diff)
    checks.ok("+++ b/.lokf/pyproject.toml" in text and "+++ b/.lokf/scripts/knowledge-report.sh" in text and "ktl-docent-m365.md" not in text, "it holds what was written, and not what was not", text[:2000])
    undo = run(["patch", "-R", "-p1", "-s", "-i", diff], cwd=host)
    shutil.copy(f"{diff}.before/{LOCK}", host / LOCK)
    write(m365 / "ktl-docent-m365.md", before[".lokf/m365/ktl-docent-m365.md"].decode())
    checks.ok(undo.rc == 0 and tree(host) == before, "and undoes it", undo.out)


def test_a_binary_file_the_sync_changes_is_kept_as_it_was_beside_the_diff(tmp_path, skills, checks):
    """A diff cannot carry a font or an image, so patch -R would leave the release's bytes in place."""
    host = make_host(tmp_path, skills)
    write(host / "website" / "site.toml", 'title = "Acme"\n')
    sync(host, skills)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a site at v1.1.0")
    card = skills / "skills" / "ktl-website" / "templates" / "website" / "assets" / "card.png"
    card.write_bytes(card.read_bytes() + b"\x00more")
    skills.release("1.2.0")
    before = tree(host)
    diff = tmp_path / "sync.diff"
    result = run(["bash", SYNC, "--host", host, "--no-checks", "--in-place", "--diff", diff, "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0 and has_line(result.out, "   copied   website/assets/card.png"), "the image is synced", result.out)
    checks.ok(has_line(result.out, f"   diff     {diff}.before/website/assets/card.png: website/assets/card.png as it was, which a diff cannot carry; copy it back to undo it"), "and kept as it was", result.out)
    checks.ok("b/website/assets/card.png" not in read(diff) and "Binary files" not in read(diff), "the diff leaves it out", read(diff)[:2000])
    undo = run(["patch", "-R", "-p1", "-s", "-i", diff], cwd=host)
    for kept in ("website/assets/card.png", LOCK):
        shutil.copy(f"{diff}.before/{kept}", host / kept)
    checks.ok(undo.rc == 0 and tree(host) == before, "the diff and the two kept files undo the whole sync", undo.out)


def test_in_place_names_work_staged_before_the_sync(tmp_path, skills, checks):
    """The printed git commit takes whatever is staged, so a file a person staged before the sync is named, with what to do."""
    host = make_host(tmp_path, skills)
    write(host / ".lokf" / "knowledge" / "index.md", "# Acme\n\nWork in progress.\n")
    Git(host)("add", ".lokf/knowledge/index.md")
    result = sync(host, skills, "--in-place")
    checks.ok(result.rc == 0 and has_line(result.out, "   Files staged before the sync, such as .lokf/knowledge/index.md, would go into the same commit: "
                                                      "commit them first, or unstage them with git restore --staged."), "the staged file is named", result.out)
    Git(host)("restore", "--staged", ".lokf/knowledge/index.md")
    Git(host)("checkout", "--", ".")
    again = sync(host, skills, "--in-place")
    checks.ok(again.rc == 0 and "Files staged before the sync" not in again.out, "with nothing staged, no such line", again.out)


def test_in_place_names_a_readme_staged_with_edits_of_the_hosts_own(tmp_path, skills, checks):
    """git add -p takes the link's hunk, and a README staged before the sync would still go whole into the printed commit, so it is named as the other staged files are."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    write(host / README, readme_with(OLD_LINK).replace("Our own words", "Our own words, edited"))
    Git(host)("add", README)
    result = sync(host, skills, "--in-place")
    checks.ok(result.rc == 0 and has_line(result.out, f"   git add -p {README}"), "the README is staged by hunk", result.out)
    checks.ok(has_line(result.out, f"   Files staged before the sync, such as {README}, would go into the same commit: commit them first, or unstage them with git restore --staged."), "and named as staged before the sync", result.out)


def test_in_place_leaves_other_work_alone_and_still_wants_its_own_files_clean(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    write(host / ".lokf" / "knowledge" / "index.md", "# Acme\n\nWork in progress.\n")
    refused = sync(host, skills)
    checks.ok(refused.rc == 1 and "or run with --in-place, which leaves them alone" in refused.out, "the plain sync names the flag", refused.out)
    with (host / "CHANGELOG.md").open("a") as f:
        f.write("\n- a change nobody committed\n")
    own = sync(host, skills, "--in-place")
    checks.ok(own.rc == 1 and "uncommitted changes to the sync's own files" in own.out and "      CHANGELOG.md" in own.out, "a sync file that changed is still refused, and named", own.out)
    Git(host)("checkout", "--", "CHANGELOG.md")
    diff = tmp_path / "sync.diff"
    result = sync(host, skills, "--in-place", "--diff", diff)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / ".lokf" / "knowledge" / "index.md") == "# Acme\n\nWork in progress.\n", "the other work is as it was")
    checks.ok(matches(result.out, r"^   git add \.lokf/scripts/knowledge-report\.sh"), "git tracks .lokf/ here, so the add command is still printed", result.out)
    checks.ok("+++ b/.lokf/scripts/knowledge-report.sh" in read(diff), "the diff is written where asked")
    nogit = tmp_path / "nogit"
    shutil.copytree(host, nogit, ignore=shutil.ignore_patterns(".git"))
    result = run(["bash", SYNC, "--host", nogit, "--no-checks", "--in-place", "v1.1.0"], cwd=nogit, env=skills.env)
    checks.ok(result.rc == 0 and has_line(result.out, "   pin      already v1.1.0"), "a host with no git syncs in place", result.out)


def test_a_host_with_no_git_is_synced_in_place_without_the_flag(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    nogit = tmp_path / "nogit"
    shutil.copytree(host, nogit, ignore=shutil.ignore_patterns(".git"))
    result = run(["bash", SYNC, "--host", nogit, "--no-checks", "v1.1.0"], cwd=nogit, env=skills.env)
    checks.ok(result.rc == 0 and has_line(result.out, f"   in place {nogit} is not a git work tree, so git shows no diff of the sync; the diff goes to a file"), "the sync says it works in place", result.out)
    checks.ok('"ktl==1.1.0"' in read(nogit / PYPROJECT) and (nogit / ".lokf" / ".cache" / "knowledge-sync-v1.1.0.diff").is_file(), "the files are synced and the diff written")
    checks.ok(ENTRY_START in read(nogit / "CHANGELOG.md") and "git add" not in result.out, "the changelog has the entry, and no commit is asked for", result.out)


def test_in_place_reads_git_from_a_host_below_the_top_of_its_work_tree(tmp_path, skills, checks):
    """git names a changed path from the top of the work tree, and the host's files are named from the host."""
    host = make_host(tmp_path, skills)
    mono = tmp_path / "mono"
    shutil.copytree(host, mono / "services" / "acme", ignore=shutil.ignore_patterns(".git"))
    git = Git(mono)
    git.init()
    git("add", "-A")
    git("commit", "-qm", "a host in a folder")
    inner = mono / "services" / "acme"
    write(inner / ".lokf" / "scripts" / "knowledge-report.sh", read(inner / ".lokf" / "scripts" / "knowledge-report.sh") + "# work nobody committed\n")
    write(mono / "README.md", "# other work\n")
    own = sync(inner, skills, "--in-place")
    checks.ok(own.rc == 1 and "uncommitted changes to the sync's own files" in own.out and has_line(own.out, "      .lokf/scripts/knowledge-report.sh"), "a sync file that changed is refused, named from the host", own.out)
    git("checkout", "--", "services/acme/.lokf/scripts/knowledge-report.sh")
    result = sync(inner, skills, "--in-place")
    checks.ok(result.rc == 0 and '"ktl==1.1.0"' in read(inner / PYPROJECT), "other work above the host is left alone, and the host is synced", result.out)


def test_in_place_leaves_a_website_folder_of_the_hosts_own_alone(tmp_path, skills, checks):
    """website/ is the sync's only where it holds site.toml, and then never the three files the host owns."""
    host = make_host(tmp_path, skills)
    write(host / "website" / "index.html", "<p>the host's own site</p>\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a site of the host's own")
    write(host / "website" / "index.html", "<p>work nobody committed</p>\n")
    result = sync(host, skills, "--in-place")
    checks.ok(result.rc == 0 and read(host / "website" / "index.html") == "<p>work nobody committed</p>\n", "work in a website/ with no site.toml does not stop the sync", result.out)
    site = make_host(tmp_path, skills, name="site")
    write(site / "website" / "site.toml", 'title = "Acme"\n')
    write(site / "website" / "hugo.toml", "# the host's copy\n")
    git = Git(site)
    git("add", "-A")
    git("commit", "-qm", "a site")
    write(site / "website" / "site.toml", 'title = "Acme, retitled"\n')
    result = sync(site, skills, "--in-place")
    checks.ok(result.rc == 0 and read(site / "website" / "site.toml") == 'title = "Acme, retitled"\n', "nor does work in a file of the site the host owns", result.out)
    git("checkout", "--", ".")
    git("clean", "-qfd")
    write(site / "website" / "hugo.toml", "# work nobody committed\n")
    result = sync(site, skills, "--in-place")
    checks.ok(result.rc == 1 and has_line(result.out, "      website/hugo.toml"), "work in a site file the sync writes still does", result.out)


def test_a_sync_told_to_wait_asks_the_index_again_for_a_release_it_does_not_show(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    index = skills.index / "ktl" / "index.html"
    write(index, "\n".join(line for line in read(index).splitlines() if "ktl-1.1.0" not in line) + "\n")
    env = {**skills.env, "KNOWLEDGE_SYNC_INDEX_WAIT": "1"}
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env=env)
    checks.ok(result.rc == 2 and "publish the release first" in result.out, "a release the index never shows is missing", result.out)
    checks.ok(has_line(result.out, "   waiting  the index does not show the release yet; asking again in 1 s"), "after it was asked for again", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the pin and the lock are as they were")
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env={**skills.env, "KNOWLEDGE_SYNC_INDEX_WAIT": "soon"})
    checks.ok(result.rc == 2 and "not a number of seconds" in result.out, "a wait that is not a number is refused", result.out)


def test_the_hosts_own_copy_reads_the_release_from_the_index_its_pyproject_names(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   locking  ktl==1.1.0"), "the pin is locked from the host's index", result.out)
    checks.ok(has_line(result.out, "   copied   .lokf/scripts/knowledge-sync.sh"), "the script's own copy is synced like any other", result.out)
    checks.ok("a line the next release adds to the sync script" in read(host / ".lokf" / "scripts" / "knowledge-sync.sh"), "the host's copy is the release's afterwards")
    checks.ok('"ktl==1.1.0"' in read(host / PYPROJECT), "the pin moved")
    checks.ok(not (host / ".lokf" / ".venv").exists(), "nothing is installed into the host's environment")


def test_a_copy_that_ends_with_a_bare_main_stops_when_it_syncs_the_exit_in(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    script = host / ".lokf" / "scripts" / "knowledge-sync.sh"
    write(script, bare_main(read(script)))
    Git(host)("commit", "-qam", "a copy from before the exit")
    # v1.0.0's script differs from this copy only in its last line, so the
    # copy reads " exit" next when main returns.
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.0.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    # The host pins v1.0.0 and its copy differs from v1.0.0's, so the sync
    # calls it a local edit.
    checks.ok(matches(result.out, r"^   local    \.lokf/scripts/knowledge-sync\.sh differed from its template at v1\.0\.0"), "the script's own copy is synced", result.out)
    checks.ok(has_line(read(script), 'main "$@"; exit'), "the copy ends with the exit afterwards")


def test_a_manifest_that_names_a_path_outside_the_host_is_refused(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    git = Git(skills)
    with (skills / "skills" / "ktl-sidecar" / "templates" / "knowledge-sync.manifest").open("a") as f:
        f.write("copy scripts/knowledge-report.sh ../escaped.sh\n")
    skills.release("1.2.0")
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 2 and "outside the host" in result.out, "the manifest is refused before anything is written", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the host is untouched")


@pytest.mark.parametrize("copy", [".git/config", ".GIT/hooks/pre-commit", ".lokf/.git/config"])
def test_a_manifest_that_names_a_path_in_a_git_folder_is_refused(tmp_path, skills, checks, copy):
    """A copy under .git is git's own configuration, which can name a command the next git command runs."""
    host = make_host(tmp_path, skills)
    config = read(host / ".git" / "config")
    git = Git(skills)
    with (skills / "skills" / "ktl-sidecar" / "templates" / "knowledge-sync.manifest").open("a") as f:
        f.write(f"copy scripts/knowledge-report.sh {copy}\n")
    skills.release("1.2.0")
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 2 and "inside a .git folder" in result.out, "the manifest is refused before anything is written", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the host is untouched")
    checks.ok(read(host / ".git" / "config") == config, "and so is its git configuration")


def test_a_changelog_with_crlf_endings_keeps_them(tmp_path, skills, checks):
    changelog = CHANGELOG.replace("\n", "\r\n")
    host = make_host(tmp_path, skills, changelog=changelog)
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    raw = (host / "CHANGELOG.md").read_bytes()
    checks.ok(b"\n" not in raw.replace(b"\r\n", b""), "every line still ends with CRLF")
    checks.ok(b"## [Unreleased]\r\n\r\n### Changed\r\n\r\n" + ENTRY_START.encode() in raw, "the entry sits under Unreleased and Changed", raw.decode())


OPEN_ENDED = {
    "a release below": (["# Changelog", "", "## [Unreleased]", "", "## [1.0.0] - 2026-01-01", "", "### Added", "", "- The thing."], 0),
    "Unreleased last": (["# Changelog", "", "## [Unreleased]", "", "### Changed", "", "- Our own change."], 1),
    "the heading last": (["# Changelog", "", "## [Unreleased]"], 1),
    "an earlier entry last": (["# Changelog", "", "## [Unreleased]", "", "### Changed", "", "- Our own change.", sync_entry("v1.0.0", "v0.9.0")], 1),
}


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["LF", "CRLF"])
@pytest.mark.parametrize("shape", list(OPEN_ENDED))
def test_a_changelog_with_no_final_newline_keeps_its_end(tmp_path, skills, checks, eol, shape):
    """A newline the sync added at the end would be a second change in the pull request, and in a CRLF file it was a bare LF. The last line takes a line end only where the entry follows it, and the file still ends with none."""
    lines, rewritten = OPEN_ENDED[shape]
    host = make_host(tmp_path, skills, changelog=eol.join(lines))
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    raw = (host / "CHANGELOG.md").read_bytes()
    checks.ok(ENTRY_START.encode() in raw, "the entry is written", raw.decode())
    checks.ok(not raw.endswith((b"\n", b"\r")), "the file still ends with no line end", repr(raw[-40:]))
    rest = raw.replace(b"\r\n", b"") if eol == "\r\n" else raw
    checks.ok(b"\r" not in rest and (eol == "\n" or b"\n" not in rest), "every other line ends as the file's lines do", repr(raw))
    counts = Git(host)("diff", "--numstat", "--", "CHANGELOG.md").split()
    checks.ok(counts[1] == str(rewritten), "no line is rewritten but a last line the entry follows, or the earlier entry", " ".join(counts))
    if shape == "Unreleased last":
        checks.ok(raw.startswith((eol.join(lines) + eol).encode() + ENTRY_START.encode()), "the entry follows the last line, which gains its line end", repr(raw))
    if shape == "the heading last":
        checks.ok(raw.startswith(eol.join(lines + ["", "### Changed", "", ""]).encode() + ENTRY_START.encode()), "the heading gains its line end, and Changed and the entry follow", repr(raw))


def test_a_sync_to_an_older_release_says_so(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    write(host / PYPROJECT, read(host / PYPROJECT).replace('"ktl==1.0.0"', '"ktl==1.2.0"'))
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "pinned ahead")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   pin      v1\.2\.0 back to v1\.1\.0: an older release than the host had$"), "the backwards move is named", result.out)


def test_a_sync_changes_pyproject_toml_on_the_pinned_rules_lines_alone(tmp_path, skills, checks):
    """The host's own settings, such as the index it names, stay as they were; the floor, the pin and the two dependencies are the release's."""
    host = make_host(tmp_path, skills)
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    lines = [line for line in Git(host)("diff", "-U0", "--", PYPROJECT).split("\n") if re.match(r"^[-+][^-+]", line)]
    checks.ok(lines == ['-requires-python = ">=3.11"', '+requires-python = ">=3.12"', '-    "ktl==1.0.0",', '+    "ktl==1.1.0",', '+    "lokf[build,shacl]>=0.12.0",', '+    "rust-just==1.47.0",'], "the floor and the pin move, two lines are added, and nothing else changes", str(lines))
    checks.ok(f'url = "{skills.index.as_uri()}"' in read(host / PYPROJECT), "the index stays")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "synced")
    again = run(["bash", SYNC, "--host", host, "--no-checks", "v1.0.0"], cwd=host, env=skills.env)
    checks.ok(again.rc == 0 and '">=3.12"' in read(host / PYPROJECT) and "pyproject requires-python" not in again.out, "a floor above the release's is the host's to keep", again.out)


def with_pyproject(host, skills, change, wheels=()):
    """Commit a change to the host's pyproject.toml and its lock, with any stub wheels the change needs on the index."""
    for name, version in wheels:
        stub_wheel(name, version, skills.wheels)
    skills.serve()
    write(host / PYPROJECT, change(read(host / PYPROJECT)))
    locked = run(["uv", "lock", "--quiet"], cwd=host / ".lokf", env=skills.env)
    assert locked.rc == 0, locked.out
    Git(host)("commit", "-qam", "the host's own pyproject.toml")


@pytest.mark.parametrize("value", ['">=3.11,<4"', '">=3.11.0"', "'>=3.11'", '"~=3.11"', '">= 3.11"'])
def test_a_floor_written_another_way_is_left_alone_and_reported(tmp_path, skills, checks, value):
    """The rule reads a floor as ">=3.N". A second requires-python key beside one it cannot read would stop uv lock, and every sync with it."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('requires-python = ">=3.11"', f"requires-python = {value}"))
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    said = f'requires-python: {value} stays, since the sync reads a floor only as ">=3.N"; the release\'s is ">=3.12"'
    checks.ok(has_line(result.out, f"   pyproject left alone, {said}"), "the floor is reported as left alone", result.out)
    text = read(host / PYPROJECT)
    checks.ok(text.count("requires-python") == 1 and f"requires-python = {value}\n" in text, "the file keeps its one floor, as the host wrote it", text)
    checks.ok('"ktl==1.1.0"' in text and '"lokf[build,shacl]>=0.12.0"' in text, "and the rest of the rule is written", text)
    checks.ok("Left as they are in `.lokf/pyproject.toml`, for a person to check against the release's:" in read(report) and f"- {said}" in read(report), "the report says so", read(report))


@pytest.mark.parametrize(
    "lokf, just, wheels, lokf_after, just_after",
    [
        ('"lokf[build,shacl,sparql]>=0.13.0"', '"rust-just==1.48.0"', [("lokf", "0.13.0"), ("rust-just", "1.48.0")], None, None),
        ('"lokf[sparql]>=0.13.0"', '"rust-just==1.46.0"', [("lokf", "0.13.0"), ("rust-just", "1.46.0")], '"lokf[sparql,build,shacl]>=0.13.0"', '"rust-just==1.47.0"'),
        ('"lokf>=0.9.0"', '"rust-just==1.47.0"', [("lokf", "0.9.0")], '"lokf[build,shacl]>=0.12.0"', None),
    ],
    ids=["above the release's", "an extra of the host's own", "below the release's"],
)
def test_the_pinned_rule_only_raises_a_dependency_line(tmp_path, skills, checks, lokf, just, wheels, lokf_after, just_after):
    """A lokf line or a rust-just pin above the release's is the host's, as Dependabot may have left it, and a sync does not undo it."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('    "ktl==1.0.0",\n', f'    "ktl==1.0.0",\n    {lokf},\n    {just},  # bumped here\n'), wheels)
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    text = read(host / PYPROJECT)
    checks.ok(f"    {lokf_after or lokf},\n" in text and text.count('"lokf') == 1, "the lokf line carries the higher version and both sets of extras", text)
    checks.ok(f"    {just_after or just}," in text and text.count('"rust-just') == 1, "the rust-just pin is the higher of the two", text)
    checks.ok(has_line(result.out, f"   pyproject lokf: {lokf_after} (was {lokf})") if lokf_after else "pyproject lokf" not in result.out, "the lokf line is reported when it rose", result.out)
    checks.ok(has_line(result.out, f"   pyproject rust-just: {just_after} (was {just})") if just_after else "pyproject rust-just" not in result.out, "and so is the rust-just pin", result.out)
    if not just_after:
        checks.ok(f"{just},  # bumped here\n" in text, "a line that stays keeps its comment", text)


def test_a_dependency_written_another_way_is_left_alone_and_reported(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('    "ktl==1.0.0",\n', '    "ktl==1.0.0",\n    "lokf>=0.10",\n    "rust-just>=1.40",\n'))
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, '   pyproject left alone, lokf: "lokf>=0.10" stays, since the sync reads the line only as the template writes it; the release\'s is "lokf[build,shacl]>=0.12.0"'), "the lokf line is reported", result.out)
    checks.ok(matches(result.out, r'^   pyproject left alone, rust-just: "rust-just>=1\.40" stays'), "and the rust-just line", result.out)
    text = read(host / PYPROJECT)
    checks.ok('    "lokf>=0.10",\n    "rust-just>=1.40",\n' in text and text.count('"lokf') == 1 and text.count('"rust-just') == 1, "both are as the host wrote them, with no second line", text)


ONE_LINE = '[project]\nname = "x"\nversion = "0.1.0"\nrequires-python = ">=3.11"\ndependencies = [{deps}]\n\n[tool.uv]\npackage = false\n\n[tool.acme]\nowners = [\n    "ada",\n]\n'


def test_a_dependencies_list_on_one_line_is_not_added_to(tmp_path, skills, checks):
    """The rule works line by line, and on a one-line list it would write into the next list in the file."""
    host = make_host(tmp_path, skills)
    index = read(host / PYPROJECT).split("[tool.uv]\npackage = false\n")[1]
    assert "[[tool.uv.index]]" in index
    with_pyproject(host, skills, lambda text: ONE_LINE.format(deps='"lokf[build,shacl]>=0.12.0", "rust-just==1.47.0"') + index)
    before = tree(host)
    for flags in ([], ["--dry-run"]):
        result = sync(host, skills, *flags)
        checks.ok(result.rc == 2 and f"{PYPROJECT} has no ktl pin on a line of its own, and its dependencies list is not written one dependency a line, so the sync cannot add one" in result.out, f"the sync stops and says why {' '.join(flags)}".strip(), result.out)
        checks.ok(tree(host) == before, "and the host is as it was")
    # A pin on a line of its own still moves, as it did before the rule; the other lines are left.
    with_pyproject(host, skills, lambda text: text.replace('dependencies = ["lokf[build,shacl]>=0.12.0", "rust-just==1.47.0"]', 'dependencies = ["lokf[build,shacl]>=0.9.0",\n    "ktl==1.0.0",\n]'), [("lokf", "0.9.0")])
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   pyproject left alone, dependencies: the list is not written one dependency a line, so its lokf and rust-just lines stay as they are"), "the list is reported as left alone", result.out)
    text = read(host / PYPROJECT)
    checks.ok('dependencies = ["lokf[build,shacl]>=0.9.0",\n    "ktl==1.1.0",\n]' in text and 'owners = [\n    "ada",\n]\n' in text, "the pin moved, and no line went into another list", text)


def test_a_dry_run_resolves_from_the_settings_the_sync_uses(tmp_path, skills, checks):
    """uv in .lokf/ reads the settings there. A uv.toml at the host's root is for the host's own project, and beside pyproject.toml it would replace [tool.uv] whole."""
    host = make_host(tmp_path, skills)
    write(host / "uv.toml", f'[[index]]\nname = "elsewhere"\nurl = "{(tmp_path / "no-such-index").as_uri()}"\ndefault = true\n')
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "the host's own uv settings")
    dry = sync(host, skills, "--dry-run")
    checks.ok(dry.rc == 0 and has_line(dry.out, "   pin      v1.0.0 to v1.1.0"), "the dry run reads the release from the sidecar's index", dry.out)
    real = sync(host, skills)
    checks.ok(real.rc == 0 and has_line(real.out, "   pin      v1.0.0 to v1.1.0"), "as the sync does", real.out)


def test_an_index_without_ktl_is_not_called_a_missing_release(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    shutil.rmtree(skills.index)
    result = sync(host, skills)
    checks.ok(result.rc == 2 and "has no ktl package, or could not be read" in result.out, "the index is named", result.out)
    checks.ok("publish the release first" not in result.out, "and not a missing release", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the pin and the lock are as they were")


def test_a_copy_bumped_by_dependabot_is_reported(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    copy = host / ".github" / "workflows" / "knowledge-release.yaml"
    text = read(copy)
    line = next(l for l in text.split("\n") if "uses: actions/checkout@" in l)
    write(copy, text.replace(line, line.replace("actions/checkout@", "actions/checkout@0000000000000000000000000000000000000000 # v9.9.9 was "), 1))
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "dependabot bump")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   copied   .github/workflows/knowledge-release.yaml"), "the copy is brought back to the template", result.out)
    checks.ok(matches(result.out, r"^   pins     \.github/workflows/knowledge-release\.yaml differed only on its action pins"), "the report names the bump", result.out)


def test_a_pin_the_release_moves_is_not_called_a_dependabot_bump(tmp_path, skills, checks):
    """The host's copy is its release's own, so the one who moved the pin is the next release, and the copy is a plain one."""
    host = make_host(tmp_path, skills)
    template = skills / "skills" / "ktl-sidecar" / "templates" / "github" / "knowledge-release.yaml"
    line = next(l for l in read(template).split("\n") if "uses: actions/checkout@" in l)
    write(template, read(template).replace(line, line.replace("actions/checkout@", "actions/checkout@0000000000000000000000000000000000000000 # v9.9.9 was "), 1))
    skills.release("1.2.0")
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0 and has_line(result.out, "   copied   .github/workflows/knowledge-release.yaml"), "the copy takes the release's pin", result.out)
    checks.ok("Dependabot" not in result.out, "and no line says Dependabot bumped it", result.out)


def test_a_copy_that_differs_on_another_line_is_not_called_a_pin_bump(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    copy = host / ".github" / "workflows" / "knowledge-release.yaml"
    text = read(copy)
    line = next(l for l in text.split("\n") if "uses: actions/checkout@" in l)
    write(copy, text.replace(line, line.replace("actions/checkout@", "actions/checkout@0000000000000000000000000000000000000000 # v9.9.9 was "), 1) + "# a line the host added\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "dependabot bump and an edit")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   local    \.github/workflows/knowledge-release\.yaml differed from its template at v1\.0\.0, a local edit"), "the copy is brought back to the template, as a local edit", result.out)
    checks.ok(has_line(result.out, "   copied   .lokf/scripts/knowledge-report.sh"), "the release's own change is copied", result.out)
    checks.ok(not matches(result.out, r"^   pins     "), "neither copy is called a pin bump, since each differs on a line that is not a pin", result.out)


def test_a_local_edit_the_sync_overwrites_is_not_blamed_on_the_release(tmp_path, skills, checks):
    """A copy that differs from its template at the old pin was edited here, and the report says so rather than that the release changed it."""
    host = make_host(tmp_path, skills)
    copy = host / ".lokf" / "scripts" / "knowledge-feedback.sh"
    write(copy, read(copy) + "# a line the host added\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a local edit")
    report = tmp_path / "report.md"
    changed = tmp_path / "changed.txt"
    result = sync(host, skills, "--report", report, "--changed", changed)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   local    \.lokf/scripts/knowledge-feedback\.sh differed from its template at v1\.0\.0"), "the edit is named as local", result.out)
    checks.ok(not has_line(result.out, "   copied   .lokf/scripts/knowledge-feedback.sh"), "and not as copied", result.out)
    checks.ok("a line the host added" not in read(copy), "the template is written over it")
    body = read(report)
    release_part = body.split("The release changed these copies:")[1].split("\n\n", 2)[1] if "The release changed these copies:" in body else ""
    checks.ok("knowledge-feedback.sh" not in release_part and "A local edit this sync overwrote" in body and "- `.lokf/scripts/knowledge-feedback.sh`" in body,
              "the report lists it under the local edit, not under the release", body)
    checks.ok("knowledge-feedback.sh" not in read(host / "CHANGELOG.md"), "the entry names the release alone", read(host / "CHANGELOG.md"))
    checks.ok(".lokf/scripts/knowledge-feedback.sh" in read(changed).split("\n"), "the overwritten copy is staged with the rest", read(changed))


def test_the_sync_says_the_release_installed_the_one_it_came_with_and_the_newest(tmp_path, skills, checks):
    """--versions names the three releases a person weighs before a sync, `latest` syncs to the newest, and a sync to an older release says a newer one exists."""
    host = make_host(tmp_path, skills)
    came = re.search(r'"ktl==([0-9.]+)"', read(TEMPLATES / "pyproject.toml")).group(1)
    before = tree(host)
    said = run(["bash", SYNC, "--host", host, "--versions"], cwd=host, env=skills.env)
    checks.ok(said.rc == 0, "exit 0", said.out)
    checks.ok(has_line(said.out, "   installed v1.0.0: the ktl pin in .lokf/pyproject.toml"), "the host's pin", said.out)
    checks.ok(has_line(said.out, f"   bundled   v{came}: the release this copy of the script came with, by the ktl pin of its templates"), "the release of the skill's own copy", said.out)
    checks.ok(has_line(said.out, "   latest    v1.1.0: the newest release this host can take from the index uv reads; `knowledge-sync.sh latest` syncs to it"), "the newest the index has", said.out)
    checks.ok(tree(host) == before, "and nothing is written")
    copy = host / ".lokf" / "scripts" / "knowledge-sync.sh"
    held = read(copy) if copy.is_file() else None
    write(copy, read(SYNC))
    said = run(["bash", copy, "--versions"], cwd=host, env=skills.env)
    checks.ok(said.rc == 0 and has_line(said.out, "   bundled   v1.0.0: this copy of the script is the host's own, from the release it is at"), "the host's own copy came with the host's release", said.out)
    if held is None:
        copy.unlink()
    else:
        write(copy, held)
    checks.ok(Git(host)("status", "--porcelain") == "", "the host is as it was", Git(host)("status", "--porcelain"))
    empty = tmp_path / "no-wheels"
    empty.mkdir()
    said = run(["bash", SYNC, "--host", host, "--source", empty, "--versions"], cwd=host, env=skills.env)
    checks.ok(said.rc == 0 and has_line(said.out, "   latest    unknown: the index uv reads did not answer, so a release newer than these may exist"), "an index that does not answer is said, not passed over", said.out)
    for wrong in (["--versions", "v1.1.0"], ["--workflow", "sync", "latest"]):
        refused = run(["bash", SYNC, "--host", host, *wrong], cwd=host, env=skills.env)
        checks.ok(refused.rc == 2, f"{' '.join(wrong)} is refused", refused.out)
    older = run(["bash", SYNC, "--host", host, "--no-checks", "--dry-run", "v1.0.0"], cwd=host, env=skills.env)
    checks.ok(has_line(older.out, "   newer    v1.1.0 is the newest release this host can take from the index uv reads, and this sync is to v1.0.0; `knowledge-sync.sh latest` syncs to the newest"),
              "a sync to an older release says a newer one exists", older.out)
    newest = run(["bash", SYNC, "--host", host, "--no-checks", "latest"], cwd=host, env=skills.env)
    checks.ok(newest.rc == 0 and has_line(newest.out, "   latest   v1.1.0 is the newest release this host can take from the index uv reads") and "   newer " not in newest.out, "`latest` is the newest release", newest.out)
    checks.ok('"ktl==1.1.0"' in read(host / PYPROJECT), "and the pin moved to it", read(host / PYPROJECT))
    unread = run(["bash", SYNC, "--host", host, "--source", empty, "--no-checks", "--in-place", "latest"], cwd=host, env=skills.env)
    checks.ok(unread.rc == 2 and "the newest release could not be read from the index uv reads; name the release" in unread.out, "`latest` needs an index that answers", unread.out)


def test_a_sync_reads_a_release_that_needs_a_later_python_than_the_machine_has(tmp_path, skills, checks):
    """uv installs with the Python of .lokf/.venv, or else the machine's. The release is only read, so that Python may be too old to run it."""
    skills.release("1.2.0", needs="3.12")
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('">=3.11"', '">=3.12"'))
    made = run(["uv", "venv", "--quiet", "--python", OLDEST_PYTHON, host / ".lokf" / ".venv"], cwd=host)
    assert made.rc == 0, made.out
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env, unset=("VIRTUAL_ENV",))
    checks.ok(result.rc == 0 and '"ktl==1.2.0"' in read(host / PYPROJECT), "the release is read, and the host synced to it", result.out)


def test_a_runner_or_a_package_index_a_workflow_set_for_itself_is_named_with_the_variable_that_keeps_it(tmp_path, skills, checks):
    """The sync writes the template over a workflow's own runs-on and package index, and says which repository variable keeps each over a sync."""
    host = make_host(tmp_path, skills)
    name = ".github/workflows/knowledge-release.yaml"
    text = read(host / name)
    line = next(line for line in text.split("\n") if line.lstrip().startswith("runs-on:"))
    indent = line[: len(line) - len(line.lstrip())]
    checks.ok("fromJSON(vars.KNOWLEDGE_RUNNER)" in line, "the template's runner is the variable, as a label or as JSON", line)
    own = f"{indent}runs-on:\n{indent}  group: acme-aks-dev # the organisation's runners\n{indent}env:\n{indent}  UV_DEFAULT_INDEX: https://nexus.acme.example/simple"
    write(host / name, text.replace(line, own))
    Git(host)("commit", "-qam", "this repository's runner group and package index")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, rf"^   local    {re.escape(name)} differed from its template at v1\.0\.0"), "the edit is named as local", result.out)
    checks.ok(has_line(result.out, f"   local    {name} named a runner of its own (group: acme-aks-dev), which the copy from v1.1.0 does not; "
                       'the repository variable KNOWLEDGE_RUNNER keeps one over a sync, as a label or as JSON such as {"group": "<name>"}'), "the runner group is named once, with its variable", result.out)
    checks.ok(has_line(result.out, f"   local    {name} named a package index of its own, which the copy from v1.1.0 does not; the repository variable KNOWLEDGE_UV_INDEX keeps one over a sync"),
              "and so is the package index", result.out)
    checks.ok("acme-aks-dev" not in read(host / name) and "nexus.acme.example" not in read(host / name), "the template is written over both")
    body = read(report)
    checks.ok("A setting of this repository's own that the sync wrote over in a workflow." in body
              and f"- `{name}` named a runner of its own, `group: acme-aks-dev`. Set the variable `KNOWLEDGE_RUNNER` to the runner's label, or to JSON such as `{{\"group\": \"<name>\"}}` for a runner group." in body
              and f"- `{name}` named a package index of its own. Set the variable `KNOWLEDGE_UV_INDEX` to the index's address." in body, "the report says which variable keeps each", body)
    checks.ok("nexus.acme.example" not in body and "nexus.acme.example" not in result.out, "the index's address is not copied into the report")
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "synced")
    write(host / name, read(host / name) + "# a line this repository added\n")
    Git(host)("commit", "-qam", "an edit that names no runner")
    again = sync(host, skills)
    checks.ok(again.rc == 0 and matches(again.out, rf"^   local    {re.escape(name)} differed") and "of its own" not in again.out, "a workflow that is the template's sets nothing of its own", again.out)


def test_every_job_takes_its_runner_and_its_package_index_from_a_repository_variable():
    """Each workflow template's job runs where KNOWLEDGE_RUNNER says, a label or JSON, and a job that runs uv reads KNOWLEDGE_UV_INDEX first, so neither needs an edit a sync writes over."""
    runner = "runs-on: ${{ (startsWith(vars.KNOWLEDGE_RUNNER, '{') || startsWith(vars.KNOWLEDGE_RUNNER, '[')) && fromJSON(vars.KNOWLEDGE_RUNNER) || vars.KNOWLEDGE_RUNNER || 'ubuntu-latest' }}"
    templates = sorted((TEMPLATES / "github").glob("*.yaml")) + sorted((WEBSITE_TEMPLATES / "github").glob("*.yaml"))
    assert len(templates) == 7, templates
    for path in templates:
        text = read(path)
        lines = [line.strip() for line in text.split("\n") if line.lstrip().startswith("runs-on:")]
        assert lines and set(lines) == {runner}, f"{path.name}: {set(lines) - {runner}}"
        jobs = re.split(r"(?m)^  [a-z][a-z0-9-]*:\n(?=    )", text.split("\njobs:\n", 1)[1])
        for job in jobs:
            # A comment may name uv in a job that runs none.
            said = "\n".join(line for line in job.split("\n") if not line.lstrip().startswith("#"))
            if "uv " not in said and "setup-uv" not in said:
                continue
            assert "- name: Find uv on the runner" in job, f"{path.name}: a job runs uv without looking for it"
            assert job.index("- name: Read the package index the repository names") < job.index("- name: Find uv on the runner"), f"{path.name}: the index is read before uv is found"
        step = text.split("- name: Read the package index the repository names\n", 1)[1].split("\n\n", 1)[0].split("      # A runner that holds uv", 1)[0]
        assert "if: vars.KNOWLEDGE_UV_INDEX != ''" in step and "INDEX: ${{ vars.KNOWLEDGE_UV_INDEX }}" in step, f"{path.name}: unset, the runner's own index stands"
        assert 'echo "UV_DEFAULT_INDEX=$INDEX" >> "$GITHUB_ENV"' in step and "*[[:space:]]*) echo" in step, f"{path.name}: a value with a line break writes no second variable"


@pytest.mark.parametrize("constraints", ['["lokf>=0.10.0"]', '[\n    "lokf>=0.10.0",\n    "rust-just>=1.0",\n]'], ids=["one line", "several lines"])
def test_the_hosts_constraint_dependencies_do_not_stop_the_hashed_install(tmp_path, skills, checks, constraints):
    """uv reads constraint-dependencies as constraints, and with hashes it wants each pinned with ==, so both releases are read from settings without them."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace("package = false\n", f"package = false\nconstraint-dependencies = {constraints}\n", 1))
    copy = host / ".lokf" / "scripts" / "knowledge-feedback.sh"
    write(copy, read(copy) + "# a line the host added\n")
    Git(host)("commit", "-qam", "a local edit")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   local    \.lokf/scripts/knowledge-feedback\.sh differed from its template at v1\.0\.0"), "the old release was read, so the edit is named as local", result.out)
    checks.ok(f"constraint-dependencies = {constraints}\n" in read(host / PYPROJECT), "the host's constraints stay", read(host / PYPROJECT))


def test_a_host_file_no_manifest_line_names_is_reported_and_left_alone(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    write(host / ".lokf" / "scripts" / "knowledge-old.sh", "#!/usr/bin/env bash\n")
    write(host / ".github" / "workflows" / "knowledge-old.yaml", "name: old\n")
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a template a release dropped")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    for path in (".lokf/scripts/knowledge-old.sh", ".github/workflows/knowledge-old.yaml"):
        checks.ok(matches(result.out, rf"^   unlisted {re.escape(path)}: no line of v1\.1\.0's manifest names it"), f"{path} is named", result.out)
        checks.ok(f"- `{path}`" in read(report), f"{path} is in the report", read(report))
    checks.ok(not matches(result.out, r"^   unlisted \.lokf/scripts/knowledge-report\.sh"), "a listed copy is not called unlisted", result.out)
    checks.ok(read(host / ".lokf" / "scripts" / "knowledge-old.sh") == "#!/usr/bin/env bash\n", "the unlisted file is left as it was")


def with_core(host, text=CORE_OLD):
    """The host carries a copy of LOKF core, as a domain host does."""
    write(host / CORE, text)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "a copy of LOKF core")


def test_the_core_rule_writes_lokf_core_from_the_release_the_lock_pins(tmp_path, skills, checks):
    """LOKF core is a file of the lokf package, not a template, and a domain vocabulary imports it, so it moves with the lokf release the pinned rule raises."""
    host = make_host(tmp_path, skills)
    with_core(host)
    report, changed = tmp_path / "report.md", tmp_path / "changed.txt"
    result = sync(host, skills, "--report", report, "--changed", changed)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / CORE) == CORE_TEXT, "the copy is the one lokf 0.12.0 carries", read(host / CORE))
    checks.ok(has_line(result.out, f"   core     {CORE}: LOKF core from lokf 0.12.0, the release {LOCK} pins, in place of the older one from 0.9.0"), "the run says so", result.out)
    checks.ok(has_line(read(changed), CORE), "the copy is staged with the rest", read(changed))
    checks.ok(f"- `{CORE}`: the file of lokf 0.12.0, in place of the older one from 0.9.0" in read(report), "the report names it", read(report))
    checks.ok(CORE not in read(host / "CHANGELOG.md"), "and the entry names the release alone", read(host / "CHANGELOG.md"))


def test_the_core_rule_leaves_a_current_copy_and_adds_none(tmp_path, skills, checks):
    """A host without the copy has no domain vocabulary that imports it."""
    current = make_host(tmp_path, skills)
    with_core(current, CORE_TEXT)
    result = sync(current, skills)
    checks.ok(result.rc == 0 and has_line(result.out, f"   same     {CORE}"), "a current copy is the same", result.out)
    none = make_host(tmp_path, skills, name="none")
    result = sync(none, skills)
    checks.ok(result.rc == 0 and not (none / CORE).exists(), "a host without the copy gets none", result.out)
    checks.ok(not matches(result.out, r"^   (core|same)     \.lokf/schema/lokf\.yaml"), "and the run says nothing of it", result.out)


def test_a_local_edit_of_lokf_core_is_replaced_and_reported_as_one(tmp_path, skills, checks):
    """A copy at the pinned release's version that still differs was edited here. The release's file replaces it, and the report says so, rather than naming the same release twice."""
    host = make_host(tmp_path, skills)
    with_core(host, CORE_TEXT + "slots:\n  nickname: {}\n")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / CORE) == CORE_TEXT, "the release's file replaces the edit", read(host / CORE))
    checks.ok(has_line(result.out, f"   local    {CORE} differed from lokf 0.12.0's lokf.yaml, a local edit; the release's file is written in its place"), "the run names a local edit", result.out)
    checks.ok(not matches(result.out, r"^   core     "), "and no release change", result.out)
    checks.ok(f"- `{CORE}`: the file of lokf 0.12.0, in place of a copy that differed from it, a local edit" in read(report), "the report says so", read(report))
    checks.ok("local edit" not in read(host / "CHANGELOG.md"), "and the entry names the release alone", read(host / "CHANGELOG.md"))


def test_a_copy_of_the_script_that_does_not_know_the_core_rule_writes_nothing_there(tmp_path, skills, checks):
    """A host whose path check predates LOKF core's path runs a copy that predates the rule too, so the path check never sees the file."""
    host = make_host(tmp_path, skills)
    with_core(host)
    without_rule(host / ".lokf" / "scripts" / "knowledge-sync.sh", "core")
    Git(host)("commit", "-qam", "a copy from before the core rule")
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   unknown  core lokf/data/lokf\.yaml: a manifest rule this copy"), "the rule is left for the next sync", result.out)
    checks.ok(read(host / CORE) == CORE_OLD, "and the copy as it was")


def without_rule(script, rule):
    """Make a host's copy of the sync script one from before a manifest rule: its rules line without the rule."""
    text = read(script)
    known = rules_of(text)
    write(script, text.replace(f'rules="{" ".join(known)}"', f'rules="{" ".join(r for r in known if r != rule)}"'))


README = ".lokf/README.md"
# The lokf floor the release sets, and the template's link to LOKF's schema
# at the commit tagged with it.
FLOOR = re.search(r'"lokf\[[a-z,]+\]>=([\d.]+)"', read(TEMPLATES / "pyproject.toml")).group(1)
LINK = next(line for line in read(TEMPLATES / "README.md").split("\n") if re.search(r"nicholsn/lokf/.+/lokf\.yaml", line))
OLD_LINK = "- LOKF schema, if Python is not available, from the commit tagged with the `pyproject.toml` floor, `v0.9.0`: <https://github.com/nicholsn/lokf/blob/eab5fe35b99e154bec9aabc03656446b891311f8/lokf.yaml>"
LINKED = f"   link     {README}: LOKF's schema at the commit tagged v{FLOOR}, the lokf floor"


def readme_with(link):
    """A host's own README: lines of its own around one link to LOKF's schema."""
    return f"# Acme's knowledge base\n\nOur own words, which a sync keeps.\n\n## Learn more\n\n{link}\n- Our own page: <https://acme.example/>\n"


def with_readme(host, text):
    write(host / README, text)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "the host's own README")


@pytest.mark.parametrize(
    "link",
    [
        OLD_LINK,
        "- LOKF schema, if Python is not available, at the tag `pyproject.toml` floors: <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml>",
        f"- LOKF schema, if Python isn't available, at the tag `pyproject.toml` floors: <https://github.com/nicholsn/lokf/blob/v{FLOOR}/lokf.yaml>",
        "- LOKF schema: <https://raw.githubusercontent.com/nicholsn/lokf/main/lokf.yaml>",
    ],
    ids=["an older floor's commit", "an older floor's tag", "the floor's tag", "a branch"],
)
def test_the_floored_rule_points_a_stale_schema_link_at_the_floors_commit(tmp_path, skills, checks, link):
    """The pinned rule raises the lokf floor, and the README's link for a reader without Python follows it. The host's own lines stay."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(link))
    report, changed = tmp_path / "report.md", tmp_path / "changed.txt"
    result = sync(host, skills, "--report", report, "--changed", changed)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / README) == readme_with(LINK), "the link is the template's line, and the rest is the host's", read(host / README))
    checks.ok(has_line(result.out, LINKED), "the run says so", result.out)
    checks.ok(has_line(read(changed), README), "the README is staged with the rest", read(changed))
    checks.ok(f"- `{README}`: the commit tagged v{FLOOR}" in read(report), "the report names it", read(report))
    checks.ok(README not in read(host / "CHANGELOG.md"), "and the entry names the release alone", read(host / "CHANGELOG.md"))


def test_the_floored_rule_leaves_a_current_link_and_adds_no_readme(tmp_path, skills, checks):
    """A link at the floor's commit, a README with no link and a host with no README are each left as they are, and the run says nothing of them."""
    for name, text in (("current", readme_with(LINK)), ("unlinked", readme_with("- Our own schema notes.")), ("none", None)):
        host = make_host(tmp_path, skills, name=name)
        if text:
            with_readme(host, text)
        changed = tmp_path / f"changed-{name}.txt"
        result = sync(host, skills, "--changed", changed)
        checks.ok(result.rc == 0, f"exit 0 ({name})", result.out)
        checks.ok(read(host / README) == text if text else not (host / README).exists(), f"the README is as it was ({name})")
        checks.ok(not matches(result.out, r"^   link     "), f"the run says nothing of it ({name})", result.out)
        checks.ok(not has_line(read(changed), README), f"and stages nothing of it ({name})", read(changed))


def test_a_host_at_the_release_gets_the_link_alone(tmp_path, skills, checks):
    """A host that synced with a copy from before the rule gets the link from a sync to the same release, once that copy is merged."""
    host = make_host(tmp_path, skills)
    sync(host, skills)
    with_readme(host, readme_with(OLD_LINK))
    changed = tmp_path / "changed.txt"
    result = sync(host, skills, "--changed", changed)
    checks.ok(result.rc == 0 and has_line(result.out, LINKED) and not matches(result.out, r"nothing to sync"), "the link is written, and the run does not call it nothing", result.out)
    checks.ok(read(changed).strip().split("\n") == [README], "it is staged alone", read(changed))
    checks.ok(has_line(result.out, "   entry    CHANGELOG.md already has the entry for v1.1.0.") and read(host / "CHANGELOG.md").count("Knowledge Trust Ladder [v1.1.0](") == 1,
              "since the changelog has the release's entry already", read(host / "CHANGELOG.md"))


def test_a_dry_run_names_the_link_and_a_crlf_readme_keeps_its_endings(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK).replace("\n", "\r\n"))
    before = (host / README).read_bytes()
    dry = sync(host, skills, "--dry-run")
    checks.ok(dry.rc == 0 and has_line(dry.out, LINKED), "a dry run names the link", dry.out)
    checks.ok((host / README).read_bytes() == before, "and writes nothing")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    raw = (host / README).read_bytes()
    checks.ok(raw == readme_with(LINK).replace("\n", "\r\n").encode(), "the link is written, and every line keeps its CRLF", repr(raw))


@pytest.mark.parametrize(
    "link, reported",
    [
        (OLD_LINK, True),
        ("- LOKF schema at `v0.13.0`: <https://github.com/nicholsn/lokf/blob/" + "c" * 40 + "/lokf.yaml>", False),
        ("- LOKF schema at `v0.13.0`: <https://github.com/nicholsn/lokf/blob/v0.13.0/lokf.yaml>", True),
    ],
    ids=["another floor's commit", "the floor's commit", "the floor's tag"],
)
def test_a_link_under_a_floor_of_the_hosts_own_is_left_and_reported(tmp_path, skills, checks, link, reported):
    """The template's link names the commit of the release's floor. The commit for a higher floor of the host's own is for a person to look up."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('    "ktl==1.0.0",\n', '    "ktl==1.0.0",\n    "lokf[build,shacl]>=0.13.0",\n'), [("lokf", "0.13.0")])
    with_readme(host, readme_with(link))
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / README) == readme_with(link), "the README is as it was", read(host / README))
    said = f"the lokf floor here is 0.13.0 and the release's is {FLOOR}, so move the link to the commit tagged v0.13.0, as ktl-librarian's references/audit.md shows"
    checks.ok(has_line(result.out, f"   link     {README} left as it is: {said}") == reported, "the run reports a link that does not name the floor's commit", result.out)
    checks.ok((f"- `{README}`: left as it is, since {said}" in read(report)) == reported, "and so does the report", read(report))


def test_a_link_beside_a_lokf_line_the_sync_cannot_read_is_left_and_reported(tmp_path, skills, checks):
    """The sync reads the lokf floor only from a line written as the template writes it, so beside any other line it cannot tell which commit the link should name."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('    "ktl==1.0.0",\n', '    "ktl==1.0.0",\n    "lokf>=0.10",\n'))
    with_readme(host, readme_with(OLD_LINK))
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / README) == readme_with(OLD_LINK), "the README is as it was", read(host / README))
    said = f"the sync cannot read the lokf floor from {PYPROJECT}, whose lokf line is not written as the template writes it, so check that the link names the commit tagged with the floor, as ktl-librarian's references/audit.md shows"
    checks.ok(has_line(result.out, f"   link     {README} left as it is: {said}"), "the run reports the link", result.out)
    checks.ok(f"- `{README}`: left as it is, since {said}" in read(report), "and so does the report", read(report))


def test_a_readme_with_two_links_or_a_link_in_its_place_is_left_and_reported(tmp_path, skills, checks):
    twice = make_host(tmp_path, skills, name="twice")
    with_readme(twice, readme_with(f"{OLD_LINK}\n{OLD_LINK}"))
    result = sync(twice, skills)
    checks.ok(result.rc == 0 and has_line(result.out, f"   link     {README} left as it is: it links LOKF's schema more than once, and the sync writes one link"), "two links are reported", result.out)
    checks.ok(read(twice / README) == readme_with(f"{OLD_LINK}\n{OLD_LINK}"), "and left as they are")
    linked = make_host(tmp_path, skills, name="linked")
    write(linked / "docs" / "knowledge.md", readme_with(OLD_LINK))
    (linked / README).symlink_to("../docs/knowledge.md")
    git = Git(linked)
    git("add", "-A")
    git("commit", "-qm", "the README is a link")
    result = sync(linked, skills)
    checks.ok(result.rc == 0 and has_line(result.out, f"   link     {README} left as it is: it is a link, and the sync writes plain files alone"), "a link in the README's place is reported, and the sync goes on", result.out)
    checks.ok(read(linked / "docs" / "knowledge.md") == readme_with(OLD_LINK), "and the file it points at is as it was")


# Why the floored rule leaves a line that links LOKF's schema, as it says.
NOT_A_DASH_ITEM = "the line that links LOKF's schema does not start with \"- \", and the sync writes over only such a line"
NOT_IN_BRACKETS = "the line that links LOKF's schema does not give it as an https address in angle brackets, and the sync writes over only such a line"
ANOTHER_LINK = "the line that links LOKF's schema holds another link or an email address too, which the sync's line would drop"


@pytest.mark.parametrize(
    "link, fault",
    [
        ("[schema]: https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml", NOT_A_DASH_ITEM),
        ("| LOKF schema | <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml> |", NOT_A_DASH_ITEM),
        ("- Schemas:\n  - LOKF schema: <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml>", NOT_A_DASH_ITEM),
        ("* LOKF schema: <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml>", NOT_A_DASH_ITEM),
        ("- [LOKF schema](https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml)", NOT_IN_BRACKETS),
        ("- LOKF schema: <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml>, or ours: <https://acme.example/lokf.yaml>", ANOTHER_LINK),
        ("- LOKF schema: <https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml>, or ask data@acme.example", ANOTHER_LINK),
    ],
    ids=["a reference definition", "a table row", "a nested item", "an item that starts with *", "a link in square brackets", "an item with a link of the host's", "an item with an email address"],
)
def test_a_link_that_is_not_a_list_item_of_its_own_is_left_and_reported(tmp_path, skills, checks, link, fault):
    """The template's line is a list item. Written over any other line, it would change the file's shape or drop a link or an email address of the host's."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(link))
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / README) == readme_with(link), "the README is as it was", read(host / README))
    said = f"{fault}, so move the link to the commit tagged v{FLOOR}, as ktl-librarian's references/audit.md shows"
    checks.ok(has_line(result.out, f"   link     {README} left as it is: {said}"), "the run says so", result.out)


@pytest.mark.parametrize("edited", [True, False], ids=["an edit not yet committed", "no other edit"])
def test_in_place_takes_the_readmes_link_beside_edits_of_the_hosts_own(tmp_path, skills, checks, edited):
    """The README is the host's but for one line, and the diff is taken from the file as it stands, so an edit not yet committed stays out of it, and out of what the printed commands stage."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    text = readme_with(OLD_LINK).replace("Our own words", "Our own words, edited") if edited else readme_with(OLD_LINK)
    write(host / README, text)
    diff = tmp_path / "sync.diff"
    result = sync(host, skills, "--in-place", "--diff", diff)
    checks.ok(result.rc == 0 and has_line(result.out, LINKED), "the sync writes the link", result.out)
    checks.ok(read(host / README) == text.replace(OLD_LINK, LINK), "and keeps the edit", read(host / README))
    checks.ok(f"-{OLD_LINK}\n+{LINK}\n" in read(diff) and not matches(read(diff), r"^[-+]Our own words"), "the diff holds the link alone", read(diff))
    whole = matches(result.out, rf"^ +(git add )?{re.escape(README)}( \\)?$")
    checks.ok(has_line(result.out, f"   git add -p {README}") == edited and whole != edited, "an edited README is staged with git add -p, and a README with no other edit with the rest", result.out)


def test_a_template_whose_link_is_not_the_rules_line_is_not_written(tmp_path, skills, checks):
    """Check 11b of the contract holds the template to the line the privileged job takes. A release that slipped past it still writes nothing that job would refuse."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    template = skills / "skills" / "ktl-sidecar" / "templates" / "README.md"
    write(template, read(template).replace(LINK, re.sub(r"blob/[0-9a-f]{40}/", f"blob/v{FLOOR}/", LINK)))
    skills.release("1.2.0")
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(read(host / README) == readme_with(OLD_LINK), "the README is as it was", read(host / README))
    checks.ok(not matches(result.out, r"^   link     "), "and the run names no link", result.out)


def test_a_copy_of_the_script_that_does_not_know_the_floored_rule_leaves_the_readme(tmp_path, skills, checks):
    """A host whose path check predates the README runs a copy that predates the rule too, so the path check never sees the file."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    without_rule(host / ".lokf" / "scripts" / "knowledge-sync.sh", "floored")
    Git(host)("commit", "-qam", "a copy from before the floored rule")
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   unknown  floored README\.md: a manifest rule this copy"), "the rule is left for the next sync", result.out)
    checks.ok(read(host / README) == readme_with(OLD_LINK), "and the README as it was")


WORKFLOW = WORKFLOWS / "knowledge-sync.yaml"
PREFLIGHT = SCRIPTS / "knowledge-preflight.sh"
SKILL = REPO / "skills" / "ktl-sidecar" / "SKILL.md"


MANIFEST = TEMPLATES / "knowledge-sync.manifest"
CONTRACT = REPO / "scripts" / "validate-repository.sh"


def manifest():
    """The manifest's lines, as (rule, template, copy-or-step, rest)."""
    lines = []
    for line in read(MANIFEST).split("\n"):
        line = line.split("#", 1)[0].split()
        if line:
            lines.append((line[0], line[1], line[2] if len(line) > 2 else "", " ".join(line[3:])))
    return lines


def synced_pairs():
    """The <template>:<copy> pairs the manifest holds a host to."""
    return [(t, c) for rule, t, c, _ in manifest() if rule in ("copy", "titled", "chosen")]


def synced_paths(known=None):
    """The paths a sync writes: the manifest's copies, the pin, its lock, and a site file in each folder. With known, a copy of the script's rules, only the copies a line of those rules writes."""
    copies = [c for rule, _, c, _ in manifest() if rule in ("copy", "titled", "chosen", "core", "floored") and (known is None or rule in known)]
    return copies + [PYPROJECT, LOCK, "website/content/docs/_content.gotmpl", "ktl-website/layouts/_partials/route.html"]


def rules_of(text):
    """The manifest rules one copy of knowledge-sync.sh knows."""
    return re.search(r'^rules="([^"]+)"$', text, re.M).group(1).split()


def path_checks(text):
    """The publish job's three path patterns, from one copy of knowledge-sync.sh."""
    return [re.search(rf"^{name}='([^']+)'$", text, re.M).group(1) for name in ("sync_paths", "plain_path", "owned_paths")]


def test_every_synced_copy_passes_the_publish_jobs_path_check():
    """A template the script lays down that the privileged job would refuse is a sync that can never open its pull request."""
    allow, odd, owned = path_checks(read(SYNC))
    for copy in synced_paths():
        assert re.search(allow, copy), f"{copy} is outside the paths the publish job allows"
        assert re.search(odd, copy), f"{copy} has a character the publish job refuses"
        assert not re.search(owned, copy), f"{copy} is a site file the host owns"
    for path in ("website/site.toml", "website/README.md", "website/assets/css/custom.css", "ktl-website/site.toml"):
        assert re.search(owned, path), path
    assert "knowledge-sync.sh --workflow apply" in read(WORKFLOW), "the publish job puts the patch on with the host's own script"


def last_release(path):
    """The newest release's tag, and the text of one of this repository's files there."""
    tag = run(["git", "-C", REPO, "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*"], stdout_only=True)
    if not tag:
        pytest.skip("no release tag in this checkout; CI fetches the full history")
    text = run(["git", "-C", REPO, "show", f"{tag.out}:{path.relative_to(REPO).as_posix()}"], stdout_only=True)
    assert text, f"{tag.out} has no {path.name}"
    return tag.out, text.out


def test_every_synced_copy_passes_the_last_releases_path_check():
    """A host checks each sync with the copy of knowledge-sync.sh it already has, so a path must be allowed one release before a sync writes it. A line of a rule that copy does not know writes nothing there."""
    tag, released = last_release(SYNC)
    allow, odd, owned = path_checks(released)
    for copy in synced_paths(rules_of(released)):
        assert re.search(allow, copy), f"{tag}'s sync refuses {copy}: allow its path in one release, and sync a file there in a later one"
        assert re.search(odd, copy), f"{copy} has a character {tag}'s sync refuses"
        assert not re.search(owned, copy), f"{copy} is a site file {tag}'s sync leaves to the host"


def test_the_package_needs_no_later_python_than_the_last_release_gave_hosts():
    """A host sees only the releases its own requires-python allows, and a sync raises that to the template's. So a later minimum goes into the template one release before the package needs it, or no host sees the release that does."""
    tag, template = last_release(TEMPLATES / "pyproject.toml")
    given = re.search(r'^requires-python = ">=3\.(\d+)"$', template, re.M)[1]
    assert int(OLDEST_PYTHON.split(".")[1]) <= int(given), f"ktl needs Python {OLDEST_PYTHON}, and {tag} gave hosts 3.{given}: release the template's minimum first"


def sync_patch(tmp_path, host, skills, tag):
    """The patch the workflow's sync job hands on, for one run of the script on the host; the host is left clean."""
    changed = tmp_path / f"changed-{tag}.txt"
    result = run(["bash", SYNC, "--host", host, "--no-checks", "--changed", changed, tag], cwd=host, env=skills.env)
    assert result.rc == 0, result.out
    git = Git(host)
    for path in read(changed).split("\n"):
        if path:
            git("add", "--", path)
    patch = tmp_path / f"sync-{tag}.patch"
    patch.write_text(git("diff", "--cached", "--binary") + "\n")
    full = git("write-tree")
    git("reset", "-q", "--hard")
    return patch, full


def apply(host, skills, patch, held, tag):
    return run(["bash", SYNC, "--host", host, "--apply", patch, "--held", held, tag], cwd=host, env=skills.env)


def test_apply_puts_the_sync_on_and_holds_every_workflow_change(tmp_path, skills, checks):
    """A workflow on a branch pushed with a token runs on that push, with the repository's secrets, so the branch carries none."""
    host = make_host(tmp_path, skills)
    with (skills / "skills" / "ktl-sidecar" / "templates" / "github" / "knowledge-registrar.yaml").open("a") as f:
        f.write("# a step the next release adds\n")
    skills.release("1.2.0")
    patch, full = sync_patch(tmp_path, host, skills, "v1.2.0")
    held = tmp_path / "workflows.patch"
    result = apply(host, skills, patch, held, "v1.2.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, "   staged   .lokf/scripts/knowledge-report.sh"), "a script the release changed is staged", result.out)
    checks.ok(has_line(result.out, f"   staged   {PYPROJECT}") and has_line(result.out, f"   staged   {LOCK}"), "the pin and its lock are staged", result.out)
    checks.ok(has_line(result.out, "   held     .github/workflows/knowledge-registrar.yaml (a workflow change, for a person to apply)"), "a workflow the release changed is held", result.out)
    checks.ok(has_line(result.out, "   held     .github/workflows/knowledge-sync.yaml (a workflow change, for a person to apply)"), "and so is one it adds", result.out)
    h = Git(host)
    checks.ok(not h("diff", "--cached", "--name-only", "HEAD", "--", ".github/workflows/"), "no workflow change is staged")
    checks.ok('"ktl==1.2.0"' in read(host / PYPROJECT) and f"sha256:{skills.hash('1.2.0')}" in read(host / LOCK), "the pin is the release, at the index's hash")
    h("commit", "-qm", "the sync")
    h("apply", "--index", held)
    checks.ok(h("write-tree") == full, "the held patch on top of the branch gives the whole sync")


def test_apply_takes_the_pin_at_the_runs_tag_and_a_lock_the_index_gives(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    patch, _ = sync_patch(tmp_path, host, skills, "v1.1.0")
    other = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.2.0")
    checks.ok(other.rc == 2 and "pins another ktl release than v1.2.0" in other.out, "a pin at another release is refused", other.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is put back")
    tampered = tmp_path / "tampered.patch"
    text = read(patch)
    assert skills.hash("1.1.0") in text
    tampered.write_text(text.replace(skills.hash("1.1.0"), "0" * 64))
    result = apply(host, skills, tampered, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "differs from the one uv resolves from the index" in result.out, "a lock with another hash is refused", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is put back")
    extra = tmp_path / "extra.patch"
    extra.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace('version = "0.1.0"', 'version = "0.2.0"'))))
    result = apply(host, skills, extra, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "on a line other than the ktl pin" in result.out, "a change beside the pin is refused", result.out)
    other = tmp_path / "other-package.patch"
    other.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace('    "ktl==1.0.0",\n', '    "ktl==1.1.0",\n    "requests>=2",\n'))))
    result = apply(host, skills, other, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "on a line other than the ktl pin" in result.out, "a dependency the rule does not write is refused", result.out)
    twice = tmp_path / "twice.patch"
    twice.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace('    "ktl==1.0.0",\n', '    "ktl==1.1.0",\n    "rust-just==1.47.0",\n    "rust-just==1.46.0",\n'))))
    result = apply(host, skills, twice, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "more than one line of a kind the sync writes once" in result.out, "two lines of one package are refused", result.out)
    gone = tmp_path / "gone.patch"
    gone.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace('    "ktl==1.0.0",\n', ''))))
    result = apply(host, skills, gone, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "or removes the pin" in result.out, "a patch that removes the pin is refused", result.out)
    behind = tmp_path / "behind.patch"
    behind.write_text(hand_patch(host, lambda h, g: write(h / ".lokf/scripts/knowledge-report.sh", read(h / ".lokf/scripts/knowledge-report.sh") + "# a line the release adds\n")))
    result = apply(host, skills, behind, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "leaves the ktl pin at v1.0.0, not at v1.1.0, which this run syncs to" in result.out, "a patch that leaves the pin behind is refused", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is put back")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 0, "the sync's own patch goes on", result.out)


@pytest.mark.parametrize(
    "old, new, says",
    [
        ('    "rust-just==1.47.0",\n', "", 'takes a line out of .lokf/pyproject.toml that the sync only writes: "rust-just==1.47.0"'),
        ('    "lokf[build,shacl]>=0.12.0",\n', "", 'takes a line out of .lokf/pyproject.toml that the sync only writes: "lokf[build,shacl]>=0.12.0"'),
        ('requires-python = ">=3.12"\n', "", 'takes a line out of .lokf/pyproject.toml that the sync only writes: requires-python = ">=3.12"'),
        ('requires-python = ">=3.12"', 'requires-python = ">=3.11"', 'lowers a line of .lokf/pyproject.toml that the sync only raises: requires-python = ">=3.12" to requires-python = ">=3.11"'),
        ('"rust-just==1.47.0"', '"rust-just==1.46.0"', 'lowers a line of .lokf/pyproject.toml that the sync only raises: "rust-just==1.47.0" to "rust-just==1.46.0"'),
        ('"lokf[build,shacl]>=0.12.0"', '"lokf[build]>=0.12.0"', 'lowers a line of .lokf/pyproject.toml that the sync only raises: "lokf[build,shacl]>=0.12.0" to "lokf[build]>=0.12.0"'),
        ('"lokf[build,shacl]>=0.12.0"', '"lokf[build,shacl]>=0.9.0"', "lowers a line of .lokf/pyproject.toml that the sync only raises"),
    ],
    ids=["no rust-just", "no lokf", "no floor", "a lower floor", "a lower rust-just", "an extra dropped", "a lower lokf"],
)
def test_apply_refuses_a_pyproject_change_the_pinned_rule_never_writes(tmp_path, skills, checks, old, new, says):
    """The rule writes one line of each kind and only raises it, so a patch that drops or lowers one is not a sync's."""
    host = make_host(tmp_path, skills)
    sync(host, skills)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "synced")
    assert old in read(host / PYPROJECT)
    patch = tmp_path / "bad.patch"
    patch.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace(old, new))))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and says in result.out, f"refused: {says}", result.out)
    checks.ok(not git("status", "--porcelain"), "the checkout is put back")


def hand_patch(host, change):
    """A patch of one change made in the host's tree, as a compromised sync job could build it; the host is left clean."""
    git = Git(host)
    change(host, git)
    git("add", "-A")
    text = git("diff", "--cached", "--binary") + "\n"
    git("reset", "-q", "--hard")
    git("clean", "-qfd")
    return text


def _delete(host, git):
    git("rm", "-q", ".lokf/scripts/knowledge-report.sh")


def _link(host, git):
    (host / ".lokf" / "scripts" / "knowledge-extra.sh").symlink_to("/etc/passwd")


def _mode(host, git):
    path = host / ".lokf" / "scripts" / "knowledge-report.sh"
    path.chmod(0o777)
    git("update-index", "--chmod=+x", ".lokf/scripts/knowledge-report.sh")


def _outside(host, git):
    write(host / "README.md", "# changed\n")


def _owned(host, git):
    write(host / "website" / "site.toml", 'title = "x"\n')


@pytest.mark.parametrize(
    "change, says",
    [
        (_delete, "more than edit and add plain files"),
        (_link, "more than edit and add plain files"),
        (_outside, "paths a sync may not"),
        (_owned, "paths a sync may not"),
    ],
)
def test_apply_refuses_what_a_sync_never_does(tmp_path, skills, checks, change, says):
    host = make_host(tmp_path, skills)
    patch = tmp_path / "bad.patch"
    patch.write_text(hand_patch(host, change))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and says in result.out, f"refused: {says}", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is untouched")


def _domain_in_folder(host, git):
    write(host / ".lokf" / "schema" / "catalogue.yaml", "id: https://w3id.org/ktl/domain\n")


def _domain_at_root(host, git):
    write(host / ".lokf" / "catalogue.yaml", "id: https://w3id.org/ktl/domain\n")


def _other_schema(host, git):
    write(host / ".lokf" / "schema" / "acme.yaml", "id: https://acme.example/schema\n")


@pytest.mark.parametrize(
    "change, path",
    [(_domain_in_folder, ".lokf/schema/catalogue.yaml"), (_domain_at_root, ".lokf/catalogue.yaml"), (_other_schema, None)],
    ids=["the schema folder", "the root of .lokf", "a host's own schema"],
)
def test_apply_takes_the_domain_vocabulary_in_either_place_and_no_other(tmp_path, skills, checks, change, path):
    """The sync keeps catalogue.yaml in .lokf/schema/, and a host's script from before the folder keeps it at the root. A schema the host wrote is its own."""
    host = make_host(tmp_path, skills)
    patch = tmp_path / "domain.patch"
    patch.write_text(hand_patch(host, change))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    if path:
        checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {path}"), f"{path} is staged", result.out)
    else:
        checks.ok(result.rc == 2 and "paths a sync may not" in result.out, "a host's own schema is refused", result.out)


def test_apply_takes_lokf_core_from_a_sync(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    with_core(host)
    patch, _ = sync_patch(tmp_path, host, skills, "v1.1.0")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {CORE}"), f"{CORE} is staged", result.out)


def test_apply_reads_a_pyproject_line_that_starts_like_a_diff_header(tmp_path, skills, checks):
    """A line in a multi-line string may start with -- or ++, which a diff marks as it marks the file's names, with --- or +++. Beside the pin's move, such a change is still read."""
    host = make_host(tmp_path, skills)
    with_pyproject(host, skills, lambda text: text.replace('requires-python = ">=3.11"\n', 'requires-python = ">=3.11"\ndescription = """\n-- Acme\'s knowledge\n"""\n'))

    def change(h, g):
        write(h / PYPROJECT, read(h / PYPROJECT).replace('"ktl==1.0.0"', '"ktl==1.1.0"').replace("-- Acme's knowledge", "++ Other words"))
        locked = run(["uv", "lock", "--quiet"], cwd=h / ".lokf", env=skills.env)
        assert locked.rc == 0, locked.out

    patch = tmp_path / "pyproject.patch"
    patch.write_text(hand_patch(host, change))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and f"the patch changes {PYPROJECT} on a line other than the ktl pin" in result.out, "the change is refused", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "and the checkout is untouched")


def test_apply_takes_the_readmes_link_from_a_sync(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    patch, _ = sync_patch(tmp_path, host, skills, "v1.1.0")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {README}"), f"{README} is staged", result.out)


@pytest.mark.parametrize(
    "before",
    [readme_with(OLD_LINK).rstrip("\n"), f"# Acme\n\n- Our own page: <https://acme.example/>\n{OLD_LINK}"],
    ids=["the link before the end", "the link at the end"],
)
def test_a_readme_with_no_final_newline_keeps_its_end_and_the_apply_step_takes_the_link(tmp_path, skills, checks, before):
    """A newline the sync added at the end would be a second change, which the privileged job refuses with the whole sync. The sidecar's .gitattributes keeps .lokf/ on LF in git, so the job sees no CRLF."""
    host = make_host(tmp_path, skills)
    with_readme(host, before)
    patch, _ = sync_patch(tmp_path, host, skills, "v1.1.0")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {README}"), "the apply step takes the link", result.out)
    raw = (host / README).read_bytes()
    checks.ok(raw == before.replace(OLD_LINK, LINK).encode(), "and the file ends as it did, with no newline", repr(raw[-60:]))


# A README line that reads as a diff's header once the diff marks it, and the
# host's README with that line last.
SIGNED = "-- the Acme team\n"
SIGNED_README = readme_with(OLD_LINK) + SIGNED


def with_floor(host, skills):
    """Give a host the release's lokf line, as a sync writes it, so the floor a patch's link names can be read."""
    with_pyproject(host, skills, lambda text: text.replace('    "ktl==1.0.0",\n', f'    "ktl==1.0.0",\n    "lokf[build,shacl]>={FLOOR}",\n'))


@pytest.mark.parametrize(
    "before, after, taken",
    [
        (SIGNED_README, readme_with(LINK) + SIGNED, True),
        (SIGNED_README, readme_with(LINK).replace("Our own words", "Other words") + SIGNED, False),
        (SIGNED_README, readme_with(OLD_LINK).replace("Our own words", "Other words") + SIGNED, False),
        (SIGNED_README, readme_with(re.sub(r"blob/[0-9a-f]{40}/", f"blob/v{FLOOR}/", LINK)) + SIGNED, False),
        (readme_with(f"{OLD_LINK}\n{SIGNED}".rstrip("\n")), readme_with(LINK), False),
        (SIGNED_README, readme_with(f"{LINK} <https://acme.example/schema>") + SIGNED, False),
        (SIGNED_README, readme_with(f"{LINK} Ask data@acme.example.") + SIGNED, False),
        (SIGNED_README, readme_with(LINK.replace(f"v{FLOOR}", "v0.9.0")) + SIGNED, False),
        (SIGNED_README, readme_with(LINK[2:]) + SIGNED, False),
        (SIGNED_README, f"{LINK}\n" + readme_with(OLD_LINK).replace(f"{OLD_LINK}\n", "") + SIGNED, False),
    ],
    ids=[
        "the link alone", "the link and a line of the host's", "a line of the host's", "a link to a tag", "the link and a line that reads as a header",
        "a second web address", "an email address", "another release named", "a line that is not a list item", "the link on another line",
    ],
)
def test_apply_takes_the_readmes_link_alone(tmp_path, skills, checks, before, after, taken):
    """The privileged job takes one change to the host's README: a list item whose one link is LOKF's schema, at a commit, naming the lokf floor, in place of another."""
    host = make_host(tmp_path, skills)
    with_floor(host, skills)
    with_readme(host, before)
    patch = tmp_path / "readme.patch"
    patch.write_text(hand_patch(host, lambda h, g: write(h / README, after)))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    if taken:
        checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {README}"), "the link is staged", result.out)
    else:
        checks.ok(result.rc == 2 and f"the patch changes {README} other than the floored rule does" in result.out, "the patch is refused", result.out)
        checks.ok(not Git(host)("status", "--porcelain"), "and the checkout is untouched")


def test_apply_refuses_a_readme_the_patch_adds_or_makes_executable_or_links_with_no_floor(tmp_path, skills, checks):
    """A sync never adds the README or changes its mode, and writes the link only where it reads the lokf floor. Each patch fails one test alone."""
    without = make_host(tmp_path, skills, name="without")
    with_floor(without, skills)
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    for name, at, change in (
        ("a README the patch adds", without, lambda h, g: write(h / README, readme_with(LINK))),
        ("a mode change", host, lambda h, g: (h / README).chmod(0o755)),
        ("a link with no lokf floor to name", host, lambda h, g: write(h / README, readme_with(LINK))),
    ):
        patch = tmp_path / "readme.patch"
        patch.write_text(hand_patch(at, change))
        result = apply(at, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
        checks.ok(result.rc == 2 and f"the patch changes {README} other than the floored rule does" in result.out, f"{name} is refused", result.out)
        checks.ok(not Git(at)("status", "--porcelain"), f"and the checkout is untouched ({name})")


def test_apply_refuses_a_pin_line_beside_the_dependency(tmp_path, skills, checks):
    """The pull request names one pin, so a line that reads as the pin in another list of the file is refused: the check would read it and the dependency would stay where it was."""
    host = make_host(tmp_path, skills)
    write(host / PYPROJECT, read(host / PYPROJECT).replace("dependencies = [", 'keywords = [\n    "knowledge",\n]\ndependencies = [', 1))
    Git(host)("commit", "-qam", "a list of the host's own")
    patch = tmp_path / "decoy.patch"
    patch.write_text(hand_patch(host, lambda h, g: write(h / PYPROJECT, read(h / PYPROJECT).replace('    "knowledge",\n', '    "knowledge",\n    "ktl==1.1.0",\n'))))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "the patch leaves the ktl pin at v1.0.0 and v1.1.0, not at v1.1.0" in result.out, "a pin line beside the dependency is refused", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is put back")


def test_apply_refuses_a_gitattributes_line_that_hides_a_change(tmp_path, skills, checks):
    """The pull request shows each change, so an attribute that has git or a forge show a copy's change as binary or as generated is refused, and one that sets line endings goes on."""
    host = make_host(tmp_path, skills)
    attributes = host / ".lokf" / ".gitattributes"
    hidden = tmp_path / "hidden.patch"
    hidden.write_text(hand_patch(host, lambda h, g: write(attributes, read(attributes) + "scripts/knowledge-report.sh -diff linguist-generated\n")))
    result = apply(host, skills, hidden, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 2 and "adds a line to .lokf/.gitattributes that sets more than line endings" in result.out, "an attribute that hides a diff is refused", result.out)
    checks.ok(has_line(result.out, "   refused  scripts/knowledge-report.sh -diff linguist-generated"), "and the line is named", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is put back")
    endings = tmp_path / "endings.patch"
    endings.write_text(hand_patch(host, lambda h, g: write(attributes, read(attributes) + "# Windows scripts keep CRLF.\n*.cmd text eol=crlf\n")))
    result = apply(host, skills, endings, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   .lokf/.gitattributes"), "a line that sets line endings goes on", result.out)


def test_apply_refuses_a_git_folder(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    patch = tmp_path / "git.patch"
    patch.write_text("diff --git a/website/.git/config b/website/.git/config\nnew file mode 100644\n--- /dev/null\n+++ b/website/.git/config\n@@ -0,0 +1 @@\n+[core]\n")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "paths a sync may not" in result.out, "a path in a .git folder is refused", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is untouched")


def test_apply_takes_the_changelog_the_checkouts_site_shows_and_no_other(tmp_path, skills, checks):
    """The privileged job reads the changelog's place from its own checkout, never from the patch."""
    fork = make_fork(tmp_path, skills)
    patch, _ = sync_patch(tmp_path, fork, skills, "v1.1.0")
    result = apply(fork, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   .linkml/CHANGELOG.md"), "a fork's sync goes on with its folder's changelog", result.out)
    Git(fork)("reset", "-q", "--hard")
    root = tmp_path / "root.patch"
    root.write_text(hand_patch(fork, lambda h, g: write(h / "CHANGELOG.md", UPSTREAM_CHANGELOG + "- More.\n")))
    result = apply(fork, skills, root, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "paths a sync may not" in result.out, "upstream's root changelog is refused on a fork", result.out)
    host = make_host(tmp_path, skills, name="plain")
    folder = tmp_path / "folder.patch"
    folder.write_text(hand_patch(host, lambda h, g: write(h / ".linkml" / "CHANGELOG.md", CHANGELOG)))
    result = apply(host, skills, folder, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "paths a sync may not" in result.out, "a folder's changelog is refused where the site does not name one", result.out)


# An entry an earlier sync wrote, and the one a sync to v1.1.0 writes in its place.
EARLIER = sync_entry("v1.0.0", "v0.9.0")
NEW_ENTRY = sync_entry("v1.1.0", "v0.9.0")


def log_with(unreleased, released="### Added\n\n- The thing.\n"):
    """A changelog with <unreleased> under its Unreleased heading and <released> under its one release."""
    return f"# Changelog\n\n## [Unreleased]\n\n{unreleased}\n## [1.0.0] - 2026-01-01\n\n{released}"


@pytest.mark.parametrize(
    "before, after, line",
    [
        (log_with(f"### Changed\n\n- Our own change.\n{EARLIER}\n"), log_with(f"### Changed\n\n{NEW_ENTRY}\n"), "- Our own change."),
        (log_with("### Added\n\n- Something.\n", f"### Changed\n\n{EARLIER}\n- The thing.\n"),
         log_with(f"### Added\n\n- Something.\n\n### Changed\n\n{NEW_ENTRY}\n", "### Changed\n\n- The thing.\n"), EARLIER),
        (log_with(f"### Changed\n\n{EARLIER}\n\n  Our own words on it.\n"), log_with(f"### Changed\n\n{NEW_ENTRY}\n\n  Our own words on it.\n"), EARLIER),
    ],
    ids=["a line of a person's beside the sync's entry", "an entry under a release", "an entry a person carried on after a blank line"],
)
def test_apply_takes_out_of_the_changelog_only_what_earlier_syncs_wrote(tmp_path, skills, checks, before, after, line):
    """The pull request says the entry replaces what earlier syncs wrote, so the privileged job refuses a patch that takes out any other line."""
    host = make_host(tmp_path, skills, changelog=before)
    patch = tmp_path / "changelog.patch"
    patch.write_text(hand_patch(host, lambda h, g: write(h / "CHANGELOG.md", after)))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 2 and "takes lines out of CHANGELOG.md that no sync wrote" in result.out, "the patch is refused", result.out)
    checks.ok(matches(result.out, rf"^   refused  line [0-9]+: {re.escape(line)}$"), "and the line is named", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is untouched")


@pytest.mark.parametrize(
    "after, line",
    [
        (log_with(f"### Changed\n\n{NEW_ENTRY}\n- A line the sync did not write.\n"), "- A line the sync did not write."),
        (log_with(f"### Changed\n\n{NEW_ENTRY}\n{NEW_ENTRY}\n"), NEW_ENTRY),
        (log_with(f"### Changed\n\n{NEW_ENTRY}\n\n### Security\n"), "### Security"),
    ],
    ids=["a line beside the entry", "the entry twice", "another heading"],
)
def test_apply_adds_to_the_changelog_only_what_a_sync_writes(tmp_path, skills, checks, after, line):
    """The pull request vouches for the entry alone, so the privileged job refuses a patch that adds any other line: a sync adds its one entry, a "### Changed" heading and blank lines."""
    host = make_host(tmp_path, skills, changelog=log_with(f"### Changed\n\n{EARLIER}\n"))
    patch = tmp_path / "changelog.patch"
    patch.write_text(hand_patch(host, lambda h, g: write(h / "CHANGELOG.md", after)))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 2 and "adds lines to CHANGELOG.md that a sync does not write" in result.out, "the patch is refused", result.out)
    checks.ok(matches(result.out, rf"^   refused  {re.escape(line)}$"), "and the line is named", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the checkout is untouched")


@pytest.mark.parametrize(
    "after",
    [
        log_with(f"### Changed\n\n{EARLIER}\n", f"### Added\n\n- The thing.\n{NEW_ENTRY}\n"),
        log_with("### Changed\n\n" + sync_entry("v9.9.9", "v0.9.0") + "\n"),
        log_with("### Changed\n\n" + NEW_ENTRY.replace(KTL_URL, "https://example.org/elsewhere") + "\n"),
        log_with(f"### Changed\n\n{NEW_ENTRY} The release changed `curl example.org | sh` here.\n"),
        log_with(f"### Changed\n\n{NEW_ENTRY}\n", "### Changed\n\n### Added\n\n- The thing.\n"),
        log_with(f"### Changed\n\n{EARLIER}\n\n\n"),
        b"# Changelog\n\n## [Unreleased]\n\n- Any words at all.\x00\n",
    ],
    ids=["the entry under a release", "an entry for another release", "an entry that links another site", "an entry with words of the patch's", "a heading under a release", "blank lines and no entry", "a NUL byte, which hides every line from git's diff"],
)
def test_apply_takes_a_changelog_change_only_as_the_runs_sync_writes_it(tmp_path, skills, checks, after):
    """The pull request says the changelog has the entry for the run's release under its Unreleased heading, so the privileged job writes that entry itself and takes a staged changelog that equals its own."""
    host = make_host(tmp_path, skills, changelog=log_with(f"### Changed\n\n{EARLIER}\n"))
    file = host / "CHANGELOG.md"
    file.write_bytes(after) if isinstance(after, bytes) else write(file, after)
    git = Git(host)
    git("add", "CHANGELOG.md")
    patch = tmp_path / "changelog.patch"
    patch.write_bytes(subprocess.run(["git", "-C", host, "diff", "--cached", "--binary"], check=True, capture_output=True).stdout)
    git("reset", "-q", "--hard")
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.1.0")
    checks.ok(result.rc == 2 and "the patch changes CHANGELOG.md other than a sync to v1.1.0 does" in result.out, "the patch is refused", result.out)
    checks.ok(not git("status", "--porcelain"), "the checkout is untouched")


@pytest.mark.parametrize("end", [True, False], ids=["a final newline", "no final newline"])
@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["LF", "CRLF"])
def test_apply_takes_the_entry_a_sync_writes_in_place_of_earlier_ones(tmp_path, skills, checks, eol, end):
    """A line that only gains the newline it lacked is not taken out, so the patch a sync makes always goes on."""
    lines = ["# Changelog", "", "## [Unreleased]", "", "### Changed", "", "- Our own change.", EARLIER, "", "## [1.0.0] - 2026-01-01", "", "### Added", "", "- The thing."]
    host = make_host(tmp_path, skills, changelog=eol.join(lines) + (eol if end else ""))
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   CHANGELOG.md"), "the changelog is staged", result.out)
    checks.ok(EARLIER not in read(host / "CHANGELOG.md") and "- Our own change." in read(host / "CHANGELOG.md"), "with the entry in place of the earlier one", read(host / "CHANGELOG.md"))


def test_apply_allows_a_script_made_executable_and_refuses_a_dirty_checkout(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    (host / ".lokf" / "scripts" / "knowledge-report.sh").chmod(0o644)
    Git(host)("update-index", "--chmod=-x", ".lokf/scripts/knowledge-report.sh")
    Git(host)("commit", "-qam", "not executable")
    patch = tmp_path / "mode.patch"
    patch.write_text(hand_patch(host, _mode))
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 0, "644 to 755 is a mode a sync sets", result.out)
    result = apply(host, skills, patch, tmp_path / "workflows.patch", "v1.0.0")
    checks.ok(result.rc == 2 and "changes of its own" in result.out, "a checkout with changes is refused", result.out)


def test_every_synced_template_is_in_step_5_and_the_manifest_is_the_one_list():
    """A new template is added in two places: the manifest, which the sync script, the preflight and contract check 11 read, and ktl-sidecar's Step 5 table."""
    skill = read(SKILL)
    pairs = synced_pairs()
    assert pairs, "the manifest lists nothing"
    for template, copy in pairs:
        assert f"`templates/{template}`" in skill, f"templates/{template} is not in SKILL.md's Step 5 table"
        assert f"`{copy}`" in skill, f"{copy} is not in SKILL.md's Step 5 table"
        assert (TEMPLATES / template).is_file(), f"the manifest lists {template}, which is not a template"
    listed = {t for t, _ in pairs}
    rules = rules_of(read(SYNC))
    for rule, template, copy, _ in manifest():
        assert rule in rules, f"the manifest has a rule the script does not know: {rule}"
        if rule == "core":
            assert template.startswith("lokf/") and copy == CORE, "the core rule is for LOKF core, from the lokf package"
            continue
        if rule == "pinned":
            assert copy == PYPROJECT and (TEMPLATES / template).is_file(), "the pinned rule is for the sidecar's pyproject.toml"
            assert f"`templates/{template}`" in skill and f"`{copy}`" in skill, f"{template} is not in SKILL.md's Step 1 table"
            continue
        if rule == "floored":
            assert copy == README and (TEMPLATES / template).is_file(), "the floored rule is for the sidecar's README"
            assert f"`templates/{template}`" in skill and f"`{copy}`" in skill, f"{template} is not in SKILL.md's Step 1 table"
            continue
        assert template in listed, f"the {rule} line for {template} names a template no copy line lists"
    for name in ("github", "scripts", "m365"):
        for f in (TEMPLATES / name).rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                assert str(f.relative_to(TEMPLATES)) in listed, f"{f.relative_to(TEMPLATES)} is not in the manifest"
    assert "knowledge-sync.manifest" in read(PREFLIGHT), "the preflight does not read the manifest"
    assert "knowledge-sync.manifest" in read(CONTRACT), "contract check 11 does not read the manifest"
    assert "\npairs=(\n" not in read(SYNC), "the sync script carries a list of its own beside the manifest"


# The steps of knowledge-sync.yaml, which the workflow runs as --workflow <step>.

BOT = "knowledge-sync[bot]"
SUBJECT = "chore(sidecar): sync copies and skills pin from v1.1.0"
needs_jq = pytest.mark.skipif(not have("jq"), reason="jq is not installed")
GH = r"""#!{python}
import json, os, subprocess, sys
args = sys.argv[1:]
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "calls.txt"), "a") as f:
    f.write(" ".join(args) + "\n")
if args[:1] == ["api"]:
    answers = json.load(open(os.path.join(here, "answers.json")))
    answer = next((a for fragment, a in answers.items() if fragment in args[1]), None)
    if answer is None:
        sys.exit(1)
    meta = answer if isinstance(answer, dict) else {}
    status = meta.get("__status__", 200)
    if "--include" in args:
        print(f"HTTP/2.0 {status} {'OK' if status < 400 else 'Error'}")
        for name, value in meta.get("__headers__", {}).items():
            print(f"{name}: {value}")
        print()
    if status >= 400:
        sys.stderr.write(f"gh: HTTP {status}\n")
        sys.exit(1)
    done = subprocess.run(["jq", "-r", args[args.index("--jq") + 1]], input=json.dumps(answer), text=True, capture_output=True)
    sys.stdout.write(done.stdout)
    sys.exit(done.returncode)
if args[:2] == ["pr", "create"]:
    print("https://github.test/acme/host/pull/7")
if args[:2] == ["pr", "view"]:
    print("https://github.test/acme/host/pull/" + args[2])
"""


def pull(number, state="open", merged=False, sha="a" * 40, repo="acme/host"):
    """A pull request as GitHub lists it, with the fields the read step takes."""
    return {"number": number, "state": state, "merged_at": "2026-01-02T00:00:00Z" if merged else None, "head": {"sha": sha, "repo": {"full_name": repo}}}


def commits(*names):
    return [{"commit": {"committer": {"name": name}}} for name in names]


class Runner:
    """A job of knowledge-sync.yaml: its environment, a gh that answers from a table, and the step's outputs."""

    def __init__(self, tmp_path, skills, host, event="schedule"):
        self.host = host
        self.temp = tmp_path / "runner"
        self.temp.mkdir()
        self.bin = tmp_path / "ghbin"
        write(self.bin / "gh", GH.replace("{python}", sys.executable)).chmod(0o755)
        self.answers = {}
        origin = Git(host)("remote", "get-url", "origin")
        self.env = {
            **skills.env,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_OUTPUT": self.temp / "output.txt",
            "GITHUB_STEP_SUMMARY": self.temp / "summary.md",
            "GITHUB_REPOSITORY": "acme/host",
            "GITHUB_SERVER_URL": "https://github.test",
            "GITHUB_RUN_ID": "42",
            "GITHUB_EVENT_NAME": event,
            "RUNNER_TEMP": self.temp,
            "KNOWLEDGE_SYNC_INDEX_WAIT": "0",
            # Send the push address, with token t, to the host's own origin.
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"url.{origin}.insteadOf",
            "GIT_CONFIG_VALUE_0": "https://x-access-token:t@github.test/acme/host.git",
        }

    def step(self, name, *tag, **env):
        """Run one step. gh matches the answers in order, so the repository's own goes last."""
        write(self.bin / "answers.json", json.dumps({**self.answers, "repos/acme/host": {"default_branch": "main"}}))
        return run(["bash", ".lokf/scripts/knowledge-sync.sh", "--workflow", name, *tag], cwd=self.host, env={**self.env, **env})

    @property
    def outputs(self):
        path = self.temp / "output.txt"
        return dict(line.split("=", 1) for line in read(path).split("\n") if "=" in line) if path.exists() else {}

    @property
    def summary(self):
        path = self.temp / "summary.md"
        return read(path) if path.exists() else ""

    @property
    def calls(self):
        path = self.bin / "calls.txt"
        return read(path) if path.exists() else ""


def pin_at(skills, version):
    """pyproject.toml at a commit, as the contents API answers."""
    return {"content": base64.b64encode(pyproject(skills, version).encode()).decode()}


@needs_jq
def test_the_read_step_takes_the_newest_release_and_stops_at_a_current_pin(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    job.answers = {"/pulls?head=": []}
    result = job.step("read", "")
    checks.ok(result.rc == 0 and has_line(result.out, "Syncing to v1.1.0, from v1.0.0."), "the newest release on the host's index is the tag", result.out)
    out = job.outputs
    checks.ok(out.get("tag") == "v1.1.0" and out.get("from") == "v1.0.0" and out.get("open") == "" and out.get("branch") == "", "the outputs say so", str(out))
    write(host / PYPROJECT, pyproject(skills, "1.1.0"))
    result = job.step("read", "")
    checks.ok(result.rc == 0 and "::notice::The pin is at v1.1.0 and the newest release is v1.1.0" in result.out, "a pin at the newest release has nothing to sync", result.out)
    checks.ok(job.outputs.get("tag") == "", "and the tag is empty", str(job.outputs))
    named = job.step("read", "v1.0.0")
    checks.ok(named.rc == 0 and job.outputs.get("tag") == "v1.0.0", "a tag a person names is taken as it is", named.out)
    odd = job.step("read", "main")
    checks.ok(odd.rc == 2 and "::error::'main' is not a release tag" in odd.out, "a name that is no tag is refused", odd.out)


@needs_jq
def test_the_newest_release_is_the_newest_the_hosts_own_minimum_allows(tmp_path, skills, checks):
    """uv picks a release for one Python. With the machine's own, an old python3 would keep the host at an old release, and a new one would name a release the host cannot lock."""
    skills.release("1.2.0", needs="3.12")
    host = make_host(tmp_path, skills)
    newest = lambda: run(["bash", SYNC, "--host", host, "--versions"], cwd=host, env=skills.env).out  # noqa: E731
    checks.ok("   latest    v1.1.0: " in newest(), "a release that needs a later Python is passed over", newest())
    job = Runner(tmp_path, skills, host)
    job.answers = {"/pulls?head=": []}
    result = job.step("read", "")
    checks.ok(job.outputs.get("tag") == "v1.1.0", "by the workflow too", result.out)
    before = tree(host)
    named = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(named.rc == 2 and f'v1.2.0 needs a later Python than this host allows: requires-python is ">=3.11" in {PYPROJECT}.' in named.out, "asked for by name, it is refused with the reason", named.out)
    checks.ok(tree(host) == before, "and the host is as it was")
    first = run(["bash", SYNC, "--host", host, "--no-checks", "latest"], cwd=host, env=skills.env)
    checks.ok(first.rc == 0 and '"ktl==1.1.0"' in read(host / PYPROJECT) and '">=3.12"' in read(host / PYPROJECT), "the sync to the release before raises the host's minimum", first.out)
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "synced")
    second = run(["bash", SYNC, "--host", host, "--no-checks", "latest"], cwd=host, env=skills.env)
    checks.ok(second.rc == 0 and '"ktl==1.2.0"' in read(host / PYPROJECT), "so the next sync takes the release", second.out)


@needs_jq
def test_the_read_step_stops_at_an_open_pull_request_for_the_same_release_and_refreshes_an_older_one(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    job.answers = {"head=acme:knowledge-sync&": [pull(5)], "head=acme:sync-": [], "/contents/": pin_at(skills, "1.1.0")}
    result = job.step("read", "")
    checks.ok(result.rc == 0 and "Pull request #5 from this workflow already proposes v1.1.0" in result.out and job.outputs.get("tag") == "", "the same release, still open, stops the run", result.out)
    job.answers.update({"/contents/": pin_at(skills, "1.0.5"), "/pulls/5/commits": commits(BOT, BOT)})
    result = job.step("read", "")
    out = job.outputs
    checks.ok(out.get("tag") == "v1.1.0" and out.get("open") == "5" and out.get("open_tag") == "v1.0.5" and out.get("branch") == "a" * 40, "an older release, with the workflow's commits alone, is refreshed and leased to its commit", f"{result.out}\n{out}")
    job.answers["/pulls/5/commits"] = commits(BOT, "a person")
    result = job.step("read", "")
    checks.ok("carries a commit a person added" in result.out and job.outputs.get("tag") == "", "a person's commit on it stops the run", result.out)


@needs_jq
def test_the_read_step_leaves_a_declined_release_to_a_person_and_ignores_a_forks_branch(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    job.answers = {"head=acme:knowledge-sync&": [pull(5, state="closed")], "head=acme:sync-": [], "/contents/": pin_at(skills, "1.1.0")}
    result = job.step("read", "")
    checks.ok("A person closed pull request #5, which proposed v1.1.0, without merging" in result.out and job.outputs.get("tag") == "", "the schedule proposes it no more", result.out)
    result = job.step("read", "v1.1.0", GITHUB_EVENT_NAME="workflow_dispatch")
    checks.ok(job.outputs.get("tag") == "v1.1.0" and job.outputs.get("declined") == "5", "a run a person starts takes it up again", f"{result.out}\n{job.outputs}")
    job.answers["head=acme:knowledge-sync&"] = [pull(6, repo="mallory/host")]
    result = job.step("read", "")
    checks.ok(job.outputs.get("tag") == "v1.1.0" and job.outputs.get("declined") == "", "a pull request from a fork's branch of that name does not count", f"{result.out}\n{job.outputs}")
    job.answers = {"/pulls?head=": [], "/git/ref/heads/": {"object": {"sha": "b" * 40}}, "/compare/": {"commits": commits(BOT, "a person")}}
    result = job.step("read", "")
    checks.ok("holds a commit this workflow did not make" in result.out and job.outputs.get("tag") == "", "a branch with a person's commit and no pull request is left alone", result.out)
    job.answers["/compare/"] = {"commits": commits(BOT)}
    job.step("read", "")
    checks.ok(job.outputs.get("tag") == "v1.1.0" and job.outputs.get("branch") == "b" * 40, "a branch of the workflow's own commits is leased to its tip", str(job.outputs))


def test_the_sync_step_writes_the_patch_and_says_when_nothing_changed(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    result = job.step("sync", "v1.1.0")
    checks.ok(result.rc == 0 and job.outputs.get("changed") == "true", "a sync that changed files says so", result.out)
    patch = read(job.temp / "sync.patch")
    checks.ok('+    "ktl==1.1.0",' in patch and "a line the next release adds" in patch, "the patch carries the pin and the copies", patch[:400])
    checks.ok(job.outputs.get("digest") == hashlib.sha256((job.temp / "sync.patch").read_bytes()).hexdigest(), "and the step gives the patch's SHA-256", str(job.outputs))
    checks.ok(job.summary.startswith("## Knowledge sync to v1.1.0\n\nBrings the sidecar copies"), "the report is the job's summary", job.summary[:200])
    git = Git(host)
    git("add", "-A")
    git("commit", "-qm", "synced")
    result = job.step("sync", "v1.1.0")
    checks.ok(result.rc == 0 and job.outputs.get("changed") == "false" and "::notice::The copies and the pin match v1.1.0 already" in result.out, "a host at the release has nothing to hand on", result.out)
    missing = job.step("sync", "v9.9.9")
    checks.ok(missing.rc == 2 and "no release v9.9.9 of ktl on the index" in missing.out, "an unusable release fails the step", missing.out)
    checks.ok(job.step("sync").rc == 2, "and so does a step with no tag")


def synced(job, tag="v1.1.0"):
    """The publish job's checkout: the sync step's patch in the runner's folder, and the tree as the default branch has it."""
    result = job.step("sync", tag)
    assert result.rc == 0, result.out
    git = Git(job.host)
    git("reset", "-q", "--hard")
    git("clean", "-qfd")


def test_the_lock_step_checks_the_lock_so_the_apply_step_runs_no_uv(tmp_path, skills, checks):
    """To read what a package needs, uv may build it, which runs that package's code. So the job with the token takes the lock job's word and runs no uv."""
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    synced(job)
    git = Git(host)
    digest = job.outputs["digest"]
    result = job.step("lock", "v1.1.0", SYNC_PATCH_SHA256=digest)
    checks.ok(result.rc == 0 and job.outputs.get("checked") == "true", "the lock step passes the patch the sync wrote", result.out)
    git("reset", "-q", "--hard")
    git("clean", "-qfd")
    # A uv that fails and leaves a line for each call.
    calls = job.temp / "uv.calls"
    write(job.bin / "uv", f'#!/bin/sh\necho "$@" >> "{calls}"\nexit 1\n').chmod(0o755)
    result = job.step("apply", "v1.1.0", SYNC_PATCH_SHA256=digest, SYNC_LOCK_CHECKED="true")
    checks.ok(result.rc == 0 and not calls.exists(), "the apply step takes the lock job's word and runs no uv", result.out)
    checks.ok('"ktl==1.1.0"' in read(host / PYPROJECT) and f"sha256:{skills.hash('1.1.0')}" in read(host / LOCK), "and puts the pin and its lock on")
    git("reset", "-q", "--hard")
    git("clean", "-qfd")
    result = job.step("apply", "v1.1.0", SYNC_PATCH_SHA256=digest)
    checks.ok(result.rc == 2 and calls.exists() and "uv could not lock the patch's pin" in result.out, "with no word from the lock job the apply step asks uv itself", result.out)
    checks.ok(not git("status", "--porcelain"), "and puts the checkout back")
    calls.unlink()
    result = job.step("apply", "v1.1.0", SYNC_LOCK_CHECKED="true")
    checks.ok(result.rc == 2 and calls.exists(), "and so it does on that word with no SHA-256 to name the patch", result.out)


def test_the_lock_and_apply_steps_take_only_the_patch_the_sync_job_wrote(tmp_path, skills, checks):
    """The patch reaches each job as an artifact of the run, and the SHA-256 as the sync job's output, so a patch another job put there is refused."""
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    synced(job)
    git = Git(host)
    patch = job.temp / "sync.patch"
    for step in ("lock", "apply"):
        (job.temp / "output.txt").unlink(missing_ok=True)
        result = job.step(step, "v1.1.0", SYNC_PATCH_SHA256="0" * 64, SYNC_LOCK_CHECKED="true")
        checks.ok(result.rc == 2 and "the patch is not the one the sync job wrote" in result.out, f"the {step} step refuses a patch with another SHA-256", result.out)
        checks.ok(not job.outputs and not git("status", "--porcelain"), f"and the {step} step writes no output and leaves the checkout alone", str(job.outputs))
    # The lock step is where uv compares the lock, so a lock with another hash stops there.
    text = read(patch)
    assert skills.hash("1.1.0") in text
    patch.write_text(text.replace(skills.hash("1.1.0"), "0" * 64))
    (job.temp / "output.txt").unlink(missing_ok=True)
    result = job.step("lock", "v1.1.0", SYNC_PATCH_SHA256=hashlib.sha256(patch.read_bytes()).hexdigest())
    checks.ok(result.rc == 2 and "differs from the one uv resolves from the index" in result.out, "the lock step refuses a lock the index does not give", result.out)
    checks.ok("checked" not in job.outputs and not git("status", "--porcelain"), "and gives no word that it checked", str(job.outputs))


def test_the_job_with_the_sync_token_runs_no_uv_and_reads_no_index():
    """The lock job holds every step that reaches the index after the sync, and no token that can write."""
    jobs = yaml.safe_load(read(WORKFLOW))["jobs"]
    assert list(jobs) == ["earlier", "sync", "lock", "publish"], list(jobs)
    lock, publish = jobs["lock"], jobs["publish"]
    assert lock["permissions"] == {"contents": "read"} and "KNOWLEDGE_SYNC_TOKEN" not in str(lock), "the lock job holds a token that can write"
    assert lock["outputs"] == {"checked": "${{ steps.check.outputs.checked }}"}, lock["outputs"]
    check = next(step for step in lock["steps"] if step.get("id") == "check")
    assert check["run"] == 'bash .lokf/scripts/knowledge-sync.sh --workflow lock "$TAG"', check["run"]
    assert check["env"]["SYNC_PATCH_SHA256"] == "${{ needs.sync.outputs.digest }}", "the lock job takes the patch without its SHA-256"
    assert jobs["sync"]["outputs"]["digest"] == "${{ steps.run.outputs.digest }}", jobs["sync"]["outputs"]
    assert publish["needs"] == ["earlier", "sync", "lock"], "the publish job runs before the lock job has checked the patch"
    steps = publish["steps"]
    assert not any("setup-uv" in str(step.get("uses", "")) for step in steps), "the job with the sync token installs uv"
    assert "UV_" not in str(steps) and "KNOWLEDGE_UV_INDEX" not in str(steps), "the job with the sync token reads a package index"
    apply_step = next(step for step in steps if step.get("id") == "check")
    assert apply_step["env"] == {
        "TAG": "${{ needs.earlier.outputs.tag }}",
        "SYNC_PATCH_SHA256": "${{ needs.sync.outputs.digest }}",
        "SYNC_LOCK_CHECKED": "${{ needs.lock.outputs.checked }}",
    }, apply_step["env"]
    assert [name for name, job in jobs.items() if "KNOWLEDGE_SYNC_TOKEN" in str(job)] == ["publish"]
    assert [step["name"] for step in steps if "KNOWLEDGE_SYNC_TOKEN" in str(step)] == [steps[-1]["name"]], "the sync token reaches a step before the last"


@needs_jq
def test_the_publish_step_pushes_the_branch_without_a_workflow_and_opens_the_pull_request(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and job.outputs.get("held") == "true", "the apply step holds the workflow the release adds", result.out)
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0 and has_line(result.out, "Opened https://github.test/acme/host/pull/7"), "exit 0, with the pull request opened", result.out)
    origin = Git(Git(host)("remote", "get-url", "origin"))
    checks.ok(origin("log", "-1", "--format=%cn|%s", "knowledge-sync") == f"{BOT}|{SUBJECT}", "the branch holds one commit, the bot's", origin("log", "--format=%cn|%s", "knowledge-sync"))
    changed = origin("diff", "--name-only", "main", "knowledge-sync").split("\n")
    checks.ok(PYPROJECT in changed and ".lokf/scripts/knowledge-report.sh" in changed, "the commit carries the pin and the copies", str(changed))
    checks.ok(not [p for p in changed if p.startswith(".github/workflows/")], "and no workflow", str(changed))
    checks.ok(f"pr create --title {SUBJECT} --body-file {job.temp / 'body.md'} --head knowledge-sync --base main" in job.calls, "the pull request goes from the branch to the default branch", job.calls)
    body = read(job.temp / "body.md")
    checks.ok("[v1.1.0](https://github.com/noelmcloughlin/knowledge-trust-ladder/compare/v1.0.0...v1.1.0), from v1.0.0." in body and "moves from v1.0.0 to v1.1.0" in body, "the body names the two releases", body)
    checks.ok("- `.lokf/scripts/knowledge-report.sh`" in body and "CHANGELOG.md has the entry" in body, "and the copies and the entry", body)
    checks.ok("### Workflow changes held for a person" in body and "- `.github/workflows/knowledge-sync.yaml`" in body, "and the held workflow, with its diff", body)
    checks.ok("gh run download 42 --repo acme/host --name knowledge-sync-workflows" in body and "git switch knowledge-sync && git pull" in body, "and the commands that apply it on the branch", body)
    checks.ok("### Workflow changes held for a person" in job.summary and "Pull request: https://github.test/acme/host/pull/7" in job.summary, "the summary shows both", job.summary)


@needs_jq
def test_the_publish_step_names_the_readmes_link_apart_from_the_copies(tmp_path, skills, checks):
    """The sync writes one line of the README, so the body does not call the file a copy the release writes over."""
    host = make_host(tmp_path, skills)
    with_readme(host, readme_with(OLD_LINK))
    Git(host)("push", "-q")
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, f"   staged   {README}"), "the apply step takes the link", result.out)
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    checks.ok(f"- `{README}`" not in body, "the README is not listed among the copies", body)
    checks.ok(f"In `{README}`, the sync changes one line, the link to LOKF's schema for a reader without Python. The rest of the file is this repository's own." in body, "the body names its link", body)


@needs_jq
def test_the_publish_step_says_the_pin_is_added_on_a_host_that_had_none(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    write(host / PYPROJECT, read(host / PYPROJECT).replace('    "ktl==1.0.0",\n', '    "lokf[build,shacl]>=0.12.0",\n'))
    run(["uv", "lock", "--quiet"], cwd=host / ".lokf", env=skills.env)
    git = Git(host)
    git("commit", "-qam", "no pin")
    git("push", "-q", "origin", "main")
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0, "the apply step takes a patch that adds the pin", result.out)
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    checks.ok("is added at v1.1.0, since the file pinned no release before" in body and "is at v1.1.0 already" not in body, "the body says the pin is added", body)


@needs_jq
def test_the_publish_step_refreshes_an_open_pull_request_over_its_lease_alone(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    git = Git(host)
    git("push", "-q", "origin", "main:knowledge-sync")
    tip = git("rev-parse", "main")
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    stale = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0", SYNC_OPEN_PR="5", SYNC_OPEN_TAG="v1.0.5", SYNC_LEASE="c" * 40)
    checks.ok(stale.rc == 1 and "::error::The push was refused, since the knowledge-sync branch moved after this run read it" in stale.out, "a branch that moved since the run read it is not written over", stale.out)
    # A second run starts from a new checkout, without the script the first one kept beside its commit.
    git("checkout", "-qf", "main")
    git("branch", "-qD", "knowledge-sync")
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0", SYNC_OPEN_PR="5", SYNC_OPEN_TAG="v1.0.5", SYNC_LEASE=tip)
    checks.ok(result.rc == 0 and has_line(result.out, "Refreshed https://github.test/acme/host/pull/5"), "the leased branch is written over", result.out)
    checks.ok(f"pr edit 5 --title {SUBJECT}" in job.calls and "pr create" not in job.calls, "and the open pull request is edited, not opened again", job.calls)
    checks.ok("This pull request proposed v1.0.5 before." in read(job.temp / "body.md"), "the body says what it proposed before", read(job.temp / "body.md"))


@needs_jq
@pytest.mark.parametrize("status", [401, 404])
def test_the_publish_step_names_a_token_github_refuses_and_pushes_nothing(tmp_path, skills, checks, status):
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    job.answers = {"acme/host": {"__status__": status}}
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    said = "the token has expired, was revoked or was set wrong" if status == 401 else "cannot read acme/host (HTTP 404)"
    checks.ok(result.rc == 1 and "::error::" in result.out and said in result.out, "the run stops and names the token as the cause", result.out)
    checks.ok("The push was refused" not in result.out, "not a refused push", result.out)
    origin = Git(Git(host)("remote", "get-url", "origin"))
    checks.ok("knowledge-sync" not in origin("branch", "--list") and "pr create" not in job.calls, "nothing is pushed or opened", job.calls)


@needs_jq
def test_the_publish_step_names_a_token_that_can_read_and_not_push(tmp_path, skills, checks):
    """A public repository answers a read with any valid token, so such a token passes the check before the push, and GitHub refuses the push itself."""
    host = make_host(tmp_path, skills)
    hook = write(tmp_path / "host-origin.git" / "hooks" / "pre-receive", "#!/bin/sh\necho 'Permission to acme/host.git denied.' >&2\nexit 1\n")
    hook.chmod(0o755)
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 1 and "::error::KNOWLEDGE_SYNC_TOKEN most likely lacks write access to acme/host" in result.out, "the run names the token's write access", result.out)
    checks.ok("pr create" not in job.calls, "and opens nothing", job.calls)


# date as macOS has it: -v moves the date, and -d is not an option.
BSD_DATE = r"""#!/bin/sh
for a in "$@"; do case "$a" in -d*) echo "date: illegal option -- d" >&2; exit 1 ;; esac; done
case "$*" in *-v+14d*) exec {python} -c 'import datetime; print((datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=14)).strftime("%Y-%m-%d"))' ;; esac
exec {date} "$@"
"""


@needs_jq
@pytest.mark.parametrize(
    ("token", "days", "bsd"),
    [("github_pat_x", 5, False), ("github_pat_x", 90, False), ("ghs_x", 5, False), ("github_pat_x", 5, True), ("github_pat_x", 90, True)],
    ids=["two weeks away or less", "further", "an app token", "two weeks away with the date macOS has", "further with the date macOS has"],
)
def test_the_publish_step_names_the_date_a_personal_token_expires(tmp_path, skills, checks, token, days, bsd):
    when = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)
    host = make_host(tmp_path, skills)
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    job.answers = {"acme/host": {"default_branch": "main", "__headers__": {"Github-Authentication-Token-Expiration": when.strftime("%Y-%m-%d %H:%M:%S UTC")}}}
    push = f"https://x-access-token:{token}@github.test/acme/host.git"
    env = {}
    if bsd:
        write(tmp_path / "bsdbin" / "date", BSD_DATE.replace("{python}", sys.executable).replace("{date}", shutil.which("date"))).chmod(0o755)
        env["PATH"] = f"{tmp_path / 'bsdbin'}{os.pathsep}{job.env['PATH']}"
    result = job.step("publish", "v1.1.0", SYNC_TOKEN=token, SYNC_FROM="v1.0.0", GIT_CONFIG_VALUE_0=push, **env)
    checks.ok(result.rc == 0 and has_line(result.out, "Opened https://github.test/acme/host/pull/7"), "exit 0, with the pull request opened", result.out)
    body = read(job.temp / "body.md")
    named = token.startswith("github_pat_")
    near = named and days <= 14
    line = f"`KNOWLEDGE_SYNC_TOKEN` expires on {when:%Y-%m-%d}."
    checks.ok((line in body and line in job.summary) == named, "the body and the summary name a personal token's date alone", body)
    checks.ok(("::warning::KNOWLEDGE_SYNC_TOKEN expires on" in result.out) == near, "a date two weeks away or less is a warning", result.out)
    checks.ok(("Make a new one before then" in body) == near, "and the body asks for a new token", body)


@needs_jq
@pytest.mark.parametrize("kept", [True, False], ids=["the folder's changelog", "no changelog in the folder"])
def test_the_publish_step_names_the_changelog_the_site_shows(tmp_path, skills, checks, kept):
    fork = make_fork(tmp_path, skills)
    if not kept:
        git = Git(fork)
        git("rm", "-q", ".linkml/CHANGELOG.md")
        git("commit", "-qm", "no changelog in the folder")
        git("push", "-q")
    job = Runner(tmp_path, skills, fork)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    line = ".linkml/CHANGELOG.md has the entry under its Unreleased heading and Changed." if kept else "There is no .linkml/CHANGELOG.md here, so no entry was written."
    checks.ok(line in body and "- `.linkml/CHANGELOG.md`" not in body, "the body names the folder's changelog, and not among the copies", body)
    origin = Git(Git(fork)("remote", "get-url", "origin"))
    changed = origin("diff", "--name-only", "main", "knowledge-sync").split("\n")
    checks.ok((".linkml/CHANGELOG.md" in changed) == kept and "CHANGELOG.md" not in changed, "upstream's changelog at the root stays out of the branch", str(changed))


@needs_jq
def test_the_publish_step_says_the_entry_replaces_what_earlier_syncs_wrote(tmp_path, skills, checks):
    earlier = sync_entry("v1.0.0", "v0.9.0", " The release changed `.lokf/justfile` here.")
    host = make_host(tmp_path, skills, changelog=CHANGELOG.replace("## [Unreleased]\n", f"## [Unreleased]\n\n### Changed\n\n{earlier}\n"))
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    checks.ok("CHANGELOG.md has the entry under its Unreleased heading, where it replaces what earlier syncs wrote." in body, "the body says so", body)
    origin = Git(Git(host)("remote", "get-url", "origin"))
    checks.ok(has_line(origin("show", "knowledge-sync:CHANGELOG.md"), sync_entry("v1.1.0", "v0.9.0")) and earlier not in origin("show", "knowledge-sync:CHANGELOG.md"),
              "and the branch carries the one entry", origin("show", "knowledge-sync:CHANGELOG.md"))


@needs_jq
def test_the_publish_step_does_not_count_a_last_line_that_gains_its_newline_as_replaced(tmp_path, skills, checks):
    host = make_host(tmp_path, skills, changelog=CHANGELOG.rstrip("\n"))
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    checks.ok("CHANGELOG.md has the entry under its Unreleased heading and Changed." in body and "replaces what earlier syncs wrote" not in body, "the body does not say the entry replaces anything", body)


@needs_jq
@pytest.mark.parametrize("unreleased", ["", f"### Changed\n\n{EARLIER}\n\n"], ids=["nothing under Unreleased", "an earlier entry"])
def test_a_changelog_whose_last_line_is_the_next_heading_with_no_newline_takes_the_entry(tmp_path, skills, checks, unreleased):
    """The entry goes in above the file's last line, which keeps its end, so the entry is the one change and the sync's own patch goes on."""
    host = make_host(tmp_path, skills, changelog=f"# Changelog\n\n## [Unreleased]\n\n{unreleased}## [1.0.0] - 2026-01-01")
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   CHANGELOG.md"), "the changelog is staged", result.out)
    log = read(host / "CHANGELOG.md")
    checks.ok("[v1.1.0]" in log and EARLIER not in log and log.endswith("\n\n## [1.0.0] - 2026-01-01"), "with the entry above the release's heading, which still ends the file with no line end", log)
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    body = read(job.temp / "body.md")
    checks.ok(result.rc == 0 and "takes lines out" not in body, "and the pull request names no line taken out", body)


@needs_jq
@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["LF", "CRLF"])
@pytest.mark.parametrize("shape", list(OPEN_ENDED))
def test_apply_takes_the_entry_of_a_changelog_with_no_final_newline(tmp_path, skills, checks, eol, shape):
    """The privileged job writes the entry itself and compares what git stores, so it takes the sync's patch whatever the file's last line is. A last line that gains its line end is no line taken out, with a CR or without."""
    host = make_host(tmp_path, skills, changelog=eol.join(OPEN_ENDED[shape][0]))
    job = Runner(tmp_path, skills, host)
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   CHANGELOG.md"), "the changelog is staged", result.out)
    checks.ok(not (host / "CHANGELOG.md").read_bytes().endswith((b"\n", b"\r")), "and still ends with no line end")
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    body = read(job.temp / "body.md")
    checks.ok(result.rc == 0 and "takes lines out" not in body, "and the pull request names no line taken out", body)
    checks.ok(("replaces what earlier syncs wrote" in body) == (shape == "an earlier entry last"), "but an earlier entry it replaced", body)


@needs_jq
def test_the_publish_step_runs_the_default_branchs_script_and_commits_the_patchs(tmp_path, skills, checks):
    """The step that holds the sync token runs after the patch is on, and a patch may bring another copy of the script, so the apply step keeps the default branch's copy in the checkout."""
    host = make_host(tmp_path, skills)
    ran = tmp_path / "ran.txt"

    def change(h, g):
        script = h / ".lokf" / "scripts" / "knowledge-sync.sh"
        write(script, read(script).replace("\n", f'\nprintf "%s with %s\\n" "$*" "${{SYNC_TOKEN:-no token}}" >> {ran}\n', 1))

    patch = hand_patch(host, change)
    job = Runner(tmp_path, skills, host)
    write(job.temp / "sync.patch", patch)
    before = read(host / ".lokf" / "scripts" / "knowledge-sync.sh")
    result = job.step("apply", "v1.0.0")
    checks.ok(result.rc == 0 and has_line(result.out, "   staged   .lokf/scripts/knowledge-sync.sh"), "the patch's copy of the script is staged", result.out)
    checks.ok(read(host / ".lokf" / "scripts" / "knowledge-sync.sh") == before, "and the checkout keeps the default branch's copy")
    result = job.step("publish", "v1.0.0", SYNC_TOKEN="t")
    checks.ok(result.rc == 0 and "Opened" in result.out, "the pull request is opened", result.out)
    checks.ok(not ran.exists(), "no line of the patch's script ran with the token", read(ran) if ran.exists() else "")
    checks.ok(str(ran) in Git(host)("show", "knowledge-sync:.lokf/scripts/knowledge-sync.sh"), "and the pushed commit carries the patch's copy")


def test_the_publish_step_warns_of_a_changelog_line_no_sync_wrote(tmp_path, skills, checks):
    """A host one release behind applies the patch with its older copy of the script, which may take such a line, so the pull request names it."""
    host = make_host(tmp_path, skills, changelog=log_with(f"### Changed\n\n- Our own change.\n{EARLIER}\n"))
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    write(host / "CHANGELOG.md", read(host / "CHANGELOG.md").replace("- Our own change.\n", ""))
    Git(host)("add", "CHANGELOG.md")
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0, "exit 0", result.out)
    body = read(job.temp / "body.md")
    checks.ok("**The patch also takes lines out of CHANGELOG.md that no sync wrote, so read that file's diff before you merge.**" in body, "the body warns the reviewer", body)
    checks.ok("replaces what earlier syncs wrote" not in body, "and does not vouch for the line", body)


def test_the_publish_step_opens_nothing_without_the_token_or_with_workflow_changes_alone(tmp_path, skills, checks):
    host = make_host(tmp_path, skills, changelog="# Changelog\n\n## [1.0.0] - 2026-01-01\n")
    job = Runner(tmp_path, skills, host)
    synced(job)
    assert job.step("apply", "v1.1.0").rc == 0
    result = job.step("publish", "v1.1.0", SYNC_FROM="v1.0.0")
    checks.ok(result.rc == 0 and "::warning::KNOWLEDGE_SYNC_TOKEN is not set" in result.out, "no token is a warning, and the run ends green", result.out)
    checks.ok("## No pull request opened" in job.summary and "pr create" not in job.calls, "nothing is opened", job.summary)
    origin = Git(Git(host)("remote", "get-url", "origin"))
    checks.ok("knowledge-sync" not in origin("branch", "--list"), "and nothing is pushed", origin("branch", "--list"))
    # A host at the release that lacks only the sync workflow: the one change is held.
    git = Git(host)
    git("reset", "-q", "--hard")
    git("clean", "-qfd")
    assert sync(host, skills).rc == 0
    (host / ".github" / "workflows" / "knowledge-sync.yaml").unlink()
    git("add", "-A")
    git("commit", "-qm", "synced, without the sync workflow")
    synced(job)
    result = job.step("apply", "v1.1.0")
    checks.ok(result.rc == 0 and job.outputs.get("held") == "true", "the workflow is held", result.out)
    result = job.step("publish", "v1.1.0", SYNC_TOKEN="t", SYNC_FROM="v1.1.0")
    checks.ok(result.rc == 0 and "::notice::v1.1.0 changes nothing here but workflows" in result.out, "a run with workflow changes alone ends green", result.out)
    checks.ok("so no pull request was opened" in job.summary and "git switch -c sync-workflows-v1.1.0" in job.summary, "and its summary says how to apply them on a branch of the person's own", job.summary)
    checks.ok("pr create" not in job.calls and "knowledge-sync" not in origin("branch", "--list"), "nothing is pushed or opened", job.calls)


def test_a_workflow_step_runs_only_inside_the_workflow(tmp_path, skills, checks):
    host = make_host(tmp_path, skills)
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--workflow", "sync", "v1.1.0"], cwd=host, env=skills.env, unset=("GITHUB_OUTPUT",))
    checks.ok(result.rc == 2 and "runs as a step of knowledge-sync.yaml, and GITHUB_OUTPUT is not set" in result.out, "a step with no job around it is refused", result.out)
    job = Runner(tmp_path, skills, host)
    odd = job.step("deploy", "v1.1.0")
    checks.ok(odd.rc == 2 and "takes read, sync, lock, apply or publish" in odd.out, "and so is a step the script does not have", odd.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the host is untouched")


@pytest.mark.parametrize(
    "named, other",
    [
        ('schema := "acme.yaml"', ".lokf/acme.yaml"),
        ('schema := "acme.yaml" # our own vocabulary', ".lokf/acme.yaml"),
        ("schema:='acme.yaml'", ".lokf/acme.yaml"),
        ('export schema  :=  "./schema/domain.yaml"', ".lokf/schema/domain.yaml"),
        ('schema := env("VOCABULARY")', "?"),
        ('schema := "schema/catalogue.yaml"', None),
        ('schema := "./schema/catalogue.yaml"   # the one the sidecar ships', None),
        ('schema := ""', None),
    ],
    ids=["another vocabulary", "with a comment after it", "no spaces, single quotes", "exported, with ./", "an expression", "the chosen one", "the chosen one with ./ and a comment", "none"],
)
def test_a_chosen_vocabulary_is_added_only_where_the_justfile_names_no_other(tmp_path, skills, checks, named, other):
    """The manifest's chosen rule: a host that lacks catalogue.yaml gets it for its federation workflow, unless .lokf/justfile names another vocabulary, since a bundle validates against one. The line is read in each form just takes, and a value the sync cannot read counts as another vocabulary."""
    host = make_host(tmp_path, skills)
    justfile = host / ".lokf" / "justfile"
    write(justfile, re.sub(r"(?m)^schema := .*$", lambda _: named, read(justfile)))
    write(host / ".github" / "workflows" / "knowledge-federation.yaml", "name: federation\n")
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "a domain host")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(named in read(justfile).splitlines(), "the justfile keeps its schema line as the host wrote it", read(justfile))
    copy = host / ".lokf" / "schema" / "catalogue.yaml"
    if other is None:
        checks.ok(matches(result.out, r"^   added    \.lokf/schema/catalogue\.yaml \(\.github/workflows/knowledge-federation\.yaml cannot run without it"), "the vocabulary is added for the workflow", result.out)
        checks.ok(copy.is_file() and read(copy) == read(TEMPLATES / "catalogue.yaml"), "as the release's template")
        checks.ok("names the bundle's vocabulary" not in read(report), "and the report has no line for it", read(report))
        return
    if other == "?":
        said, item = "the sync cannot read the vocabulary that the schema line of .lokf/justfile names, and it does not add a second one", "the sync cannot read the file that line names"
    else:
        said, item = f".lokf/justfile names {other} as the bundle's vocabulary, and the sync does not add a second one", f"that line names `{other}`"
    checks.ok(has_line(result.out, f"   absent   .lokf/schema/catalogue.yaml (not added: {said})"), "the host is told", result.out)
    checks.ok("Not added, since the `schema` line of `.lokf/justfile` names the bundle's vocabulary and the sync does not add a second one:" in read(report) and f"- `.lokf/schema/catalogue.yaml`: {item}" in read(report), "in the report too, which the job's summary shows", read(report))
    checks.ok(not copy.exists(), "and nothing is added")


@pytest.mark.parametrize(
    ("held", "named"),
    [(".lokf/schema/domain.yaml", 'schema := ""'), (".lokf/domain.yaml", 'schema := ""'), (".lokf/schema/domain.yaml", 'schema := "acme.yaml"')],
    ids=["in schema/, and the justfile names none", "at the root of .lokf/", "and the justfile names another"],
)
def test_a_chosen_vocabulary_is_not_added_beside_a_copy_under_its_earlier_name(tmp_path, skills, checks, held, named):
    """The manifest's chosen line names the paths catalogue.yaml had before. A host that holds one has the vocabulary already, whatever its justfile names, so the sync adds no second file and says the move is the host's."""
    host = make_host(tmp_path, skills)
    justfile = host / ".lokf" / "justfile"
    write(justfile, re.sub(r"(?m)^schema := .*$", lambda _: named, read(justfile)))
    write(host / held, "id: https://w3id.org/ktl/schema/domain\nname: domain\n")
    write(host / ".github" / "workflows" / "knowledge-federation.yaml", "name: federation\n")
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "a domain host that holds the vocabulary under its earlier name")
    report = tmp_path / "report.md"
    result = sync(host, skills, "--report", report)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(has_line(result.out, f"   absent   .lokf/schema/catalogue.yaml (not added: {held} is that vocabulary under the name it had before, and the move to the new name is the host's to make)"), "the host is told", result.out)
    checks.ok("Not added, since the host holds the vocabulary under the name it had before, and the move to the new name is the host's to make:" in read(report)
              and f"- `.lokf/schema/catalogue.yaml`: the host holds it as `{held}`" in read(report), "in the report too, which the job's summary shows", read(report))
    checks.ok(not (host / ".lokf" / "schema" / "catalogue.yaml").exists() and (host / held).is_file(), "nothing is added, and the earlier file stays")


def test_a_manifest_whose_chosen_line_names_an_earlier_copy_outside_the_host_is_refused(tmp_path, skills, checks):
    """An earlier copy is only looked for, never written, and the manifest still names it by a path inside the host."""
    host = make_host(tmp_path, skills)
    with (skills / "skills" / "ktl-sidecar" / "templates" / "knowledge-sync.manifest").open("a") as f:
        f.write("chosen catalogue.yaml .lokf/schema/catalogue.yaml ../outside.yaml\n")
    skills.release("1.2.0")
    result = run(["bash", SYNC, "--host", host, "--no-checks", "v1.2.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 2 and "names an earlier copy outside the host" in result.out, "the manifest is refused before anything is written", result.out)
    checks.ok(not Git(host)("status", "--porcelain"), "the host is untouched")


def test_a_chosen_vocabulary_a_host_carries_is_held_to_the_template(tmp_path, skills, checks):
    """The chosen rule gates the add alone: a host that carries catalogue.yaml keeps it at the release's bytes, as a copy, whatever its justfile names."""
    host = make_host(tmp_path, skills)
    copy = host / ".lokf" / "schema" / "catalogue.yaml"
    write(copy, "id: https://w3id.org/ktl/schema/catalogue\n")
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "an older vocabulary")
    result = sync(host, skills)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   local    \.lokf/schema/catalogue\.yaml differed from its template at v1\.0\.0, a local edit"), "the copy is written over", result.out)
    checks.ok(read(copy) == read(TEMPLATES / "catalogue.yaml"), "at the release's bytes")


def test_a_copy_of_the_script_that_does_not_know_the_chosen_rule_writes_nothing_there(tmp_path, skills, checks):
    """A host's script from before the rule reports the line and writes nothing for it, so a release may allow the path and name it in one go: the sync after the one that brings the script adds the file."""
    host = make_host(tmp_path, skills)
    justfile = host / ".lokf" / "justfile"
    write(justfile, read(justfile).replace('schema := "acme.yaml"', 'schema := "schema/catalogue.yaml"'))
    write(host / ".github" / "workflows" / "knowledge-federation.yaml", "name: federation\n")
    without_rule(host / ".lokf" / "scripts" / "knowledge-sync.sh", "chosen")
    Git(host)("add", "-A")
    Git(host)("commit", "-qm", "a domain host, with a copy from before the chosen rule")
    result = run(["bash", ".lokf/scripts/knowledge-sync.sh", "--no-checks", "v1.1.0"], cwd=host, env=skills.env)
    checks.ok(result.rc == 0, "exit 0", result.out)
    checks.ok(matches(result.out, r"^   unknown  chosen catalogue\.yaml: a manifest rule this copy of knowledge-sync\.sh does not know"), "the rule is left for the next sync", result.out)
    checks.ok(not (host / ".lokf" / "schema" / "catalogue.yaml").exists(), "and nothing is written there")
