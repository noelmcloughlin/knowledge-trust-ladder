"""The ktl-website templates install a complete site, and the files a host owns are named alike everywhere.

Step 1 of the skill copies templates/website/ into a host and fills five
placeholders in two files. The copy must be complete, no placeholder may
remain, and the build must refuse a site.toml that still holds one. The
tests run the snippet SKILL.md gives for the placeholders, so a value is
written as a TOML string and a value with a line break is refused. The site
takes no setting for what it shows: hugo.toml mounts each input from where a
repository keeps it, and a mount that finds nothing draws nothing, so the
mounts are the list of what the site can find.

The three files a repair never replaces are named in the skill's page, its
preflight, the contract and the sidecar's knowledge-sync.sh, and the four
must agree. The site's folder is website/, or ktl-website/ where website/ is
another site's, and the workflows and the sync look in both.

The site's plain Python is tested here: the link check, the cleaning of raw
HTML, the SVG check and the reading of site.toml. prepare.sh runs as far as
`lokf export`, under a uv that runs each command as it is, and uv-env.sh
under one that records each call. The build itself is
scripts/smoke-test-website.sh, which needs the network.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import json
import tomllib
from pathlib import Path

import pytest

from conftest import REPO, TEMPLATES, WEBSITE, WEBSITE_TEMPLATES, bash, have, read, run, write

SITE_TEMPLATES = WEBSITE_TEMPLATES / "website"
PLACEHOLDERS = {
    "REPO_OWNER": "acme",
    "REPO_NAME": "acme-platform",
    "SITE_URL": "https://acme.github.io/acme-platform/",
    "PROJ_NAME": "Acme Platform",
    "PROJ_DESC": "The platform Acme runs.",
}
PLACEHOLDER = re.compile(r"<(?:REPO|PROJ|SITE)_[A-Z]+>")
BINARY = {".woff2", ".png"}
OWNED = {"site.toml", "README.md", "assets/css/custom.css"}


def template_files():
    return [p for p in SITE_TEMPLATES.rglob("*") if p.is_file()]


def text_files():
    return [p for p in template_files() if p.suffix not in BINARY]


def step_one(host, folder="website", **values):
    """The snippet SKILL.md gives for the placeholders, run in the host as written, on the site's folder."""
    found = re.search(r"```bash\n(export REPO_OWNER REPO_NAME SITE_URL PROJ_NAME PROJ_DESC\n.*?)```", read(WEBSITE / "SKILL.md"), re.S)
    assert found, "SKILL.md's Step 1 still gives the snippet that fills the placeholders"
    script = found.group(1).replace("website/", f"{folder}/")
    path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
    return run(["bash", "-c", script], cwd=host, env={**PLACEHOLDERS, **values, "PATH": path})


def lay_down(host, folder="website", **values):
    """Step 1 as the skill gives it: copy, rename the gitignore, fill the placeholders in the two files."""
    site = host / folder
    shutil.copytree(SITE_TEMPLATES, site)
    (site / "gitignore").rename(site / ".gitignore")
    filled = step_one(host, folder, **values)
    assert filled, filled.out
    return site


def test_every_template_file_lands_and_no_placeholder_remains(tmp_path):
    site = lay_down(tmp_path)
    expected = {p.relative_to(SITE_TEMPLATES).as_posix() for p in template_files()}
    expected = {".gitignore" if f == "gitignore" else f for f in expected}
    landed = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    assert landed == expected
    leftovers = [p for p in site.rglob("*") if p.is_file() and p.suffix not in BINARY and PLACEHOLDER.search(p.read_text(encoding="utf-8"))]
    assert not leftovers, leftovers


def test_only_the_two_host_owned_text_files_carry_placeholders():
    carrying = sorted(p.relative_to(SITE_TEMPLATES).as_posix() for p in text_files() if PLACEHOLDER.search(p.read_text(encoding="utf-8")))
    assert carrying == ["README.md", "site.toml"]


def test_the_template_holds_nothing_of_one_repository_or_of_a_build():
    """The same files go into every host, so none names this repository, and none is what a build writes."""
    for path in text_files():
        text = path.read_text(encoding="utf-8")
        assert "noelmcloughlin" not in text, path
    names = {p.relative_to(SITE_TEMPLATES).parts[0] for p in template_files()}
    assert not names & {"dist", "generated", "resources", ".venv", "public", "node_modules", "data"}, names
    ignored = read(SITE_TEMPLATES / "gitignore")
    for folder in ("dist/", "generated/", "resources/", ".venv/", "static/pagefind/"):
        assert folder in ignored.splitlines(), folder


def named_in(text, pattern):
    m = re.search(pattern, text, re.S)
    assert m, pattern
    return set(re.findall(r"[\w./-]+\.(?:toml|md|css)", m.group(1)))


def test_the_host_owned_files_are_named_alike_everywhere():
    contract = (REPO / "scripts" / "validate-repository.sh").read_text()
    sync = (TEMPLATES / "scripts" / "knowledge-sync.sh").read_text()
    preflight = (WEBSITE / "scripts" / "website-preflight.sh").read_text()
    skill = (WEBSITE / "SKILL.md").read_text()
    assert named_in(contract, r"host_owned=\(([^)]*)\)") == OWNED
    assert named_in(sync, r"website_owned=\(([^)]*)\)") == OWNED
    assert named_in(preflight, r'case "\$rel" in ([^)]*)\)') == OWNED
    assert {f"website/{f}" for f in OWNED} <= set(re.findall(r"`(website/[\w./-]+)`", skill))
    for name in OWNED:
        assert (SITE_TEMPLATES / name).is_file(), f"a host-owned file still needs its template: {name}"


def test_site_toml_is_valid_toml_once_filled_and_sets_only_what_a_site_must(tmp_path):
    site = lay_down(tmp_path)
    settled = tomllib.loads(read(site / "site.toml"))
    assert settled == {
        "baseURL": "https://acme.github.io/acme-platform/",
        "title": "Acme Platform",
        "params": {"description": "The platform Acme runs.", "repo": "https://github.com/acme/acme-platform"},
    }, "every other value is found in the repository or has a default in hugo.toml"
    shared = tomllib.loads(read(site / "hugo.toml"))
    assert not {"baseURL", "title"} & set(shared), "hugo.toml is the same on every site"
    assert not {"description", "repo", "logo", "docsGroups", "redirects"} & set(shared["params"])
    assert shared["publishDir"] == "dist", "the workflows upload <site>/dist"


def test_the_build_refuses_a_placeholder_left_behind(tmp_path):
    write(tmp_path / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    site = tmp_path / "website"
    shutil.copytree(SITE_TEMPLATES, site)
    result = bash(site / "scripts" / "build.sh")
    assert not result and "site.toml still holds a <PLACEHOLDER>" in result.out, f"build.sh took a placeholder: {result.out}"
    assert not (site / "generated").exists(), "it stopped before it wrote anything"


def test_step_one_writes_a_value_as_a_toml_string_and_refuses_a_line_break(tmp_path):
    """The description comes from the bundle or the README, which a model may have written, and prepare.sh runs site.toml's browseBuild."""
    spoken = 'Acme\'s "platform" \N{EM DASH} with C:\\tools.'
    site = lay_down(tmp_path / "quoted", PROJ_NAME='The "Acme" Platform', PROJ_DESC=spoken)
    settled = tomllib.loads(read(site / "site.toml"))
    assert settled["title"] == 'The "Acme" Platform' and settled["params"]["description"] == spoken, settled
    assert read(site / "README.md").startswith('# The The "Acme" Platform website\n'), "the README takes the value as it is"

    for name, value in (
        ("a line break", 'The platform."\nbrowseBuild = "touch pwned'),
        ("a carriage return", "The platform.\rbrowseBuild = 1"),
        ("a character that does not print", "The platform." + chr(0x200B)),
    ):
        host = tmp_path / name.replace(" ", "-")
        shutil.copytree(SITE_TEMPLATES, host / "website")
        before = read(host / "website" / "site.toml")
        refused = step_one(host, PROJ_DESC=value)
        assert not refused and "PROJ_DESC: line break or unprintable character" in refused.out, f"Step 1 took {name}: {refused.out}"
        assert read(host / "website" / "site.toml") == before and "<PROJ_NAME>" in read(host / "website" / "README.md"), "it wrote neither file"
    for value in ("acme.github.io/acme-platform/", "https://acme.github.io/acme-platform", 'https://acme.github.io/"x"/'):
        host = tmp_path / f"address-{len(value)}"
        shutil.copytree(SITE_TEMPLATES, host / "website")
        refused = step_one(host, SITE_URL=value)
        assert not refused and "SITE_URL: not an http or https address ending with /" in refused.out, f"Step 1 took SITE_URL={value!r}: {refused.out}"
        assert "<SITE_URL>" in read(host / "website" / "site.toml"), "it wrote site.toml"


NPM_STUB = """#!/usr/bin/env bash
# `npm pack <package>@<version>` as a registry answers it: a .tgz in the
# --pack-destination folder, named as npm names it, that holds each file of
# $FILE as package/<file>, or package/dist/<name>.min.js where none is named,
# with $BODY in it. With $REFUSED it fails as npm does, on those lines.
# `npm config get registry` prints $REGISTRY. Each call is a line of $CALLS.
printf '%s\\n' "$*" >> "$CALLS"
case " $* " in *" config get registry "*) echo "$REGISTRY"; exit 0 ;; esac
if [ -n "${REFUSED:-}" ]; then printf '%s\\n' "$REFUSED" >&2; exit 1; fi
spec=${!#}; name=${spec%@*}; pack=${spec#@}; pack=${pack//\\//-}
args=("$@"); for i in "${!args[@]}"; do [ "${args[i]}" != --pack-destination ] || cd "${args[i+1]}"; done
for file in ${FILE:-dist/$name.min.js}; do
  mkdir -p "$(dirname "package/$file")" && printf '%s' "$BODY" > "package/$file"
done
tar -czf "${pack/@/-}.tgz" package && rm -rf package
"""


def vendor_site(tmp_path):
    """A site's scripts with a uv and an npm of the test's, and what vendor.sh needs of the environment."""
    site = tmp_path / "website"
    shutil.copytree(SITE_TEMPLATES / "scripts", site / "scripts")
    write(site / "uv.lock", "version = 1\\n")
    for name, stub in (("uv", UV_STUB), ("npm", NPM_STUB)):
        write(tmp_path / "bin" / name, stub).chmod(0o755)
    env = {"PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "PYTHON": sys.executable, "CALLS": str(tmp_path / "calls"), "TMPDIR": str(tmp_path),
           "UV_DEFAULT_INDEX": "", "UV_INDEX_URL": "", "UV_INDEX": ""}
    return site, env


def packs(tmp_path):
    """The npm stub's `pack` calls, each folder npm wrote the package to as <work>."""
    return [re.sub(r"--pack-destination \S+", "--pack-destination <work>", line) for line in read(tmp_path / "calls").splitlines() if " pack " in line]


def library(name, package, path, body, more=""):
    """A [params.vendor] entry as hugo.toml writes one, for a file that holds body."""
    return f'[params.vendor.{name}]\nnpm = "{package}"\npath = "{path}"\nsha256 = "{hashlib.sha256(body.encode()).hexdigest()}"\n{more}'


def test_vendor_sh_keeps_a_file_from_the_npm_registry_only_at_the_hash_hugo_toml_names(tmp_path):
    """A company registry gives the same file as the public one, and a file of another version must not reach assets/vendor."""
    site, env = vendor_site(tmp_path)
    body = "/* cytoscape */"
    write(site / "hugo.toml", library("cytoscape", "cytoscape@3.34.4", "dist/cytoscape.min.js", body))
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": body})
    assert result and read(site / "assets" / "vendor" / "cytoscape.js") == body, result.out
    assert packs(tmp_path) == [f"--prefix {tmp_path} pack --loglevel error --ignore-scripts --pack-destination <work> cytoscape@3.34.4"], \
        "npm fetches the package and version hugo.toml names, runs no script of it, and takes the repository's root as its project, where its .npmrc is"
    (site / "assets" / "vendor" / "cytoscape.js").unlink()
    result = bash(site / "scripts" / "vendor.sh", "cytoscape", env={**env, "BODY": "/* another version */"})
    assert result.rc == 1 and "not the" in result.out and "no file is written" in result.out and not (site / "assets" / "vendor" / "cytoscape.js").exists(), result.out
    assert not list(tmp_path.glob("vendor.*")), "the fetched packages are removed"
    result = bash(site / "scripts" / "vendor.sh", "mermaid", env={**env, "BODY": body})
    assert result.rc == 1 and "hugo.toml names no library mermaid" in result.out, result.out
    for entry in (library("cytoscape", "cytoscape@3.34.4", "../../x.js", body), library("cytoscape", "cytoscape", "dist/cytoscape.min.js", body),
                  '[params.vendor.cytoscape]\nurl = "https://cdn.jsdelivr.net/npm/cytoscape@3.34.4/dist/cytoscape.min.js"\nsha256 = "' + "0" * 64 + '"\n'):
        write(site / "hugo.toml", entry)
        result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": body})
        assert result.rc == 1 and "the library cytoscape needs npm = " in result.out, (entry, result.out)
    # The template's own list is read whole before a package is fetched, and the first file then fails its hash.
    write(site / "hugo.toml", read(SITE_TEMPLATES / "hugo.toml"))
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": body})
    assert result.rc == 1 and "cytoscape@" in result.out and "no file is written" in result.out, f"the template's libraries are ones vendor.sh reads: {result.out}"


def test_vendor_sh_keeps_a_copy_at_its_hash_and_needs_npm_only_for_another(tmp_path):
    """build.sh runs vendor.sh every time, so a copy already at its hash costs no fetch, and a repair that moves a version fetches that one alone."""
    site, env = vendor_site(tmp_path)
    old, new = "/* mermaid 12.1 */", "/* mermaid 12.2 */"
    write(site / "hugo.toml", library("cytoscape", "cytoscape@3.34.4", "dist/cytoscape.min.js", "/* cytoscape */")
          + library("mermaid", "@mermaid-js/tiny@12.2.0", "dist/mermaid.tiny.js", new))
    write(site / "assets" / "vendor" / "cytoscape.js", "/* cytoscape */")
    write(site / "assets" / "vendor" / "mermaid.js", old)
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("bash", "env", "dirname", "mktemp", "rm", "mkdir", "tar", "gzip", "cp", "cut", "sort", "paste", "sed"):
        (tools / name).symlink_to(shutil.which(name))
    no_npm = f"{tmp_path / 'bin'}{os.pathsep}{tools}"
    (tmp_path / "bin" / "npm").rename(tmp_path / "npm")
    result = bash(site / "scripts" / "vendor.sh", env={**env, "PATH": no_npm})
    assert result.rc == 1 and "npm not found; it fetches @mermaid-js/tiny@12.2.0 from the registry it reads" in result.out, result.out
    assert read(site / "assets" / "vendor" / "mermaid.js") == old, "a copy of another version stays until npm gives the one hugo.toml names"
    (tmp_path / "npm").rename(tmp_path / "bin" / "npm")
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": new, "FILE": "dist/mermaid.tiny.js"})
    assert result and "wrote assets/vendor/mermaid.js from @mermaid-js/tiny@12.2.0" in result.out and read(site / "assets" / "vendor" / "mermaid.js") == new, result.out
    assert [line.rsplit(" ", 1)[1] for line in packs(tmp_path)] == ["@mermaid-js/tiny@12.2.0"], "a copy at its hash is not fetched again"
    (tmp_path / "bin" / "npm").unlink()
    result = bash(site / "scripts" / "vendor.sh", env={**env, "PATH": no_npm})
    assert result and result.out == "", f"with every copy at its hash, the build needs no npm and no network: {result.out}"


def test_vendor_sh_fetches_a_package_once_and_reads_site_toml_as_hugo_does(tmp_path):
    """The module and the binary are two files of one package, and a library site.toml names again, such as the whole of Mermaid, is the one Hugo checks."""
    site, env = vendor_site(tmp_path)
    body, release = "sqlite", "@sqlite.org/sqlite-wasm@3.54.1-build1"
    write(site / "hugo.toml", library("sqlite3", release, "dist/index.mjs", body) + library("sqlite3-wasm", release, "dist/sqlite3.wasm", body, 'file = "sqlite3.wasm"\n'))
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": body, "FILE": "dist/index.mjs dist/sqlite3.wasm"})
    assert result and sorted(p.name for p in (site / "assets" / "vendor").iterdir()) == ["sqlite3.js", "sqlite3.wasm"], result.out
    assert [line.rsplit(" ", 1)[1] for line in packs(tmp_path)] == [release], "one fetch of a package serves each of its files"
    (tmp_path / "calls").unlink()
    whole = "/* the whole of mermaid */"
    write(site / "hugo.toml", library("mermaid", "@mermaid-js/tiny@12.2.0", "dist/mermaid.tiny.js", "/* tiny */"))
    write(site / "site.toml", 'title = "Acme"\n' + library("mermaid", "mermaid@12.2.0", "dist/mermaid.min.js", whole))
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": whole, "FILE": "dist/mermaid.min.js"})
    assert result and "wrote assets/vendor/mermaid.js from mermaid@12.2.0" in result.out and read(site / "assets" / "vendor" / "mermaid.js") == whole, result.out
    # One value alone: the rest of the entry stays hugo.toml's, as Hugo merges the two files.
    write(site / "site.toml", '[params.vendor.mermaid]\nfile = "diagrams.js"\n')
    result = bash(site / "scripts" / "vendor.sh", env={**env, "BODY": "/* tiny */", "FILE": "dist/mermaid.tiny.js"})
    assert result and "wrote assets/vendor/diagrams.js from @mermaid-js/tiny@12.2.0" in result.out, result.out


def test_vendor_sh_gives_npm_s_own_reason_and_the_registry_when_a_fetch_fails(tmp_path):
    """Behind a company proxy the reason is a certificate or a login, which npm names and --silent hid, and the registry is the one the repository's .npmrc names."""
    site, env = vendor_site(tmp_path)
    write(site / "hugo.toml", library("cytoscape", "cytoscape@3.34.4", "dist/cytoscape.min.js", "/* cytoscape */"))
    refused = "npm error code SELF_SIGNED_CERT_IN_CHAIN\nnpm error request to https://npm.example.com/cytoscape failed, reason: self-signed certificate in certificate chain\nnpm error     at ClientRequest.<anonymous> (index.js:130:14)\nnpm error A complete log of this run can be found in: /home/someone/.npm/_logs/debug-0.log"
    result = bash(site / "scripts" / "vendor.sh", env={**env, "REFUSED": refused, "REGISTRY": "https://someone:secret@npm.example.com/"})
    assert result.rc == 1 and not (site / "assets" / "vendor" / "cytoscape.js").exists(), result.out
    assert "vendor.sh:   npm error code SELF_SIGNED_CERT_IN_CHAIN" in result.out and "reason: self-signed certificate in certificate chain" in result.out, f"npm's reason is shown: {result.out}"
    assert "ClientRequest" not in result.out and "complete log" not in result.out, f"npm's stack and its log's path are left out: {result.out}"
    assert "npm could not fetch cytoscape@3.34.4 from the registry it reads, https://npm.example.com/" in result.out and "secret" not in result.out, f"the registry is named without its login: {result.out}"
    assert f"--prefix {tmp_path} config get registry" in read(tmp_path / "calls"), "the registry is the one npm reads with the repository's root as its project"


def test_vendor_sh_keeps_a_file_under_the_name_hugo_toml_gives_it(tmp_path):
    """SQLite's module and its binary are two files of one scoped package, and the binary is no script: `file` names what it is kept as."""
    site, env = vendor_site(tmp_path)
    body = "the binary"
    def named(file):
        return library("sqlite3-wasm", "@sqlite.org/sqlite-wasm@3.54.1-build1", "dist/sqlite3.wasm", body, file)
    env = {**env, "BODY": body, "FILE": "dist/sqlite3.wasm"}
    write(site / "hugo.toml", named('file = "sqlite3.wasm"\n'))
    result = bash(site / "scripts" / "vendor.sh", env=env)
    assert result and "wrote assets/vendor/sqlite3.wasm from @sqlite.org/sqlite-wasm@3.54.1-build1" in result.out, result.out
    assert sorted(p.name for p in (site / "assets" / "vendor").iterdir()) == ["sqlite3.wasm"] and read(site / "assets" / "vendor" / "sqlite3.wasm") == body
    assert packs(tmp_path)[0].endswith(" @sqlite.org/sqlite-wasm@3.54.1-build1"), "a scoped package is fetched by its whole name"
    shutil.rmtree(site / "assets")
    write(site / "hugo.toml", named(""))
    result = bash(site / "scripts" / "vendor.sh", env=env)
    assert result and read(site / "assets" / "vendor" / "sqlite3-wasm.js") == body, f"with no file named, it is <name>.js: {result.out}"
    shutil.rmtree(site / "assets")
    for file in ("../sqlite3.wasm", "wasm/sqlite3.wasm", ".hidden", "", "sqlite3 wasm"):
        write(site / "hugo.toml", named(f'file = "{file}"\n'))
        result = bash(site / "scripts" / "vendor.sh", env=env)
        assert result.rc == 1 and "hugo.toml's file for sqlite3-wasm is not a plain file name" in result.out, (file, result.out)
        assert not (site / "assets").exists() and not (site / "sqlite3.wasm").exists(), f"{file!r} wrote a file"
    vendor = tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["params"]["vendor"]
    assert re.fullmatch(r"@sqlite\.org/sqlite-wasm@[0-9]\S*", vendor["sqlite3"]["npm"]) and vendor["sqlite3"]["path"] == "dist/index.mjs", "the module is the package's own"
    assert vendor["sqlite3-wasm"]["npm"] == vendor["sqlite3"]["npm"] and vendor["sqlite3-wasm"]["path"] == "dist/sqlite3.wasm", "the module and the binary are of one release, since one loads the other"
    assert "file" not in vendor["sqlite3"] and vendor["sqlite3-wasm"]["file"] == "sqlite3.wasm", "the module is served as a script, and the binary under the name the module asks for"


def site_values(tmp_path, text):
    return run([sys.executable, "-I", str(SITE_TEMPLATES / "scripts" / "site-values.py"), str(write(tmp_path / "site.toml", text))])


def test_prepare_reads_site_toml_as_hugo_does(tmp_path):
    """A TOML parser reads the file, so a line is a key only where TOML says it is, and a file Hugo would read another way stops the build."""
    site = lay_down(tmp_path)
    result = run([sys.executable, "-I", str(site / "scripts" / "site-values.py"), str(site / "site.toml")])
    assert result and result.out == "repo=https://github.com/acme/acme-platform", result.out
    result = site_values(tmp_path, 'title = "Acme"\nbrowseBuild = "not under params"\n[params]\n# browseBuild = "just build-browse"\ndescription = """\nA long one.\nbrowseBuild = "touch pwned"\n"""\n'
                         "repo = 'https://github.com/acme/acme-platform'\nBranch = \"trunk\"\nparams.unused = 1\n\"browse\" = \"data/browse\"\nsource = \".linkml/\"\n")
    assert result and result.out.splitlines() == ["repo=https://github.com/acme/acme-platform", "branch=trunk", "source=.linkml/", "browse=data/browse"], result.out
    for text, message in (
        ('[params]\nrepo = "a"\nbrowseBuild = "just x"\nbrowseBuild = "touch pwned"\n', "cannot be read as TOML"),
        ('[params]\nrepo = "a"\nbrowseBuild = "just x"\nbrowsebuild = "touch pwned"\n', "sets both browseBuild and browsebuild, which Hugo reads as one key"),
        ('[params]\nrepo = "a"\nbrowse = ["data"]\n', "sets browse to a value that is not a string"),
        ('[params]\nrepo = "a"\nbrowseBuild = "just x\\ntouch pwned"\n', "sets browseBuild to a value that holds a line break"),
        ('params = "none"\n', "where a [params] table is expected"),
        ('[params]\nrepo = "a\n', "cannot be read as TOML"),
    ):
        result = site_values(tmp_path, text)
        assert not result and f"site-values: {tmp_path / 'site.toml'}" in result.out and message in result.out, (text, result.out)
    prepare = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    assert "site.toml\")" not in prepare.replace('site-values.py" "$here/site.toml")', ""), "prepare.sh reads site.toml through site-values.py alone"
    for name in ("repo", "branch", "source", "linkml", "schema", "schemaProject", "browse", "browseBuild"):
        assert f"$(value {name})" in prepare, name


def test_the_site_scripts_run_each_other_through_bash_and_python_helpers_isolated():
    """The scripts run each other through bash, so a copy that lost its executable bit still builds, and run their Python helpers with python -I."""
    direct = re.compile(r'(?:^|[;&|(!]|\b(?:then|do|else|if|elif|while|until|exec)\b)\s*"?(?:\$\{?(?:here|root)\}?"?/|\./)?scripts/[a-z-]+\.sh')
    helper = re.compile(r'\bpython3?((?:\s+-\w+)*)\s+"?(?:\$\{?here\}?"?/)?scripts/[a-z-]+\.py')
    for path in sorted((SITE_TEMPLATES / "scripts").glob("*.sh")):
        for number, line in enumerate(read(path).splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            where = f"{path.name}:{number}: {line.strip()}"
            assert not direct.search(line), f"{where} runs a script without bash"
            assert all("-I" in m.group(1).split() for m in helper.finditer(line)), f"{where} runs a Python helper without -I"


SVG = 'xmlns="http://www.w3.org/2000/svg"'
ACTIVE_SVG = {
    "prefixed.svg": (f'<svg {SVG}><h:script xmlns:h="http://www.w3.org/1999/xhtml">alert(1)</h:script></svg>', "holds a script element"),
    "charref.svg": (f'<svg {SVG}><a href="java&#115;cript:alert(1)"><rect/></a></svg>', "holds an address that runs, in href"),  # codespell:ignore cript
    "UPPER.SVG": (f"<svg {SVG}><script>alert(1)</script></svg>", "holds a script element"),
    "spaced.svg": (f'<svg {SVG} xmlns:x="http://www.w3.org/1999/xlink"><a x:href=" java&#x09;script:alert(1)"><rect/></a></svg>', "holds an address that runs, in href"),
    "handler.svg": (f'<svg {SVG} onload="alert(1)"/>', "holds an event handler, onload"),
    "foreign.svg": (f"<svg {SVG}><foreignObject><p>x</p></foreignObject></svg>", "holds a foreignObject element"),
    "frame.svg": (f'<svg {SVG}><iframe xmlns="http://www.w3.org/1999/xhtml" srcdoc="x"/></svg>', "holds an XHTML iframe element"),
    "animated.svg": (f'<svg {SVG}><a><animate attributeName="href" values="#a;javascript:alert(1)"/></a></svg>', "holds an address that runs, in values"),
    "page.svg": (f'<svg {SVG}><a href="data:text/html,x"><rect/></a></svg>', "holds an address that runs, in href"),
    "used.svg": (f'<svg {SVG}><use href="data:image/svg+xml,x#a"/></svg>', "holds an address that runs, in href"),
    "entity.svg": (f'<!DOCTYPE svg [<!ENTITY x "y">]><svg {SVG}>&x;</svg>', "holds a DOCTYPE"),
    "styled.svg": (f'<?xml-stylesheet type="text/xsl" href="#x"?><svg {SVG}/>', "holds an xml-stylesheet instruction"),
    "broken.svg": (f"<svg {SVG}><rect></svg>", "is not XML the check can read"),
    "packed.SVGZ": ("x", "is compressed, so it is not read"),
}
CLEAN_SVG = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg {SVG} xmlns:x="http://www.w3.org/1999/xlink" viewBox="0 0 1 1"><title>on top: javascript:</title>'
             '<style>a { fill: red }</style><a x:href="https://example.org/"><rect width="1" height="1" style="fill:red"/></a>'
             '<image href="data:image/svg+xml;base64,AAAA"/><image href="data:image/png;base64,AAAA"/></svg>\n')


def check_svg(*folders):
    return run([sys.executable, "-I", str(SITE_TEMPLATES / "scripts" / "check-svg.py"), *map(str, folders)])


def test_the_svg_check_reads_each_file_as_a_browser_does(tmp_path):
    """A browser opens an SVG as a page of the site's origin, so the check parses it as XML: a prefix, a character reference or a capital hides nothing."""
    write(tmp_path / "clean" / "figures" / "ok.svg", CLEAN_SVG)
    write(tmp_path / "clean" / "notes.txt", "<script>alert(1)</script>")
    result = check_svg(tmp_path / "clean", tmp_path / "missing")
    assert result and result.out == "", f"a clean SVG was named, or a missing folder stopped it: {result.out}"
    for name, (text, _) in ACTIVE_SVG.items():
        write(tmp_path / "active" / "deep" / name, text)
    result = check_svg(tmp_path / "clean", tmp_path / "active")
    assert not result and "check-svg: these SVG files hold a script, an event handler, an address that runs or markup the check cannot read, and the site would serve them:" in result.out, result.out
    for name, (_, reason) in ACTIVE_SVG.items():
        assert f"  {tmp_path / 'active' / 'deep' / name}: {reason}" in result.out, (name, result.out)
    assert "ok.svg" not in result.out and "notes.txt" not in result.out, result.out
    own = check_svg(REPO / ".assets", REPO / "docs", REPO / ".lokf" / "knowledge", SITE_TEMPLATES / "static")
    assert own, f"one of this repository's own figures is named: {own.out}"


UV_STUB = """#!/usr/bin/env bash
# Writes each call to $CALLS. `sync` exits $SYNC, `pip` exits $PIP, and `run`
# runs python as this test's and names any other command, with status 7.
printf '%s\\n' "$*" >> "$CALLS"
case "$1" in
  sync) [ "${SYNC:-0}" -eq 0 ] || echo "stub: files.pythonhosted.org is blocked" >&2; exit "${SYNC:-0}" ;;
  export) while [ $# -gt 0 ]; do if [ "$1" = --output-file ]; then echo "hugo==1 --hash=sha256:0" > "$2"; fi; shift; done ;;
  venv) mkdir -p .venv && : > .venv/pyvenv.cfg ;;
  pip) [ "${PIP:-0}" -eq 0 ] || echo "stub: the index has no such file" >&2; exit "${PIP:-0}" ;;
  run) shift 5; if [ "$1" = python ]; then shift; exec "$PYTHON" "$@"; fi; echo "stub: $*"; exit 7 ;;
esac
"""


def prepare(host, tmp_path):
    """prepare.sh under a uv that runs each command as it is: python as this test's, and any other as a line that names it, with status 7."""
    stub = write(tmp_path / "bin" / "uv", UV_STUB)
    stub.chmod(0o755)
    env = {"PATH": f"{stub.parent}{os.pathsep}{os.environ['PATH']}", "PYTHON": sys.executable, "CALLS": os.devnull, "UV_DEFAULT_INDEX": "", "UV_INDEX_URL": "", "UV_INDEX": ""}
    return bash(host / "website" / "scripts" / "prepare.sh", env=env)


def test_prepare_stops_on_an_svg_that_could_run_and_on_a_site_toml_it_cannot_read(tmp_path):
    host = tmp_path / "host"
    write(host / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://acme.example/knowledge/\n---\n\n# Acme\n")
    write(host / ".assets" / "figure.svg", CLEAN_SVG)
    site = lay_down(host)
    result = prepare(host, tmp_path)
    assert result.rc == 1 and ".lokf holds no uv.lock; run uv lock in that folder and commit the file" in result.out, f"prepare.sh went on with no lock for the toolkit: {result.out}"
    shutil.rmtree(site / "generated")
    write(host / ".lokf" / "uv.lock", "version = 1\n")
    result = prepare(host, tmp_path)
    assert result.rc == 7 and "stub: lokf export" in result.out and "check-svg" not in result.out, f"both checks pass, and prepare.sh goes on to the export: {result.out}"
    shutil.rmtree(site / "generated")
    for folder, name in ((host / "docs" / "img", "UPPER.SVG"), (host / ".assets", "charref.svg"), (site / "static", "prefixed.svg")):
        planted = write(folder / name, ACTIVE_SVG[name][0])
        result = prepare(host, tmp_path)
        assert result.rc == 1 and f"  {planted}: {ACTIVE_SVG[name][1]}" in result.out and "stub: lokf export" not in result.out, f"prepare.sh went on past {name}: {result.out}"
        planted.unlink()
    shutil.rmtree(site / "generated")
    write(site / "site.toml", read(site / "site.toml") + 'browse = "data"\nbrowseBuild = "just x"\nbrowseBuild = "touch pwned"\n')
    result = prepare(host, tmp_path)
    assert result.rc == 1 and "site-values:" in result.out and "cannot be read as TOML" in result.out and "stub: lokf export" not in result.out, f"prepare.sh read a site.toml that is not TOML: {result.out}"
    assert not (host / "pwned").exists() and not (site / "generated").exists(), "it stopped before it wrote or ran anything"


def uv_env(tmp_path, project, **env):
    """uv-env.sh on a project, under a uv that records each call: its result, and the calls."""
    stub = write(tmp_path / "bin" / "uv", UV_STUB)
    stub.chmod(0o755)
    calls = tmp_path / "calls"
    calls.write_text("")
    result = bash(SITE_TEMPLATES / "scripts" / "uv-env.sh", project,
                  env={"PATH": f"{stub.parent}{os.pathsep}{os.environ['PATH']}", "CALLS": str(calls), "TMPDIR": str(tmp_path),
                       "UV_DEFAULT_INDEX": "", "UV_INDEX_URL": "", "UV_INDEX": "", **env})
    return result, calls.read_text().splitlines()


def test_the_build_installs_its_tools_from_the_index_uv_reads_and_leaves_the_lock_alone(tmp_path):
    """Behind a mirror, the lock's pins and hashes are installed from the mirror, with no relock."""
    project = tmp_path / "site"
    lock = write(project / "uv.lock", read(SITE_TEMPLATES / "uv.lock"))
    for name in ("UV_DEFAULT_INDEX", "UV_INDEX_URL", "UV_INDEX"):
        shutil.rmtree(project / ".venv", ignore_errors=True)
        result, calls = uv_env(tmp_path, project, **{name: "https://mirror.example/simple"})
        assert result and result.out.strip() == "--no-sync", f"{name}: {result.out}"
        assert [c.split()[0] for c in calls] == ["export", "venv", "pip"], f"{name}: {calls}"
        assert "--frozen" in calls[0] and "--no-emit-project" in calls[0], f"the pins come from the lock as it is: {calls[0]}"
        assert calls[2].startswith(f"pip install --quiet --require-hashes --python {project}/.venv "), f"each file is checked against the lock's hash: {calls[2]}"
    result, calls = uv_env(tmp_path, project, UV_DEFAULT_INDEX="https://mirror.example/simple")
    assert [c.split()[0] for c in calls] == ["export", "pip"], f"an environment that exists is kept: {calls}"
    assert read(lock) == read(SITE_TEMPLATES / "uv.lock") and not any(c.startswith("lock") for c in calls), "uv.lock is not written again"
    assert not list(tmp_path.glob("uv-env.*")), "the exported pins are removed"
    result, calls = uv_env(tmp_path, project, UV_DEFAULT_INDEX="https://mirror.example/simple", PIP="1")
    assert result.rc == 1 and "the index has no such file" in result.out and "did not give the files" in result.out and "--no-sync" not in result.out, result.out


def test_the_build_takes_the_lock_s_own_addresses_first_where_no_index_is_named(tmp_path):
    project = tmp_path / "site"
    write(project / "uv.lock", read(SITE_TEMPLATES / "uv.lock"))
    result, calls = uv_env(tmp_path, project)
    assert result and result.out.strip() == "--frozen" and calls == [f"sync --project {project} --frozen --inexact --quiet"], (result.out, calls)
    # A uv.toml names the mirror, so no variable does: the lock's addresses fail, and the index serves.
    result, calls = uv_env(tmp_path, project, SYNC="2")
    assert result and result.out.strip() == "--no-sync" and [c.split()[0] for c in calls] == ["sync", "export", "venv", "pip"], (result.out, calls)
    result, calls = uv_env(tmp_path, project, SYNC="2", PIP="1")
    assert result.rc == 1 and "files.pythonhosted.org is blocked" in result.out and "neither from the addresses in its uv.lock nor from the index" in result.out, result.out
    result, _ = uv_env(tmp_path, tmp_path / "none")
    assert result.rc == 1 and "holds no uv.lock" in result.out, result.out


def test_every_tool_of_the_build_runs_as_uv_env_says_and_no_template_turns_a_certificate_check_off():
    build = read(SITE_TEMPLATES / "scripts" / "build.sh")
    prepare_sh = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    assert 'mode=$(bash scripts/uv-env.sh "$here")\ntool=(uv run --project "$here" "$mode" --quiet)' in build
    assert 'mode=$(bash "$here/scripts/uv-env.sh" "$here")\ntool=(uv run --project "$here" "$mode" --quiet)' in prepare_sh
    assert 'mode=$(bash "$here/scripts/uv-env.sh" "$root/.lokf")\nlokf=(uv run --project "$root/.lokf" "$mode" --quiet)' in prepare_sh
    assert "--frozen" not in build and prepare_sh.count("--frozen") == 1, "only the schemaProject, the repository's own project, runs from its lock's addresses"
    assert "uv lock" not in build and "uv lock" not in prepare_sh, "no step of the build writes a lock"
    workflow = read(WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml")
    assert 'bash "$SITE_DIR/scripts/uv-env.sh" .lokf > /dev/null' in workflow and "uv lock" not in workflow
    for path in [*text_files(), WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml"]:
        text = read(path)
        assert "UV_INSECURE_HOST" not in text and "--allow-insecure-host" not in text, path.name


def test_a_library_is_the_site_s_own_copy_from_npm_checked_by_its_hash_and_no_page_calls_a_cdn():
    """The build takes each library from assets/vendor/<file>, which vendor.sh writes from the npm registry before Hugo runs, and nothing else."""
    partial = read(SITE_TEMPLATES / "layouts" / "_partials" / "vendor.html")
    assert "GetRemote" not in partial, "no address is fetched at build time: the npm registry is the one source, through vendor.sh"
    local, check, copy = partial.index('resources.Get (printf "vendor/%s" $name)'), partial.index("crypto.SHA256 .Content"), partial.index("resources.Copy")
    assert local < check < copy and partial.count("crypto.SHA256") == 1 and partial.count("ne $got $v.sha256") == 1, "the copy is checked before it is published"
    assert '{{- $name := $v.file | default (printf "%s.js" .) -}}' in partial, "a library's file is <name>.js unless it names another"
    assert "no assets/vendor/%s; scripts/vendor.sh" in partial and 'resources.Copy (printf "js/vendor/%s" $name)' in partial, "the messages and the published file take the same name as the copy"
    vendor = tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["params"]["vendor"]
    assert sorted(vendor) == ["cytoscape", "mermaid", "sqlite3", "sqlite3-wasm"] and all(sorted(set(v) - {"file"}) == ["npm", "path", "sha256"] for v in vendor.values()), vendor
    assert vendor["mermaid"]["npm"].startswith("@mermaid-js/tiny@"), "Mermaid's tiny build, a package of 0.75 MB in place of 26 MB"
    for path in sorted(WEBSITE_TEMPLATES.rglob("*")):
        if path.is_file() and path.suffix not in BINARY | {".lock"}:
            assert "jsdelivr" not in read(path).lower(), f"{path.relative_to(WEBSITE_TEMPLATES)} names the CDN"
    build = read(SITE_TEMPLATES / "scripts" / "build.sh")
    assert build.index("bash scripts/vendor.sh") < build.index("bash scripts/prepare.sh") < build.index('hugo=("${tool[@]}" hugo'), "the build fetches the libraries before it does anything else"
    assert "assets/vendor/" in read(SITE_TEMPLATES / "gitignore").splitlines(), "the copies are fetched, never committed"
    mounts = tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["module"]["mounts"]
    assert [m["source"] for m in mounts if m["target"] == "assets"] == ["assets"], "assets/vendor/ is the site's folder alone"
    assert not [m for m in mounts if m["target"].startswith("assets/vendor")], "no repository folder is mounted there"
    assert not (SITE_TEMPLATES / "assets" / "vendor").exists(), "the templates hold no copy: vendor.sh writes it"


def test_dependabot_watches_the_libraries_at_the_versions_hugo_toml_names():
    """Dependabot reads no hugo.toml, so .vendor/package.json names the same packages, and its bump fails here until hugo.toml moves with it."""
    vendor = tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["params"]["vendor"]
    watched = json.loads(read(REPO / ".vendor" / "package.json"))
    pinned = dict(v["npm"].rsplit("@", 1) for v in vendor.values())
    assert watched["dependencies"] == pinned, (
        "set `npm` in both hugo.toml files to the version .vendor/package.json names, remove the copy in website/assets/vendor/, "
        "and run website/scripts/vendor.sh: it prints the SHA-256 the new file has, which is the library's `sha256`"
    )
    assert watched["private"] is True and set(watched) == {"name", "private", "description", "dependencies"}, "nothing installs from it, and it runs no script"
    assert not (REPO / ".vendor" / "package-lock.json").exists() and 'directory: "/.vendor"' in read(REPO / ".github" / "dependabot.yml")


def test_the_build_names_a_page_whose_diagram_mermaid_s_tiny_build_does_not_draw():
    """A mindmap shows an error on the published page, so the build's log says which page, unless site.toml names the whole of Mermaid."""
    hook = read(SITE_TEMPLATES / "layouts" / "_markup" / "render-codeblock-mermaid.html")
    assert "findRE `\\A\\s*(mindmap|architecture)`" in hook and "warnf" in hook and "errorf" not in hook, "a warning, so a host's build goes on"
    assert 'hasPrefix (site.Params.vendor.mermaid.npm | default "") "@mermaid-js/tiny@"' in hook, "the whole of Mermaid draws them, and gets no warning"


def test_the_site_finds_each_input_through_a_mount_and_takes_no_setting_for_it():
    """A mount whose source is missing mounts nothing, so each of these appears on a site only where the repository has it."""
    mounts = {m["source"]: m["target"] for m in tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["module"]["mounts"]}
    for source, target in {
        "../README.md": "assets/readme/README.md",
        "../SPEC.md": "assets/spec/SPEC.md",
        "../docs": "static/docs",
        "../.assets": "static/assets",
        "../CHANGELOG.md": "assets/changelog/CHANGELOG.md",
        "../.lokf/knowledge": "static/knowledge",
        "generated/schema": "assets/gendoc",
        "../.github/workflows/knowledge-federation.yaml": "assets/host/knowledge-federation.yaml",
        "../.lokf/ingest.lock.yaml": "assets/ingest/ingest.lock.yaml",
        "generated/browse": "static/browse",
        "generated/exhibit": "static/exhibit/pages",
    }.items():
        assert mounts.get(source) == target, source
    assert 'resources.Get "readme/README.md"' in read(SITE_TEMPLATES / "content" / "_content.gotmpl"), "the README is read as data, as the docs are"
    assert 'resources.Get "spec/SPEC.md"' in read(SITE_TEMPLATES / "content" / "_content.gotmpl"), "and so is a root SPEC.md"
    assert 'resources.Match "docs/**.md"' in read(SITE_TEMPLATES / "content" / "docs" / "_content.gotmpl")
    assert 'resources.Get "host/knowledge-federation.yaml"' in read(SITE_TEMPLATES / "layouts" / "graph.html")
    prepare = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    assert 'for model in ${linkml:+"$root/$linkml"/src/*/schema/*.yaml} "$root"/src/*/schema/*.yaml "$root"/.linkml/src/*/schema/*.yaml; do' in prepare, "the schema is looked for in site.toml's linkml folder, at the root, then in the .linkml/ sidecar"


def test_a_mount_that_serves_a_repository_folder_names_the_kinds_of_file_it_serves():
    """Each mount lists what it serves, since no list of what a browser runs as a page is complete."""
    config = tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))
    kinds = config["params"]["served"]
    assert kinds == ["avif", "gif", "ico", "jpeg", "jpg", "pdf", "png", "svg", "webp"], "figures and PDF files, and nothing a browser runs as a page"
    served = {m["source"]: m.get("files") for m in config["module"]["mounts"] if m["target"].startswith("static/") and m["source"].startswith("../")}
    dots = ["! .**", "! **/.**"]
    assert served == {
        "../.assets": [*dots, "**.{%s}" % ",".join(kinds), "**/"],
        "../docs": [*dots, "**.{%s}" % ",".join(kinds), "**/"],
        "../.lokf/knowledge": [*dots, "**.md", "**/"],
    }, "each served mount leaves out dot files first, then names what it serves"
    route = read(SITE_TEMPLATES / "layouts" / "_partials" / "route.html")
    assert '{{- $served := in site.Params.served (path.Ext $rel | strings.TrimPrefix "." | lower) -}}' in route
    assert '(hasPrefix $rel ".assets/") $served' in route and '(hasPrefix $rel "docs/") $served (resources.Get $rel)' in route, "a link to a file the site does not serve goes to GitHub"


def test_a_page_sends_no_referrer_and_still_loads_a_remote_image():
    base = read(SITE_TEMPLATES / "layouts" / "baseof.html")
    assert '<meta name="referrer" content="no-referrer">' in base
    assert "img-src 'self' https: data:;" in base, "a README's badges are remote images"


def test_a_source_folder_moves_the_five_root_mounts_and_build_reads_it_last(tmp_path):
    """site.toml's source moves the README, SPEC.md, docs/, the changelog and .assets/ mounts, and no other; Hugo takes the last file's mounts whole."""
    prepare = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    block = prepare[prepare.index('  sed -n \'/^\\[\\[module'):prepare.index('>"$out/source.toml"')]
    hugo = tmp_path / "hugo.toml"
    hugo.write_text(read(SITE_TEMPLATES / "hugo.toml"), encoding="utf-8")
    script = f'source=.linkml; here={tmp_path}\n{block.strip()}'
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout
    moved = {m["source"] for m in tomllib.loads(out)["module"]["mounts"]}
    before = {m["source"] for m in tomllib.loads(read(SITE_TEMPLATES / "hugo.toml"))["module"]["mounts"]}
    five = {"../README.md", "../SPEC.md", "../docs", "../CHANGELOG.md", "../.assets"}
    assert moved == (before - five) | {s.replace("../", "../.linkml/", 1) for s in five}, moved ^ before
    build = read(SITE_TEMPLATES / "scripts" / "build.sh")
    assert build.index("scripts/prepare.sh") < build.index("config=$config,generated/source.toml") < build.index('hugo=("${tool[@]}" hugo --config "$config")')


def test_the_home_page_names_its_part_as_any_page_of_the_guide_does_and_has_no_buttons():
    """The navigation lists both parts, so the home page opens with the line every page of the guide has, then the README."""
    layouts = SITE_TEMPLATES / "layouts"
    home = read(layouts / "home.html")
    assert '  </details>\n  {{- end }}\n  {{- with partial "content.html" . }}' in home, "the README follows the schema's lead"
    assert "button" not in home and "actions" not in home, "the page has no buttons of its own"
    assert '<li><a href="{{ .RelPermalink }}"><b>{{ $n }}</b> <span>{{ cond (eq $n 1) (.Title | singularize) .Title | lower }}</span></a></li>' in home, "each count of the schema's lead links the page of its kind"
    assert '<details class="hero" open data-pagefind-ignore>\n    <summary class="eyebrow">On exhibit · LinkML schema</summary>' in home, "the lead is open until a reader folds it away"
    script = read(SITE_TEMPLATES / "assets" / "js" / "site.js")
    assert 'exhibit.open = prefs.exhibit !== "closed";' in script and 'prefs.exhibit = exhibit.open ? "open" : "closed";\n      savePrefs();' in script, "and stays as the reader left it"
    base = read(layouts / "baseof.html")
    assert '{{- if in (slice "guide" "bundle") $part }}\n      <p class="wing" data-pagefind-ignore>' in base, "the home page has the line too"
    assert '{{ if .IsHome }}<span class="wing__name">Guide</span>{{ else }}<a href="{{ "" | relURL }}">Guide</a>{{ end }} <span>The repository in its own words.</span>' in base, "the home page does not link itself"
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    assert '.prose > picture > img[align="right"], .prose > img[align="right"] { margin-right: max(0px, 100% - 46rem); }' in css, "a README's logo ends where its words do"


def test_the_quick_start_is_a_line_of_the_guide_s_part_drawn_only_where_one_is_found():
    """Nothing sets it: a docs page of that name, or the first heading that says so, in the install page, then any docs page, then the README."""
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    quick = read(partials / "quick-start.html")
    assert '{{- range slice "/docs/quick-start" "/docs/quickstart" "/docs/getting-started" -}}' in quick
    assert '{{- range $id := slice "quick-start" "quickstart" "getting-started" "get-started" -}}' in quick
    assert quick.index('site.GetPage "/docs/install"') < quick.index('where site.RegularPages "Section" "docs"') < quick.index("| append site.Home"), "the install page first, the README last"
    assert quick.rstrip().endswith("{{- return $quick -}}")
    sidebar = read(partials / "sidebar.html")
    line = '    <li><a href="{{ "" | relURL }}">Home</a></li>\n    {{- with partialCached "quick-start.html" "quick" }}\n    <li class="nav-start"><a href="{{ . }}">{{ partial "icon.html" "start" }}Quick start</a></li>\n    {{- end }}\n'
    assert line in sidebar, "its line is right under Home, and is not drawn where none is found"
    assert ".sidebar :is(.nav-start, .nav-graph) a {" in read(SITE_TEMPLATES / "assets" / "css" / "site.css"), "it has the emphasis the bundle's graph has"
    assert '"start" "M13 3' in read(partials / "icon.html")
    script = read(SITE_TEMPLATES / "assets" / "js" / "site.js")
    assert 'const links = [...document.querySelectorAll("#nav a")].filter((a) => !a.hash);' in script, "a quick start that is a heading of a page is never marked as the current page"


def test_a_closed_part_of_the_navigation_says_what_it_holds():
    """Each part's heading says under its name what the part holds, while the part is closed. Open, its lines show it, and the page says it above its title."""
    sidebar = read(SITE_TEMPLATES / "layouts" / "_partials" / "sidebar.html")
    assert re.findall(r'<summary>\{\{ partial "icon.html" "(\w+)" \}\}([\w ]+)<span class="section__lead">([^<]+)</span></summary>', sidebar) == [
        ("guide", "Guide", "The repository in its own words."),
        ("schema", "Schema", "The LinkML schema, element by element."),
        ("bundle", "Knowledge bundle", '{{ $total }} {{ cond (eq $total 1) "concept" "concepts" }} about the repository, each labelled with who has checked it.'),
    ]
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    assert ".section[open] .section__lead { display: none; }" in css


def test_each_button_of_the_header_is_a_sign_with_its_word():
    """A small drawing over its word, and the Display button stays hidden until the script shows it."""
    base = read(SITE_TEMPLATES / "layouts" / "baseof.html")
    assert '<button class="top__button" type="button" popovertarget="prefs" id="prefs-open" hidden>{{ partial "icon.html" "display" }}Display</button>' in base
    assert '<a class="top__button top__menu" href="#nav">{{ partial "icon.html" "menu" }}Menu</a>' in base
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    assert ".top__button[hidden] { display: none; }" in css, "the sign's own display would otherwise undo the hidden attribute"
    assert css.index(".top__button {") < css.index(".top__menu, .sidebar__close { display: none; }") < css.index(".top__menu { display: inline-grid; }"), "the menu's sign is drawn on a narrow screen alone"
    assert ".top__button:has(+ :popover-open) .icon {" in css, "the Display sign's tile is filled while its menu is open"
    icons = read(SITE_TEMPLATES / "layouts" / "_partials" / "icon.html")
    assert '"display" "M12 8a4' in icons and '"menu" "M4 7h16' in icons


def test_the_home_page_leads_on_to_the_first_docs_page():
    """The home page is the first page of the guide's reading order, and a page with none before or after it has no pager."""
    pager = read(SITE_TEMPLATES / "layouts" / "_partials" / "pager.html")
    assert "{{- else if or .IsHome .Params.docName -}}\n  {{- $list = slice site.Home -}}" in pager
    assert '{{- if or $prev $next }}\n<nav class="pager"' in pager, "a home page with no docs page after it has no empty landmark"
    assert '{{ if .IsHome }}Home{{ else }}{{ partial "title.html" . }}{{ end }}' in pager, "the first docs page names it as the navigation does"


def test_the_site_links_back_to_the_repository_from_the_header_and_the_narrow_menu():
    """The header's sign is hidden on a narrow screen, so the menu there has a line for the repository."""
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    assert '{{- return cond (strings.Contains (site.Params.repo | default "") "//github.com/") "GitHub" "Repository" -}}' in read(partials / "forge.html"), "another forge is named by a plain word"
    assert '<a class="top__button top__github" href="{{ site.Params.repo }}">{{ partial "icon.html" "repo" }}{{ partialCached "forge.html" "forge" }}</a>' in read(SITE_TEMPLATES / "layouts" / "baseof.html")
    sidebar = read(partials / "sidebar.html")
    assert sidebar.rstrip().endswith('{{- with site.Params.repo }}\n<a class="section--link section--repo" href="{{ . }}">{{ partial "icon.html" "repo" }}{{ partialCached "forge.html" "forge" }}</a>\n{{- end }}'), "the menu names the forge as the header does"
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    hidden, narrow = css.index(".sidebar a.section--repo { display: none; }"), css.index("@media (max-width: 56rem)")
    assert hidden < narrow < css.index(".sidebar a.section--repo { display: flex; }") and css.index(".top__github { display: none; }") > narrow, "the menu shows it exactly where the header hides its own"
    assert '"repo" "M6 3v12' in read(partials / "icon.html")


def test_a_card_s_last_check_is_its_latest_by_time():
    """Last checked names the check with the latest time, whatever its place in the file, and two checks in one second compare by their fraction, as the report script compares them. The smoke test builds the card."""
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    card = read(partials / "concept-card.html")
    assert '{{- range $checks }}{{ $time := partial "event-time.html" .at }}{{ if gt $time $when }}{{ $when = $time }}{{ $latest = . }}{{ end }}{{ end -}}' in card, "the card takes the last check in the file"
    assert "{{- with $latest }}Last checked {{ substr .at 0 10 }} by" in card
    assert '.UTC.Format "2006-01-02T15:04:05.000000Z"' in read(partials / "event-time.html"), "a time is cut to the second, so of two checks in one second the first in the file wins"


def test_the_site_reads_the_domain_vocabulary_under_the_name_it_had_before():
    """A domain host moves from domain.yaml to catalogue.yaml by hand, and its site shows the vocabulary before the move as after it."""
    site = WEBSITE_TEMPLATES / "website"
    assert 'for model in "$root/.lokf/schema/catalogue.yaml" "$root/.lokf/schema/domain.yaml" "$core"; do' in read(site / "scripts" / "prepare.sh"), "prepare.sh passes over domain.yaml"
    assert '"domain" (in (slice ".lokf/schema/catalogue.yaml" ".lokf/schema/domain.yaml") $path)' in read(site / "layouts" / "_partials" / "schema-file.html"), "the schema's page calls domain.yaml LOKF core"


def test_the_schema_the_bundle_is_written_in_is_a_line_of_the_bundle_s_part():
    """LOKF core or a domain vocabulary, shown where the repository has no schema of its own, has no part of the navigation and no button."""
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    sidebar = read(partials / "sidebar.html")
    assert '{{- $core := resources.Get "gendoc/core.txt" -}}\n{{- with and (not $core) (site.GetPage "/schema") }}\n<details class="section" data-part="schema"' in sidebar, "the Schema part is for a schema of the repository's own"
    line = '    {{- if $core }}{{ with site.GetPage "/schema" }}\n    <li><a href="{{ .RelPermalink }}">Bundle schema</a></li>\n    {{- end }}{{ end }}\n'
    assert sidebar.index('<details class="section" data-part="bundle"') < sidebar.index(line) < sidebar.index("{{- range .Sections.ByTitle }}"), "its line is among the bundle's own pages"
    key = read(partials / "nav-key.html")
    core = '{{- else if and .Params.schemaKind (resources.Get "gendoc/core.txt") }}{{ $key = "bundle" -}}'
    assert key.index(core) < key.index('{{- else if .Params.schemaKind }}{{ $key = printf "schema:%s" .Params.schemaKind -}}'), "its pages open the bundle's part"
    base = read(SITE_TEMPLATES / "layouts" / "baseof.html")
    assert '{{- if and .Params.schemaKind (ne .Params.schemaKind "schema") (resources.Get "gendoc/core.txt") }}{{ with site.GetPage "/schema" }}{{ $retells = .RelPermalink }}{{ end }}{{ end }}' in base, "an element's page marks that line"
    assert '<span>{{ if .Params.schemaKind }}The schema its concepts are written in.{{ else }}Concepts about the repository' in base, "its pages say they are the schema, not concepts"


def test_a_page_says_which_part_of_the_site_it_is_in_and_the_bundle_has_its_own_colour():
    base = read(SITE_TEMPLATES / "layouts" / "baseof.html")
    assert '{{- $key := partial "nav-key.html" . }}' in base and '<body{{ with $part }} data-part="{{ . }}"{{ end }}>' in base
    assert '{{- partialCached "sidebar.html" (dict "key" $key "part" $part) $key }}' in base, "the navigation is still built once per key"
    assert '{{- $open := .key -}}\n{{- $part := .part -}}\n' in read(SITE_TEMPLATES / "layouts" / "_partials" / "sidebar.html"), "the part is worked out once, in baseof.html"
    assert '{{ if eq .RelPermalink $to }}<span class="wing__name">Knowledge bundle</span>{{ else }}<a href="{{ $to }}">Knowledge bundle</a>{{ end }}' in base, "the bundle's own page does not link itself"
    assert '{{- if in (slice "guide" "bundle") $part }}\n      <p class="wing" data-pagefind-ignore>\n        {{- partial "icon.html" $part }}' in base, "the label is words, so no reader depends on the colour, and search leaves it out"
    sidebar = read(SITE_TEMPLATES / "layouts" / "_partials" / "sidebar.html")
    assert re.findall(r'<details class="section" data-part="([a-z]+)" name="part"', sidebar) == ["guide", "schema", "bundle"]
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    assert '.section[data-part="bundle"], body[data-part="bundle"] :is(.top, main, .aside) { --brand: var(--bundle); --tint: color-mix(in srgb, var(--bundle) 14%, transparent); }' in css
    hidden, narrow = css.index(".wing .icon { display: none;"), css.index("@media (max-width: 56rem)")
    assert hidden < narrow < css.index(".sidebar { display: none; }") < css.index(".wing .icon { display: block; }"), "the line draws its icon only where the navigation, which shows it too, is a menu"
    assert "data-part" not in read(SITE_TEMPLATES / "scripts" / "clean-html.py"), "a file's raw HTML cannot claim a part: the cleaner keeps no data-part"
    assert '(hasPrefix .Path "/browse") (eq .Kind "404")) }}{{ $key = "guide" -}}' in read(SITE_TEMPLATES / "layouts" / "_partials" / "nav-key.html"), "the page for a missing address is in no part, so it names none"


def test_a_root_spec_md_is_a_page_of_the_guide_and_nothing_names_it_where_it_is_missing():
    """The adapter adds /spec/ only where the mount finds SPEC.md, and each part that names the page asks for it first."""
    adapter = read(SITE_TEMPLATES / "content" / "_content.gotmpl")
    found = adapter.index('{{- with resources.Get "spec/SPEC.md" -}}')
    added = adapter.index('{{- $.AddPage (dict "kind" "page" "path" "spec" "title" (or $title "Specification")')
    assert found < added < adapter.index("{{- end -}}", found), "the page is added only where the file is"
    assert '"params" (dict "repoPath" (path.Join (strings.Trim (site.Params.source | default "") "/") "SPEC.md"))' in adapter, "its links resolve from the file, and a link to the file finds the page"
    assert "transform.Unmarshal" not in adapter[: adapter.index("$redirects")], "neither the README's frontmatter nor SPEC.md's reaches Hugo"
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    assert '{{- with site.GetPage "/spec" }}{{ if eq (partial "site-path.html" (partial "repo-path.html" .)) "SPEC.md" }}{{ $out = . }}{{ end }}{{ end -}}' in read(partials / "spec.html"), "a redirect from an old address /spec/ is not the specification's page"
    assert '{{ else if and (eq .Path "/spec") (eq $rel "SPEC.md") }}{{ $at = "spec.md" }}' in read(partials / "markdown-file.html"), "its Markdown is served at spec.md"
    assert '{{ if or (hasPrefix $rel "docs/") (eq $rel "SPEC.md") }}' in read(SITE_TEMPLATES / "layouts" / "page.html"), "it has a docs page's Edit link"
    sidebar = read(partials / "sidebar.html")
    line = '    {{- with partialCached "spec.html" "spec" }}\n    <li><a href="{{ .RelPermalink }}">Specification</a></li>\n    {{- end }}\n'
    assert sidebar.index('<li class="nav-start">') < sidebar.index(line) < sidebar.index('{{- with site.GetPage "/docs" }}'), "its line is under Home and the quick start, above the docs"
    assert '{{- else if not (or (hasPrefix .Path "/changelog") (hasPrefix .Path "/browse") (eq .Kind "404")) }}{{ $key = "guide" -}}' in read(partials / "nav-key.html"), "its page opens the guide"
    llms = read(SITE_TEMPLATES / "layouts" / "home.llms.txt")
    assert '{{- with partialCached "spec.html" "spec" }}{{ $s := . }}{{ with partialCached "markdown-file.html" $s $s.RelPermalink }}\n- [{{ $s.Title }}]({{ .Permalink }}){{ end }}{{ end }}' in llms, "llms.txt lists its Markdown as a docs page's"
    workflow = read(WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml")
    assert workflow.count('      - "SPEC.md"') == 2, "a push and a pull request that change it both build the site"


def test_the_concept_card_reads_one_value_where_a_list_is_usual():
    """OKF 0.3, section 11.2: one item is a list of one. A `tags` of plain text stopped the whole build, since Hugo's range does not go over text, and a number printed that many chips. An event counts as the report script counts it."""
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    card = read(partials / "concept-card.html")
    for page in (card, read(partials / "levels.html")):
        assert "{{ if not (reflect.IsSlice $tags) }}{{ $tags = slice $tags }}{{ end" in page and "range $c.tags" not in page, "tags of plain text are one tag"
    assert "{{- if not (reflect.IsSlice $sources) }}{{ $sources = slice $sources }}{{ end }}" in card, "one source is a list of one"
    actor = re.search(r"\(findRE `([^`]+)` \(string \.by\)\) \}\}\{\{ \$checks = ", card).group(1)
    assert re.match(actor, "team:finance") and re.match(actor, "acme-agent/2.1") and not re.match(actor, "human:") and not re.match(actor, "ada"), "an event by no actor is no check"
    person = re.search(r"cond \(findRE `([^`]+)` \(string \.by\)", card).group(1)
    assert re.match(person, "human:ada") and not re.match(person, "human:") and not re.match(person, "team:finance"), "only human: with an id is a person"
    assert "{{- if and $kind (index $parts 1) -}}" in read(partials / "actor.html"), "an actor with no id is printed as written"


def test_a_retelling_is_found_by_its_file_name_and_has_no_line_in_the_navigation():
    levels = read(SITE_TEMPLATES / "layouts" / "_partials" / "levels.html")
    pattern = re.search(r"findRESubmatch `(\^\(\.\+\)[^`]+)` \$file", levels).group(1)
    assert re.match(pattern, "docs/architecture.en-simple.md").group(1) == "docs/architecture"
    assert re.match(pattern, "docs/cast/curator.fra-simple.md")
    assert not re.match(pattern, "docs/simple.md") and not re.match(pattern, "docs/architecture.simple.md")
    groups = read(SITE_TEMPLATES / "layouts" / "_partials" / "docs-groups.html")
    assert "(not (index $retold $p.RelPermalink))" in groups, "a retelling is in no group of the navigation"


def test_no_file_frontmatter_reaches_hugo():
    """A docs page or a concept that sets url, draft or layout must change nothing, so each adapter passes frontmatter as data only."""
    for section in ("docs", "knowledge"):
        adapter = read(SITE_TEMPLATES / "content" / section / "_content.gotmpl")
        assert "$.AddPage (merge $page (dict" in adapter
        assert not re.search(r"AddPage \(merge \$page \$fm|merge \$fm ", adapter), section
    assert 'target = "content/docs"' not in read(SITE_TEMPLATES / "hugo.toml"), "a mounted docs file would be read with its own frontmatter"


def test_the_workflows_and_the_sync_look_in_either_folder():
    website = read(WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml")
    assert 'if [ -f ktl-website/site.toml ]; then echo "dir=ktl-website" >> "$GITHUB_OUTPUT"; else echo "dir=website" >> "$GITHUB_OUTPUT"; fi' in website
    assert "path: ${{ steps.site.outputs.dir }}/dist" in website
    assert website.count('      - "ktl-website/**"') == 2, "a push and a pull request both start it"
    assert website.count('      - "**/exhibit.json"') == 2, "and both build the site for a change to an exhibit's card"
    assert website == read(REPO / ".github" / "workflows" / "knowledge-website.yaml")
    assert "setup-node" not in website and not re.search(r"^\s*(- )?(run: )?(npm|npx) ", website, re.M), "the workflow installs no Node.js and runs no npm itself: build.sh's vendor.sh runs the runner's npm"
    federation = read(TEMPLATES / "github" / "knowledge-federation.yaml")
    assert "hashFiles('website/site.toml', 'ktl-website/site.toml') != ''" in federation
    assert "if [ -d ktl-website/dist ]; then dist=ktl-website/dist; elif [ -d website/dist ]; then dist=website/dist;" in federation
    sync = read(TEMPLATES / "scripts" / "knowledge-sync.sh")
    assert "for o in ktl-website website; do" in sync, "the sync takes ktl-website/ first, as the website workflow does"


def test_both_workflows_that_build_the_site_install_the_just_the_sidecar_pins():
    """A browseBuild that runs just fails where just is missing, so the federation workflow, a domain host's one site build, installs it as the website workflow does."""
    pin = re.search(r'"rust-just==([0-9.]+)"', read(TEMPLATES / "pyproject.toml")).group(1)
    for workflow in (WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml", TEMPLATES / "github" / "knowledge-federation.yaml"):
        text = read(workflow)
        assert "/scripts/site-values.py\" \"$" in text and "| sed -n 's/^browseBuild=//p')\"" in text and 'case "$build" in' in text, f"{workflow.name} reads browseBuild as TOML"
        assert "grep -q '^browseBuild" not in text, workflow.name
        assert 'ln -sf "$PWD/.lokf/.venv/bin/just" "$HOME/.local/bin/just"' in text, workflow.name
        assert f"uv tool install rust-just=={pin}" in text, workflow.name
        assert text.index("Install just, when the") < text.index("/scripts/build.sh"), f"{workflow.name} installs just after the build"


def test_the_workspace_folder_is_the_one_the_federation_workflow_serves():
    """The graph page fetches workspace/graph.json, so the workflow copies the snapshot to workspace/ under the site, and the page names that address."""
    workflow = read(TEMPLATES / "github" / "knowledge-federation.yaml")
    assert 'cp -R snapshot "$dist/workspace"' in workflow
    assert '/workspace"' in read(TEMPLATES / "scripts" / "knowledge-federate.py")
    assert 'data-workspace="{{ "workspace/graph.json" | relURL }}"' in read(SITE_TEMPLATES / "layouts" / "graph.html")


def test_the_federation_reads_the_site_s_address_from_site_toml_in_either_folder(tmp_path):
    script = f"import sys, pathlib; sys.path.insert(0, {str(TEMPLATES / 'scripts')!r}); import importlib.util\n" \
             f"spec = importlib.util.spec_from_file_location('federate', {str(TEMPLATES / 'scripts' / 'knowledge-federate.py')!r})\n" \
             "source = pathlib.Path(spec.origin).read_text()\n" \
             "start, end = source.index('def public_url('), source.index('def host_schema(')\n" \
             "scope = {'pathlib': pathlib, 're': __import__('re'), 'Failed': SystemExit}\n" \
             "exec('from __future__ import annotations\\n' + source[start:end], scope)\n" \
             "print(scope['public_url'](pathlib.Path(sys.argv[1]), None))\n"
    for folder in ("website", "ktl-website"):
        host = tmp_path / folder
        lay_down(host, folder)
        result = run([sys.executable, "-c", script, str(host)])
        assert result and result.out.strip() == "https://acme.github.io/acme-platform/workspace", (folder, result.out)
    assert run([sys.executable, "-c", script, str(tmp_path)]).out.strip() == "", "a host with no site has no address to give"
    site = tmp_path / "website" / "website" / "site.toml"
    write(site, "# baseURL = \"https://commented.example/\"\nbaseurl = 'https://docs.example.org/'\n[params]\nbaseURL = \"https://params.example/\"\n")
    result = run([sys.executable, "-c", script, str(tmp_path / "website")])
    assert result and result.out.strip() == "https://docs.example.org/workspace", f"the address is the top-level key, in any case and either quote: {result.out}"
    write(site, 'baseURL = "https://docs.example.org/\n')
    result = run([sys.executable, "-c", script, str(tmp_path / "website")])
    assert not result and "website/site.toml cannot be read as TOML" in result.out, result.out


def timetable(host, folder="timetable", pages="dist", **card):
    """An exhibit's finished pages and its card, as a repository holds them."""
    write(host / folder / pages / "index.html", "<!DOCTYPE html><title>Timetable</title><script src=app.js></script>")
    write(host / folder / pages / "stops.html", "<!DOCTYPE html><title>Stops</title>")
    write(host / folder / "exhibit.json", json.dumps({"title": "Bus timetable", "lead": "The next bus from each stop.", "pages": pages, **card}))


def exhibit(host, tmp_path, setting=None):
    """prepare.sh as far as `lokf export`, which it reaches once the exhibit is settled: its output, and the card the home page reads. A setting names the card in site.toml, and "" takes the line out."""
    if not (host / "website").exists():
        write(host / ".lokf" / "knowledge" / "index.md", "---\nbase_iri: https://example.org/knowledge/\n---\n\n# Example\n")
        write(host / ".lokf" / "uv.lock", "version = 1\n")
        lay_down(host)
    site = host / "website"
    if setting is not None:
        text = re.sub(r"(?m)^exhibit = .*\n", "", read(site / "site.toml"))
        write(site / "site.toml", text.replace("[params]\n", f"[params]\nexhibit = {json.dumps(setting)}\n", 1) if setting else text)
    result = prepare(host, tmp_path)
    card = site / "generated" / "exhibit.json"
    return result.out, json.loads(read(card)) if card.is_file() else None


def test_the_home_page_leads_with_the_one_exhibit_the_repository_holds(tmp_path):
    host = tmp_path / "host"
    timetable(host, kind="Web app", counts=[{"number": 12, "label": "stops", "page": "stops.html"}, {"number": 12.5, "label": "minutes apart", "page": "stops.html"}],
              links=[{"label": "plan a trip", "page": "index.html#plan"}])
    write(host / "timetable" / "dist" / ".env", "left=out")
    out, card = exhibit(host, tmp_path)
    assert "stub: lokf export" in out, f"prepare.sh goes on to the export: {out}"
    assert card == {"title": "Bus timetable", "lead": "The next bus from each stop.", "kind": "Web app",
                    "counts": [{"label": "stops", "page": "stops.html", "number": "12"}, {"label": "minutes apart", "page": "stops.html", "number": "12.5"}],
                    "links": [{"label": "plan a trip", "page": "index.html#plan"}]}
    served = host / "website" / "generated" / "exhibit"
    assert sorted(p.name for p in served.iterdir()) == ["index.html", "stops.html"], "the pages are served, and no dot file"
    home = read(SITE_TEMPLATES / "layouts" / "home.html")
    assert home.index('{{- with site.GetPage "/exhibit" }}') < home.index('{{- else with and (not (resources.Get "gendoc/core.txt")) (site.GetPage "/schema") }}'), "the schema leads where there is no exhibit"
    assert "generated/exhibit.json" not in home, "the home page reads the card from the exhibit's page, which the adapter makes of it"


def test_a_repository_with_no_exhibit_or_with_exhibit_none_leads_as_before(tmp_path):
    host = tmp_path / "host"
    out, card = exhibit(host, tmp_path)
    assert card is None and "exhibit" not in out and "stub: lokf export" in out, out
    timetable(host)
    assert exhibit(host, tmp_path)[1], "the card is the signal"
    out, card = exhibit(host, tmp_path, "none")
    assert card is None and "stub: lokf export" in out, out


def test_with_two_cards_the_home_page_leads_with_the_one_site_toml_names(tmp_path):
    host = tmp_path / "host"
    timetable(host)
    timetable(host, "tides", title="Tide table")
    out, card = exhibit(host, tmp_path)
    assert card is None and "tides/exhibit.json and timetable/exhibit.json are each the card of an exhibit" in out and "stub: lokf export" in out, out
    out, card = exhibit(host, tmp_path, "tides/exhibit.json")
    assert card["title"] == "Tide table", out
    out, card = exhibit(host, tmp_path, "gone/exhibit.json")
    assert card is None and "names gone/exhibit.json, which is no file of the repository" in out and "stub: lokf export" not in out, out


def test_the_search_reads_any_file_name_and_passes_over_a_card_whose_path_is_not_one_line(tmp_path):
    host = tmp_path / "host"
    timetable(host)
    timetable(host, "time\ntable")
    write(host / "docs" / "guide.md", "# Guide\n")
    open(os.path.join(os.fsencode(host / "docs"), b"caf\xe9.txt"), "wb").close()
    assert run(["git", "init", "-q", str(host)])
    out, card = exhibit(host, tmp_path)
    assert card and card["title"] == "Bus timetable" and "UnicodeDecodeError" not in out, out
    assert "prepare.sh: time\\ntable/exhibit.json holds a line break or a byte that is not text in its path" in out, out


def test_the_search_passes_over_a_file_of_the_card_s_name_that_is_no_card(tmp_path):
    host = tmp_path / "host"
    timetable(host)
    write(host / "data" / "exhibit.json", "[]")
    write(host / "tests" / "data" / "exhibit.json", json.dumps({"name": "a record"}))
    write(host / "fixtures" / "exhibit.json", "{")
    write(tmp_path / "outside" / "exhibit.json", json.dumps({"title": "Outside", "lead": "Not the repository's."}))
    (host / "linked").mkdir()
    (host / "linked" / "exhibit.json").symlink_to(tmp_path / "outside" / "exhibit.json")
    out, card = exhibit(host, tmp_path)
    assert card and card["title"] == "Bus timetable" and "each the card" not in out, out
    for name, why in (("data/exhibit.json", "is no JSON object that gives a title, a lead, pages or a build"), ("tests/data/exhibit.json", "is no JSON object that gives"),
                      ("fixtures/exhibit.json", "cannot be read as JSON"), ("linked/exhibit.json", "is a symbolic link that leads out of the repository")):
        assert f"prepare.sh: {name} {why}" in out and "name it as exhibit in site.toml to have the build check it" in out, f"{name}: {out}"


def test_the_build_names_each_page_of_the_exhibit_that_loads_code_from_another_site(tmp_path):
    host = tmp_path / "host"
    timetable(host)
    write(host / "timetable" / "dist" / "index.html", '<script src="app.js"></script><script src=" https://cdn.example.net/lib.js"></script>'
          '<link rel="stylesheet" href="//fonts.example.com/a.css"><link rel="icon" href="https://example.org/icon.png">'
          '<style>@import url("https://fonts.example.com/b.css");</style><script src="\\\\cdn.example.net/c.js"></script>')
    write(host / "timetable" / "dist" / "app.css", "@import 'local.css';\n@import url(https://fonts.example.com/d.css);\n")
    out, card = exhibit(host, tmp_path)
    assert card and "the exhibit's pages load code from another site, which then learns the address of each reader who opens them" in out and "stub: lokf export" in out, out
    found = [line.strip() for line in out.splitlines() if " loads " in line]
    assert found == ["app.css loads https://fonts.example.com/d.css", "index.html loads https://cdn.example.net/lib.js", "index.html loads //fonts.example.com/a.css",
                     "index.html loads https://fonts.example.com/b.css", "index.html loads \\\\cdn.example.net/c.js"], out


def test_a_card_among_another_card_s_pages_is_no_second_exhibit(tmp_path):
    """Pages a repository commits may hold the card their build wrote."""
    host = tmp_path / "host"
    timetable(host)
    write(host / "timetable" / "dist" / "exhibit.json", json.dumps({"lead": "Written by the build."}))
    out, card = exhibit(host, tmp_path)
    assert card and card["title"] == "Bus timetable" and card["lead"] == "Written by the build." and "each the card" not in out, out


def test_a_card_git_ignores_among_committed_pages_is_not_read(tmp_path):
    """A card among the pages gives fresher values only as one of the files served, so a link git ignores there, which may lead out of the repository, is never read."""
    host = tmp_path / "host"
    timetable(host)
    write(tmp_path / "elsewhere.json", json.dumps({"lead": "From outside the repository."}))
    (host / "timetable" / "dist" / "exhibit.json").symlink_to(tmp_path / "elsewhere.json")
    write(host / ".gitignore", "timetable/dist/exhibit.json\n")
    assert run(["git", "init", "-q", str(host)]) and run(["git", "-C", str(host), "add", "timetable", ".gitignore"])
    out, card = exhibit(host, tmp_path)
    assert card and card["lead"] == "The next bus from each stop." and "exhibit.json" not in served(host), out


def test_a_decimal_count_is_shown_as_the_card_writes_it(tmp_path):
    host = tmp_path / "host"
    timetable(host)
    counts = '[{"number": 12.50, "label": "minutes apart", "page": "stops.html"}, {"number": %s, "label": "trips", "page": "stops.html"}]'
    write(host / "timetable" / "exhibit.json", '{"title": "Bus timetable", "lead": "The next bus.", "pages": "dist", "counts": %s}' % (counts % "1E3"))
    out, card = exhibit(host, tmp_path)
    assert card and [count["number"] for count in card["counts"]] == ["12.50", "1E3"], out
    write(host / "timetable" / "exhibit.json", '{"title": "Bus timetable", "lead": "The next bus.", "pages": "dist", "counts": %s}' % (counts % "1e400"))
    out, card = exhibit(host, tmp_path)
    assert card is None and "needs a number for trips" in out, f"a number past what a float holds is no count: {out}"


def served(host):
    folder = host / "website" / "generated" / "exhibit"
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())


def test_of_pages_git_holds_the_site_serves_none_that_git_ignores_and_no_node_modules(tmp_path):
    """A card may lie among committed pages, and the build never runs then, so a file git ignores there is no page."""
    host = tmp_path / "host"
    write(host / "planner" / "exhibit.json", json.dumps({"title": "Planner", "lead": "Plan an upgrade."}))
    for page in ("index.html", "steps.html", "package.json"):
        write(host / "planner" / page, "<title>Planner</title>")
    write(host / "planner" / "config.local.json", "{}")
    write(host / "planner" / "node_modules" / "pkg" / "test.html", "<script>alert(1)</script>")
    (host / "planner" / "node_modules" / "pkg" / "self").symlink_to(host / "planner")
    write(host / "planner" / ".cache" / "kept", "x")
    (host / "planner" / ".cache" / "link").symlink_to(tmp_path)
    write(host / ".gitignore", "config.local.json\nnode_modules/\n")
    assert run(["git", "init", "-q", str(host)]) and run(["git", "-C", str(host), "add", "planner", ".gitignore"])
    out, card = exhibit(host, tmp_path)
    assert card and served(host) == ["exhibit.json", "index.html", "package.json", "steps.html"], out
    timetable(host, "tides")
    write(host / "tides" / "dist" / "node_modules" / "pkg" / "test.html", "<script>alert(1)</script>")
    write(host / ".gitignore", "config.local.json\nnode_modules/\ndist/\n")
    out, card = exhibit(host, tmp_path, "tides/exhibit.json")
    assert card and served(host) == ["index.html", "stops.html"], f"pages a build writes, which git ignores, are served but for node_modules: {out}"


def test_a_card_s_build_writes_the_pages_and_may_write_fresher_values(tmp_path):
    """The build runs for the card site.toml names alone: a card the search found could sit in a vendored folder, and its command would run on the runner."""
    host = tmp_path / "host"
    write(host / "timetable" / "exhibit.json", json.dumps({"pages": "dist", "build": "bash make.sh"}))
    write(host / "timetable" / "make.sh", """mkdir -p dist && echo made >> ../runs && echo '<title>Made</title>' > dist/index.html
echo '{"title": "Made", "lead": "By its build.", "pages": "/etc", "counts": [{"number": "1,200", "label": "trips", "page": "./"}]}' > dist/exhibit.json
""")
    write(host / ".gitignore", "dist/\n")
    assert run(["git", "init", "-q", str(host)])
    out, card = exhibit(host, tmp_path)
    assert card is None and not (host / "runs").exists(), f"a found card's build ran: {out}"
    assert ('prepare.sh: the exhibit\'s card timetable/exhibit.json gives a build command, which the site runs for the card site.toml names alone: '
            'add exhibit = "timetable/exhibit.json" under [params] in website/site.toml to build and show it, or exhibit = "none" to leave the exhibit out') in out, out
    out, card = exhibit(host, tmp_path, "timetable/exhibit.json")
    assert "building the exhibit of timetable/exhibit.json with `bash make.sh`" in out, out
    assert card == {"title": "Made", "lead": "By its build.", "kind": "", "counts": [{"label": "trips", "page": "./", "number": "1,200"}], "links": []}, out
    out, card = exhibit(host, tmp_path, "timetable/exhibit.json")
    assert card and read(host / "runs") == "made\n", "pages that are there are not built again"
    out, card = exhibit(host, tmp_path, "")
    assert card and read(host / "runs") == "made\n", "a found card whose pages are there is shown without a build, and the ignored copy of the card is no second signal"


def demo(host):
    """A card in docs/ whose build writes its pages outside the folder, and a package with a README and a script-bearing SVG beside the card."""
    write(host / "docs" / "demo" / "exhibit.json", json.dumps({"title": "Demo", "lead": "A demo.", "pages": "../../demo-site", "build": "bash make.sh"}))
    write(host / "docs" / "demo" / "make.sh", f"""mkdir -p ../../demo-site node_modules/pkg && echo '<title>Demo</title>' > ../../demo-site/index.html
echo '# A package' > node_modules/pkg/README.md && echo '{ACTIVE_SVG["UPPER.SVG"][0]}' > node_modules/pkg/x.svg
""")


def test_an_exhibit_s_build_that_writes_into_a_folder_the_site_serves_stops_the_build(tmp_path):
    host = tmp_path / "host"
    demo(host)
    write(host / ".gitignore", "node_modules/\ndemo-site/\n")
    assert run(["git", "init", "-q", str(host)])
    write(host / "docs" / "draft.md", "# A page nobody has committed yet\n")
    out, card = exhibit(host, tmp_path, "docs/demo/exhibit.json")
    assert card is None and "the exhibit's build for docs/demo/exhibit.json changed what the site reads from the disk" in out, out
    assert "  docs/demo/node_modules/pkg/README.md\n  docs/demo/node_modules/pkg/x.svg\n" in out and "draft.md" not in out and "stub: lokf export" not in out, out
    assert "have the build write outside docs/, .assets/, .lokf/knowledge/ and website/, or commit the files it writes" in out, out


def guard(host, steps):
    """prepare.sh's check on a build, run around the shell steps given in place of one, at the host's root."""
    script = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    found = re.search(r"(?ms)^served=\(.*?\n^unwritten\(\) \{.*?\n^\}\n", script)
    assert found, "prepare.sh keeps the check on a build in one place"
    body = found.group(0) + f'before=$(seen)\n{steps}\nunwritten "\\`make data\\`" "$before"\necho "went on"\n'
    return run(["bash", "-c", body], cwd=host, env={"root": str(host), "src_root": str(host), "source": "", "here": str(host / "website")})


def test_the_data_s_build_that_writes_into_a_folder_the_site_serves_stops_the_build(tmp_path):
    """The data's browseBuild runs after the SVG check, so a file it writes in docs/, .assets/ or the bundle would be served unchecked: prepare.sh stops, as it does for an exhibit's build."""
    script = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    assert re.search(r'before=\$\(seen\)\n *\(cd "\$root" && bash -c "\$build"\)\n *unwritten ', script), "the data's build is checked"
    assert re.search(r'before=\$\(seen\)\n.*\n *\(cd "\$root/\$\(dirname "\$card"\)" && bash -c "\$build"\)\n *unwritten ', script), "and the exhibit's"
    host = tmp_path / "host"
    write(host / "docs" / "index.md", "# Docs\n")
    write(host / ".gitignore", "data/\n")
    assert run(["git", "init", "-q", str(host)])
    result = guard(host, 'mkdir -p data docs/charts && touch data/a.db && echo "<svg/>" > docs/charts/x.svg')
    assert result.rc == 1 and "went on" not in result.out, result.out
    assert "prepare.sh: `make data` changed what the site reads from the disk" in result.out and "  docs/charts/x.svg\n" in result.out and "a.db" not in result.out, result.out
    quiet = guard(host, "touch data/b.db")
    assert quiet.rc == 0 and "went on" in quiet.out, quiet.out


def test_a_build_may_change_no_file_the_site_reads_with_git_or_without(tmp_path):
    """The check lists each file the site reads with a checksum, so it needs no git, and it sees a file written again that git ignores or that was changed already."""
    host = tmp_path / "host"
    write(host / "docs" / "index.md", "# Docs\n")
    write(host / "docs" / "local.md", "# A page git ignores\n")
    write(host / "docs" / "old.md", "# A page the build removes\n")
    write(host / "README.md", "# Example\n")
    write(host / "website" / "static" / "robots.txt", "User-agent: *\n")
    for steps, named in (
        ("echo more >> docs/local.md", "  docs/local.md\n"),
        ("rm docs/old.md", "  docs/old.md\n"),
        ("echo more >> README.md", "  README.md\n"),
        ("echo '<b>x</b>' > website/static/x.html", "  website/static/x.html\n"),
        ("mkdir -p website/generated/knowledge && echo x > website/generated/knowledge/x.html", "  website/generated/knowledge/x.html\n"),
        ("mkdir -p website/layouts && echo x > website/layouts/baseof.html", "  website/layouts/baseof.html\n"),
        ("ln -s /etc/hostname docs/name.md", "  docs/name.md\n"),
        ("echo x > SPEC.md", "  SPEC.md\n"),
    ):
        result = guard(host, steps)
        assert result.rc == 1 and "went on" not in result.out and named in result.out, f"outside git, {steps}: {result.out}"
        run(["rm", "-rf", "website/generated", "website/layouts", "website/static/x.html", "docs/name.md", "SPEC.md"], cwd=host)
    write(host / "docs" / "old.md", "# A page the build removes\n")
    write(host / ".gitignore", "local.md\n")
    assert run(["git", "init", "-q", str(host)]) and run(["git", "-C", str(host), "add", "-A"])
    result = guard(host, "echo more >> docs/local.md")
    assert result.rc == 1 and "  docs/local.md\n" in result.out, f"a file git ignores, written again: {result.out}"
    quiet = guard(host, "touch docs/index.md && mkdir -p build && echo x > build/out.txt && cp README.md README.copy && mv README.copy README.md")
    assert quiet.rc == 0 and "went on" in quiet.out, f"a file written with what it held is no change: {quiet.out}"


def test_the_check_on_a_build_covers_every_source_hugo_mounts():
    """hugo.toml's mounts say what Hugo reads from the disk; a mount added there without a line in prepare.sh would be a folder a build could write into unseen."""
    script = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    listed = re.search(r"(?ms)^disk=\((.*?)\)\n", script)
    assert listed, "prepare.sh lists what the site reads from the disk"
    paths = [p.replace("${source:+$source/}", "").replace("$web/", "website/").removeprefix("./") for p in re.findall(r'"?(\./[^"\s]+)"?', listed.group(1))]
    mounts = re.findall(r'(?m)^source = "([^"]+)"$', read(SITE_TEMPLATES / "hugo.toml"))
    assert len(mounts) > 10, mounts
    for source in mounts:
        path = source[3:] if source.startswith("../") else f"website/{source}"
        assert any(path == listed_path or path.startswith(listed_path + "/") for listed_path in paths), f"hugo.toml mounts {source}, which the check on a build does not read: {paths}"


def test_an_exhibit_s_build_is_held_to_the_rule_outside_git_too(tmp_path):
    """The check reads the files themselves, so a build in a folder that is no git checkout, such as an unpacked archive, is stopped as well, before the SVG check."""
    host = tmp_path / "host"
    demo(host)
    out, card = exhibit(host, tmp_path, "docs/demo/exhibit.json")
    assert card is None and "building the exhibit of docs/demo/exhibit.json" in out, out
    assert "the exhibit's build for docs/demo/exhibit.json changed what the site reads from the disk" in out and "  docs/demo/node_modules/pkg/x.svg\n" in out, out
    assert "holds a script element" not in out and "stub: lokf export" not in out, out


def test_the_search_index_is_built_without_the_exhibit_s_pages(tmp_path):
    """Pagefind takes any page that carries data-pagefind-body, with the filters the page names, and clean-html.py leaves the exhibit's pages as they are. So build.sh moves them aside while the index is built, in each of its three builds."""
    build = read(SITE_TEMPLATES / "scripts" / "build.sh")
    found = re.search(r"(?ms)^index\(\) \{.*?\n^\}\n", build)
    assert found and build.count("python -m pagefind") == 1 and len(re.findall(r"(?m)^    index (dist|\.preview)\b", build)) == 3, "each build makes its index through index()"
    site = tmp_path / "website"
    write(site / "dist" / "index.html", "<main data-pagefind-body></main>")
    write(site / "dist" / "exhibit" / "index.html", "<main data-pagefind-body></main>")
    write(site / "dist" / "exhibit" / "pages" / "index.html", '<main data-pagefind-body data-pagefind-filter="Trust:Confirmed by a person"></main>')
    write(site / "generated" / "aside" / "left.html", "from a build that was stopped")
    stub = 'tool=()\npython() { echo "ran $*"; find dist -name "*.html" | LC_ALL=C sort; return "${FAIL:-0}"; }\n'
    result = run(["bash", "-c", stub + found.group(0) + "index dist --output-path out; echo rc=$?"], cwd=site)
    assert "ran -m pagefind --site dist --output-path out\ndist/exhibit/index.html\ndist/index.html\nrc=0" in result.out, result.out
    assert read(site / "dist" / "exhibit" / "pages" / "index.html") and not (site / "generated" / "aside").exists(), "the pages are back where the site serves them"
    result = run(["bash", "-c", stub + found.group(0) + "index dist; echo rc=$?"], cwd=site, env={"FAIL": "3"})
    assert "rc=3" in result.out and (site / "dist" / "exhibit" / "pages" / "index.html").is_file(), f"and when Pagefind fails: {result.out}"
    shutil.rmtree(site / "dist" / "exhibit" / "pages")
    result = run(["bash", "-c", stub + found.group(0) + "index dist; echo rc=$?"], cwd=site)
    assert "rc=0" in result.out and not (site / "dist" / "exhibit" / "pages").exists(), f"a site with no exhibit is indexed as it is: {result.out}"


def test_a_broken_card_or_one_that_leads_out_of_the_repository_stops_the_build(tmp_path):
    host = tmp_path / "host"
    write(tmp_path / "outside" / "index.html", "<title>Outside</title>")
    for card, why in (
        ({"title": ""}, "needs title as one line of text"),
        ({"lead": None}, "needs lead as one line of text"),
        ({"kind": 3}, "needs kind as one line of text"),
        ({"counts": {"number": 1}}, "needs counts as a list of objects"),
        ({"counts": [{"number": True, "label": "stops", "page": "stops.html"}]}, "needs a number for stops"),
        ({"counts": [{"number": float("inf"), "label": "stops", "page": "stops.html"}]}, "needs a number for stops"),
        ({"links": [{"label": "away", "page": "https://example.org/"}]}, "links https://example.org/, which is no page of the exhibit"),
        ({"links": [{"label": "away", "page": "javascript:alert(1)"}]}, "links javascript:alert(1), which is no page"),
        ({"links": [{"label": "up", "page": "../exhibit.json"}]}, "links ../exhibit.json, which is no page"),
        ({"links": [{"label": "up", "page": "%2e%2e/exhibit.json"}]}, "links %2e%2e/exhibit.json, which is no page"),
        ({"links": [{"label": "gone", "page": "gone.html"}]}, "links gone.html, which is no page"),
        ({"links": [{"label": "nul", "page": "stops%00.html"}]}, "links stops%00.html, which is no page"),
        ({"links": [{"label": "left out", "page": ".cache/old.html"}]}, "links .cache/old.html, which is no page"),
        ({"counts": [{"number": 1, "label": "left out", "page": "node_modules/pkg/"}]}, "links node_modules/pkg/, which is no page"),
        ({"pages": "../../outside"}, "names ../../outside as its pages, which must be a folder inside the repository"),
        ({"pages": str(tmp_path / "outside")}, "as its pages, which must be a folder inside the repository"),
        ({"pages": ".."}, "names .. as its pages, which must be a folder inside the repository and not the whole of it"),
        ({"pages": "empty"}, "has no index.html in timetable/empty"),
    ):
        timetable(host)
        write(host / "timetable" / "dist" / ".cache" / "old.html", "<title>Old</title>")
        write(host / "timetable" / "dist" / "node_modules" / "pkg" / "index.html", "<title>A package</title>")
        write(host / "timetable" / "exhibit.json", json.dumps({"title": "Bus timetable", "lead": "The next bus.", "pages": "dist", **card}))
        out, shown = exhibit(host, tmp_path)
        assert shown is None and f"prepare.sh: the exhibit's card timetable/exhibit.json " in out and why in out and "stub: lokf export" not in out, f"{card}: {out}"
    write(host / "timetable" / "exhibit.json", "{")
    out, shown = exhibit(host, tmp_path, "timetable/exhibit.json")
    assert shown is None and "the exhibit's card timetable/exhibit.json cannot be read as JSON" in out and "stub: lokf export" not in out, out
    timetable(host)
    (host / "timetable" / "dist" / "more").symlink_to(tmp_path / "outside")
    assert "has a symbolic link among its pages, timetable/dist/more" in exhibit(host, tmp_path)[0]
    out, shown = exhibit(host, tmp_path, "../outside/index.html")
    assert shown is None and "names ../outside/index.html, which is no file of the repository" in out, out


def test_the_link_check_wants_the_exhibit_s_pages_there_and_does_not_read_them(tmp_path):
    site = tmp_path / "dist"
    write(site / "index.html", '<a href="/site/exhibit/">x</a><a href="/site/exhibit/#stops.html#late">x</a>')
    write(site / "exhibit" / "index.html", '<iframe src="/site/exhibit/pages/"></iframe>')
    write(site / "exhibit" / "pages" / "index.html", '<a href="#written-by-a-script">x</a>')
    result = check_links(site, "https://example.org/site/")
    assert result.rc == 1 and "exhibit/#stops.html#late names no file of the site" in result.out and "2 pages, 1 broken link(s)" in result.out, result.out
    write(site / "exhibit" / "pages" / "stops.html", "<title>Stops</title>")
    assert check_links(site, "https://example.org/site/"), "a heading a script writes is not looked for"


def test_the_exhibit_has_a_page_a_line_of_the_navigation_and_a_button_in_the_header():
    layouts = SITE_TEMPLATES / "layouts"
    adapter = read(SITE_TEMPLATES / "content" / "_content.gotmpl")
    assert '{{- if os.FileExists "generated/exhibit.json" -}}' in adapter and '"path" "exhibit" "title" $card.title "linkTitle" (or $card.kind $card.title) "layout" "exhibit"' in adapter, "the card's kind names it, else its title"
    sidebar = read(layouts / "_partials" / "sidebar.html")
    line = '{{- with site.GetPage "/exhibit" }}\n<a class="section--link section--exhibit" href="{{ .RelPermalink }}">{{ partial "icon.html" "exhibit" }}{{ .LinkTitle }}</a>\n{{- end }}\n'
    assert '</details>\n' + line + '{{- $core := ' in sidebar and sidebar.index('data-part="guide"') < sidebar.index(line) < sidebar.index('data-part="schema"'), "it has a line of its own below the guide, only where there is one"
    assert '{{- else if eq .Path "/exhibit" }}{{ $key = "exhibit" -}}' in read(layouts / "_partials" / "nav-key.html") and 'data-part="exhibit"' not in sidebar, "it is in no part, so on its page every part is closed"
    base = read(layouts / "baseof.html")
    button = base.index('<a class="top__button top__exhibit" href="{{ .RelPermalink }}"{{ if $exhibit }} aria-current="page"{{ end }}>{{ partial "icon.html" "exhibit" }}<span>{{ .LinkTitle }}</span></a>')
    assert base.index('{{- with site.GetPage "/exhibit" }}') < button < base.index('id="prefs-open"'), "its button comes before Display"
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    assert "  .top__exhibit { display: none; }" in css[css.index("@media (max-width: 56rem)"):], "on a narrow screen the menu alone has it"
    home = read(layouts / "home.html")
    assert '<a href="{{ .RelPermalink }}">{{ .Title }}</a>' in home and '<a href="{{ printf "exhibit/#%s" .page | relURL }}">' in home, "the home page's links open the exhibit in the site's frame"
    assert '"params" (dict "description" $card.lead "kind" $card.kind "counts" $card.counts "links" $card.links)' in adapter, "the page carries the card's values"


def test_the_exhibit_s_page_alone_may_hold_a_frame_and_of_the_exhibit_s_pages_alone():
    layouts = SITE_TEMPLATES / "layouts"
    base = read(layouts / "baseof.html")
    assert """frame-src {{ if $exhibit }}{{ "exhibit/pages/" | absURL }}{{ else }}'none'{{ end }};""" in base and base.count("frame-src") == 1, "not every page of the owner's origin"
    assert base.count("$exhibit :=") == 1 and '{{- $exhibit := eq .Layout "exhibit" }}' in base
    framed = [path.relative_to(layouts).as_posix() for path in layouts.rglob("*.html") if "<iframe" in read(path)]
    assert framed == ["exhibit.html"], framed
    assert '<iframe class="exhibit__frame" src="{{ $pages }}" title="{{ .Title }}"></iframe>' in read(layouts / "exhibit.html")


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_the_exhibit_s_frame_opens_only_a_page_of_the_exhibit_and_the_address_keeps_its_place():
    script = BROWSER + r"""
const first = "https://example.org/site/exhibit/pages/";
const opened = [], kept = [], told = {}, clicks = [];
globalThis.location = new URL("https://example.org/site/exhibit/" + process.env.PLACE);
globalThis.history = { replaceState: (state, title, place) => { kept.push(place); location.href = new URL(place, location).href; } };
// A frame shows its first page once loaded, or the page it was last sent to: its address moves when that page loads, as a browser's does.
const view = { location: { href: process.env.LOADED ? first : "about:blank", replace(href) { opened.push(href); this.sent = href; } }, addEventListener: (type, call) => (told[type] = call),
  getComputedStyle: () => ({ colorScheme: "normal" }), document: { documentElement: { style: {} }, addEventListener: (type, call) => clicks.push(call) } };
const load = () => { view.location.href = view.location.sent ?? first; told.load(); };
const frame = element({ getAttribute: () => "/site/exhibit/pages/", contentWindow: view, contentDocument: { readyState: "complete" }, addEventListener: (type, call) => (told[type] = call) });
document.querySelectorAll = (selector) => (selector === ".exhibit__frame" ? [frame] : []);
document.querySelector = (selector) => (selector === ".exhibit__frame" ? frame : element());
// The page's own elements are named in plain words, as `nav` and `main` are. No page of the exhibit is an element.
const named = document.getElementById;
document.getElementById = (id) => (/^[a-z-]+$/.test(id) ? named(id) : null);
// The parser meeting the frame, which the script watches for from the page's head.
const watching = [];
globalThis.MutationObserver = class { constructor(call) { this.call = call; watching.push(this); } observe() { this.on = true; } disconnect() { this.on = false; } };
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  if (process.env.PARSED) for (const watch of watching.filter((watch) => watch.on)) watch.call([]);
  await tell("window", "DOMContentLoaded");
  // A frame that loaded before the script ran tells of no load.
  if (!process.env.LOADED) load();
  if (process.env.THEN) { location.hash = process.env.THEN; await tell("window", "hashchange"); }
  view.location.href = first + "stops.html#late";
  told.hashchange();
  const link = (href) => { const a = { href, protocol: new URL(href).protocol, target: "" }; clicks.at(-1)({ target: { closest: () => a } }); return a.target; };
  console.log(JSON.stringify({ opened, kept, watched: watching.length, targets: [link(first + "stops.html"), link("https://example.org/site/docs/"), link("mailto:a@example.org")] }));
})();
"""
    site = str(SITE_TEMPLATES / "assets" / "js" / "site.js")
    def at(place, then="", loaded="", parsed=""):
        result = run(["node", "-e", script], env={"SCRIPT": site, "PLACE": place, "THEN": then, "LOADED": loaded, "PARSED": parsed})
        assert result, result.out
        return json.loads(result.out)
    pages = "https://example.org/site/exhibit/pages/"
    for parsed in ("", "yes"):
        assert at("#stops.html", parsed=parsed) == {"opened": [f"{pages}stops.html"], "kept": ["#stops.html#late"], "watched": 1, "targets": ["", "_top", ""]}, (
            "the frame goes to the page the address names once, as the parser meets it or once the page is read, and a link that leaves the exhibit takes the whole window")
        assert at("#index.html?day=2#plan", parsed=parsed)["opened"] == [f"{pages}index.html?day=2#plan"]
        for place in ("", "#", "#//example.com/", "#https://example.com/", "#javascript:alert(1)", "#../", "#../../docs/", "#%2e%2e/%2e%2e/", "#/site/", "#\\\\example.com/", "#data:text/html,x", "#blob:https://example.org/x"):
            assert at(place, parsed=parsed)["opened"] == [], f"{place} opened a page outside the exhibit"
        for own in ("#nav", "#main"):
            assert at(own, parsed=parsed)["opened"] == [] and at("", own, parsed=parsed)["opened"] == [], f"{own} is the menu's link or the skip link, and names no page of the exhibit"
            assert at("#stops.html", own, parsed=parsed)["opened"] == [f"{pages}stops.html"], f"{own} leaves the frame on its page"
    assert at("")["watched"] == 0, "with nothing after the # the script watches for no frame"
    assert at("#nav", loaded="yes")["targets"] == ["", "_top", ""], "a frame that loaded first is listened to where the address opens no page"


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_move_that_leaves_the_exhibit_takes_the_whole_window_and_a_refused_frame_throws_nothing():
    script = BROWSER + r"""
const first = "https://example.org/site/exhibit/pages/";
const told = {}, moves = {}, opened = [];
globalThis.location = new URL("https://example.org/site/exhibit/");
globalThis.history = { replaceState() {} };
const view = { location: { href: first, replace(href) { opened.push(href); } }, addEventListener() {}, getComputedStyle: () => ({ colorScheme: "normal" }),
  navigation: { addEventListener: (type, call) => (moves[type] = call) }, document: { documentElement: { style: {} }, addEventListener() {} } };
const frame = element({ getAttribute: () => "/site/exhibit/pages/", contentWindow: view, contentDocument: { readyState: "complete" }, addEventListener: (type, call) => (told[type] = call) });
document.querySelectorAll = (selector) => (selector === ".exhibit__frame" ? [frame] : []);
const named = document.getElementById;
document.getElementById = (id) => (/^[a-z-]+$/.test(id) ? named(id) : null);
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  const go = (url, extra = {}) => {
    let stopped = false;
    moves.navigate({ cancelable: true, destination: { url }, formData: null, downloadRequest: null, preventDefault: () => (stopped = true), ...extra });
    return stopped;
  };
  const stopped = [go(first + "stops.html"), go("https://example.com/"), go("mailto:a@example.org"), go("https://example.com/send", { formData: {} }),
    go("https://example.com/file.zip", { downloadRequest: "" }), go("https://example.com/", { cancelable: false })];
  const top = location.href;
  // The browser's own page for an address the frame is refused: its address cannot be read, though the frame can still be sent elsewhere.
  view.location = { get href() { throw new Error("SecurityError"); }, replace(href) { opened.push(href); } };
  told.load();
  location.hash = "#stops.html";
  await tell("window", "hashchange");
  console.log(JSON.stringify({ stopped, top, opened }));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": str(SITE_TEMPLATES / "assets" / "js" / "site.js")})
    assert result, result.out
    assert json.loads(result.out) == {"stopped": [False, True, False, False, False, False], "top": "https://example.com/",
                                      "opened": ["https://example.org/site/exhibit/pages/stops.html"]}, result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_page_of_the_exhibit_that_tells_of_its_load_late_is_listened_to_once():
    """The frame's page may be complete when the site's script runs and tell of its load after. A second reading took the scheme the first had set for the page's own, and the Display menu reached the page no more."""
    script = BROWSER + r"""
globalThis.location = new URL("https://example.org/site/exhibit/");
globalThis.history = { replaceState() {} };
globalThis.localStorage = { getItem: () => JSON.stringify({ theme: "dark" }), setItem() {} };
const first = "https://example.org/site/exhibit/pages/";
const told = {};
const html = { style: { colorScheme: "" } };
// A browser's computed value is the inline one once that is set.
const view = { location: { href: first, replace() {} }, addEventListener() {}, getComputedStyle: () => ({ colorScheme: html.style.colorScheme || "light dark" }),
  document: { documentElement: html, addEventListener() {}, readyState: "complete" } };
const frame = element({ getAttribute: () => "/site/exhibit/pages/", contentWindow: view, contentDocument: view.document, addEventListener: (type, call) => (told[type] = call) });
document.querySelectorAll = (selector) => (selector === ".exhibit__frame" ? [frame] : []);
document.querySelector = (selector) => (selector === ".exhibit__frame" ? frame : element());
const inputs = [["theme", "auto"], ["theme", "light"], ["theme", "dark"], ["size", "medium"]].map(([name, value]) => element({ name, value, addEventListener(type, call) { this[type] = call; } }));
const menu = element({ querySelectorAll: (selector) => inputs.filter((input) => selector === "input" || selector.includes(`"${input.name}"`)) });
const named = document.getElementById;
document.getElementById = (id) => (id === "prefs" ? menu : named(id));
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  const seen = [html.style.colorScheme];
  told.load();
  for (const value of ["light", "auto"]) {
    inputs.find((input) => input.value === value).change();
    await settle();
    seen.push(html.style.colorScheme);
  }
  console.log(JSON.stringify(seen));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": str(SITE_TEMPLATES / "assets" / "js" / "site.js")})
    assert result and json.loads(result.out) == ["dark", "light", ""], result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_the_display_menu_s_choice_reaches_a_page_of_the_exhibit_that_offers_both_schemes():
    script = BROWSER + r"""
globalThis.location = new URL("https://example.org/site/exhibit/");
globalThis.history = { replaceState() {} };
globalThis.localStorage = { getItem: () => JSON.stringify({ theme: process.env.THEME }), setItem() {} };
const first = "https://example.org/site/exhibit/pages/";
const told = {};
const html = { style: { colorScheme: process.env.OWN } };
const view = { location: { href: first, replace() {} }, addEventListener() {}, getComputedStyle: () => ({ colorScheme: process.env.DECLARED }),
  document: { documentElement: html, addEventListener() {} } };
const frame = element({ getAttribute: () => "/site/exhibit/pages/", contentWindow: view, contentDocument: view.document, addEventListener: (type, call) => (told[type] = call) });
document.querySelectorAll = (selector) => (selector === ".exhibit__frame" ? [frame] : []);
document.querySelector = (selector) => (selector === ".exhibit__frame" ? frame : element());
// The Display menu, whose inputs the script reads and listens to.
const inputs = [["theme", "auto"], ["theme", "light"], ["theme", "dark"], ["size", "medium"]].map(([name, value]) => element({ name, value, addEventListener(type, call) { this[type] = call; } }));
const menu = element({ querySelectorAll: (selector) => inputs.filter((input) => selector === "input" || selector.includes(`"${input.name}"`)) });
const named = document.getElementById;
document.getElementById = (id) => (id === "prefs" ? menu : named(id));
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  told.load();
  const seen = [html.style.colorScheme];
  for (const value of ["light", "auto"]) {
    inputs.find((input) => input.value === value).change();
    await settle();
    seen.push(html.style.colorScheme);
  }
  console.log(JSON.stringify(seen));
})();
"""
    site = str(SITE_TEMPLATES / "assets" / "js" / "site.js")
    def seen(declared, theme, own=""):
        result = run(["node", "-e", script], env={"SCRIPT": site, "DECLARED": declared, "THEME": theme, "OWN": own})
        assert result, result.out
        return json.loads(result.out)
    assert seen("light dark", "dark") == ["dark", "light", ""], "a page that offers both takes the choice, and System gives it back its own"
    assert seen("light dark", "dark", own="light dark") == ["dark", "light", "light dark"], "and its own inline value"
    for declared in ("normal", "light", "only dark"):
        assert seen(declared, "dark", own="x") == ["x", "x", "x"], f"a page whose color-scheme is {declared} is left as it is"


def check_links(site, address="https://acme.github.io/acme-platform/"):
    return run([sys.executable, str(SITE_TEMPLATES / "scripts" / "check-links.py"), str(site), address])


def test_the_link_check_follows_links_and_headings_within_the_site_alone(tmp_path):
    site = tmp_path / "dist"
    write(site / "index.html", '<meta property="og:image" content="https://acme.github.io/acme-platform/og/index.png">'
          '<a href="/acme-platform/docs/guide/#start">g</a> <a href="docs/guide.md">raw</a> <img src="/acme-platform/assets/a.svg">'
          ' <a href="https://example.org/missing">out</a> <a href="https://acme.github.io/other-site/x">another site</a> <a href="/acme-platform/workspace/graph.json">later</a>')
    write(site / "og" / "index.png", "png")
    write(site / "docs" / "guide" / "index.html", '<h2 id="start">Start</h2> <a href="../../">home</a> <a href="#start">here</a>')
    write(site / "docs" / "guide.md", "# The guide\n\nSee [home](https://acme.github.io/acme-platform/).\n")
    write(site / "assets" / "a.svg", "<svg/>")
    write(site / "llms.txt", "- [guide](https://acme.github.io/acme-platform/docs/guide.md)\n")
    result = check_links(site)
    assert result and "2 pages, 0 broken link(s)" in result.out, result.out
    write(site / "docs" / "guide" / "index.html", '<h2 id="begin">Start</h2> <a href="../nowhere/">gone</a>')
    write(site / "llms.txt", "- [guide](https://acme.github.io/acme-platform/docs/absent.md)\n")
    write(site / "docs" / "guide.md", "# The guide\n\n[ref]: https://acme.github.io/acme-platform/docs/gone/\n")
    (site / "og" / "index.png").unlink()
    write(site / "about" / "index.html", '<a href="/docs/guide.md">from the root</a>')
    result = check_links(site)
    assert not result, "a broken link passed"
    for line in ("index.html: /acme-platform/docs/guide/#start names no heading of that page",
                 "index.html: https://acme.github.io/acme-platform/og/index.png names no file of the site",
                 "docs/guide/index.html: ../nowhere/ names no file of the site",
                 "about/index.html: /docs/guide.md is outside the site's path, /acme-platform/",
                 "llms.txt: https://acme.github.io/acme-platform/docs/absent.md names no file of the site",
                 "docs/guide.md: https://acme.github.io/acme-platform/docs/gone/ names no file of the site"):
        assert line in result.out, (line, result.out)
    assert "6 broken link(s)" in result.out, result.out


def clean_html(site, mark="0123abcd"):
    return run([sys.executable, str(SITE_TEMPLATES / "scripts" / "clean-html.py"), str(site), mark])


def test_the_raw_html_cleaner_keeps_what_github_allows_and_shows_the_rest_as_text(tmp_path):
    """Between the build's two marks, raw HTML is cleaned as GitHub cleans a README; outside them the page is left alone."""
    site = tmp_path / "dist"
    region = ('<h2 id="a">A<a class="anchor" href="#a" data-pagefind-ignore data-site="0123abcd">#</a></h2>'
              '<meta http-equiv="refresh" content="0;url=https://example.com/"><style>p{display:none}</style><!-- a note -->'
              '<p onclick="alert(1)" style="color:red" align="center">Hi <a href="javascript:alert(1)">there</a>'
              ' <img src="/acme-platform/assets/a.svg" onerror="alert(1)" alt="a"> <kbd>Q</kbd></p>'
              '<table><tr><th style="text-align:left">T</th></tr></table><details open><summary>More</summary><div>'
              '<input type="checkbox" checked disabled> <input type="text" value="x">')
    write(site / "index.html", f'<html><head><script src="/acme-platform/js/site.js"></script></head><body><!--# raw 0123abcd -->{region}<!--# /raw 0123abcd --></body></html>')
    result = clean_html(site)
    assert result and "1 region(s) of raw HTML cleaned" in result.out, result.out
    page = (site / "index.html").read_text(encoding="utf-8")
    assert '<script src="/acme-platform/js/site.js"></script>' in page, "the page around the marks is the site's own, and is left alone"
    assert "0123abcd" not in page, "the marks go"
    for kept in ('<h2 id="a">A<a class="anchor" href="#a" data-pagefind-ignore="">#</a></h2>', '<p align="center">Hi <a>there</a>',
                 '<img src="/acme-platform/assets/a.svg" alt="a">', "<kbd>Q</kbd>", '<th style="text-align:left">T</th>',
                 '<details open=""><summary>More</summary><div><input type="checkbox" checked="" disabled="">',
                 '&lt;meta http-equiv="refresh"',
                 "&lt;style&gt;p{display:none}&lt;/style&gt;", "&lt;input type=\"text\" value=\"x\"&gt;", "</div></details></body>"):
        assert kept in page, (kept, page)
    for gone in ("onclick", "onerror", "javascript:", "color:red", "a note"):
        assert gone not in page, (gone, page)
    for shown in ('<meta http-equiv="refresh"', "<style>", '<input type="text"'):
        assert f"index.html: {shown}" in result.out, (shown, result.out)


def cleaned(tmp_path, *regions):
    """One page with each region between the build's marks, cleaned: the page, and what the cleaner printed."""
    site = tmp_path / "dist"
    write(site / "index.html", "<body>" + "<nav>between</nav>".join(f"<!--# raw 0123abcd -->{region}<!--# /raw 0123abcd -->" for region in regions) + "</body>")
    result = clean_html(site)
    assert result, result.out
    return (site / "index.html").read_text(encoding="utf-8"), result.out


def test_the_raw_html_cleaner_keeps_a_class_or_a_data_attribute_only_where_the_site_wrote_it(tmp_path):
    """A repository file cannot draw a trust label, name itself in a search filter or word a link's preview, in the body or the list of sections."""
    own = 'data-site="0123abcd"'
    body = (
        '<p class="label label--person" data-pagefind-filter="Trust:Confirmed by a person">Confirmed by a person</p>'
        '<a href="https://example.com/" data-preview="Confirmed by a person. Forged.">forged</a>'
        '<a href="/k/" data-preview="Forged too." data-site="ffff0000">guessed</a>'
        f'<a href="/k/" data-preview="Checked by automation only." {own}>the pen</a>'
        '<span class="dot dot--person" aria-current="page" data-do="close" data-workspace="x"></span>'
        '<p class="label" class="footnotes">first</p>'
        '<div class="highlight label label--person" id="code" data-pagefind-filter="Trust:x"><pre tabindex="0" class="chroma">'
        '<code class="language-go label" data-lang="go"><span class="line hl"><span class="cl"><span class="kn">package</span></span></span></code></pre></div>'
        '<span class="language-go">not code</span>'
        f'<div class="alert alert--note" role="note" {own}><p class="alert__title" {own}>Note</p></div>'
        '<div class="alert alert--note"><p class="alert__title">Forged note</p></div>'
        f'<pre class="mermaid" data-pagefind-ignore {own}>graph TD</pre><pre class="mermaid" data-pagefind-ignore>forged</pre>'
        f'<h2 id="a">A<a class="anchor" href="#a" aria-label="Link to this section" data-pagefind-ignore {own}>#</a></h2>'
        '<sup id="fnref:1"><a href="#fn:1" class="footnote-ref" role="doc-noteref">1</a></sup>'
        '<div class="footnotes" role="doc-endnotes"><a href="#fnref:1" class="footnote-backref" role="doc-backlink">back</a></div>'
        '<img name="getElementById" src="/x.png" alt="x"><a name="top" id="top"></a>'
    )
    contents = '<ul><li><a href="#a"><span class="label label--person" data-pagefind-filter="Trust:x">Confirmed by a person</span> A</a></li></ul>'
    page, _ = cleaned(tmp_path, contents, body)
    for kept in (
        "<p>Confirmed by a person</p>",
        '<a href="https://example.com/">forged</a>',
        '<a href="/k/">guessed</a>',
        '<a href="/k/" data-preview="Checked by automation only.">the pen</a>',
        "<span></span>",
        "<p>first</p>",
        '<div class="highlight" id="code"><pre tabindex="0" class="chroma"><code class="language-go" data-lang="go"><span class="line hl"><span class="cl"><span class="kn">package</span>',
        "<span>not code</span>",
        '<div class="alert alert--note" role="note"><p class="alert__title">Note</p></div>',
        "<div><p>Forged note</p></div>",
        '<pre class="mermaid" data-pagefind-ignore="">graph TD</pre><pre>forged</pre>',
        '<a class="anchor" href="#a" aria-label="Link to this section" data-pagefind-ignore="">#</a>',
        '<a href="#fn:1" class="footnote-ref" role="doc-noteref">1</a>',
        '<div class="footnotes" role="doc-endnotes"><a href="#fnref:1" class="footnote-backref" role="doc-backlink">back</a></div>',
        '<img src="/x.png" alt="x"><a name="top" id="top"></a>',
        '<ul><li><a href="#a"><span>Confirmed by a person</span> A</a></li></ul><nav>between</nav>',
    ):
        assert kept in page, (kept, page)
    for gone in ("label--person", "data-pagefind-filter", "Forged.", "Forged too.", "dot--person", "aria-current", "data-do", "data-workspace", "data-site", "0123abcd", "ffff0000", "getElementById"):
        assert gone not in page, (gone, page)


def test_the_raw_html_cleaner_keeps_none_of_the_site_s_own_classes(tmp_path):
    """Every class the site's stylesheets style is dropped from a file's HTML, but those Goldmark and Chroma write themselves."""
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css") + read(SITE_TEMPLATES / "assets" / "css" / "custom.css")
    classes = sorted(set(re.findall(r"\.([a-zA-Z][\w-]*)", re.sub(r"/\*.*?\*/|url\([^)]*\)", "", css, flags=re.S))))
    assert {"label", "label--person", "dot", "card", "chip", "button", "anchor", "mermaid", "alert", "highlight"} <= set(classes), "the stylesheet is read"
    page, _ = cleaned(tmp_path, "".join(f'<span class="{name}">{name}</span><code class="{name}"></code>' for name in classes))
    assert set(re.findall(r'class="([^"]*)"', page)) == {"highlight"}, "a class the site styles reached the page from a file"


def test_no_page_skips_a_heading_level_below_its_title():
    """A release's sections move up under its version, and a page with a frontmatter title moves its headings down only when its sections start at `#` outside code."""
    layouts = SITE_TEMPLATES / "layouts"
    hook = read(layouts / "_markup" / "render-heading.html")
    assert "{{- with .Page.Params.move }}{{ $level = math.Min 6 (math.Max 2 (add $.Level .)) }}{{ end -}}" in hook, "no heading moves to h1, the title's level"
    top = read(layouts / "_partials" / "top-sections.html")
    assert "{{- else if and (not $fence) (findRE `^ {0,3}#[ \\t]` . 1) -}}" in top, "a `#` line in fenced code is no section"
    for adapter in ("docs", "knowledge"):
        text = read(SITE_TEMPLATES / "content" / adapter / "_content.gotmpl")
        assert '{{- if partial "top-sections.html" $body }}{{ $move = 1 }}{{ end -}}' in text, adapter
        assert text.index("{{- $titled = true -}}") < text.index('{{- if partial "top-sections.html" $body }}'), f"{adapter}: only a titled page moves its headings down"
    assert '"release" true "move" -1' in read(SITE_TEMPLATES / "content" / "changelog" / "_content.gotmpl"), "a release's sections move up under its version"
    assert "{{ $toc = .Fragments.ToHTML (sub 2 $move) (sub 3 $move) false }}" in read(layouts / "_partials" / "tools.html"), "the list of sections follows the move"
    assert '"shift" (eq (.page.Params.move | default 0) 1)' in read(layouts / "home.llmsfull.txt"), "llms-full.txt moves a concept's headings as its page does"
    used = [path.name for path in layouts.rglob("*") if path.is_file() and "Params.shift" in read(path)]
    assert not used, f"the shift is now titled and move: {used}"


def test_a_table_has_no_empty_heading():
    """A header row with no words, as above a list of names and values, is left out, and an empty header cell, as a table's corner, is an ordinary cell."""
    hook = read(SITE_TEMPLATES / "layouts" / "_markup" / "render-table.html")
    assert "{{- range .THead }}{{ range . }}{{ if .Text }}{{ $words = true }}{{ end }}{{ end }}{{ end -}}" in hook
    assert hook.index("{{- if $words }}") < hook.index("<thead>") < hook.index("</thead>\n  {{- end }}"), "a header row with no words is left out"
    assert "{{ if .Text }}<th{{ with .Alignment }}" in hook and "{{ else }}<td{{ with .Alignment }}" in hook, "an empty header cell is an ordinary cell"


def test_each_template_that_writes_into_a_page_s_text_marks_what_it_writes():
    """The cleaner keeps a class or a data-* attribute on an element that names the mark, so each hook and partial that writes one must name it."""
    hooks = SITE_TEMPLATES / "layouts" / "_markup"
    partials = SITE_TEMPLATES / "layouts" / "_partials"
    cleaner = read(SITE_TEMPLATES / "scripts" / "clean-html.py")
    assert 'OWN = "data-site"' in cleaner and 'printf ` data-site="%s"` .' in read(partials / "own.html")
    kept = set(re.search(r"SITE_DATA = \{([^}]*)\}", cleaner).group(1).replace('"', "").replace(" ", "").split(","))
    written = set()
    for template in sorted(hooks.glob("*.html")):
        for tag in re.findall(r"<[a-z](?:[^<>{]|\{(?!\{)|\{\{[^}]*\}\})*>", read(template)):
            marks = re.findall(r"\bdata-[a-z-]+", tag)
            written |= set(marks)
            if "class=" in tag or marks:
                assert 'partial "own.html" .' in tag, f"{template.name} writes {tag} with no mark, so the cleaner drops its class or data attribute"
    assert written == kept, "the cleaner keeps the data-* attributes the hooks write, and no other"
    assert '(printf "<details data-pagefind-ignore%s>\\n<summary>YAML</summary>\\n" (partial "own.html" .))' in read(partials / "gendoc.html"), "search still leaves a schema element's YAML out"
    tools = read(partials / "tools.html")
    assert '{{ partial "raw.html" (dict "html" . "from" (partial "repo-path.html" $)) }}' in tools and "{{ . }}" not in tools, "the list of a page's sections is cleaned as its body is"
    assert '(replace (string .Content) (string (partial "own.html" .)) "")' in read(SITE_TEMPLATES / "layouts" / "page.atom.xml"), "the feed carries no mark"


def test_the_raw_html_cleaner_keeps_an_input_only_as_a_checkbox_and_writes_each_attribute_once(tmp_path):
    """A browser reads the first of an attribute written twice, so `type="password" type="checkbox"` is a password field."""
    page, log = cleaned(
        tmp_path,
        '<input type="password" type="checkbox"> <input type="checkbox" type="text"> <input value="x"> '
        '<input type="CHECKBOX" type="checkbox" checked disabled> <p align="left" align="right" title="a" title="b">twice</p>',
    )
    for kept in ('&lt;input type="password" type="checkbox"&gt;', '&lt;input type="checkbox" type="text"&gt;', '&lt;input value="x"&gt;',
                 '<input type="CHECKBOX" checked="" disabled="">', '<p align="left" title="a">twice</p>'):
        assert kept in page, (kept, page)
    assert "<input type=\"password\"" not in page and "<input value" not in page
    assert log.count("is not a tag GitHub allows, and is shown as text") == 3, log


def test_the_raw_html_cleaner_stops_on_a_mark_with_no_end_and_on_a_build_with_no_mark(tmp_path):
    site = tmp_path / "dist"
    write(site / "index.html", "<body><!--# raw 0123abcd --><p>Hi <!-- never closed<!--# /raw 0123abcd --></body>".replace("<!--# /raw 0123abcd -->", ""))
    result = clean_html(site)
    assert not result and "index.html holds a mark with no end" in result.out, result.out
    write(site / "index.html", '<body><!--# raw 0123abcd --><!--# raw 0123abcd --><p data-site="0123abcd">Hi</p><!--# /raw 0123abcd --></body>')
    result = clean_html(site)
    assert not result and "index.html holds a mark with no end" in result.out, "a region opened twice passed"
    write(site / "index.html", "<body><p>No mark.</p></body>")
    result = clean_html(site)
    assert not result and "no page holds the build's mark" in result.out, result.out


def test_the_raw_html_cleaner_does_not_read_the_exhibit_s_pages(tmp_path):
    site = tmp_path / "dist"
    write(site / "index.html", '<body><!--# raw 0123abcd --><p>Hi</p><!--# /raw 0123abcd --></body>')
    (site / "exhibit" / "pages").mkdir(parents=True)
    (site / "exhibit" / "pages" / "index.html").write_bytes('<meta charset="iso-8859-1"><p>Caf\xe9</p>'.encode("latin-1"))
    result = clean_html(site)
    assert result and "1 region(s) of raw HTML cleaned" in result.out, result.out


def test_the_bundle_s_adapter_asks_for_no_label_where_the_report_prints_none():
    """index.md and log.md in any folder, and diataxis.md at the bundle's root, are not concepts, so a page for one would stop the build at trust.html."""
    adapter = read(SITE_TEMPLATES / "content" / "knowledge" / "_content.gotmpl")
    skip = '{{- if or (eq $rel "diataxis.md") (and (eq (path.Base $rel) "log.md") (ne $rel "log.md")) }}{{ continue }}{{ end -}}'
    assert skip in adapter, "a folder's log.md and the root's diataxis.md get no page, and a folder's diataxis.md is a concept"
    assert adapter.index(skip) < adapter.index("transform.Unmarshal") < adapter.index("$.AddPage"), "it is passed over before its frontmatter is read"
    assert '{{- if eq (path.Base $id) "index" -}}' in adapter and '{{- else if eq $id "log" -}}' in adapter, "a folder's index.md is its page, and the root's log.md the bundle log"
    assert "printed no label for %s.md" in read(SITE_TEMPLATES / "layouts" / "_partials" / "trust.html")
    untyped = '{{- if not (or (eq (path.Base $id) "index") (eq $id "log") (and (eq (printf "%T" $type) "string") (strings.TrimSpace $type))) }}{{ continue }}{{ end -}}'
    assert untyped in adapter and adapter.index("transform.Unmarshal") < adapter.index(untyped) < adapter.index("$.AddPage"), (
        "a file with no type is no concept (OKF 0.3, section 3.2), so it gets no page once its frontmatter is read"
    )


def test_a_label_parts_into_its_rung_and_what_follows_at_the_first_flag_the_report_prints():
    """trust.html shows the rung apart from the flags after it. Every flag knowledge-report.sh prints parts the label, a status that OKF does not define among them."""
    source = read(SITE_TEMPLATES / "layouts" / "_partials" / "trust.html")
    pattern = re.search(r"replaceRE `([^`]+)` \"\\x00\$1\" \$label 1", source).group(1)

    def parts(label):
        return re.sub(pattern, "\x00\\1", label, count=1).split("\x00")

    assert parts("checked by automation only") == ["checked by automation only"]
    assert parts("nobody has checked this yet, still a draft") == ["nobody has checked this yet", "still a draft"]
    assert parts("confirmed by a person, 2026-01-02, against 3f9c2a1, reopened 2026-02-01 by ann: 1 question waits") == [
        "confirmed by a person, 2026-01-02, against 3f9c2a1", "reopened 2026-02-01 by ann: 1 question waits"]
    assert parts("confirmed by a person, 2026-01-02, status archived, past its review date (2026-01-01)") == [
        "confirmed by a person, 2026-01-02", "status archived, past its review date (2026-01-01)"]
    assert parts("edited since a person last confirmed it (confirmed 2026-01-02, edited 2026-01-05), a reader disputed this on 2026-02-01") == [
        "edited since a person last confirmed it (confirmed 2026-01-02, edited 2026-01-05)", "a reader disputed this on 2026-02-01"]
    assert parts("confirmed by a person, 2026-01-02, against 3f9c2a1, a source moved since (src/a.md)") == [
        "confirmed by a person, 2026-01-02, against 3f9c2a1", "a source moved since (src/a.md)"]
    assert parts("confirmed by a person, 2026-01-02, 3 sources moved since (src/a.md and 2 more)") == [
        "confirmed by a person, 2026-01-02", "3 sources moved since (src/a.md and 2 more)"]
    assert parts("confirmed by a person, 2026-01-02, a reader disputed this on 2026-02-01, a source moved since (src/a.md)") == [
        "confirmed by a person, 2026-01-02", "a reader disputed this on 2026-02-01, a source moved since (src/a.md)"]
    assert parts("confirmed by a person, 2026-01-02, against 3f9c2a1, a person refuted this on 2026-01-20, past its review date (2026-01-01)") == [
        "confirmed by a person, 2026-01-02, against 3f9c2a1", "a person refuted this on 2026-01-20, past its review date (2026-01-01)"]
    assert parts("nobody has checked this yet, automation refuted this, still a draft") == ["nobody has checked this yet", "automation refuted this, still a draft"]
    assert read(REPO / "website" / "layouts" / "_partials" / "trust.html") == source, "the site of this repository parts a label as the template does"


def test_the_badge_and_the_health_page_count_the_concepts_the_health_line_counts():
    """`knowledge-report.sh health` prints "Confirmed by a person: n of m" with a retired concept in m, so the badge and the page do too."""
    report = read(TEMPLATES / "scripts" / "knowledge-report.sh")
    counted = report[report.index("health() {"):]
    assert counted.index("{ n++; r = rung() }") < counted.index('r == "retired" { retired++; next }'), "the health line counts a retired concept in its total"
    badge = read(SITE_TEMPLATES / "layouts" / "home.badge.json")
    assert '{{- range (partialCached "concepts.html" "concepts").id }}{{ $n.Add "all" 1 }}{{ $n.Add .trust.tone 1 }}{{ end -}}' in badge and 'ne .trust.tone "retired"' not in badge
    health = read(SITE_TEMPLATES / "layouts" / "health.html")
    assert "{{- $total := len $all.id -}}" in health


def test_the_health_page_draws_no_bar_for_a_bundle_with_no_concept():
    """A progress element needs a total above nought."""
    health = read(SITE_TEMPLATES / "layouts" / "health.html")
    empty, bars, progress = health.index("{{- if not $total }}"), health.index('<div class="bars">'), health.index('<progress class="bar__track')
    assert empty < health.index("The bundle holds no concept yet.") < health.index("{{- else }}", empty) < bars < progress < health.index('<p class="card__caption">Also counted</p>')


def test_the_stylesheet_names_the_size_a_reader_starts_with_and_the_site_it_is():
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    script = read(SITE_TEMPLATES / "assets" / "js" / "site.js")
    assert 'const defaults = { theme: "auto", size: "medium" };' in script and ":root { font-size: 100%; }" in css
    comments = " ".join(" ".join(re.findall(r"/\*.*?\*/", css, re.S)).split())
    assert "Medium, the browser's own size, is the size a reader gets before choosing one." in comments
    assert "Medium, the size a reader starts with, has room to spare." in comments
    assert "Astro" not in css and "Large is the size" not in comments and "Large, the size a reader starts with" not in comments


BROWSER = r"""
// A page as the site's scripts need it, with no browser: an element holds what a script sets, and does nothing.
const fs = require("fs");
const vm = require("vm");
const heard = { window: {}, document: {} };
const hear = (who) => (type, call) => (heard[who][type] ??= []).push(call);
const tell = (who, type) => Promise.all((heard[who][type] ?? []).map((call) => call({ type })));
const settle = () => new Promise((done) => setImmediate(done));
const element = (extra = {}) => ({
  dataset: {}, style: {}, attributes: {}, hidden: true, textContent: "",
  classList: { add() {}, remove() {}, toggle() {} },
  querySelector: () => null, querySelectorAll: () => [],
  addEventListener() {}, append() {}, remove() {},
  setAttribute(name, value) { this.attributes[name] = value; },
  removeAttribute(name) { delete this.attributes[name]; },
  ...extra,
});
const page = { dark: false };
const scheme = { matches: false, addEventListener: (type, call) => hear("window")("scheme", call) };
const diagram = element({ textContent: "graph TD; A-->B;" });
const note = element();
const ids = { graph: element({
  dataset: { src: "graph.json", workspace: "workspace/graph.json", extra: "{}", tones: JSON.stringify({ order: ["person"] }) },
  querySelector: (selector) => (selector === ".graph__note" ? note : element()),
}) };
globalThis.window = globalThis;
globalThis.document = {
  documentElement: element(), body: element({ appendChild: (node) => node }), readyState: "complete", title: "Knowledge graph",
  getElementById: (id) => (ids[id] ??= element()),
  querySelector: () => element(),
  querySelectorAll: (selector) => (selector === ".prose .mermaid" ? [diagram] : []),
  createElement: () => element(),
  addEventListener: hear("document"),
  dispatchEvent: (event) => tell("document", event.type),
};
globalThis.addEventListener = hear("window");
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.location = new URL("https://acme.example/acme-platform/graph/" + (process.env.QUERY ?? ""));
globalThis.matchMedia = () => scheme;
globalThis.getComputedStyle = () => ({ color: page.dark ? "rgb(20, 20, 20)" : "rgb(250, 250, 250)", fontFamily: "sans-serif" });
"""


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_diagram_is_drawn_again_when_the_scheme_changes():
    """Mermaid keeps the colours it was started with, so site.js keeps each diagram's source and draws it again on the Display menu's event and the system's."""
    script = BROWSER + r"""
const drawings = [];
globalThis.mermaid = {
  initialize(config) { this.config = config; },
  async run({ nodes }) {
    for (const node of nodes) {
      drawings.push({ paper: this.config.themeVariables.background, source: node.textContent, processed: node.attributes["data-processed"] ?? null, onLoad: this.config.startOnLoad });
      node.textContent = "<svg>";
      node.attributes["data-processed"] = "true";
    }
  },
};
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  await settle();
  page.dark = true;
  document.dispatchEvent(new Event("displaychange"));
  await settle();
  // The Text size sends the same event, and changes no colour.
  document.dispatchEvent(new Event("displaychange"));
  await settle();
  page.dark = false;
  await tell("window", "scheme");
  await settle();
  console.log(JSON.stringify(drawings));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": SITE_TEMPLATES / "assets" / "js" / "site.js"})
    assert result, result.out
    light, dark = "rgb(250, 250, 250)", "rgb(20, 20, 20)"
    assert json.loads(result.out) == [{"paper": paper, "source": "graph TD; A-->B;", "processed": None, "onLoad": False} for paper in (light, dark, light)], result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_each_set_of_code_colours_applies_in_its_own_scheme_alone():
    """The light code colours style tokens the dark ones leave alone, such as punctuation, so each set applies only where its scheme is shown, as the Display menu chooses."""
    script = BROWSER + r"""
const dark = element();
document.querySelectorAll = (selector) => (selector.includes("#code-dark") ? [dark] : []);
globalThis.localStorage = { getItem: () => JSON.stringify({ theme: process.env.THEME }), setItem() {} };
vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
console.log(JSON.stringify([dark.media, ids["code-light"].media]));
"""
    site = str(SITE_TEMPLATES / "assets" / "js" / "site.js")
    seen = {}
    for theme in ("auto", "dark", "light"):
        result = run(["node", "-e", script], env={"SCRIPT": site, "THEME": theme})
        assert result, result.out
        seen[theme] = json.loads(result.out)
    assert seen == {
        "auto": ["(prefers-color-scheme: dark)", "not all and (prefers-color-scheme: dark)"],
        "dark": ["all", "not all"],
        "light": ["not all", "all"],
    }, seen
    base = read(SITE_TEMPLATES / "layouts" / "baseof.html")
    assert '<link rel="stylesheet" href="{{ $light.RelPermalink }}" media="not all and (prefers-color-scheme: dark)" id="code-light">' in base
    assert base.index('id="code-light"') < base.index("{{ $css.RelPermalink }}") < base.index('id="code-dark"'), "custom.css comes after the light code colours, and the dark ones after both"
    assert '{{- $css := slice (resources.Get "css/site.css") (resources.Get "css/custom.css") | resources.Concat "css/site.css" | minify }}' in base, "the site's stylesheet holds no code colours"


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_diagram_opens_from_a_button_of_its_own_and_is_no_button_itself():
    """A schema class's diagram links each class it names, and a link may not sit inside a button, so the Enlarge button beside the drawing opens it, as a click on the drawing away from a link does."""
    script = BROWSER + r"""
const looked = [];
const listening = (extra = {}) => element({ heard: {}, addEventListener(type, call) { this.heard[type] = call; }, ...extra });
const pre = listening({ querySelector: (selector) => (looked.push(selector), null) });
const box = element({ added: [], querySelector: (selector) => (selector === ".mermaid" ? pre : null), append(...nodes) { this.added.push(...nodes); } });
document.querySelectorAll = (selector) => (selector === ".prose .diagram" ? [box] : []);
document.createElement = () => listening();
const click = (onLink) => ({ target: { closest: (selector) => (selector === "a" && onLink ? element() : null) } });
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  await settle();
  const [button] = box.added;
  pre.heard.click(click(true));
  const onLink = looked.length;
  pre.heard.click(click(false));
  button.heard.click(click(false));
  console.log(JSON.stringify({ role: pre.attributes.role ?? null, tabIndex: pre.tabIndex ?? null, keys: "keydown" in pre.heard, added: box.added.length, type: button.type, text: button.textContent, onLink, looked }));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": SITE_TEMPLATES / "assets" / "js" / "site.js"})
    assert result, result.out
    assert json.loads(result.out) == {"role": None, "tabIndex": None, "keys": False, "added": 1, "type": "button", "text": "Enlarge", "onLink": 0, "looked": ["svg", "svg"]}, result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_page_with_no_line_of_its_own_marks_the_line_it_belongs_to_as_the_current_item():
    """A retelling, or a page of the schema the bundle is written in, marks the line data-retells names: the current item, not the current page."""
    script = BROWSER + r"""
// Two lines of a navigation that shows 100 pixels: the first in view, the second below it.
const link = (pathname, top) => element({ pathname, hash: "", getBoundingClientRect: () => ({ top, bottom: top + 20 }) });
const lines = [link("/acme-platform/graph/", 10), link("/acme-platform/schema/", 150)];
document.querySelectorAll = (selector) => (selector === "#nav a" ? lines : []);
globalThis.location = new URL("https://acme.example" + process.env.HERE);
ids.main = element({ dataset: process.env.RETELLS ? { retells: process.env.RETELLS } : {} });
ids.nav = element({ scrollTop: 0, getBoundingClientRect: () => ({ top: 0, bottom: 100 }) });
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  await settle();
  console.log(JSON.stringify([...lines.map((a) => a.attributes["aria-current"] ?? null), ids.nav.scrollTop]));
})();
"""
    site = str(SITE_TEMPLATES / "assets" / "js" / "site.js")
    own = run(["node", "-e", script], env={"SCRIPT": site, "HERE": "/acme-platform/graph/"})
    assert own and json.loads(own.out) == ["page", None, 0], own.out
    element = run(["node", "-e", script], env={"SCRIPT": site, "HERE": "/acme-platform/schema/classes/Concept/", "RETELLS": "/acme-platform/schema/"})
    assert element and json.loads(element.out) == [None, "true", 70], f"the navigation scrolls the line into view: {element.out}"
    # scrollIntoView moves the browser's starting point for Tab to the line, so the first Tab stop would be the line after it.
    assert "scrollIntoView" not in read(SITE_TEMPLATES / "assets" / "js" / "site.js").replace("scrollIntoView would move", "")


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_table_that_scrolls_sideways_takes_the_keyboard_s_focus_while_it_does():
    """A wide table with no link in it is otherwise out of a keyboard's reach, and one that fits takes no stop of its own."""
    script = BROWSER + r"""
const wide = element({ scrollWidth: 900, clientWidth: 358 });
const fits = element({ scrollWidth: 358, clientWidth: 358, attributes: { tabindex: "0" } });
document.querySelectorAll = (selector) => (selector === ".prose table" ? [wide, fits] : []);
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  await settle();
  const first = [wide.attributes.tabindex ?? null, fits.attributes.tabindex ?? null];
  wide.clientWidth = 900;
  await tell("window", "resize");
  console.log(JSON.stringify({ first, wider: wide.attributes.tabindex ?? null, heard: ["resize", "load"].every((type) => heard.window[type]?.length) && !!heard.document.displaychange?.length }));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": str(SITE_TEMPLATES / "assets" / "js" / "site.js")})
    assert result and json.loads(result.out) == {"first": ["0", None], "wider": None, "heard": True}, result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_the_graph_page_says_so_when_there_is_no_concept_to_draw():
    script = BROWSER + r"""
globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ nodes: [], edges: [], meta: { bundles: [] } }) });
globalThis.cytoscape = () => { throw new Error("it went on to draw a graph with no concept"); };
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded").catch((error) => console.log(error.message));
  console.log(JSON.stringify({ hidden: note.hidden, words: note.textContent }));
})();
"""
    for query, words in (("", "The bundle holds no concept yet."), ("?graph=workspace", "The workspace holds no concept yet.")):
        result = run(["node", "-e", script], env={"SCRIPT": SITE_TEMPLATES / "assets" / "js" / "graph.js", "QUERY": query})
        assert result and json.loads(result.out) == {"hidden": False, "words": words}, (query, result.out)


BROWSE = SITE_TEMPLATES / "assets" / "js" / "browse.js"
VIEWER = r"""
vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
// What a database's page declares before it draws anything, read by name as a later script reads it.
const viewer = vm.runInThisContext("({ address, route, reading, where, order, binder, literal, quote, filterKey, indexed, labelled, csv, spelled })");
"""


def test_a_database_s_page_loads_all_it_runs_from_the_site_under_the_policy_every_page_has():
    """The page sends a reader to no other site: SQLite's build is a library of hugo.toml, checked by its hash, and runs under the policy as it stood."""
    layouts, scripts = SITE_TEMPLATES / "layouts", SITE_TEMPLATES / "assets" / "js"
    page, worker, viewer = read(layouts / "browse" / "page.html"), read(scripts / "browse-worker.js"), read(BROWSE)
    assert 'partial "vendor.html" "sqlite3" -}}' in page and 'partial "vendor.html" "sqlite3-wasm" -}}' in page, "the engine and its binary are libraries hugo.toml names by hash"
    assert 'resources.Get "js/browse-worker.js"' in page and 'resources.Get "js/browse.js"' in page and "://" not in page, "the page's scripts are the site's own, and it names no address"
    assert "{{- if and $engine $wasm }}" in page, "a library the build could not have draws no viewer"
    for path in text_files():
        assert "lite.datasette.io" not in read(path), f"{path.relative_to(SITE_TEMPLATES)} sends a reader to another site for the data"
    policy = next(line for line in read(layouts / "baseof.html").splitlines() if "Content-Security-Policy" in line)
    assert "default-src 'self'; script-src {{ \"js/\" | absURL }} {{ \"pagefind/\" | absURL }} 'wasm-unsafe-eval';" in policy, "scripts and the worker come from the site's js/ folder, and WebAssembly may compile"
    for source in ("worker-src", "connect-src", "child-src", "blob:", "'unsafe-eval'"):
        assert source not in policy, f"the policy was widened with {source}"
    for name, text in (("browse.js", viewer), ("browse-worker.js", worker)):
        for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "importScripts", "://"):
            assert word not in text, f"{name} holds {word}"
    assert not re.search(r"(?<![\w.])open\(", re.sub(r"//.*", "", worker)), "CodeQL reads a call named open() as window.open(), and raises an alert on every host"
    assert "SQLITE_DESERIALIZE_READONLY" in worker and 'new Worker(el.dataset.worker, { type: "module" })' in viewer
    listing = read(layouts / "browse" / "section.html")
    assert '<a class="button" href="{{ .RelPermalink }}"' in listing, "the list of the databases links each one's page"
    assert re.findall(r"\w+://[^\s\"'<>]*", listing) == ["https://sqlite.org/wasm"], "it names no other site but SQLite Wasm's own pages"
    assert '{{- if and .IsPage (eq .Section "browse") }}{{ $retells = .Parent.RelPermalink }}{{ end }}' in read(layouts / "baseof.html"), "a database's page marks the data's line of the navigation"


def test_the_data_page_leads_with_browsing_and_each_button_holds_its_words():
    """Browse the tables leads, and a smaller, shaded Download names the file in its label. A button is as wide as its words, and one too wide for a phone wraps its words inside."""
    listing = read(SITE_TEMPLATES / "layouts" / "browse" / "section.html")
    assert '>{{ partial "icon.html" "data" }}Browse the tables</a>' in listing
    assert 'download aria-label="Download {{ $d.file }}, {{ $d.size }}">{{ partial "icon.html" "download" }}Download</a>' in listing, "a reader who hears the link hears which file it is"
    assert listing.index("Browse the tables</a>") < listing.index("Download</a>") < listing.index('<span class="muted">{{ $d.file }}, {{ $d.size }}'), "the page's own feature comes first, and the file's name and size follow its button"
    css = read(SITE_TEMPLATES / "assets" / "css" / "site.css")
    rule = re.search(r"^\.actions > \.button \{([^}]*)\}$", css, re.M)
    assert rule and "white-space: normal;" in rule[1] and "overflow-wrap: anywhere;" in rule[1], "a button too wide for the screen wraps its words inside"
    assert "max-width" not in rule[1] and "flex:" not in rule[1], "no width is set narrower than its words"
    assert ".button--secondary { padding: .3rem .95rem; border-color: transparent; background: var(--tint); color: var(--brand); font-size: .875rem; }" in css, "the download button is smaller, and shaded as the navigation's current page is"
    assert '"download" "M12 4v11' in read(SITE_TEMPLATES / "layouts" / "_partials" / "icon.html")


def listed(tmp_path, files, metadata=None):
    """The part of prepare.sh that serves the databases and lists them, run on a folder of the test's."""
    found = re.search(r"""python - "\$root" "\$folder" "\$out" "\$build" "\$made" <<'PY'\n(.*?)\nPY\n""", read(SITE_TEMPLATES / "scripts" / "prepare.sh"), re.S)
    assert found, "prepare.sh still lists the databases in Python"
    folder, out = tmp_path / "data", tmp_path / "generated"
    for name, size in files.items():
        write(folder / name, "x" * size)
    if metadata is not None:
        write(folder / "metadata.json", json.dumps(metadata))
    (out / "browse").mkdir(parents=True, exist_ok=True)
    result = run([sys.executable, "-", tmp_path, "data" if files else "", out, "just data", tmp_path / "made"], stdin=found.group(1))
    return result, (json.loads(read(out / "browse.json"))["databases"] if result and (out / "browse.json").is_file() else [])


def test_prepare_gives_each_database_a_page_named_after_its_file(tmp_path):
    """A page's address takes the file's name in the letters an address takes, and two files that would share one get a number."""
    pytest.importorskip("yaml")
    result, databases = listed(tmp_path, {"Acme Services.db": 1200, "acme-services.sqlite": 2_500_000, "acme_services.sqlite3": 10, "été.db": 10, "notes.txt": 10},
                               {"source": "Acme", "license_url": "https://acme.example/licence", "plugins": {"x": "SECRET"},
                                "databases": {"Acme Services": {"title": "The services", "description": "What runs.", "source": "The platform team", "source_url": "https://acme.example/team"}, "été": "not a table"}})
    assert result, result.out
    assert [(d["file"], d["name"], d["page"]) for d in databases] == [
        ("Acme Services.db", "Acme Services", "acme-services"), ("acme-services.sqlite", "acme-services", "acme-services-2"),
        ("acme_services.sqlite3", "acme_services", "acme-services-3"), ("été.db", "été", "t")], databases
    first, second = databases[0], databases[1]
    assert (first["title"], first["description"], first["bytes"], first["size"]) == ("The services", "What runs.", 1200, "1 kB")
    assert (first["source"], first["source_url"], first["license"], first["license_url"]) == ("The platform team", "https://acme.example/team", "https://acme.example/licence", "https://acme.example/licence")
    assert (second["title"], second["size"], second["source"], second["source_url"]) == ("acme-services", "2.5 MB", "Acme", ""), "a database the metadata says nothing of takes its file's name, and what the metadata says of them all"
    assert sorted(p.name for p in (tmp_path / "generated" / "browse").iterdir()) == ["Acme Services.db", "acme-services.sqlite", "acme_services.sqlite3", "metadata.json", "été.db"]
    assert "SECRET" not in read(tmp_path / "generated" / "browse" / "metadata.json")
    result, databases = listed(tmp_path / "nameless", {"---.db": 10, "___.db": 10})
    assert result and [d["page"] for d in databases] == ["database", "database-2"], f"a name with no letter an address takes: {result.out} {databases}"


def test_prepare_lists_the_databases_the_site_made_after_the_repository_s_own(tmp_path):
    """A database data-db.py made is served beside the repository's own, with the metadata written for it and the names of its tables, and takes no licence the repository gave its own."""
    pytest.importorskip("yaml")
    import sqlite3

    made = tmp_path / "made"
    made.mkdir()
    for name in ("acme-examples", "acme"):
        db = sqlite3.connect(made / f"{name}.sqlite")
        db.executescript("create table files (file text primary key); create table Service (_file text, name text); create view Live as select * from Service;")
        db.close()
    entry = {"kind": "examples", "title": "Examples of the schema", "description": "One file.", "source": "tests/data/valid", "source_url": "https://acme.example/tree/main/tests/data/valid", "tables": ["files", "Service"]}
    about = {"title": "Examples of the schema", "description": "One file.", "source": "tests/data/valid", "source_url": entry["source_url"], "tables": {"files": {"sort": "file"}}}
    left = [{"folder": "data/big", "url": "https://acme.example/tree/main/data/big", "files": 2, "size": "30.0 MB"}]
    write(made / "listing.json", json.dumps({"databases": [{**entry, "file": "acme-examples.sqlite", "name": "acme-examples"}, {**entry, "file": "acme.sqlite", "name": "acme"}],
                                             "metadata": {"acme-examples": about, "acme": about}, "left": left}))
    result, databases = listed(tmp_path, {"Acme.db": 10}, {"license": "CC0", "databases": {"Acme": {"title": "The services"}}})
    assert result, result.out
    assert "data holds a database named acme, so the site does not make its own of tests/data/valid" in result.out, "the repository's own database keeps its name"
    assert [(d["file"], d["page"], d["kind"], d["title"], d["license"], d["tables"]) for d in databases] == [
        ("Acme.db", "acme", "database", "The services", "CC0", []),
        ("acme-examples.sqlite", "acme-examples", "examples", "Examples of the schema", "", ["Live", "Service", "files"])], databases
    assert (databases[1]["source"], databases[1]["source_url"], databases[1]["description"]) == ("tests/data/valid", entry["source_url"], "One file.")
    browse = json.loads(read(tmp_path / "generated" / "browse.json"))
    assert (browse["left"], browse["build"], browse["metadata"]) == (left, "just data", True)
    metadata = json.loads(read(tmp_path / "generated" / "browse" / "metadata.json"))
    assert metadata["databases"]["acme-examples"]["tables"] == {"files": {"sort": "file"}} and metadata["databases"]["Acme"] == {"title": "The services"}, metadata
    assert sorted(p.name for p in (tmp_path / "generated" / "browse").iterdir()) == ["Acme.db", "acme-examples.sqlite", "metadata.json"]
    # With no folder of the repository's own, the site's databases stand alone, and no command is said to build them.
    alone = tmp_path / "alone"
    (alone / "made").mkdir(parents=True)
    shutil.copyfile(tmp_path / "generated" / "browse" / "acme-examples.sqlite", alone / "made" / "acme-examples.sqlite")
    write(alone / "made" / "listing.json", json.dumps({"databases": [{**entry, "file": "acme-examples.sqlite", "name": "acme-examples"}], "metadata": {"acme-examples": about}, "left": []}))
    result, databases = listed(alone, {})
    assert result and [d["file"] for d in databases] == ["acme-examples.sqlite"], result.out
    assert json.loads(read(alone / "generated" / "browse.json"))["build"] == ""
    # With nothing to serve, the site has no data pages.
    result, databases = listed(tmp_path / "none", {})
    assert result and databases == [] and not (tmp_path / "none" / "generated" / "browse").exists(), result.out


ACME_SCHEMA = """
id: https://acme.example/platform
name: acme
title: Acme platform
prefixes:
  linkml: https://w3id.org/linkml/
  acme: https://acme.example/platform/
default_prefix: acme
default_range: string
imports:
  - linkml:types
classes:
  Service:
    description: A service Acme runs.
    attributes:
      name:
        identifier: true
        description: The service's name.
      owner:
        range: Team
        inlined: true
      status:
        range: ServiceStatus
  Team:
    attributes:
      team:
        required: true
      size:
        range: integer
enums:
  ServiceStatus:
    permissible_values:
      LIVE:
      RETIRED:
"""


def linkml_python():
    """A Python that has LinkML: this test's, or else the one of the repository's own sidecar."""
    import importlib.util

    if importlib.util.find_spec("linkml"):
        return sys.executable
    found = REPO / ".lokf" / ".venv" / "bin" / "python"
    if found.is_file() and run([found, "-c", "import linkml"]):
        return found
    pytest.skip("no LinkML here - the smoke test builds a site with the databases of a schema's examples")


def test_the_site_makes_a_database_of_a_schema_s_examples_and_of_the_data_files(tmp_path):
    """data-db.py tables each file under the class it is an object of, and says what LinkML's validator found: a counter-example fails, and a file with no class in its name takes the class it fits."""
    import sqlite3

    python = linkml_python()
    root, out = tmp_path / "host", tmp_path / "out"
    schema = write(root / "src" / "acme" / "schema" / "acme.yaml", ACME_SCHEMA)
    write(root / "tests" / "data" / "valid" / "Service-001.yaml", "name: billing\nowner:\n  team: Payments\n  size: 4\nstatus: LIVE\n")
    write(root / "tests" / "data" / "valid" / "Team-001.json", '{"team": "Search"}')
    write(root / "tests" / "data" / "valid" / "notes.txt", "not an example")
    write(root / "tests" / "data" / "invalid" / "Service-colour.yaml", "name: billing\ncolour: red\n")
    write(root / "tests" / "data" / "invalid" / "Ghost-001.yaml", "name: nobody\n")
    write(root / "tests" / "data" / "invalid" / "Team-torn.yaml", "team: [unclosed\n")
    write(root / "data" / "metadata.yaml", "title: The Datasette metadata of the databases beside it\n")
    write(root / "data" / "Service-search.yaml", "name: search\nstatus: RETIRED\n")
    write(root / "data" / "teams" / "deep" / "payments.yaml", "team: Payments\nsize: 4\n")
    write(root / "data" / "teams" / "report.json", '{"made": "2026-12-09"}')
    write(root / "data" / "teams" / ".cache" / "old.yaml", "team: Old\n")
    write(root / "data" / "notes" / "todo.json", '{"todo": "nothing of the schema"}')
    write(root / "data" / "big" / "Team-large.json", '{"team": "Large"}' + " " * 25_000_000)
    result = run([python, "-I", SITE_TEMPLATES / "scripts" / "data-db.py", schema, root, out, "https://acme.example/tree/main/", "data=data", "examples=tests/data/valid", "counter-examples=tests/data/invalid"])
    assert result, result.out
    assert "data/big holds 1 files of 25.0 MB together, more than the 25 MB the site makes a database of" in result.out, result.out
    assert "no file in data/notes is an object of a class of the Acme platform schema" in result.out, result.out
    listing = json.loads(read(out / "listing.json"))
    made = {d["name"]: d for d in listing["databases"]}
    assert list(made) == ["data", "data-teams", "acme-examples", "acme-counter-examples"], "the data first, then the examples, and no database of a folder too large or with no object of a class"
    assert listing["left"] == [{"folder": "data/big", "url": "https://acme.example/tree/main/data/big", "files": 1, "size": "25.0 MB"}]
    assert [(d["kind"], d["title"], d["source"], d["source_url"]) for d in made.values()] == [
        ("data", "The files of data", "data", "https://acme.example/tree/main/data"),
        ("data", "The files of data/teams", "data/teams", "https://acme.example/tree/main/data/teams"),
        ("examples", "Examples of the schema", "tests/data/valid", "https://acme.example/tree/main/tests/data/valid"),
        ("counter-examples", "Counter-examples of the schema", "tests/data/invalid", "https://acme.example/tree/main/tests/data/invalid")]
    assert made["acme-examples"]["description"] == ("2 files in tests/data/valid, each an example of the class its name begins with. They conform to the Acme platform schema: "
                                                    "LinkML's validator checked each one when this site was built and found no problem.")
    assert made["acme-counter-examples"]["description"] == ("3 files in tests/data/invalid, each made to break the Acme platform schema. None conforms to it: "
                                                            "LinkML's validator checked each one when this site was built and found a problem in each, as the files table says.")
    assert made["data"]["description"] == ("One file in data. It conforms to the Acme platform schema, as an object of the class the files table names: "
                                           "LinkML's validator checked it when this site was built and found no problem.")
    assert made["data-teams"]["description"] == ("2 files in data/teams. When this site was built, LinkML's validator checked each one against the Acme platform schema, "
                                                 "as an object of the class the files table names: 1 conforms, and 1 does not.")
    assert made["acme-examples"]["tables"] == ["files", "Service", "Team"]

    def rows(name, sql):
        db = sqlite3.connect(out / f"{name}.sqlite")
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    assert rows("acme-examples", "select * from files") == [("Service-001.yaml", "Service", "yes", None), ("Team-001.json", "Team", "yes", None)]
    assert rows("acme-examples", "select * from Service") == [("Service-001.yaml", "/", "billing", '{"team": "Payments", "size": 4}', "LIVE")], "an object's own values, and an inlined object as JSON text"
    assert rows("acme-examples", 'select "_file", "_path", team, size from Team order by 1') == [("Service-001.yaml", "/owner", "Payments", 4), ("Team-001.json", "/", "Search", None)], "an inlined object has a row of its own"
    assert rows("acme-examples", "select \"table\", \"from\", \"to\" from pragma_foreign_key_list('Team')") == [("files", "_file", "file")], "a row links the file it is in"
    bad = dict((file, (name, conforms, problems)) for file, name, conforms, problems in rows("acme-counter-examples", "select * from files"))
    assert bad["Ghost-001.yaml"] == (None, "no", "The schema has no class Ghost.")
    assert bad["Service-colour.yaml"][:2] == ("Service", "no") and "colour" in bad["Service-colour.yaml"][2], "a slot the class does not have is a problem, as linkml-validate finds"
    assert bad["Team-torn.yaml"][:2] == ("Team", "no") and bad["Team-torn.yaml"][2].startswith("It cannot be read: ")
    assert rows("acme-counter-examples", "select colour from Service") == [("red",)], "a counter-example's rows show what its file holds, a key of no slot too"
    assert rows("data", "select * from files") == [("Service-search.yaml", "Service", "yes", None)], "the Datasette metadata beside the databases is no data file"
    assert rows("data-teams", "select * from files") == [("deep/payments.yaml", "Team", "yes", None), ("report.json", None, "no", "No class of the schema has all the keys of this file.")], "a file in a hidden folder is not read"
    about = listing["metadata"]["acme-examples"]
    assert about["tables"]["Service"]["description"] == "A service Acme runs." and about["tables"]["Service"]["columns"]["name"] == "The service's name."
    assert about["tables"]["files"]["facets"] == ["class", "conforms"] and about["source_url"] == "https://acme.example/tree/main/tests/data/valid"


def test_the_data_pages_link_a_table_named_after_a_class_to_the_class_s_page():
    """Hugo finds the tables named after classes of the repository's own schema, whatever the case of their letters, and the pages name the schema."""
    layouts = SITE_TEMPLATES / "layouts"
    found, said = read(layouts / "_partials" / "browse-classes.html"), read(layouts / "_partials" / "browse-named.html")
    assert '{{- if not (resources.Get "gendoc/core.txt") -}}' in found, "the schema the bundle is written in names no table"
    assert 'where site.RegularPages "Params.schemaKind" "classes"' in found and "(dict (lower .Title) .RelPermalink)" in found and "index $classes (lower $table)" in found
    assert 'named after {{ if or (eq $k 1) (eq $k $n) }}a class{{ else }}classes{{ end }} of the {{ if not (strings.HasSuffix (lower $named.schema.Title) "schema") }}schema {{ end }}<a href="{{ $named.schema.RelPermalink }}">{{ $named.schema.Title }}</a>' in said, "a title that ends in the word is not given it twice"
    page, listing = read(layouts / "browse" / "page.html"), read(layouts / "browse" / "section.html")
    assert '{{ partial "browse-named.html" $d }}' in page and '{{ partial "browse-named.html" $d }}' in listing
    assert '{{ with $named.links }} data-classes="{{ jsonify . }}" data-schema="{{ $named.schema.Title }}" data-schema-href="{{ $named.schema.RelPermalink }}"{{ end }}' in page
    assert '<h2 id="{{ $d.page }}">' in listing, "two databases whose names differ only in case have headings with their own anchors"
    assert '{{ if eq $d.kind "database" }}{{ with $.Params.browse.build }}, built by <code>{{ . }}</code>{{ end }}{{ end }}' in listing, "the command is said of the databases it builds"
    assert "{{- with .Params.browse.left }}" in listing and '<li><a href="{{ .url }}">{{ .folder }}</a>, {{ .files }} files, {{ .size }}</li>' in listing, "a folder too large for a database is linked on the forge"


def test_prepare_finds_the_data_by_itself_and_browse_none_serves_none():
    """prepare.sh reads data/ when browse is not set, and the tests/data of the project the schema shown is in, and a database it makes is an extra the build does without."""
    script = read(SITE_TEMPLATES / "scripts" / "prepare.sh")
    assert 'if [ "$browse" != none ]; then' in script
    assert 'elif [ -n "$(databases data)" ]; then\n    folder=data' in script, "with no browse, the databases are those in data/"
    assert 'if [ -z "$browse" ] && [ -d "$root/data" ]; then sources+=("data=data"); fi' in script, "a folder browse names takes the place of data/"
    assert 'tests="${shown%/src/*/schema/*.yaml}/tests/data"' in script and 'sources+=("examples=$tests/valid")' in script and 'sources+=("counter-examples=$tests/invalid")' in script
    assert script.count("shown=$model") == 2 and "shown=\nnamed=$(value schema)" in script, "the schema of a package, of the bundle or of LOKF core has no examples in the repository"
    assert '"${lokf[@]}" python -I "$here/scripts/data-db.py" "$shown" "$root" "$made" "$repo_url/tree/$ref" "${sources[@]}" ||' in script
    assert 'rm -rf "$made"; }' in script, "when data-db.py stops, the site is built without its databases"


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_view_of_a_database_has_an_address_that_reads_back_as_it_was_written():
    """A table or a key may hold any character, and an address of the page's own, such as #main, is no view."""
    script = BROWSER + VIEWER + r"""
const back = (hash) => { const at = viewer.route(hash); return at && [at.parts, [...at.options]]; };
console.log(JSON.stringify({
  written: viewer.address(["a b", "c/d"], [["_sort", "x y"]]),
  odd: back(viewer.address(["a/b c", "x?y#z%", 'é "ü"'], [["q&x", "1=2 +3"], ["_search", "100%"], ["_facet", "a"], ["_facet", "b"]])),
  statement: back(viewer.address([], [["sql", "select '?' as \"a?b\" -- #/x?y"]])),
  tables: ["", "#", "#/"].map(back),
  other: ["#main", "#heading-2"].map(back),
  unreadable: back("#/%E0%A4%A/x?y=1"),
  filters: [["owner"], ["owner", "contains"], ["_sort"], ["_facet", "exact"]].map((given) => viewer.filterKey(...given)),
}));
"""
    result = run(["node", "-e", script], env={"SCRIPT": BROWSE}, stdout_only=True)
    assert result, result.out
    assert json.loads(result.out) == {
        "written": "#/a%20b/c%2Fd?_sort=x+y",
        "odd": [["a/b c", "x?y#z%", 'é "ü"'], [["q&x", "1=2 +3"], ["_search", "100%"], ["_facet", "a"], ["_facet", "b"]]],
        "statement": [[], [["sql", "select '?' as \"a?b\" -- #/x?y"]]],
        "tables": [[[], []]] * 3,
        "other": [None, None],
        "unreadable": [[], []],
        "filters": ["owner", "owner__contains", "_sort__exact", "_facet__exact"],
    }, result.out


SERVICES = '''
create table service (id text primary key, owner, note text, cost, code);
insert into service values
  ('a', 'Acme', 'runs the 100% plan', 5, '5'),
  ('b', 'Beta', 'under_score', 5.5, 5),
  ('c', 'Acme', null, 12, '05'),
  ('d', 'O''Brien', 'a "quoted" note', 7, 'x'),
  ('e', null, 'last', null, null);
create table "odd ""name""" ("a b" text, "q""x" text, "_sort" text);
insert into "odd ""name""" values ('1', 'one', 'k'), ('2', 'two', 'k'), ('3', 'three', 'm');
'''
INDEX = "create virtual table service_fts using fts5(note, content='service'); insert into service_fts(rowid, note) select rowid, note from service;"


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_only_a_name_the_database_holds_reaches_a_statement_and_every_value_is_bound():
    """Each address is made into the statement the page would run, and SQLite runs it: the rows are the ones asked for, and no word of the address is SQL."""
    import sqlite3
    from urllib.parse import quote, urlencode

    everything = ["a", "b", "c", "d", "e"]
    cases = [
        ("service", [], everything),
        ("service", [("owner", "Acme")], ["a", "c"]),
        ("service", [("owner", "O'Brien")], ["d"]),
        ("service", [("owner__not", "Acme")], ["b", "d"]),
        # A column with no declared type holds 5 as a number and as text, and the address finds both.
        ("service", [("code", "5")], ["a", "b"]),
        ("service", [("code", "05")], ["c"]),
        ("service", [("code__not", "5")], ["c", "d"]),
        ("service", [("cost__gt", "6")], ["c", "d"]),
        ("service", [("cost__gte", "7")], ["c", "d"]),
        ("service", [("cost__lt", "5.5")], ["a"]),
        ("service", [("cost__lte", "5.5")], ["a", "b"]),
        ("service", [("cost__isnull", "1")], ["e"]),
        ("service", [("cost__notnull", "1")], ["a", "b", "c", "d"]),
        # The reader's own % and _ stand for themselves.
        ("service", [("note__contains", "100%")], ["a"]),
        ("service", [("note__contains", "%")], ["a"]),
        ("service", [("note__contains", "_")], ["b"]),
        ("service", [("note__startswith", "under")], ["b"]),
        ("service", [("note__startswith", "score")], []),
        ("service", [("owner", "Acme"), ("cost__gt", "6")], ["c"]),
        ("service", [("_search", "quoted")], ["d"]),
        ("service", [("_search", "%")], ["a"]),
        ("service", [("_search", "  Acme ")], ["a", "c"]),
        ("service", [("_sort_desc", "cost")], ["c", "d", "b", "a", "e"]),
        ("service", [("_sort", "owner")], ["e", "a", "c", "b", "d"]),
        ("service", [("_sort", "owner"), ("_sort_desc", "id")], ["e", "d", "c", "b", "a"]),
        # What names nothing of the table is left out.
        ("service", [("_sort", 'id"; drop table service; --')], everything),
        ("service", [('id"; drop table service; --', "a")], everything),
        ("service", [("owner__regexp", ".*"), ("owner__constructor", "x"), ("toString", "x"), ("__proto__", "x")], everything),
        # A value is a value, whatever it holds.
        ("service", [("owner", "x' or '1'='1")], []),
        ("service", [("owner", 'x" or "1"="1')], []),
        ("service", [("_search", "x%' or 1=1 --")], []),
        ('odd "name"', [], [1, 2, 3]),
        ('odd "name"', [("a b", "1")], [1]),
        ('odd "name"', [('q"x__contains', "o"), ("_sort_desc", "a b")], [2, 1]),
        ('odd "name"', [("_sort__exact", "k")], [1, 2]),
        ('odd "name"', [("_sort", 'q"x')], [1, 3, 2]),
        # A full-text index is asked for each word and its beginning, and its own syntax is quoted away.
        ("indexed", [("_search", "quot")], ["d"]),
        ("indexed", [("_search", "plan runs")], ["a"]),
        ("indexed", [("_search", 'note: OR "x')], []),
        ("indexed", [("_search", "runs"), ("owner", "Acme")], ["a"]),
    ]
    db = sqlite3.connect(":memory:")
    db.executescript(SERVICES)
    try:
        db.executescript(INDEX)
    except sqlite3.OperationalError:
        cases = [case for case in cases if case[0] != "indexed"]
    held = db.execute("select count(*) from sqlite_master").fetchone()
    script = BROWSER + VIEWER + r"""
// The tables as the page learns them from the database.
const columns = (...names) => names.map((name) => ({ name }));
const service = { name: "service", columns: columns("id", "owner", "note", "cost", "code"), key: [{ name: "id", sql: '"id"' }], about: {} };
const tables = { service, indexed: { ...service, search: { index: "service_fts", on: "rowid" } }, 'odd "name"': { name: 'odd "name"', columns: columns("a b", 'q"x', "_sort"), key: [{ name: "rowid", sql: "rowid" }], rowid: "rowid", about: {} } };
const made = JSON.parse(process.env.CASES).map((hash) => {
  const at = viewer.route(hash);
  const table = tables[at.parts[0]];
  const state = viewer.reading(table, at.options);
  const written = (put) => `select ${table.key[0].sql} from ${viewer.quote(table.name)}${viewer.where(table, state, put)}${viewer.order(table, state)}`;
  const { bind, put } = viewer.binder();
  return { sql: written(put), bind, literal: written(viewer.literal) };
});
const pages = ["3", "2.7", "0", "-1", "abc", "Infinity", "1e300", ""].map((n) => viewer.reading(service, new URLSearchParams([["_page", n]])).page);
console.log(JSON.stringify({ made, pages }));
"""
    hashes = [f"#/{quote(name, safe='')}?{urlencode(options)}" for name, options, _ in cases]
    result = run(["node", "-e", script], env={"SCRIPT": BROWSE, "CASES": json.dumps(hashes)}, stdout_only=True)
    assert result, result.out
    answer = json.loads(result.out)
    names = {"service", "service_fts", "id", "owner", "note", "cost", "code", 'odd "name"', "a b", 'q"x', "_sort"}
    for (_, _, rows), hash_, made in zip(cases, hashes, answer["made"], strict=True):
        assert [row[0] for row in db.execute(made["sql"], made["bind"])] == rows, (hash_, made)
        assert [row[0] for row in db.execute(made["literal"])] == rows, (hash_, made)
        quoted = re.findall(r'"((?:[^"]|"")*)"', made["sql"])
        assert {name.replace('""', '"') for name in quoted} <= names, f"{hash_} put a name of its own into {made['sql']}"
        bare = re.sub(r'"(?:[^"]|"")*"', "name", made["sql"]).replace("escape '\\'", "escape")
        assert re.fullmatch(r"[a-z0-9 ?(),=<>]+", bare), f"{hash_} put a value into {made['sql']}"
    assert db.execute("select count(*) from sqlite_master").fetchone() == held
    assert answer["pages"] == [3, 2, 1, 1, 1, 1, 1, 1], "a page that is no whole number from 1 is the first"


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_database_s_page_reads_an_index_a_label_and_a_number_as_the_database_means_them():
    """A full-text index names the table it covers in the statement that made it, a row's label is found as Datasette finds it, and text is a number only when it is the one way to write it."""
    script = BROWSER + VIEWER + r"""
console.log(JSON.stringify({
  indexed: [
    "CREATE VIRTUAL TABLE docs_fts USING fts5(title, body, content='docs', content_rowid='id')",
    'create virtual table "f" using FTS5 (a, content_rowid=[row id], content="my docs")',
    "create virtual table f using fts5(a, content = `d`, tokenize = 'porter')",
    "create virtual table f using fts5(a, b)",
    "create virtual table f using fts5(my_content, content='')",
    "create virtual table f using fts4(a, content='docs')",
    "create virtual table r using rtree(id, x0, x1)",
  ].map(viewer.indexed),
  labelled: [[["id", "name", "x"]], [["id", "Title"]], [["id", "label"]], [["pk", "value", "more"]], [["id", "pk"]], [["id", "name"], "id"], [["a", "b"], "c"]].map((given) => viewer.labelled(...given) ?? null),
  spelled: ["5", "-5", "5.5", "05", "5.0", "1e3", "+5", " 5", "", "9007199254740993", "-0"].map((text) => viewer.spelled(text) ?? null),
  csv: viewer.csv([["a", "b,c"], [1, 'say "hi"'], [null, { bytes: 3 }], ["two\nlines", 2.5]]),
}));
"""
    result = run(["node", "-e", script], env={"SCRIPT": BROWSE}, stdout_only=True)
    assert result, result.out
    assert json.loads(result.out) == {
        "indexed": [{"content": "docs", "rowid": "id"}, {"content": "my docs", "rowid": "row id"}, {"content": "d"}, {}, {"content": ""}, None, None],
        "labelled": ["name", "Title", "label", None, None, "id", None],
        "spelled": [5, -5, 5.5, None, None, None, None, None, None, None, None],
        "csv": 'a,"b,c"\r\n1,"say ""hi"""\r\n,\r\n"two\nlines",2.5\r\n',
    }, result.out


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_the_worker_opens_the_database_for_reading_alone_and_stops_at_the_rows_it_is_asked_for(tmp_path):
    """The worker is run beside an engine that records what it is asked: SQLite comes from beside the worker, the copy it opens is read-only, a statement's rows end at the limit, and a failure is answered in words."""
    js = tmp_path / "js"
    write(js / "package.json", '{"type": "module"}')
    write(js / "browse-worker.js", read(SITE_TEMPLATES / "assets" / "js" / "browse-worker.js"))
    write(js / "vendor" / "sqlite3.js", "export default async (options) => { globalThis.engines.push(import.meta.url); globalThis.located = options.locateFile('sqlite3.wasm', '/elsewhere/'); return globalThis.sqlite3; };")
    script = r"""
const { pathToFileURL } = require("url");
const posted = [];
const log = [];
let heard;
globalThis.addEventListener = (type, call) => { heard = call; };
globalThis.postMessage = (message) => posted.push(message);
// A database of 300 bytes, last written in WAL mode, that arrives in three parts and is larger than the page was told.
const file = new Uint8Array(300).fill(9);
file.set([2, 2], 18);
globalThis.fetch = async (url) => {
  if (url.endsWith("gone.sqlite")) return { ok: false, status: 404, statusText: "Not Found" };
  const parts = [file.subarray(0, 100), file.subarray(100, 250), file.subarray(250)];
  return { ok: true, body: { getReader: () => ({ read: async () => (parts.length ? { done: false, value: parts.shift() } : { done: true }) }) } };
};
globalThis.sqlite3 = {
  config: { warn: () => log.push("warned") },
  version: { libVersion: "3.99.0" },
  capi: {
    SQLITE_DESERIALIZE_FREEONCLOSE: 1, SQLITE_DESERIALIZE_RESIZEABLE: 2, SQLITE_DESERIALIZE_READONLY: 4,
    sqlite3_deserialize(pointer, schema, memory, size, room, flags) { log.push({ pointer, schema, mode: [...memory.slice(18, 20)], held: memory.length, size, room, flags }); return 0; },
  },
  wasm: { allocFromTypedArray: (bytes) => Uint8Array.from(bytes) },
  oo1: { DB: class {
    pointer = 7;
    checkRc(rc) { log.push({ checked: rc }); }
    selectValue(sql) { log.push({ selected: sql }); }
    exec({ sql, bind, rowMode, columnNames, callback }) {
      if (sql === "selec") throw new Error('SQLITE_ERROR: sqlite3 result code 1: near "selec": syntax error');
      columnNames.push("n", "data");
      for (let n = 1; n <= 5; n++) {
        log.push({ stepped: n, rowMode, bind });
        if (callback([n, n === 2 ? new Uint8Array(3) : null]) === false) break;
      }
    }
  } },
};
globalThis.engines = [];
const worker = pathToFileURL(process.env.SCRIPT).href;
(async () => {
  await import(worker);
  const ask = async (message) => { await heard({ data: message }); return posted.pop(); };
  const opened = await ask({ id: 1, open: { url: "https://acme.example/browse/acme.sqlite", size: 200, engine: "1a2b3c4d", wasm: "5e6f7a8b" } });
  const progress = posted.splice(0).map((message) => message.progress);
  globalThis.sqlite3.config.warn("a statement failed");
  const start = log.splice(0);
  const cut = await ask({ id: 2, sql: "select", bind: [1], limit: 2 });
  const steps = log.splice(0);
  const whole = await ask({ id: 3, sql: "select", bind: [], limit: Infinity });
  const wrong = await ask({ id: 4, sql: "selec", bind: [], limit: 10 });
  const named = await ask({ id: 5, open: { url: "https://acme.example/browse/acme.sqlite", size: 300, engine: "https://evil.example/x.js", wasm: "//evil.example/x.wasm" } });
  posted.splice(0);
  const gone = await ask({ id: 6, open: { url: "https://acme.example/browse/gone.sqlite", size: 200, engine: "1a2b3c4d", wasm: "5e6f7a8b" } });
  const here = new URL(".", worker).href;
  console.log(JSON.stringify({ opened, named, progress, engines: globalThis.engines.map((url) => url.replace(here, "")), located: globalThis.located.replace(here, ""), start, cut, steps, whole: [whole.rows.length, whole.more], wrong, gone, left: posted.length }));
})();
"""
    result = run(["node", "-e", script], env={"SCRIPT": js / "browse-worker.js"}, stdout_only=True)
    assert result, result.out
    answer = json.loads(result.out)
    assert answer["opened"] == {"id": 1, "version": "3.99.0"} and answer["named"] == {"id": 5, "version": "3.99.0"}
    assert answer["engines"] == ["vendor/sqlite3.js?v=1a2b3c4d", "vendor/sqlite3.js?v=https%3A%2F%2Fevil.example%2Fx.js"], "the module is the one beside the worker, of the release the page names, and a message gives no address to load"
    assert answer["located"] == "vendor/sqlite3.wasm?v=%2F%2Fevil.example%2Fx.wasm", "the binary is the one beside the worker, wherever the module would look"
    assert answer["progress"] == [0.5, 1, 1], "a file larger than the page was told still loads, and its progress never passes the whole"
    assert answer["start"] == [
        # The whole file, with the two bytes of its header that say WAL set to the plain mode, in memory SQLite owns (1) and will not write to (4).
        {"pointer": 7, "schema": "main", "mode": [1, 1], "held": 300, "size": 300, "room": 300, "flags": 5},
        {"checked": 0},
        {"selected": "select count(*) from sqlite_master"},
    ], "the database is opened for reading alone, and read once so a file that is no database fails here"
    assert answer["cut"] == {"id": 2, "columns": ["n", "data"], "rows": [[1, None], [2, {"bytes": 3}]], "more": True}, "a blob is answered as its size"
    assert answer["steps"] == [{"stepped": n, "rowMode": "array", "bind": [1]} for n in (1, 2, 3)], "the statement ends at the row past the limit"
    assert answer["whole"] == [5, False]
    assert answer["wrong"] == {"id": 4, "error": 'near "selec": syntax error'}, "SQLite's own words, without its code"
    assert answer["gone"] == {"id": 6, "error": "404 Not Found"} and answer["left"] == 0, "each message gets one answer"


ENGINE = '''
"""One statement of a database's page, answered as its worker answers it, by the SQLite this Python holds: the statement on stdin, the database as the argument."""
import json, sqlite3, sys
asked = json.load(sys.stdin)
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
try:
    cursor = db.execute(asked["sql"], asked["bind"])
    rows = cursor.fetchall() if asked["limit"] is None else cursor.fetchmany(asked["limit"] + 1)
    shown = [[{"bytes": len(value)} if isinstance(value, bytes) else value for value in row] for row in rows[:asked["limit"]]]
    print(json.dumps({"columns": [column[0] for column in cursor.description or []], "rows": shown, "more": len(rows) > len(shown)}))
except sqlite3.Error as error:
    print(json.dumps({"error": str(error)}))
'''
ACME = '''
create table owner (id integer primary key, name text);
insert into owner values (1, 'Acme <b>Ltd</b>'), (2, 'Beta');
create table service (id text primary key, owner_id integer references owner(id), note text, home text);
insert into service values
  ('svc-a', 1, '<img src=x onerror=alert(1)>', 'https://acme.example/a'),
  ('svc-b', 2, 'plain', 'javascript:alert(1)'),
  ('svc-c', 1, null, null);
create table log (at text, service text references service, line blob);
insert into log values ('2026-01-01', 'svc-a', x'0102');
create view live as select id from service where note is not null;
create table "x""; drop table log; --" ("a""b" text, "<i>c</i>" text);
insert into "x""; drop table log; --" values ('one', 'two');
create table kept (id integer primary key);
'''
DRAWN = r"""
// A page whose elements keep what a script gives them, so a test reads what was drawn, and a worker that answers from a real SQLite.
const { spawnSync } = require("child_process");
class Made {
  constructor(tag) { Object.assign(this, { tag, kids: [], attributes: {}, dataset: {}, heard: {}, hidden: false }); }
  append(...kids) { this.kids.push(...kids); }
  prepend(...kids) { this.kids.unshift(...kids); }
  replaceChildren(...kids) { this.kids = kids; }
  hasChildNodes() { return this.kids.length > 0; }
  get children() { return this.kids.filter((kid) => kid instanceof Made); }
  get textContent() { return this.kids.map((kid) => (kid instanceof Made ? kid.textContent : kid)).join(""); }
  set textContent(words) { this.kids = words === "" ? [] : [String(words)]; }
  set innerHTML(words) { throw new Error("the page was written as HTML"); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(type, call) { this.heard[type] = call; }
  all() { return [this, ...this.children.flatMap((kid) => kid.all())]; }
  contains() { return false; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  focus() {}
}
const workers = [];
const asked = [];
let owed = 0;
globalThis.Worker = class {
  constructor(url, options) { Object.assign(this, { url, type: options.type, heard: {} }); workers.push(this); }
  addEventListener(type, call) { this.heard[type] = call; }
  terminate() { this.ended = true; }
  postMessage({ id, open, ...statement }) {
    if (open) this.opened = open;
    else asked.push(statement);
    // A statement that never ends, for the page to stop.
    if (statement.sql === "wait") return;
    const answer = open ? { version: "3" } : JSON.parse(spawnSync(process.env.PYTHON, ["-I", process.env.ENGINE, process.env.DATABASE], { input: JSON.stringify(statement), encoding: "utf8" }).stdout);
    owed++;
    setImmediate(() => { owed--; if (!this.ended) this.heard.message({ data: { id, ...answer } }); });
  }
};
const stage = new Made("div");
const top = new Made("div");
const parts = { ".browse__status": new Made("p"), progress: new Made("progress"), ".browse__stage": stage, ".browse__top": top };
ids.browse = Object.assign(new Made("div"), {
  dataset: { src: "/acme-platform/browse/acme.sqlite", name: "acme", bytes: "8192", size: "8 kB", metadata: "/acme-platform/browse/metadata.json",
    classes: JSON.stringify([{ table: "owner", href: "/acme-platform/schema/classes/Owner/" }]), schema: "Acme <i>model</i>", schemaHref: "/acme-platform/schema/",
    engine: "/acme-platform/js/vendor/sqlite3.js?v=1", wasm: "/acme-platform/js/vendor/sqlite3.wasm?v=2", worker: "/acme-platform/js/browse-worker.min.js?v=3" },
  querySelector: (selector) => parts[selector],
});
document.createElement = (tag) => new Made(tag);
globalThis.location = new URL("https://acme.example/acme-platform/browse/acme/");
globalThis.history = { replaceState: (state, title, hash) => { location.hash = hash; } };
globalThis.fetch = async () => ({ ok: true, json: async () => JSON.parse(process.env.METADATA) });
// The view an address names, once the page has drawn it.
const go = async (hash) => { location.hash = hash; await tell("window", "hashchange"); };
const quiet = async () => { do { await settle(); await settle(); } while (owed); };
const text = (node) => node.textContent;
const every = (tag) => stage.all().filter((node) => node.tag === tag);
const lines = () => every("tr").map((line) => line.children.map(text));
const links = () => every("a").map((node) => [node.textContent, node.href]);
const press = (node, type) => node.heard[type]({ preventDefault() {} });
const tags = new Set();
const seen = () => { for (const node of stage.all()) tags.add(node.tag); };
"""


@pytest.mark.skipif(not have("node"), reason="node not installed locally - CI runs the site's script")
def test_a_database_s_page_writes_what_the_database_holds_as_text_and_runs_no_statement_a_link_carries(tmp_path):
    """The page's script is run on a page that keeps what it draws, with a worker that answers from a real SQLite: a name or a value of the database is text wherever it is shown."""
    import sqlite3

    if sqlite3.sqlite_version_info < (3, 37):
        pytest.skip("this Python's SQLite has no pragma_table_list, which the page reads the tables from")
    database = tmp_path / "acme.sqlite"
    db = sqlite3.connect(database)
    db.executescript(ACME)
    db.close()
    metadata = {"databases": {"acme": {"tables": {"kept": {"hidden": True}, "service": {"description": "What <em>runs</em>.", "facets": ["owner_id"]}}}}}
    script = BROWSER + DRAWN + r"""
(async () => {
  vm.runInThisContext(fs.readFileSync(process.env.SCRIPT, "utf8"));
  await tell("window", "DOMContentLoaded");
  await quiet();
  const tabs = () => top.children[0].children.map((tab) => [tab.textContent, tab.href, tab.attributes["aria-current"] ?? null]);
  const out = { worker: [workers[0].url, workers[0].type, workers[0].opened], tabs: [tabs()] };
  out.engine = [top.children.at(-1).className, top.children.at(-1).textContent];
  seen();
  out.tables = { items: every("li").map(text), links: links(), kept: every("summary").map(text) };
  asked.length = 0;
  await go("#/service?owner_id=1");
  seen();
  out.rows = { asked: asked.splice(0), lines: lines(), links: links(), said: every("p").map(text), counted: every("li").map(text) };
  out.tabs.push(tabs());
  await go("#/service");
  seen();
  out.all = { lines: lines(), outside: links().map(([, href]) => href).filter((href) => !href.startsWith("#/")) };
  await go("#/owner");
  out.named = { said: every("p").map(text)[0], links: links().filter(([, href]) => href.startsWith("/acme-platform/schema/")) };
  await go("#/service/svc-a");
  seen();
  out.row = { heading: every("h2").map(text), values: every("dd").map(text), links: links() };
  await go("#/log");
  seen();
  out.log = { lines: lines(), links: links().filter(([, href]) => href.startsWith("#/log/") || href.startsWith("#/service/")) };
  asked.length = 0;
  await go("#/x%22%3B%20drop%20table%20log%3B%20--");
  seen();
  out.odd = { asked: asked[0], lines: lines() };
  await go("#/nothing");
  out.nothing = stage.children.map(text);
  await go("#main");
  out.other = stage.children.map(text);
  // A statement in an address is put in the box, and runs when the reader says.
  asked.length = 0;
  await go("#/?sql=select+home%2C+note+from+service+order+by+id");
  const [form] = every("form");
  const [box] = every("textarea");
  out.sql = { before: asked.splice(0), box: box.value };
  out.tabs.push(tabs());
  await press(form, "submit");
  seen();
  out.sql.after = asked.splice(0);
  out.sql.lines = lines();
  out.sql.links = links();
  out.sql.said = every("p").map(text);
  out.sql.address = location.hash;
  // A statement that does not end is stopped with its worker, and the next runs on another.
  const [, halt] = every("button");
  box.value = "wait";
  const running = press(form, "submit");
  await settle();
  out.stop = { during: [halt.textContent, halt.hidden, every("p").map(text)[1]] };
  halt.heard.click();
  await running;
  out.stop.after = [halt.hidden, every("p").filter((node) => node.className === "alert").map(text), workers.length, workers[0].ended === true];
  box.value = "select 1 as one";
  await press(form, "submit");
  out.stop.next = lines();
  out.tags = [...tags].sort();
  console.log(JSON.stringify(out));
})();
"""
    env = {"SCRIPT": BROWSE, "PYTHON": sys.executable, "ENGINE": write(tmp_path / "engine.py", ENGINE), "DATABASE": database, "METADATA": json.dumps(metadata)}
    result = run(["node", "-e", script], env=env, stdout_only=True)
    assert result, result.out
    drawn = json.loads(result.out)
    assert drawn["worker"] == ["/acme-platform/js/browse-worker.min.js?v=3", "module", {
        "url": "https://acme.example/acme-platform/browse/acme.sqlite", "size": 8192,
        "engine": "1", "wasm": "2"}], "the worker is a module of the site's, told where the site keeps the database and which release of SQLite the page was built with"
    assert drawn["tabs"] == [[["Tables", "#/", current], ["SQL", "#/?sql=", sql]] for current, sql in (("page", None), ("true", None), (None, "page"))], "the tab of the view, or of the views a table is among"
    assert drawn["engine"] == ["browse__engine muted", "SQLite Wasm 3 runs this page in your browser."], "the toolbar names the release of SQLite that the engine reports"
    odd = 'x"; drop table log; --'
    assert drawn["tables"] == {
        "items": ["live 2 rows view", "log 1 row", "owner 2 rows class", "service 3 rowsWhat <em>runs</em>.", f"{odd} 1 row", "kept 0 rows"],
        "links": [["live", "#/live"], ["log", "#/log"], ["owner", "#/owner"], ["class", "/acme-platform/schema/classes/Owner/"], ["service", "#/service"], [odd, "#/x%22%3B%20drop%20table%20log%3B%20--"], ["kept", "#/kept"]],
        "kept": ["1 table kept out of the list"],
    }
    where = '("owner_id" = ?1 or "owner_id" = ?2)'
    assert drawn["rows"]["asked"] == [
        {"sql": f'select "id", "owner_id", "note", "home" from "service" where {where} order by "id" limit 101 offset 0', "bind": ["1", 1], "limit": 100},
        {"sql": f'select count(*) from "service" where {where}', "bind": ["1", 1], "limit": None},
        {"sql": f'select "owner_id", count(*) from "service" where {where} group by 1 order by 2 desc, 1 limit 31', "bind": ["1", 1], "limit": 30},
        # The label of the row each value names: once for the cells, once for the counted values.
        *[{"sql": 'select "id", "name" from "owner" where "id" in (?1)', "bind": [1], "limit": None}] * 2,
    ]
    assert drawn["rows"]["lines"] == [["id", "owner_id", "note", "home"], ["svc-a", "Acme <b>Ltd</b> 1", "<img src=x onerror=alert(1)>", "https://acme.example/a"], ["svc-c", "Acme <b>Ltd</b> 1", "", ""]]
    for link in (["svc-a", "#/service/svc-a"], ["Acme <b>Ltd</b>", "#/owner/1"], ["https://acme.example/a", "https://acme.example/a"], ["\u00d7", "#/service"],
                 ["note", "#/service?owner_id=1&_sort=note"], ["Count its values", "#/service?owner_id=1&_facet=home"]):
        assert link in drawn["rows"]["links"], link
    assert drawn["rows"]["said"][:2] == ["What <em>runs</em>.", "2 rows."] and drawn["rows"]["counted"] == ["owner_id is 1 \u00d7", "Acme <b>Ltd</b> 2"]
    assert drawn["named"] == {"said": "Named after the class owner of the schema Acme <i>model</i>.", "links": [["owner", "/acme-platform/schema/classes/Owner/"], ["Acme <i>model</i>", "/acme-platform/schema/"]]}, \
        "a table named after a class links the class's page and the schema's, and the schema's title is text"
    assert drawn["all"]["lines"][2] == ["svc-b", "Beta 2", "plain", "javascript:alert(1)"] and drawn["all"]["outside"] == ["https://acme.example/a"], "a value is a link only as a web address, or as the key of another row"
    assert drawn["row"] == {"heading": ["svc-a"], "values": ["svc-a", "Acme <b>Ltd</b> 1", "<img src=x onerror=alert(1)>", "https://acme.example/a"],
                            "links": [["service", "#/service"], ["Acme <b>Ltd</b>", "#/owner/1"], ["https://acme.example/a", "https://acme.example/a"], ["1 row", "#/log?service=svc-a"]]}
    assert drawn["log"] == {"lines": [["Row", "at", "service", "line"], ["1", "2026-01-01", "svc-a", "2 bytes of binary data"]], "links": [["1", "#/log/1"], ["svc-a", "#/service/svc-a"]]}
    assert drawn["odd"] == {"asked": {"sql": 'select rowid, "a""b", "<i>c</i>" from "x""; drop table log; --" order by rowid limit 101 offset 0', "bind": [], "limit": 100},
                            "lines": [["Row", 'a"b', "<i>c</i>"], ["1", "one", "two"]]}, "a name of the database is quoted in a statement, and text on the page"
    assert drawn["nothing"] == ["No such table", "This database has no table named nothing."] == drawn["other"], "an address of the page's own, such as #main, leaves the view as it is"
    statement = "select home, note from service order by id"
    assert drawn["sql"]["before"] == [] and drawn["sql"]["box"] == statement, "a link's statement waits in the box"
    assert drawn["sql"]["after"] == [{"sql": statement, "bind": [], "limit": 1000}] and drawn["sql"]["address"] == "#/?sql=select+home%2C+note+from+service+order+by+id"
    assert drawn["sql"]["lines"] == [["home", "note"], ["https://acme.example/a", "<img src=x onerror=alert(1)>"], ["javascript:alert(1)", "plain"], ["", ""]] and drawn["sql"]["links"] == [], "its rows are text alone"
    assert drawn["sql"]["said"][1] == "3 rows."
    assert drawn["stop"] == {"during": ["Stop", False, "Running."], "after": [True, ["Stopped."], 2, True], "next": [["one"], ["1"]]}, "Stop ends the worker with its statement, and the next statement runs on another"
    assert not {"img", "b", "i", "em", "script"} & set(drawn["tags"]) and {"table", "td", "a", "form"} <= set(drawn["tags"]), "no element is made of what the database holds"
