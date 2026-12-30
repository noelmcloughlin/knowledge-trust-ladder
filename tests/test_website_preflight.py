"""website-preflight.sh always ends on its summary line and exits 0, whatever the host lacks.

It runs on this repository, and on a bare directory with no bundle, no git and
no site. It:

- reads a README's title, and says when there is none;
- warns of another Pages publisher, but not of its own workflow, and names
  an mkdocs site as the one the site replaces;
- warns of a changelog with no released version;
- reads the owner and the name from the origin remote;
- reads the site's address from the Pages API, a private site's own domain
  included, and warns when site.toml's baseURL differs;
- names the registry npm reads for the repository, without its login, and
  with no npm warns where the site committed its copies;
- names the report script the sidecar must still install;
- finds a LinkML schema in the folder site.toml's linkml names, at the root
  or under .linkml/, and a domain host's federation workflow;
- reads the README, the docs, the changelog and the figures from the folder
  site.toml's source names;
- warns when site.toml's source or schema names a path the repository does
  not have;
- settles the site's folder: website/, or ktl-website/ where website/ is
  another site's, on a first run and on a rerun, and names the earlier Astro
  site as one to move. The skill's page gives the same rule, in the order
  the preflight tries its cases.

Run under sh it stops on one line that names bash.

The rows its prerequisites page must carry for each line stay in the contract
script, check 12w: that is a fact about this repository's own pages.
"""

from __future__ import annotations

import json
import os
import re
import shutil

import pytest

from conftest import REPO, SCRIPTS, TEMPLATES, WEBSITE, WEBSITE_PREFLIGHT, WEBSITE_TEMPLATES, Git, bash, have, matches, read, run, write


def preflight(*args, cwd=None):
    return bash(WEBSITE_PREFLIGHT, *args, cwd=cwd)


def skeleton(root):
    """A host with the sidecar's dummy bundle and its report script, and nothing else."""
    shutil.copytree(TEMPLATES / "knowledge", root / ".lokf" / "knowledge")
    (root / ".lokf" / "scripts").mkdir()
    shutil.copy(SCRIPTS / "knowledge-report.sh", root / ".lokf" / "scripts")
    return root


def test_runs_on_this_repository_and_ends_on_its_summary_line():
    result = preflight(".", cwd=REPO)
    assert result and matches(result.out, r"^Preflight: "), f"preflight failed on this repository: {result.out}"


def test_copes_with_a_bare_directory(tmp_path):
    result = preflight(cwd=tmp_path)
    assert (
        result
        and matches(result.out, r"^missing bundle")
        and matches(result.out, r"^info    git ")
        and matches(result.out, r"^ok      website .*no website/ yet - Step 1 installs the site there")
        and matches(result.out, r"^Preflight: ")
    ), f"preflight misbehaves on a bare directory: {result.out}"


def test_reads_a_readme_title_and_says_when_there_is_none(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "README.md", "# Acme\n\nThe platform.\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r'^ok      readme .*titled "Acme"'), f"preflight missed the title: {result.out}"
    write(tmp_path / "README.md", "Acme\n\nThe platform.\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    readme .*no '# ' title"), f"preflight missed the missing title: {result.out}"


def test_warns_of_another_pages_publisher(tmp_path):
    skeleton(tmp_path)
    write(
        tmp_path / ".github" / "workflows" / "deploy-docs.yaml",
        "name: docs\non: push\njobs:\n  d:\n    runs-on: ubuntu-latest\n    steps:\n      - run: mkdocs gh-deploy --force\n",
    )
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    pages .*deploy-docs\.yaml"), f"preflight missed the publisher: {result.out}"
    assert not matches(result.out, r"^info    mkdocs"), f"preflight named an mkdocs site with no mkdocs.yml: {result.out}"
    write(tmp_path / "mkdocs.yml", "site_name: acme\nsite_url: https://acme.github.io/acme-platform\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    pages .*deploy-docs\.yaml, mkdocs\.yml with a site_url"), f"preflight missed mkdocs' site_url: {result.out}"
    assert matches(result.out, r"^info    mkdocs +mkdocs\.yml at the root - the site replaces it: .*redirects and docsExclude"), (
        f"preflight did not name the mkdocs site the site replaces: {result.out}"
    )


def test_leaves_its_own_workflow_out_of_the_publishers(tmp_path):
    skeleton(tmp_path)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    shutil.copy(WEBSITE_TEMPLATES / "github" / "knowledge-website.yaml", tmp_path / ".github" / "workflows")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      pages "), f"preflight took its own workflow for a publisher: {result.out}"


def test_warns_of_a_changelog_with_no_released_version(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n\n- Something.\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    changelog .*no '## \[version\] - date' heading"), (
        f"preflight missed the unreleased changelog: {result.out}"
    )
    write(tmp_path / "CHANGELOG.md", "# Changelog\n\n## [1.0.0] - 2026-01-01\n\n- Something.\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      changelog .*1 released version"), f"preflight missed the release: {result.out}"


def test_reads_the_owner_and_the_name_from_the_remote(tmp_path):
    skeleton(tmp_path)
    git = Git(tmp_path)
    git.init()
    git("remote", "add", "origin", "git@github.com:acme/acme-platform.git")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      git .*acme/acme-platform"), f"preflight misread the remote: {result.out}"


FAKE_GH = """#!/usr/bin/env bash
# gh as the preflight calls it: auth status, then one read of the Pages site.
case "$1" in
  auth) exit 0 ;;
  api) [ -n "${FAKE_PAGES_URL:-}" ] || exit 1; printf '%s\\n%s\\n%s\\n%s\\n' "$FAKE_PAGES_URL" "Pages is on: built from workflow, private" "${FAKE_PAGES_BRANCH:-}" "${FAKE_PAGES_BUILD:-}" ;;
  *) exit 1 ;;
esac
"""


FAKE_SSH = """#!/usr/bin/env bash
# ssh as git calls it for origin: the repository is a folder of the test's.
printf '%s\\n' "$*" >> "$FAKE_SSH_CALLS"
exec git-upload-pack "$FAKE_ORIGIN"
"""


def test_asks_origin_whether_it_has_the_older_publisher_s_branch(tmp_path):
    """The Pages API goes on naming a branch after Pages is switched to Actions, so origin's own refs say whether there is a branch to delete."""
    skeleton(tmp_path)
    git = Git(tmp_path)
    git.init()
    origin = tmp_path / "origin.git"
    assert run(["git", "init", "-q", "--bare", origin])
    git("remote", "add", "origin", "git@github.com:acme/acme-platform.git")
    for name, text in (("gh", FAKE_GH), ("ssh-as-told", FAKE_SSH)):
        write(tmp_path / "bin" / name, text)
        (tmp_path / "bin" / name).chmod(0o755)
    calls = tmp_path / "ssh-calls.txt"
    env = {"PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "GIT_SSH_COMMAND": str(tmp_path / "bin" / "ssh-as-told"), "FAKE_ORIGIN": str(origin), "FAKE_SSH_CALLS": str(calls),
           "FAKE_PAGES_URL": "https://acme.github.io/acme-platform/"}

    def line(**more):
        result = bash(WEBSITE_PREFLIGHT, tmp_path, env={**env, **more})
        assert result, result.out
        return next((line for line in result.out.splitlines() if line.split()[1:2] == ["branch"]), "")

    assert line() == "", "with no older publisher, no mkdocs.yml and no branch in the Pages API, origin is not asked"
    assert not calls.exists(), "and git reaches for no remote"
    named = {"FAKE_PAGES_BRANCH": "gh-pages", "FAKE_PAGES_BUILD": "workflow"}
    assert re.match(r"info +branch +origin has no branch gh-pages, though the Pages API still names it, as it does after a switch to Actions - there is none to delete$", line(**named)), line(**named)
    asked = read(calls).strip().split("\n")[-1]
    assert asked.startswith("-o BatchMode=yes ") and asked.endswith("git@github.com git-upload-pack 'acme/acme-platform.git'"), f"git asks through the person's own ssh command, with no prompt: {asked}"
    git("commit", "-q", "--allow-empty", "-m", "an old site")
    assert run(["git", "-C", tmp_path, "push", "-q", str(origin), "HEAD:refs/heads/gh-pages", "HEAD:refs/heads/x/gh-pages-old"])
    assert re.match(r"info +branch +origin has the branch gh-pages, an older publisher's - delete it once the Actions deployment answers and nothing publishes to it", line(**named)), line(**named)
    legacy = {"FAKE_PAGES_BRANCH": "gh-pages", "FAKE_PAGES_BUILD": "legacy"}
    assert re.match(r"info +branch +origin has the branch gh-pages, which Pages builds the site from now - delete it last, once Pages builds from Actions and the new site answers", line(**legacy)), line(**legacy)
    other = line(FAKE_PAGES_BRANCH="gh-pages-old", FAKE_PAGES_BUILD="workflow")
    assert "origin has no branch gh-pages-old, though the Pages API still names it" in other, f"a branch is asked for by its whole name, not as the end of another's: {other}"
    assert line(FAKE_PAGES_BRANCH="x; rm -rf ~", FAKE_PAGES_BUILD="workflow") == "", "a name of another shape reaches neither git nor the screen"
    write(tmp_path / "mkdocs.yml", "site_name: Acme\n")
    assert "origin has the branch gh-pages, an older publisher's" in line(), "an mkdocs site to retire asks after gh-pages with no word from the API"
    gone = line(FAKE_ORIGIN=str(tmp_path / "nowhere.git"))
    assert re.match(r"info +branch +origin did not say whether it has the branch gh-pages - ask it with `git ls-remote --exit-code --heads origin gh-pages` before deleting one$", gone), gone


@pytest.mark.skipif(not have("jq"), reason="jq not installed locally - the preflight's expression is gh's own jq")
def test_the_pages_line_names_a_branch_only_where_pages_builds_from_one():
    """source.branch is what Pages built from before a switch to Actions, so the line leaves it out of a workflow build."""
    found = re.search(r"""gh api "repos/\$slug/pages" --jq '([^']+)'""", read(WEBSITE_PREFLIGHT))
    assert found, "the preflight still reads the Pages site in one call"

    def answer(site):
        result = run(["jq", "-r", found.group(1)], stdin=json.dumps(site))
        assert result, result.out
        return result.out.split("\n")[:4]

    assert answer({"html_url": "https://acme.github.io/x/", "build_type": "workflow", "source": {"branch": "gh-pages", "path": "/"}}) == \
        ["https://acme.github.io/x/", "Pages is on: built from workflow", "gh-pages", "workflow"]
    assert answer({"html_url": "https://acme.github.io/x/", "build_type": "legacy", "source": {"branch": "gh-pages", "path": "/"}, "cname": "acme.example", "public": False}) == \
        ["https://acme.github.io/x/", "Pages is on: built from legacy, branch gh-pages, custom domain acme.example, private", "gh-pages", "legacy"]
    assert answer({"build_type": "workflow"}) == ["", "Pages is on: built from workflow", "", "workflow"]


def test_reads_the_site_s_address_from_the_pages_api(tmp_path):
    """A private site is served from a domain GitHub gives it, which only the Pages API names, not from <owner>.github.io/<name>/."""
    skeleton(tmp_path)
    git = Git(tmp_path)
    git.init()
    git("remote", "add", "origin", "git@github.com:Acme/acme-platform.git")
    write(tmp_path / "bin" / "gh", FAKE_GH)
    (tmp_path / "bin" / "gh").chmod(0o755)
    path = f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"

    def address(pages_url):
        result = bash(WEBSITE_PREFLIGHT, tmp_path, env={"PATH": path, "FAKE_PAGES_URL": pages_url})
        assert result, result.out
        return next((line for line in result.out.splitlines() if line.split()[1:2] == ["address"]), "")

    private = "https://fluffy-adventure-q7r9.pages.github.io"
    assert re.match(r"ok +address +https://fluffy-adventure-q7r9\.pages\.github\.io/, from the Pages API: Step 1's <SITE_URL>$", address(private)), address(private)
    assert re.match(r"info +address +https://acme\.github\.io/acme-platform/, from the remote: .*Pages is not on yet", address("")), address("")
    assert "evil" not in address('https://evil.example/" x'), "an address of another shape reached the screen"
    site = install(tmp_path, "website", site_url="https://acme.github.io/acme-platform/")
    assert re.match(r"warn +address +Pages serves the site at https://fluffy-adventure-q7r9\.pages\.github\.io/, "
                    r"but website/site\.toml's baseURL is https://acme\.github\.io/acme-platform/ - set baseURL", address(private)), address(private)
    write(site / "site.toml", read(site / "site.toml").replace("https://acme.github.io/acme-platform/", "https://Fluffy-Adventure-q7r9.pages.github.io/"))
    assert re.match(r"ok +address +.* is website/site\.toml's baseURL$", address(private)), address(private)
    assert address(private.replace("https:", "http:")).startswith("ok"), "https in site.toml stands for the http Pages gives an unforced domain"
    write(site / "site.toml", read(site / "site.toml").replace("https://Fluffy", "http://Fluffy"))
    assert address(private).startswith("warn"), "http in site.toml, where Pages serves https, went unwarned"
    git("remote", "set-url", "origin", "https://github.com/Acme/Acme.github.io.git")
    (site / "site.toml").unlink()
    assert "https://acme.github.io/," in address(""), "a user site's address has no name after the domain"


def test_prints_no_credential_a_remote_address_carries(tmp_path):
    """The line goes to the agent and to any job log."""
    skeleton(tmp_path)
    git = Git(tmp_path)
    git.init()
    git("remote", "add", "origin", "https://oauth2:glpat-SECRETTOKEN1234567890@gitlab.example.com/acme/platform.git")
    result = preflight(tmp_path)
    assert result and "gitlab.example.com/acme/platform.git" in result.out and "SECRETTOKEN" not in result.out and "oauth2" not in result.out, (
        f"preflight printed the credential in the remote's address: {result.out}"
    )


def test_names_the_registry_npm_reads_for_the_repository_without_its_login(tmp_path):
    """npm reads the .npmrc of the nearest folder above that holds a package.json or a node_modules, so the preflight names the repository's root as its project, as the build does."""
    skeleton(tmp_path)
    write(tmp_path / "bin" / "npm", '#!/usr/bin/env bash\nprintf \'%s\\n\' "$*" >> "$CALLS"\ncase "$*" in --version) echo 11.5.1 ;; *"config get registry") echo "https://someone:secret@npm.example.com/" ;; esac\n').chmod(0o755)
    result = bash(WEBSITE_PREFLIGHT, tmp_path, env={"PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "CALLS": str(tmp_path / "calls")})
    assert result and matches(result.out, r"^ok      npm +npm 11\.5\.1; the libraries the pages run come from https://npm\.example\.com/$"), result.out
    assert "secret" not in result.out and f"--prefix {tmp_path} config get registry" in read(tmp_path / "calls"), result.out


def test_without_npm_the_build_is_missing_unless_the_site_committed_its_copies(tmp_path):
    """A runner with no npm builds from copies in assets/vendor/, so the line is a warning there."""
    skeleton(tmp_path)
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("bash", "env", "sh", "dirname", "basename", "pwd", "cat", "sed", "grep", "awk", "ls", "head", "tail", "tr", "cut", "sort", "uniq", "wc", "find", "git", "python3", "printf", "date", "mktemp", "rm", "readlink", "tee", "xargs", "comm", "paste"):
        if shutil.which(name):
            (tools / name).symlink_to(shutil.which(name))
    result = bash(WEBSITE_PREFLIGHT, tmp_path, env={"PATH": str(tools)})
    assert result and matches(result.out, r"^missing npm +npm not found \(nodejs\.org\) - the build fetches Cytoscape"), result.out
    write(tmp_path / "website" / "assets" / "vendor" / "cytoscape.js", "/* cytoscape */")
    result = bash(WEBSITE_PREFLIGHT, tmp_path, env={"PATH": str(tools)})
    assert result and matches(result.out, r"^warn    npm +npm not found \(nodejs\.org\) - the build takes the copies in website/assets/vendor while each is at the hash hugo\.toml names"), result.out


def test_finds_a_schema_at_the_root_first_then_in_the_linkml_sidecar(tmp_path):
    skeleton(tmp_path)
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    schema +no src/<name>/schema/<name>\.yaml .* a Bundle schema line for LOKF core"), f"preflight found a schema in a bare host: {result.out}"
    write(tmp_path / ".linkml" / "src" / "acme" / "schema" / "acme.yaml", "id: https://acme.example/schema\nname: acme\n")
    write(tmp_path / ".linkml" / "src" / "acme" / "schema" / "other.yaml", "id: https://acme.example/other\nname: other\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      schema +\.linkml/src/acme/schema/acme\.yaml: the Schema part"), f"preflight missed the sidecar's schema: {result.out}"
    write(tmp_path / "src" / "platform" / "schema" / "platform.yaml", "id: https://acme.example/platform\nname: platform\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      schema +src/platform/schema/platform\.yaml"), f"the root's schema does not come first: {result.out}"


def test_names_the_schema_site_toml_sets_and_else_the_domain_vocabulary(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / ".lokf" / "schema" / "domain.yaml", read(TEMPLATES / "catalogue.yaml"))
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    schema +no src/<name>/schema/<name>\.yaml .* a Bundle schema line for \.lokf/schema/domain\.yaml, the domain vocabulary"), (
        f"preflight did not offer the vocabulary under the name it had before: {result.out}"
    )
    write(tmp_path / ".lokf" / "schema" / "catalogue.yaml", read(TEMPLATES / "catalogue.yaml"))
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    schema +no src/<name>/schema/<name>\.yaml .* a Bundle schema line for \.lokf/schema/catalogue\.yaml, the domain vocabulary"), (
        f"preflight did not offer a domain host's vocabulary: {result.out}"
    )
    write(tmp_path / "website" / "hugo.toml", "")
    write(tmp_path / "website" / "site.toml", 'schema = "pkg:acme/schema/acme.yaml"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      schema +pkg:acme/schema/acme\.yaml: the Schema part"), f"preflight passed over site.toml's schema: {result.out}"


def test_reads_the_schema_from_the_folder_site_toml_s_linkml_names_first(tmp_path):
    skeleton(tmp_path)
    for project in ("my-project/", "", ".linkml/"):
        name = project.strip("./").replace("-", "_") or "root"
        write(tmp_path / f"{project}src" / name / "schema" / f"{name}.yaml", f"id: https://acme.example/{name}\nname: {name}\n")
    write(tmp_path / "my-project" / "tests" / "data" / "valid" / "Service-001.yaml", "owner: The platform team\n")
    write(tmp_path / "website" / "hugo.toml", "")
    for setting in ('linkml = "my-project"', "linkml = 'my-project/'  # ours"):
        write(tmp_path / "website" / "site.toml", f"[params]\n{setting}\n")
        result = preflight(tmp_path)
        assert result and matches(result.out, r"^ok      schema +my-project/src/my_project/schema/my_project\.yaml: the Schema part"), f"{setting}: {result.out}"
        assert matches(result.out, r"^ok      data +a database of the schema's 1 example\(s\) in my-project/tests/data/valid: "), f"{setting}: {result.out}"
    for setting in ("", 'linkml = "elsewhere"', '[params.redirects]\nlinkml = "my-project"'):
        write(tmp_path / "website" / "site.toml", f"[params]\n{setting}\n")
        result = preflight(tmp_path)
        assert result and matches(result.out, r"^ok      schema +src/root/schema/root\.yaml: the Schema part"), f"{setting}: {result.out}"
    shutil.rmtree(tmp_path / "src")
    shutil.rmtree(tmp_path / ".linkml")
    write(tmp_path / "website" / "site.toml", '[params]\nlinkml = "elsewhere"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    schema +no src/<name>/schema/<name>\.yaml in elsewhere/, at the root or under \.linkml/ - "), result.out


def test_reads_the_pages_from_the_folder_site_toml_s_source_names(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "README.md", "# The project forked\n")
    write(tmp_path / ".linkml" / "README.md", "# Its schema\n")
    write(tmp_path / ".linkml" / "docs" / "architecture.md", "# Architecture\n")
    write(tmp_path / ".linkml" / "CHANGELOG.md", "# Changelog\n\n## [1.0.0] - 2026-01-02\n")
    write(tmp_path / ".linkml" / ".assets" / "logo.svg", "<svg/>")
    write(tmp_path / "website" / "hugo.toml", "")
    write(tmp_path / "website" / "site.toml", '[params]\nsource = ".linkml/"\n')
    for git in (False, True):
        if git:
            Git(tmp_path).init()
        result = preflight(tmp_path)
        for line in (r'^ok      readme +\.linkml/README\.md, titled "Its schema": the home page$',
                     r"^ok      docs +\.linkml/docs/, 1 Markdown page\(s\) .*; architecture\.md, the home page's Architecture button",
                     r"^ok      changelog +\.linkml/CHANGELOG\.md, 1 released version",
                     r"^ok      assets +\.linkml/\.assets/, 1 file\(s\); logo candidates: \.assets/logo\.svg$"):
            assert result and matches(result.out, line), f"{line}: {result.out}"
    write(tmp_path / "website" / "site.toml", '[[module.mounts]]\nsource = ".linkml"\n[params]\nrepo = "https://github.com/acme/acme"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r'^ok      readme +README\.md, titled "The project forked"'), f"a Hugo mount's source is not the setting: {result.out}"
    write(tmp_path / "website" / "site.toml", '[params]\nsource = "gone"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    readme +site\.toml's source names gone, which is not a folder of the repository - the build stops on it$"), result.out


def test_warns_of_a_schema_site_toml_names_that_is_not_there(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "website" / "hugo.toml", "")
    write(tmp_path / "website" / "site.toml", '[params]\nschema = "model/acme.yaml"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    schema +site\.toml's schema names model/acme\.yaml, which is not a file of the repository - the build stops on it$"), result.out
    write(tmp_path / "model" / "acme.yaml", "id: https://acme.example/schema\nname: acme\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      schema +model/acme\.yaml: the Schema part"), result.out


def test_names_the_exhibit_the_home_page_leads_with_and_says_it_takes_the_schema_s_place(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "website" / "hugo.toml", "")
    write(tmp_path / "website" / "site.toml", "")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    exhibit +no exhibit\.json - the home page leads with no tool"), result.out
    for ignored in ("website/exhibit.json", "node_modules/x/exhibit.json", ".cache/exhibit.json"):
        write(tmp_path / ignored, "{}")
    write(tmp_path / "timetable" / "exhibit.json", '{"title": "Bus timetable", "lead": "The next bus."}')
    write(tmp_path / "data" / "exhibit.json", "{}")  # a test's data, which the build's search passes over
    write(tmp_path / "src" / "platform" / "schema" / "platform.yaml", "id: https://acme.example/platform\nname: platform\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    exhibit +timetable/exhibit\.json names pages that hold no index\.html and gives no build command - the build stops on it$"), result.out
    write(tmp_path / "timetable" / "index.html", "<title>Timetable</title>")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      exhibit +timetable/exhibit\.json: the page /exhibit/, a line of the navigation and a button in the header, and the home page leads with it$"), result.out
    assert matches(result.out, r"^ok      schema +src/platform/schema/platform\.yaml: .*, and the exhibit leads the home page in its place$"), result.out
    write(tmp_path / "timetable" / "exhibit.json", '{"title": "Bus timetable", "lead": "The next bus.", "pages": "dist", "build": "bash make.sh"}')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    exhibit +timetable/exhibit\.json gives a build command and its pages are not built - the build stops on it until site\.toml's exhibit names it, since the site builds the card it names alone$"), result.out
    assert matches(result.out, r"^ok      schema +.*, and the home page leads with it$"), result.out
    write(tmp_path / "timetable" / "dist" / "index.html", "<title>Made</title>")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      exhibit +timetable/exhibit\.json: the page /exhibit/, .*, and the home page leads with it$"), result.out
    write(tmp_path / "tides" / "exhibit.json", '{"title": "Tides", "lead": "The next tide."}')
    write(tmp_path / "tides" / "index.html", "<title>Tides</title>")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    exhibit +tides/exhibit\.json, timetable/exhibit\.json are each the card of an exhibit - the home page leads with none until site\.toml's exhibit names one$"), result.out
    assert matches(result.out, r"^ok      schema +.*, and the home page leads with it$"), result.out
    for setting, line in (("tides/exhibit.json", r"^ok      exhibit +tides/exhibit\.json, which site\.toml's exhibit names"),
                          ("gone/exhibit.json", r"^warn    exhibit +site\.toml's exhibit names gone/exhibit\.json, which is no file of the repository - the build stops on it$"),
                          ("none", r"^info    exhibit +site\.toml's exhibit is none")):
        write(tmp_path / "website" / "site.toml", f'exhibit = "{setting}"\n')
        result = preflight(tmp_path)
        assert result and matches(result.out, line), f"{setting}: {result.out}"


def test_the_exhibit_line_is_what_the_build_s_own_search_answers(tmp_path):
    """The preflight asks the copy of exhibit.py the skill ships, so its line agrees with the build on a path git would quote, a card among another card's pages, a card the build stops on, and each form site.toml may write the setting in."""
    host = skeleton(tmp_path / "host")
    write(host / "website" / "hugo.toml", "")
    write(host / "website" / "site.toml", "")
    Git(host).init()
    write(host / "café" / "exhibit.json", '{"title": "Menu", "lead": "Today.", "pages": "dist"}')
    write(host / "café" / "dist" / "index.html", "<title>Menu</title>")
    write(host / "café" / "dist" / "exhibit.json", '{"lead": "Written by the build."}')
    write(tmp_path / "elsewhere.json", '{"title": "Outside", "lead": "Not of the repository."}')
    (host / "linked").mkdir()
    (host / "linked" / "exhibit.json").symlink_to(tmp_path / "elsewhere.json")
    result = preflight(host)
    assert result and matches(result.out, r"^ok      exhibit +café/exhibit\.json: the page /exhibit/"), f"one card, whose pages hold the card its build wrote, beside a link out of the repository: {result.out}"
    for setting in ('exhibit = "café/exhibit.json" # the demo', "exhibit = 'café/exhibit.json'", '  exhibit = "café/exhibit.json"'):
        write(host / "website" / "site.toml", f"[params]\n{setting}\n")
        result = preflight(host)
        assert result and matches(result.out, r"^ok      exhibit +café/exhibit\.json, which site\.toml's exhibit names"), f"{setting}: {result.out}"
    write(host / "website" / "site.toml", "")
    write(host / "café" / "exhibit.json", '{"title": "Menu", "lead": "Today.", "pages": 5}')
    result = preflight(host)
    assert result and matches(result.out, r"^warn    exhibit +the exhibit's card café/exhibit\.json .* - the build stops on it$"), f"a card the build stops on: {result.out}"


def test_names_a_domain_host_by_its_federation_workflow(tmp_path):
    skeleton(tmp_path)
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    workspace .*greys the workspace"), result.out
    write(tmp_path / ".github" / "workflows" / "knowledge-federation.yaml", "name: Knowledge federation\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      workspace .*a domain host"), result.out


def test_says_what_the_docs_folder_gives_the_home_page(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "docs" / "guide.md", "# The guide\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      docs .*no architecture\.md.*; 0 retelling"), result.out
    write(tmp_path / "docs" / "architecture.md", "# Architecture\n")
    write(tmp_path / "docs" / "architecture.en-simple.md", "# Architecture, in short\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      docs .*architecture\.md, the home page's Architecture button; 1 retelling"), result.out


def install(root, folder, site_url="https://acme.github.io/acme/"):
    """The site as Step 1 leaves it, placeholders filled."""
    site = root / folder
    shutil.copytree(WEBSITE_TEMPLATES / "website", site)
    (site / "gitignore").rename(site / ".gitignore")
    for name in ("site.toml", "README.md"):
        text = (site / name).read_text(encoding="utf-8")
        for token in ("REPO_OWNER", "REPO_NAME", "PROJ_NAME", "PROJ_DESC"):
            text = text.replace(f"<{token}>", "acme")
        text = text.replace("<SITE_URL>", site_url)
        (site / name).write_text(text, encoding="utf-8")
    return site


def test_installs_beside_another_site_s_website_folder_and_finds_its_own_on_a_rerun(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "website" / "index.html", "<p>another site</p>\n")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    website +website/ exists and is not this skill's .* installs the site in ktl-website/ instead"), (
        f"preflight did not send the site to ktl-website/: {result.out}"
    )
    assert "(no site.toml or hugo.toml)" in result.out, result.out
    assert not matches(result.out, r"^missing website"), f"another site's folder stopped the skill: {result.out}"
    write(tmp_path / "website" / "site.toml", "")
    result = preflight(tmp_path)
    assert result and "website/ exists and is not this skill's (no hugo.toml)" in result.out, f"the message named a file that is there: {result.out}"
    (tmp_path / "website" / "site.toml").unlink()
    site = install(tmp_path, "ktl-website")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      website +ktl-website/ installed, and its files match"), f"the rerun missed ktl-website/: {result.out}"
    (site / "hugo.toml").write_text(read(site / "hugo.toml") + "# an edit\n")
    (site / "layouts" / "404.html").unlink()
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    website +ktl-website/ installed; differs from the templates: hugo\.toml, layouts/404\.html \(missing\)"), result.out
    assert "site.toml" not in result.out.split("differs from the templates:")[1].splitlines()[0], "a host-owned file is never compared"


def test_prefers_website_when_it_is_this_skill_s_and_warns_of_a_placeholder(tmp_path):
    skeleton(tmp_path)
    install(tmp_path, "website")
    (tmp_path / "ktl-website").mkdir()
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^ok      website +website/ installed"), result.out
    shutil.copy(WEBSITE_TEMPLATES / "website" / "site.toml", tmp_path / "website" / "site.toml")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    website +website/site\.toml still holds a <PLACEHOLDER>"), result.out


def test_names_the_earlier_astro_site_as_one_to_move_and_two_foreign_folders_as_a_stop(tmp_path):
    skeleton(tmp_path)
    write(tmp_path / "website" / "site.config.mjs", 'export const TITLE = "Acme";\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    website +website/ is this skill's earlier Astro site"), result.out
    (tmp_path / "website" / "site.config.mjs").unlink()
    (tmp_path / "ktl-website").mkdir()
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^missing website +ktl-website/ exists and is not this skill's") and "Step 1 and every step after it" in result.out, result.out


def test_the_skill_s_page_gives_the_preflight_s_rule_for_the_site_s_folder(tmp_path):
    """A folder is this skill's when it holds site.toml and hugo.toml, and the page lists the cases in the order the preflight tries them."""
    skill = read(WEBSITE / "SKILL.md")
    assert "A folder is this skill's when it holds `site.toml` and `hugo.toml`." in skill
    section = skill[skill.index("## The site's folder"):skill.index("## Step 0")]
    assert re.findall(r"^- ([^:]+):", section, re.M) == [
        "`website/` is this skill's",
        "`ktl-website/` is this skill's",
        "`website/site.config.mjs` exists",
        "`website/` exists",
        "Neither folder exists",
    ], "the earlier Astro site is told apart before another site's folder, which it would also match"
    skeleton(tmp_path)
    write(tmp_path / "website" / "site.toml", 'title = "Another site"\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^info    website +website/ exists and is not this skill's \(no hugo\.toml\).*ktl-website/"), f"site.toml alone made the folder this skill's: {result.out}"
    write(tmp_path / "website" / "site.config.mjs", 'export const TITLE = "Acme";\n')
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^warn    website +website/ is this skill's earlier Astro site"), result.out


def test_names_the_repository_s_own_rules_for_a_commit(tmp_path):
    """The site is committed too, and a sidecar one release behind prints no such line, so this screen names the files itself, in the sidecar's words."""
    skeleton(tmp_path)
    result = preflight(tmp_path)
    assert result and not matches(result.out, r"^\w+ +rules "), f"a repository with no such file has no line: {result.out}"
    write(tmp_path / "AI_COVENANT.md", "Never add a Co-authored-by trailer that names an AI.\n")
    write(tmp_path / "AGENTS.md", "Run the tests.\n")
    result = preflight(tmp_path)
    mine = next(line for line in result.out.splitlines() if re.match(r"info +rules ", line))
    assert re.search(r"AI_COVENANT\.md, AGENTS\.md: the rules of this repository for a commit .*spoken of in AI_COVENANT\.md\. .*make no commit: stop, and ask the person to commit$", mine), mine
    sidecar = re.search(r'info rules "(.*)"$', read(TEMPLATES / "scripts" / "knowledge-preflight.sh"), re.M)
    website = re.search(r'info rules "(.*)"$', read(WEBSITE_PREFLIGHT), re.M)
    assert sidecar and website and sidecar.group(1) == website.group(1), "the two preflights say it in the same words"
    files = [re.search(r"^ *for f in (AI_COVENANT\.md .*); do$", read(script), re.M).group(1) for script in (TEMPLATES / "scripts" / "knowledge-preflight.sh", WEBSITE_PREFLIGHT)]
    assert files[0] == files[1], "and look for the same files"


def test_names_the_report_script_the_sidecar_must_lay_down(tmp_path):
    shutil.copytree(TEMPLATES / "knowledge", tmp_path / ".lokf" / "knowledge")
    result = preflight(tmp_path)
    assert result and matches(result.out, r"^missing report ") and "Step 4's build" in result.out, (
        f"preflight did not name the missing report script: {result.out}"
    )


def test_run_under_sh_stops_and_names_bash():
    result = run(["sh", WEBSITE_PREFLIGHT, "x"])
    assert not result, f"the preflight run under sh did not stop: {result.out}"
    assert matches(result.out, r"^run this with bash"), f"the preflight run under sh failed some other way: {result.out}"
