#!/usr/bin/env bash
# Copies the ktl-website templates into a throwaway host built from the
# sidecar's dummy skeleton, as the skill's Steps 1 to 4 would. It builds
# the site four times: once with a README, docs pages, a changelog,
# a root SPEC.md, figures, a LinkML schema, retellings, the federation
# workflow, a mirrored source and data, once with none of them, once with
# a domain vocabulary alone, and once with an exhibit's card and its pages.
# No setting names any of those: the site must find each, and show none of
# what is not there. This repository's own site proves a fuller site.toml,
# and this test proves a bundle that is not this repository's.
#
# Usage: scripts/smoke-test-website.sh [--keep]   (--keep leaves the host behind)
# Needs: uv, npm, git and python3, GNU grep and sed, as the workflow's runner
# has, and the network for `uv lock`, for Hugo and Pagefind from PyPI, and
# for the libraries npm fetches once.
#
# The host's toolkit is resolved as of the newest upload in this repository's
# .lokf/uv.lock, never as of today, so a release uploaded since then cannot
# fail the test before anyone relocks here.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill="$repo_root/skills/ktl-website"
sidecar="$repo_root/skills/ktl-sidecar/templates"
newest_upload="$(grep -o 'upload-time = "[^"]*"' "$repo_root/.lokf/uv.lock" | cut -d'"' -f2 | sort | tail -1)"
[[ -n "$newest_upload" ]] || { echo "no upload-time in .lokf/uv.lock - the host's toolkit cannot be resolved as of this repository's lock" >&2; exit 1; }
for tool in uv npm git python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "$tool not found - the website smoke test needs uv, npm, git and python3" >&2; exit 1; }
done

test_root="$(mktemp -d)"
keep="${1:-}"
cleanup() { if [[ "$keep" == "--keep" ]]; then echo "kept $test_root"; else rm -rf "${test_root:?}"; fi; }
trap cleanup EXIT
host="$test_root/host"
mkdir -p "$host"
echo "Test host: $host"

fail=0
assert() {
  local description="$1" check="$2"
  if eval "$check"; then echo "OK:   $description"; else echo "FAIL: $description"; fail=1; fi
}
substitute() {
  # substitute TOKEN=value ... -- <grep arguments>: literal replacement of each
  # <TOKEN> through Python, as the skills do, with no sed mini-language.
  local -a pairs=() names=()
  while [[ $# -gt 0 && "$1" != "--" ]]; do pairs+=("$1"); names+=("${1%%=*}"); shift; done
  shift
  grep -rl "$@" | xargs -I{} env "${pairs[@]}" TOKENS="${names[*]}" python3 -c '
import os, sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
for token in os.environ["TOKENS"].split():
    text = text.replace("<" + token + ">", os.environ[token])
open(path, "w", encoding="utf-8").write(text)
' {}
}

# ---- a host from the sidecar's skeleton: the bundle, its tooling, a README, a docs page, a changelog ----
(
  cd "$host"
  git init -q
  git config user.name smoke
  git config user.email smoke@example.invalid
  git config commit.gpgsign false
  git config tag.gpgsign false
  git remote add origin https://github.com/acme/acme-platform.git
  mkdir -p .lokf/scripts
  cp -R "$sidecar/knowledge" .lokf/knowledge
  cp "$sidecar/pyproject.toml" .lokf/pyproject.toml
  cp "$sidecar/gitignore" .lokf/.gitignore
  cp "$sidecar/scripts/knowledge-report.sh" "$sidecar/scripts/knowledge-preflight.sh" .lokf/scripts/
  chmod +x .lokf/scripts/*.sh
  substitute PROJ_NAME="Acme Platform" PROJ_DESC="The platform Acme runs." PROJ_SLUG=acme-platform \
    BASE_IRI=https://acme.example/knowledge/ OWNER_NAME=Acme OWNER_SLUG=acme OWNER_TYPE=Organization TODAY=2026-01-01 \
    -- -e '<PROJ_' -e '<BASE_IRI>' -e '<OWNER_' -e '<TODAY>' .lokf
  printf '# Acme Platform\n\nThe platform Acme runs. See [the bundle](.lokf/knowledge/index.md), [the guide](docs/guide.md) and [the about page](/docs/about.md), the last from the root as GitHub reads it.\n' > README.md
  printf '\nThe rules are in [the specification](SPEC.md#1-rules).\n' >> README.md
  # A specification at the root, whose frontmatter tries to rename and move it.
  printf -- '---\ntitle: Not the title\nurl: /stolen-spec/\n---\n\n# Acme specification\n\n## 1. Rules\n\nSee [the guide](docs/guide.md) and ![the figure](.assets/figure.svg).\n' > SPEC.md
  mkdir -p docs
  printf '# The guide\n\nHow to use the platform. See [the tutorial](how-to/first.md) and ![the map](img/map.png).\n' > docs/guide.md
  # Links that leave the docs folder, raw HTML GitHub would not show, and a
  # shortcode, which Hugo would otherwise run.
  cat >> docs/guide.md <<'MD'

## Out of the folder

See [the README](../README.md), [the first release](../CHANGELOG.md#100---2026-01-01) and <a href="about.md">About, in raw HTML</a>.
The rules are in [the specification](../SPEC.md).

```text
A fenced [link](../README.md) stays as written.
```

<meta http-equiv="refresh" content="0;url=https://example.com/">
<p onclick="alert(1)" style="color:red">Click <a href="javascript:alert(1)">here</a> or press <kbd>Q</kbd>.</p>
<p class="label label--person" data-pagefind-filter="Trust:Confirmed by a person">Confirmed by a person</p>

Hugo shows {{< mention >}} as written.
MD
  printf '<!doctype html><title>A report</title><script>alert(1)</script>\n' > docs/report.html
  # An XML document under a name no list of page-like names holds.
  printf '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><script xmlns="http://www.w3.org/1999/xhtml">alert(1)</script></rdf:RDF>\n' > docs/feed.rdf
  # shellcheck disable=SC2016 # literal backticks: a Markdown code fence
  printf '# Architecture\n\nHow the platform is built.\n\n> ```mermaid title="The platform"\n> flowchart LR\n>   web --> api\n> ```\n' > docs/architecture.md
  # shellcheck disable=SC2016 # literal backticks: a Markdown code fence
  printf '\n```mermaid\n---\ntitle: Parts\n---\n%%%% the parts\nmindmap\n  root((platform))\n    web\n```\n' >> docs/architecture.md
  # A table with no words in its header row, and one with none in its corner.
  printf '\n| | |\n| --- | --- |\n| **Owner** | the platform team |\n\n| | Before | After |\n| --- | --- | --- |\n| Deploys | weekly | daily |\n' >> docs/architecture.md
  # A docs folder as an mkdocs site leaves it: an index.md, a folder with one
  # of its own, and a figure. It also holds a page whose frontmatter gives its
  # title and tries to move it, and the templates and pages gen-doc keeps
  # there, which are not pages.
  mkdir -p docs/how-to docs/img docs/templates-linkml docs/elements .assets
  printf '# Acme docs\n\nWhere to start.\n' > docs/index.md
  printf '# How-to guides\n\nTask by task.\n' > docs/how-to/index.md
  printf '# A first service\n\n## Quick start\n\nRun it.\n' > docs/how-to/first.md
  printf -- '---\ntitle: About Acme\nurl: /stolen/\ndraft: true\n---\n\n# About Acme\n\nWho runs the platform.\n' > docs/about.md
  # Its sections start at `##`, under the title, and a `#` line in its code is no section.
  # shellcheck disable=SC2016 # literal backticks: a Markdown code fence
  printf '\n## On call\n\n```sh\n# not a heading\nwho-is-on-call\n```\n' >> docs/about.md
  printf 'not really a png\n' > docs/img/map.png
  printf '# Templates for gen-doc\n' > docs/templates-linkml/README.md
  printf '# Class: Old\n' > docs/elements/Old.md
  printf '<svg xmlns="http://www.w3.org/2000/svg"/>\n' > .assets/figure.svg
  # A retelling of the guide, and one of a concept, each for one audience.
  printf '# The guide, in short\n\nThis page is for readers aged 13 to 18.\n\nThe platform, in fewer words.\n' > docs/guide.en-simple.md
  cat > .lokf/knowledge/services/example-service-a-simple.md <<'MD'
---
type: Service
id: https://acme.example/knowledge/services/example-service-a-simple
title: Example Service A, for readers aged 13 to 18
description: Example Service A retold for readers aged 13 to 18.
derivedFrom:
- https://acme.example/knowledge/services/example-service-a
tags:
- audience-13-18
---

# Overview

Example Service A, in fewer words. It follows [the specification](../../../SPEC.md).
MD
  # The map the KTL Registrar plugin writes at the bundle's root, and a
  # group's own log. Neither is a concept, so the report prints no label for it.
  printf -- '---\ntitle: Diataxis map\n---\n\n# Diataxis map\n\nThe bundle by kind of page.\n' > .lokf/knowledge/diataxis.md
  printf '# Services log\n\n## 2026-01-01\n\n* **Added**: a service.\n' > .lokf/knowledge/services/log.md
  # A file with no `type`, which OKF 0.3 lets a bundle hold and which is no
  # concept either: no label, and no page.
  printf '# About this folder\n\nThe services Acme runs.\n' > .lokf/knowledge/services/README.md
  # One tag written as plain text. OKF 0.3 reads it as a list of one tag and
  # the gate passes it, so the build must not stop at it.
  printf -- '---\ntype: Service\nid: https://acme.example/knowledge/services/one-tag\ntitle: One Tag\ndescription: A concept whose tags are one line of text.\ntags: one, two\n---\n\n# Overview\n\nA page.\n' > .lokf/knowledge/services/one-tag.md
  # Three checks: the latest first in the file, and the last one with a time that does not read.
  cat > .lokf/knowledge/services/two-checks.md <<'MD'
---
type: Service
id: https://acme.example/knowledge/services/two-checks
title: Two Checks
description: A concept checked twice, the later check first in the file.
verified:
- by: human:ada
  at: "2026-03-01T09:00:00+01:00"
- by: process:librarian/1
  at: "2026-01-15T10:00:00Z"
- by: human:bob
  at: next spring
---

# Overview

A page.
MD
  # A source the ingest mirrored, as its committed lock records it.
  mkdir -p .lokf/mirror/vendor
  printf -- '---\norigin: https://vendor.example/page\n---\n\nThe vendor page.\n' > .lokf/mirror/vendor/page.md
  printf 'ingest_lock_version: 1\nentries:\n  vendor:\n    status: ok\n    items:\n      page:\n        path: .lokf/mirror/vendor/page.md\n        origin: https://vendor.example/page\n        version: "2.1"\n        retrieved_at: "2026-03-04T05:06:07Z"\n' > .lokf/ingest.lock.yaml
  python3 - .lokf/knowledge/services/example-service-a.md <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = text.replace("\n---\n", "\nsources:\n- resource: .lokf/mirror/vendor/page.md\n  excerpt: The vendor page.\n---\n", 1)
open(path, "w", encoding="utf-8").write(text)
PY
  # The data, which its command writes on the first build. Its metadata
  # carries plugin settings that must not reach the site.
  cat > make-data.sh <<'SH'
mkdir -p data/browse
python3 - <<'PY'
import sqlite3
db = sqlite3.connect("data/browse/acme.sqlite")
db.execute("create table service (id text primary key, owner text)")
db.execute("insert into service values ('a', 'Acme')")
db.commit()
PY
printf 'plugins:\n  datasette-auth-tokens:\n    tokens: [SECRET-TOKEN]\ndatabases:\n  acme:\n    title: The services\n    plugins: {x: SECRET-DB}\n' > data/browse/metadata.yaml
printf 'create table service (id text);\n' > data/browse/schema.sql
SH
  printf 'data/\n' > .gitignore
  # A LinkML schema where linkml-sidecar keeps one, and a domain host's workflow.
  mkdir -p .linkml/src/acme_platform/schema .github/workflows
  cat > .linkml/src/acme_platform/schema/acme_platform.yaml <<'YAML'
id: https://acme.example/schema
name: acme_platform
title: Acme platform schema
description: What the platform runs.
prefixes:
  acme: https://acme.example/schema/
  linkml: https://w3id.org/linkml/
default_prefix: acme
default_range: string
imports:
  - linkml:types
classes:
  Service:
    description: A service the platform runs.
    attributes:
      owner:
        description: Who owns the service.
      status:
        range: ServiceStatus
enums:
  ServiceStatus:
    permissible_values:
      LIVE:
      RETIRED:
YAML
  # The schema's examples, as linkml-project-copier keeps them: one that conforms, and one made to break it.
  mkdir -p .linkml/tests/data/valid .linkml/tests/data/invalid
  printf 'owner: The platform team\nstatus: LIVE\n' > .linkml/tests/data/valid/Service-001.yaml
  printf 'owner: Nobody\nstatus: GONE\n' > .linkml/tests/data/invalid/Service-status.yaml
  printf 'name: Knowledge federation\n' > .github/workflows/knowledge-federation.yaml
  printf '# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n\n### Added\n\n- The platform, and [its specification](SPEC.md).\n' > CHANGELOG.md
  # The template pins ktl exactly, often at a release newer than this
  # repository's lock, so the cutoff leaves ktl out.
  spare=(--exclude-newer-package "ktl=$(date -u +%Y-%m-%dT%H:%M:%SZ)")
  (cd .lokf && UV_EXCLUDE_NEWER="$newest_upload" uv lock -q "${spare[@]}" && UV_EXCLUDE_NEWER="$newest_upload" uv sync -q --locked "${spare[@]}")
  git add -A
  git commit -q -m "a host with a bundle"
  git tag v1.0.0
)

echo ""
echo "Step 0: the preflight"
preflight="$(bash "$skill/scripts/website-preflight.sh" "$host")"
printf '%s\n' "$preflight" | sed 's/^/  /'
assert "the preflight ends on its summary line" "grep -qE '^Preflight: ' <<<\"\$preflight\""
assert "the preflight sees the README, the docs and the changelog" \
  "grep -qE '^ok +readme ' <<<\"\$preflight\" && grep -qE '^ok +docs ' <<<\"\$preflight\" && grep -qE '^ok +changelog ' <<<\"\$preflight\""
assert "the preflight says what the site will serve as data" \
  "grep -qE '^ok +data +a database of the schema.s 1 example.s. in .linkml/tests/data/valid; a database of its 1 counter-example.s. in .linkml/tests/data/invalid: ' <<<\"\$preflight\""
assert "the preflight reads the owner and the name from the remote" "grep -qE '^ok +git .*acme/acme-platform' <<<\"\$preflight\""

echo ""
echo "Step 1: install the site"
(
  cd "$host"
  cp -R "$skill/templates/website" website
  mv website/gitignore website/.gitignore
  substitute REPO_OWNER=acme REPO_NAME=acme-platform SITE_URL=https://acme.github.io/acme-platform/ PROJ_NAME="Acme Platform" PROJ_DESC="The platform Acme runs." \
    -- -e '<REPO_' -e '<SITE_' -e '<PROJ_' website/site.toml website/README.md
  git add -A
  git commit -q -m "the site"
)
assert "every template file landed" \
  "[[ \$(find \"$skill/templates/website\" -type f | wc -l) -eq \$(find \"$host/website\" -type f | wc -l) ]]"
assert "no placeholder is left in the two files that carry one" "! grep -q -e '<REPO_' -e '<PROJ_' \"$host/website/site.toml\" \"$host/website/README.md\""

echo ""
echo "Step 4: build, with everything the site can find, and site.toml as Step 1 left it but for two old addresses and the data"
build() {
  # The whole log on a failure, its last line otherwise.
  if (cd "$host/website" && bash scripts/build.sh > "$test_root/build.log" 2>&1); then
    tail -n 1 "$test_root/build.log"
  else
    echo "FAIL: the build failed; its log:"
    sed 's/^/    /' "$test_root/build.log"
    fail=1
  fi
}
python3 - "$host/website/site.toml" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = text.replace('repo = "https://github.com/acme/acme-platform"\n', 'repo = "https://github.com/acme/acme-platform"\nbrowse = "data/browse"\nbrowseBuild = "bash make-data.sh"\n', 1)
open(path, "w", encoding="utf-8").write(text + '\n[params.redirects]\n"about" = "docs/about.md"\n"schema/*" = "schema/*"\n')
PY
git -C "$host" commit -qam "two old addresses, and the data"
build
dist="$host/website/dist"
for f in index.html knowledge/index.html knowledge/services/example-service-a/index.html health/index.html graph/index.html \
         knowledge/concepts.jsonld knowledge/graph.json knowledge/graph.nt knowledge/datasets.jsonld \
         knowledge/services/example-service-a.md knowledge/services/example-service-a.jsonld \
         knowledge/log.xml llms.txt llms-full.txt badge.json spec/index.html spec.md docs/index.html docs/guide/index.html docs/guide.md docs/how-to/index.html \
         docs/how-to/first/index.html docs/img/map.png assets/figure.svg changelog/index.html changelog/version/1-0-0/index.html \
         og/index.png brand/knowledge-trust-ladder-logo.svg pagefind/pagefind.js \
         schema/index.html schema/classes/Service/index.html schema/enums/ServiceStatus/index.html schema/slots/owner/index.html \
         schema/types/String/index.html schema/acme_platform.yaml; do
  assert "dist/$f is there" "[[ -f \"$dist/$f\" ]]"
done
assert "the link check passed" "grep -q 'check-links: .* 0 broken link' \"$test_root/build.log\""
assert "the home page is the README's" "grep -q 'The platform Acme runs' \"$dist/index.html\""
assert "the README's link to the guide goes to its page" "grep -q 'href=\"\\?/acme-platform/docs/guide/\"\\?' \"$dist/index.html\""
assert "the home page leads with the schema, and each count of its elements links the page of that kind" \
  "grep -q 'On exhibit' \"$dist/index.html\" && grep -q 'Acme platform schema' \"$dist/index.html\" && grep -q '<a href=\"\\?/acme-platform/schema/classes/\"\\?><b>1</b> <span>class</span></a>' \"$dist/index.html\" && grep -q '<a href=\"\\?/acme-platform/schema/types/\"\\?><b>[0-9]*</b> <span>types</span></a>' \"$dist/index.html\""
assert "the home page has no buttons and no ladder, names its part above the README, and leads on to a docs page" \
  "! grep -q 'class=\"\\?button' \"$dist/index.html\" && ! grep -q 'class=\"\\?ladder' \"$dist/index.html\" && grep -q 'class=\"\\?wing__name\"\\?>Guide</span> <span>The repository in its own words\\.</span>' \"$dist/index.html\" && grep -q '<a rel=\"\\?next\"\\? href=\"\\?/acme-platform/docs/' \"$dist/index.html\" && ! grep -q '>The schema</a>' \"$dist/index.html\""
assert "the guide's part of the navigation has the quick start right under Home, and the bundle's has the graph" \
  "grep -q 'Home</a></li><li class=\"\\?nav-start\"\\?><a href=\"\\?/acme-platform/docs/how-to/first/#quick-start\"\\?>' \"$dist/index.html\" && grep -q '<li class=\"\\?nav-graph\"\\?><a href=\"\\?/acme-platform/graph/\"\\?>' \"$dist/index.html\""
assert "each part of the navigation says under its name what it holds" \
  "grep -q 'Guide<span class=\"\\?section__lead\"\\?>The repository in its own words\\.</span>' \"$dist/index.html\" && grep -q 'Schema<span class=\"\\?section__lead\"\\?>The LinkML schema, element by element\\.</span>' \"$dist/index.html\" && grep -q 'Knowledge bundle<span class=\"\\?section__lead\"\\?>[0-9]\\+ concepts\\? about the repository, each labelled with who has checked it\\.</span>' \"$dist/index.html\""
assert "a page of each part says which it is in" \
  "grep -q '<body data-part=\"\\?bundle\"\\?>' \"$dist/knowledge/services/example-service-a/index.html\" && grep -qz '<p class=\"\\?wing\"\\?[^>]*><svg.*</svg>[[:space:]]*<a [^>]*>Knowledge bundle</a>' \"$dist/knowledge/services/example-service-a/index.html\" && grep -q '<body data-part=\"\\?guide\"\\?>' \"$dist/docs/guide/index.html\" && grep -qz '<p class=\"\\?wing\"\\?[^>]*><svg.*</svg>[[:space:]]*<a [^>]*>Guide</a>' \"$dist/docs/guide/index.html\""
assert "the header's sign and the menu of a narrow screen link back to the repository, each naming the forge" \
  "grep -qz 'class=\"top__button top__github\" href=\"\\?https://github.com/acme/acme-platform\"\\?><svg[^<]*<path[^<]*</svg>[[:space:]]*GitHub</a>' \"$dist/index.html\" && grep -qz 'class=\"section--link section--repo\" href=\"\\?https://github.com/acme/acme-platform\"\\?><svg[^<]*<path[^<]*</svg>[[:space:]]*GitHub</a>' \"$dist/index.html\""
assert "the repository's own schema is a part of the navigation, and the bundle's part has no line for it" \
  "grep -q '<details class=\"\\?section\"\\? data-part=\"\\?schema\"\\?' \"$dist/index.html\" && ! grep -q '>Bundle schema</a>' \"$dist/index.html\" && grep -q '<body data-part=\"\\?schema\"\\?>' \"$dist/schema/classes/Service/index.html\""
assert "the page for a missing address is in no part and names none" "grep -q '<body>' \"$dist/404.html\" && ! grep -q 'class=\"\\?wing' \"$dist/404.html\""
assert "the header shows the Knowledge Trust Ladder logo" "grep -q 'brand/knowledge-trust-ladder-logo.svg' \"$dist/index.html\""
assert "a file of the bundle with no type gets no label and no page, and the build does not stop at it" \
  "! grep -qi 'services/readme' \"$host/website/generated/labels.txt\" && [[ ! -e \"$dist/knowledge/services/readme/index.html\" && ! -e \"$dist/knowledge/services/README/index.html\" ]]"
assert "a concept whose tags are one line of text shows one tag, and the build does not stop at it" \
  "grep -q '<span class=\"\\?chip\"\\?>one, two</span>' \"$dist/knowledge/services/one-tag/index.html\""
assert "a concept page carries its trust label" "grep -qi 'checked' \"$dist/knowledge/services/example-service-a/index.html\""
assert "a concept's card names its latest check, as the report reads it, and not the last in the file" \
  "grep -q 'Last checked 2026-03-01 by <code>ada</code>' \"$dist/knowledge/services/two-checks/index.html\" && grep -q 'Two Checks (services/two-checks.md) - confirmed by a person, 2026-03-01' \"$host/website/generated/labels.txt\""
assert "a concept page links the graph opened on it" "grep -q 'graph/?concept=services%2fexample-service-a' \"$dist/knowledge/services/example-service-a/index.html\""
assert "a concept page links its file's history at the built commit" \
  "grep -q 'https://github.com/acme/acme-platform/commits/[0-9a-f]\\{40\\}/.lokf/knowledge/services/example-service-a.md' \"$dist/knowledge/services/example-service-a/index.html\""
assert "a release page links the repository, the docs and the bundle at the release's tag, and the release" \
  "grep -q 'https://github.com/acme/acme-platform/tree/v1.0.0/docs' \"$dist/changelog/version/1-0-0/index.html\" && grep -q 'https://github.com/acme/acme-platform/tree/v1.0.0/.lokf/knowledge' \"$dist/changelog/version/1-0-0/index.html\" && grep -q 'https://github.com/acme/acme-platform/releases/tag/v1.0.0' \"$dist/changelog/version/1-0-0/index.html\""
assert "llms.txt offers llms-full.txt, the docs pages as Markdown and the schema" \
  "grep -q '/llms-full.txt)' \"$dist/llms.txt\" && grep -q '(https://acme.github.io/acme-platform/docs/guide.md)' \"$dist/llms.txt\" && grep -q '/schema/acme_platform.yaml)' \"$dist/llms.txt\""
assert "badge.json is a shields.io endpoint badge with KTL's mark and the count of confirmed concepts" \
  "python3 -I -c 'import json, re, sys; d = json.load(open(sys.argv[1])); assert d[\"schemaVersion\"] == 1 and d[\"label\"] == \"KTL scorecard\" and re.fullmatch(r\"[0-9]+ of [0-9]+\", d[\"message\"]) and d[\"logoSvg\"].startswith(\"<svg\")' \"$dist/badge.json\""
assert "the badge counts the bundle's concepts as the health line does" \
  "python3 -I -c 'import json, sys; assert open(sys.argv[2], encoding=\"utf-8\").read().startswith(\"Confirmed by a person: \" + json.load(open(sys.argv[1]))[\"message\"] + \" \")' \"$dist/badge.json\" \"$host/website/generated/health.txt\""
assert "the root's diataxis.md and a group's log.md are no concepts: each is served as Markdown and has no page, and the map is no node of the graph" \
  "[[ -f \"$dist/knowledge/diataxis.md\" && ! -e \"$dist/knowledge/diataxis\" && -f \"$dist/knowledge/services/log.md\" && ! -e \"$dist/knowledge/services/log\" ]] && ! grep -q '/diataxis\"' \"$dist/knowledge/graph.json\""
assert "the log feed is well-formed" "python3 -c 'import sys, xml.dom.minidom; xml.dom.minidom.parse(sys.argv[1])' \"$dist/knowledge/log.xml\""
assert "every page names the log feed" "grep -q 'application/atom+xml[^>]*knowledge/log.xml' \"$dist/index.html\""
assert "every page carries the policy that stops raw HTML running a script" "grep -q \"Content-Security-Policy.*script-src https://acme.github.io/acme-platform/js/\" \"$dist/docs/guide/index.html\""
assert "a docs folder's index.md is that folder's page, and names its group" \
  "grep -q 'Task by task' \"$dist/docs/how-to/index.html\" && grep -q '<summary>How-to guides</summary>' \"$dist/docs/guide/index.html\" && grep -q '<summary>Guides</summary>' \"$dist/docs/guide/index.html\""
assert "a docs page's frontmatter gives its title and cannot move or hide it" \
  "grep -q '<h1>About Acme</h1>' \"$dist/docs/about/index.html\" && [[ ! -e \"$dist/stolen\" ]]"
assert "a figure in the docs folder is served from the site, and a link between docs pages goes to the page" \
  "grep -q 'src=\"\\?/acme-platform/docs/img/map.png' \"$dist/docs/guide/index.html\" && grep -q 'href=\"\\?/acme-platform/docs/how-to/first/' \"$dist/docs/guide/index.html\""
assert "gen-doc's own folders under docs/ are not pages" "[[ ! -e \"$dist/docs/templates-linkml/readme\" && ! -e \"$dist/docs/elements/old\" ]]"
assert "the build says which page holds a diagram Mermaid's tiny build does not draw, and of no other" \
  "grep -q \"/docs/architecture: Mermaid's tiny build draws no mindmap diagram\" \"$test_root/build.log\" && [[ \$(grep -c 'tiny build draws no' \"$test_root/build.log\") -eq 1 ]]"
assert "a quoted diagram with words after its language is drawn, and a page with none loads no mermaid" \
  "grep -q 'class=\"\\?mermaid' \"$dist/docs/architecture/index.html\" && grep -q 'js/vendor/mermaid' \"$dist/docs/architecture/index.html\" && ! grep -q 'js/vendor/mermaid' \"$dist/docs/guide/index.html\""
assert "a class page has gen-doc's diagram and its YAML as a code block, without the mkdocs wrapper" \
  "grep -q 'class=\"\\?mermaid' \"$dist/schema/classes/Service/index.html\" && grep -q '<summary>YAML</summary>' \"$dist/schema/classes/Service/index.html\" && ! grep -q 'data-search-exclude' \"$dist/schema/classes/Service/index.html\""
assert "a diagram sits in a box of its own, for the Enlarge button the site's script puts beside the drawing" \
  "grep -q 'class=\"\\?diagram\"\\?><pre class=\"\\?mermaid' \"$dist/schema/classes/Service/index.html\" && grep -q 'class=\"\\?diagram\"\\?><pre class=\"\\?mermaid' \"$dist/docs/architecture/index.html\""
assert "a table's header row with no words is left out, and an empty header cell is an ordinary cell" \
  "grep -q '<table><tbody><tr><td><strong>Owner</strong></td>' \"$dist/docs/architecture/index.html\" && grep -q '<thead><tr><td></td><th>Before</th><th>After</th></tr></thead>' \"$dist/docs/architecture/index.html\" && ! grep -q '<th></th>' \"$dist/docs/architecture/index.html\""
assert "no page skips a heading level below its title: a release's sections, a titled page's that start at ##, and a titled concept's that start at #" \
  "grep -q '<h2 id=\"\\?added\"\\?' \"$dist/changelog/version/1-0-0/index.html\" && ! grep -q '<h3' \"$dist/changelog/version/1-0-0/index.html\" && grep -q '<h2 id=\"\\?on-call\"\\?' \"$dist/docs/about/index.html\" && ! grep -q '<h3' \"$dist/docs/about/index.html\" && grep -q '<h2 id=\"\\?overview\"\\?' \"$dist/knowledge/services/example-service-a/index.html\" && grep -q '^## Overview' \"$dist/llms-full.txt\""
assert "search leaves the schema's slots and types out" "! grep -q 'data-pagefind-body' \"$dist/schema/slots/owner/index.html\" && grep -q 'data-pagefind-body' \"$dist/schema/classes/Service/index.html\""
assert "a page and its retelling offer each other, among the docs and in the bundle, and a page with none offers nothing" \
  "grep -q 'docs/guide.en-simple/[^>]*>For readers aged 13 to 18</a>' \"$dist/docs/guide/index.html\" && grep -q 'docs/guide/[^>]*>Full</a>' \"$dist/docs/guide.en-simple/index.html\" && grep -q 'example-service-a-simple/[^>]*>For readers aged 13 to 18</a>' \"$dist/knowledge/services/example-service-a/index.html\" && ! grep -q 'Reading level' \"$dist/docs/architecture/index.html\""
assert "a retelling has no line in the navigation" "! grep -q 'guide.en-simple' \"$dist/docs/architecture/index.html\""
assert "a docs page's Markdown has every address made full and its fenced code as written" \
  "grep -qF '[the README](https://acme.github.io/acme-platform/)' \"$dist/docs/guide.md\" && grep -qF '[the tutorial](https://acme.github.io/acme-platform/docs/how-to/first/)' \"$dist/docs/guide.md\" && grep -qF 'href=\"https://acme.github.io/acme-platform/docs/about/\"' \"$dist/docs/guide.md\" && grep -qF 'A fenced [link](../README.md)' \"$dist/docs/guide.md\""
assert "the README's Markdown is served at index.md, from its title, and the page names it" \
  "head -n 1 \"$dist/index.md\" | grep -qx '# Acme Platform' && grep -q 'text/markdown[^>]*acme-platform/index.md' \"$dist/index.html\""
assert "a root SPEC.md is the page /spec/, titled by its first heading, and its frontmatter cannot rename or move it" \
  "grep -q '<title>Acme specification | Acme Platform</title>' \"$dist/spec/index.html\" && grep -q '<h1 id=\"\\?acme-specification' \"$dist/spec/index.html\" && ! grep -q 'Not the title' \"$dist/spec/index.html\" && [[ ! -e \"$dist/stolen-spec\" ]]"
assert "the specification's page has a docs page's list of sections, Edit link and Markdown file, and search reads it" \
  "grep -q 'On this page' \"$dist/spec/index.html\" && grep -q 'https://github.com/acme/acme-platform/edit/main/SPEC.md' \"$dist/spec/index.html\" && grep -q 'text/markdown[^>]*acme-platform/spec.md' \"$dist/spec/index.html\" && grep -q 'data-pagefind-body' \"$dist/spec/index.html\""
assert "a link and an image in SPEC.md resolve from the repository's root" \
  "grep -q 'href=\"\\?/acme-platform/docs/guide/\"\\?>the guide' \"$dist/spec/index.html\" && grep -q 'src=\"\\?/acme-platform/assets/figure.svg' \"$dist/spec/index.html\""
assert "SPEC.md's Markdown is served at spec.md, from its title, with every address made full, and llms.txt lists it" \
  "head -n 1 \"$dist/spec.md\" | grep -qx '# Acme specification' && grep -qF '[the guide](https://acme.github.io/acme-platform/docs/guide/)' \"$dist/spec.md\" && grep -qF '![the figure](https://acme.github.io/acme-platform/assets/figure.svg)' \"$dist/spec.md\" && grep -qF '[Acme specification](https://acme.github.io/acme-platform/spec.md)' \"$dist/llms.txt\""
assert "a link to SPEC.md goes to its page from the README, a docs page, the changelog and a concept" \
  "grep -q 'href=\"\\?/acme-platform/spec/#1-rules\"\\?>the specification' \"$dist/index.html\" && grep -q 'href=\"\\?/acme-platform/spec/\"\\?>the specification' \"$dist/docs/guide/index.html\" && grep -q 'href=\"\\?/acme-platform/spec/\"\\?>its specification' \"$dist/changelog/version/1-0-0/index.html\" && grep -q 'href=\"\\?/acme-platform/spec/\"\\?>the specification' \"$dist/knowledge/services/example-service-a-simple/index.html\""
assert "the navigation lists the specification under Home and the quick start, and its page opens the Guide part, the first" \
  "grep -q 'Quick start</a></li><li><a href=\"\\?/acme-platform/spec/\"\\?>Specification</a></li>' \"$dist/docs/guide/index.html\" && [[ \"\$(grep -o '<details class=\"\\?section\"\\? data-part=\"\\?guide\"\\? name=\"\\?part\"\\?[^>]*>' \"$dist/spec/index.html\" | head -n 1)\" == *' open>' ]]"
assert "a link from the root, one to a release's heading and one in raw HTML go to their pages" \
  "grep -q 'href=\"\\?/acme-platform/docs/about/\"\\?>the about page' \"$dist/index.html\" && grep -q 'href=\"\\?/acme-platform/changelog/version/1-0-0/\"\\?>the first release' \"$dist/docs/guide/index.html\" && grep -q 'href=\"\\?/acme-platform/docs/about/\"\\?>About, in raw HTML' \"$dist/docs/guide/index.html\""
assert "raw HTML GitHub would not show is shown as text, and no handler, style or javascript: address is left" \
  "grep -q '&lt;meta http-equiv' \"$dist/docs/guide/index.html\" && ! grep -qiE '<meta http-equiv=\"?refresh|onclick|javascript:|color:red' \"$dist/docs/guide/index.html\" && grep -q '<kbd>Q</kbd>' \"$dist/docs/guide/index.html\" && grep -q 'clean-html: docs/guide/index.html: <meta' \"$test_root/build.log\""
assert "a shortcode in a docs page is shown as written" "grep -q '{{&lt; mention' \"$dist/docs/guide/index.html\""
assert "a docs page cannot draw a trust label or name itself in a search filter" \
  "grep -q '<p>Confirmed by a person</p>' \"$dist/docs/guide/index.html\" && ! grep -qE 'label--person|data-pagefind-filter|data-site' \"$dist/docs/guide/index.html\""
assert "an HTML document in the docs folder is not served, nor an XML document under another name" "[[ ! -e \"$dist/docs/report.html\" && ! -e \"$dist/docs/feed.rdf\" ]]"
assert "a mirrored source names its origin, version and fetch day, and links its own path" \
  "grep -q 'A copy of <a href=\"\\?https://vendor.example/page' \"$dist/knowledge/services/example-service-a/index.html\" && grep -q 'version <code>2.1</code>, fetched 2026-03-04' \"$dist/knowledge/services/example-service-a/index.html\" && grep -q 'blob/[0-9a-f]\\{40\\}/.lokf/mirror/vendor/page.md' \"$dist/knowledge/services/example-service-a/index.html\""
assert "the data's command ran, and its database and metadata are served, without plugin settings or the folder's other files" \
  "[[ -f \"$dist/browse/acme.sqlite\" && -f \"$dist/browse/metadata.json\" && ! -e \"$dist/browse/schema.sql\" ]] && ! grep -q SECRET \"$dist/browse/metadata.json\" && grep -q 'building data/browse with' \"$test_root/build.log\""
assert "the site made a database of the schema's example and one of its counter-example, and says which conforms" \
  "[[ -f \"$dist/browse/acme_platform-examples.sqlite\" && -f \"$dist/browse/acme_platform-counter-examples.sqlite\" ]] && grep -q 'It conforms to the Acme platform schema: LinkML' \"$dist/browse/index.html\" && grep -q 'made to break the Acme platform schema. It does not conform to it: LinkML' \"$dist/browse/index.html\""
assert "a table named after a class of the schema links the class's page, whatever the case of its letters" \
  "grep -q 'Its table is named after a class of the <a href=\"\\?/acme-platform/schema/\"\\?>Acme platform schema</a>, <a href=\"\\?/acme-platform/schema/classes/Service/\"\\?>service</a>' \"$dist/browse/index.html\" && grep -q 'data-classes=.*/acme-platform/schema/classes/Service/' \"$dist/browse/acme/index.html\" && grep -q 'One of its 2 tables is named after a class' \"$dist/browse/acme-platform-examples/index.html\""
assert "the data page lists each database with a link to its page, and the navigation and llms.txt name it" \
  "grep -q '<a class=\"\\?button\"\\? href=\"\\?/acme-platform/browse/acme/\"\\?' \"$dist/browse/index.html\" && grep -q '>The services<' \"$dist/browse/index.html\" && grep -q 'Browse the data</a>' \"$dist/index.html\" && grep -q '/browse/)' \"$dist/llms.txt\""
assert "a database's page names the database, its metadata, SQLite's two files and the page's worker, all of this site" \
  "grep -q '<div id=\"\\?browse\"\\? [^>]*data-src=\"\\?/acme-platform/browse/acme.sqlite\"\\? [^>]*data-metadata=\"\\?/acme-platform/browse/metadata.json\"\\? [^>]*data-engine=\"/acme-platform/js/vendor/sqlite3.js?v=[0-9a-f]\\{8\\}\" data-wasm=\"/acme-platform/js/vendor/sqlite3.wasm?v=[0-9a-f]\\{8\\}\" data-worker=\"/acme-platform/js/browse-worker.min.js?v=[0-9a-f]\\{8\\}\"' \"$dist/browse/acme/index.html\" && grep -q '<h1>The services</h1>' \"$dist/browse/acme/index.html\" && grep -q 'src=\"/acme-platform/js/browse.min.js?v=[0-9a-f]\\{8\\}\"' \"$dist/browse/acme/index.html\" && [[ -s \"$dist/js/browse.min.js\" && -s \"$dist/js/browse-worker.min.js\" ]]"
assert "SQLite's module and its binary are served under the names the page asks for, each the file its address gives the hash of" \
  "python3 -I -c 'import hashlib, re, sys; found = re.findall(r\"/js/vendor/(sqlite3\\.(?:js|wasm))\\?v=([0-9a-f]{8})\", open(sys.argv[1], encoding=\"utf-8\").read()); assert [name for name, _ in found] == [\"sqlite3.js\", \"sqlite3.wasm\"] and all(hashlib.sha256(open(sys.argv[2] + name, \"rb\").read()).hexdigest().startswith(part) for name, part in found)' \"$dist/browse/acme/index.html\" \"$dist/js/vendor/\""
assert "no page sends a reader to another site for the data, and a page with no database loads no SQLite" \
  "! grep -rq 'lite\\.datasette\\.io' \"$dist\" && ! grep -q 'sqlite3' \"$dist/index.html\" \"$dist/browse/index.html\""
assert "a schema page's old address sends the browser on to its page, with no setting for /elements/, and so does the About page's" \
  "grep -q 'url=/acme-platform/schema/classes/Service/' \"$dist/elements/Service/index.html\" && grep -q 'url=/acme-platform/schema/' \"$dist/elements/index.html\" && grep -q 'url=/acme-platform/schema/classes/Service/' \"$dist/schema/Service/index.html\" && grep -q 'url=/acme-platform/docs/about/' \"$dist/about/index.html\""
assert "the graph page offers the workspace on a domain host" "grep -q 'graph=workspace' \"$dist/graph/index.html\""
assert "nothing of the build is left to commit" "[[ -z \$(git -C \"$host\" status --porcelain) ]]"

echo ""
echo "Step 4 again: the bare shape, with a bundle and nothing else, and site.toml as Step 1 left it"
(
  cd "$host"
  git rm -rq README.md SPEC.md docs CHANGELOG.md .assets .linkml .github
  git checkout -q HEAD~1 -- website/site.toml
  git commit -q -m "a bare host"
)
build
assert "the link check passed" "grep -q 'check-links: .* 0 broken link' \"$test_root/build.log\""
assert "the home page is there, from the bundle's own introduction" "[[ -f \"$dist/index.html\" ]] && grep -q '<h1>Acme Platform</h1>' \"$dist/index.html\""
assert "no docs pages, no release pages, no element addresses, and no data" "[[ ! -d \"$dist/docs\" && ! -d \"$dist/changelog\" && ! -d \"$dist/elements\" && ! -d \"$dist/browse\" && ! -e \"$dist/index.md\" ]]"
assert "a site with no data serves no SQLite and no script of the data's pages" "[[ ! -e \"$dist/js/vendor/sqlite3.js\" && ! -e \"$dist/js/vendor/sqlite3.wasm\" && ! -e \"$dist/js/browse.min.js\" && ! -e \"$dist/js/browse-worker.min.js\" ]]"
assert "with no SPEC.md there is no specification page and no line for it in the navigation" \
  "[[ ! -e \"$dist/spec\" && ! -e \"$dist/spec.md\" ]] && ! grep -q '>Specification<' \"$dist/index.html\" && ! grep -q 'spec\.md' \"$dist/llms.txt\""
assert "the schema pages show LOKF core from the lokf package, served beside them" \
  "grep -q 'Linked Open Knowledge Format' \"$dist/schema/index.html\" && grep -q 'pypi.org/project/lokf/' \"$dist/schema/index.html\" && [[ -f \"$dist/schema/lokf.yaml\" && -f \"$dist/schema/classes/Concept/index.html\" ]]"
assert "the home page has no buttons, no quick start, no page to lead on to, and does not lead with LOKF core" \
  "! grep -q 'class=\"\\?button' \"$dist/index.html\" && ! grep -q 'nav-start' \"$dist/index.html\" && ! grep -q 'class=\"\\?pager' \"$dist/index.html\" && ! grep -q '>Architecture</a>' \"$dist/index.html\" && ! grep -q '>The schema</a>' \"$dist/index.html\" && ! grep -q 'On exhibit' \"$dist/index.html\""
assert "the navigation has no Schema part and no changelog, and LOKF core is a line of the bundle's part, which its pages open" \
  "! grep -q '<details class=\"\\?section\"\\? data-part=\"\\?schema\"\\?' \"$dist/index.html\" && ! grep -q 'changelog/' \"$dist/index.html\" && grep -q 'href=\"\\?/acme-platform/schema/\"\\?>Bundle schema</a>' \"$dist/index.html\" && grep -q '<body data-part=\"\\?bundle\"\\?>' \"$dist/schema/classes/Concept/index.html\" && grep -q 'data-retells=\"\\?/acme-platform/schema/\"\\?' \"$dist/schema/classes/Concept/index.html\""
assert "with no README and no docs the home page still names its part, a page of LOKF core says it is the schema, and the bundle's own page does not link itself" \
  "grep -q 'class=\"\\?wing__name\"\\?>Guide</span> <span>The repository in its own words\\.</span>' \"$dist/index.html\" && grep -q 'The schema its concepts are written in\\.' \"$dist/schema/classes/Concept/index.html\" && grep -q 'class=\"\\?wing__name\"\\?>Knowledge bundle</span>' \"$dist/knowledge/index.html\""
assert "the graph page greys the workspace" "grep -q 'aria-disabled=\"\\?true\"\\?[^>]*>The workspace' \"$dist/graph/index.html\" && ! grep -q 'graph=workspace' \"$dist/graph/index.html\""
assert "the bundle's pages, the health page and the graph are still there" \
  "[[ -f \"$dist/knowledge/index.html\" && -f \"$dist/health/index.html\" && -f \"$dist/graph/index.html\" ]]"

echo ""
echo "Step 4 a third time: a domain host's vocabulary, and still no schema of the repository's own"
(
  cd "$host"
  mkdir -p .lokf/schema
  cp "$sidecar/catalogue.yaml" .lokf/schema/catalogue.yaml
  cp "$(uv run --project .lokf --frozen --quiet python -c 'import lokf, pathlib; print(next(pathlib.Path(lokf.__file__).parent.rglob("lokf.yaml")))')" .lokf/schema/lokf.yaml
  git add .lokf/schema
  git commit -q -m "a domain vocabulary"
)
build
assert "the link check passed" "grep -q 'check-links: .* 0 broken link' \"$test_root/build.log\""
assert "the schema pages show the domain vocabulary from .lokf/schema/, served beside them, and say it adds to LOKF core" \
  "grep -q 'Domain catalogue vocabulary' \"$dist/schema/index.html\" && grep -q 'the domain vocabulary its knowledge bundle is written in, which adds to LOKF' \"$dist/schema/index.html\" && grep -q 'blob/[^ >]*/\\.lokf/schema/catalogue\\.yaml' \"$dist/schema/index.html\" && [[ -f \"$dist/schema/catalogue.yaml\" && -f \"$dist/schema/lokf.yaml\" && -f \"$dist/schema/classes/MemberBundle/index.html\" ]]"
assert "the home page does not lead with it, it is a line of the bundle's part, and its elements have no old addresses" "! grep -q 'On exhibit' \"$dist/index.html\" && ! grep -q '<details class=\"\\?section\"\\? data-part=\"\\?schema\"\\?' \"$dist/index.html\" && grep -q '>Bundle schema</a>' \"$dist/index.html\" && [[ ! -d \"$dist/elements\" ]]"

echo ""
echo "Step 4 a fourth time: an exhibit, a tool of the host's own whose card's build writes its two pages"
(
  cd "$host"
  mkdir -p timetable
  cat > timetable/exhibit.json <<'JSON'
{"kind": "Timetable", "title": "Bus timetable", "lead": "The next bus from each stop.", "pages": "dist", "build": "bash make.sh",
 "counts": [{"number": 12, "label": "stops", "page": "stops.html"}]}
JSON
  cat > timetable/make.sh <<'SH'
mkdir -p dist
printf '<!doctype html><title>Timetable</title><a href="stops.html">Stops</a>\n' > dist/index.html
printf '<!doctype html><title>Stops</title><main data-pagefind-body><p data-pagefind-filter="Trust:Forged by the exhibit">Stops</p></main>\n' > dist/stops.html
SH
  printf 'timetable/dist/\n' >> .gitignore
  # The site builds the card site.toml names alone.
  sed -i '/^\[params\]$/a exhibit = "timetable/exhibit.json"' website/site.toml
  git add -A
  git commit -q -m "an exhibit"
)
build
assert "the link check passed" "grep -q 'check-links: .* 0 broken link' \"$test_root/build.log\""
assert "the card's build ran, and both pages are served under exhibit/pages/" \
  "grep -q 'building the exhibit of timetable/exhibit.json with' \"$test_root/build.log\" && [[ -f \"$dist/exhibit/pages/index.html\" && -f \"$dist/exhibit/pages/stops.html\" ]]"
assert "the search index holds the site's own trust labels and nothing an exhibit's page names" \
  "zcat -f \"$dist\"/pagefind/filter/*.pf_filter | grep -aq 'Trust' && ! zcat -f \"$dist\"/pagefind/filter/*.pf_filter | grep -aq 'Forged by the exhibit'"
assert "the home page leads with the card: its kind, its title linking the exhibit's page, and its count linking a page of the exhibit" \
  "grep -q 'On exhibit · Timetable' \"$dist/index.html\" && grep -q '<a href=\"\\?/acme-platform/exhibit/\"\\?>Bus timetable</a>' \"$dist/index.html\" && grep -q '<a href=\"\\?/acme-platform/exhibit/#stops.html\"\\?><b>12</b> <span>stops</span></a>' \"$dist/index.html\""
assert "the navigation and the header name the exhibit by its kind" \
  "grep -qz 'class=\"section--link section--exhibit\" href=\"\\?/acme-platform/exhibit/\"\\?><svg[^<]*<path[^<]*</svg>[[:space:]]*Timetable</a>' \"$dist/index.html\" && grep -qz 'class=\"top__button top__exhibit\" href=\"\\?/acme-platform/exhibit/\"\\?><svg[^<]*<path[^<]*</svg>[[:space:]]*<span>Timetable</span></a>' \"$dist/index.html\""
assert "the exhibit's page frames the exhibit's first page" \
  "grep -q '<iframe class=\"\\?exhibit__frame\"\\? src=\"\\?/acme-platform/exhibit/pages/\"\\?' \"$dist/exhibit/index.html\""
assert "the exhibit's page alone may hold a frame, and of the exhibit's pages alone" \
  "[[ \"\$(grep -rl --include='*.html' 'frame-src https://' \"$dist\")\" == \"$dist/exhibit/index.html\" ]] && grep -q 'frame-src https://acme.github.io/acme-platform/exhibit/pages/;' \"$dist/exhibit/index.html\" && grep -q \"frame-src 'none'\" \"$dist/index.html\""
assert "nothing of the build is left to commit" "[[ -z \$(git -C \"$host\" status --porcelain) ]]"

echo ""
if [[ "$fail" -eq 0 ]]; then
  echo "Website smoke test: PASS"
else
  echo "Website smoke test: FAIL"
  exit 1
fi
