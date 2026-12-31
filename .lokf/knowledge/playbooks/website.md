---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/website
title: Build, preview and edit the website
description: How the project website in `website/` is built with Hugo from the README, a root `SPEC.md`, `docs/`, retellings, the knowledge bundle, `CHANGELOG.md`, the figures and, when the repository has one, a LinkML schema, each found with no setting; how to preview it locally with uv and `scripts/build.sh`; which file to edit for each kind of change; how raw HTML is cleaned; and how `knowledge-website.yaml` publishes it to GitHub Pages, on a push, weekly or by hand.
genre: how-to
resource: website/README.md
sources:
  - resource: website/README.md
    id: website-readme-two-parts
    excerpt: "The site has two parts: the guide, which is the repository's own pages, and the knowledge bundle."
  - resource: website/README.md
    id: website-readme-exhibit
    excerpt: the pages, in a frame at `exhibit/`, which the navigation and the header name, and the home page leads with them in place of the schema
  - resource: website
  - resource: .github/workflows/knowledge-website.yaml
    id: knowledge-website-cron
    excerpt: 'cron: "23 5 * * 1" # Mondays at 05:23 UTC'
  - resource: CHANGELOG.md
dependsOn:
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/trust-label
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:19Z"
  revision: "16915446a121646984aedd00399a62f65c37e4a4"
status: draft
verified:
  - by: human:noelmcloughlin
    at: "2026-10-13T01:04:01Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T23:50:44Z"
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
  - by: human:noelmcloughlin
    at: "2026-11-14T10:23:35Z"
    revision: "5ebcfb7b854f1758f5f57e5f27b14c59a8ebcb8e"
stale_after: 2027-11-14
---

# Overview

The folder `website/` builds the project's site with Hugo. The Knowledge website workflow, `.github/workflows/knowledge-website.yaml`, publishes the default branch's build to GitHub Pages at <https://noelmcloughlin.github.io/knowledge-trust-ladder/>. The README and the architecture page link the site at its persistent address, <https://w3id.org/ktl/>, which redirects to the GitHub Pages site. Every page comes from a file the repository already holds.

# What each page comes from

`site.toml` can name another place for some of these: `source` can move where the README, `SPEC.md`, the docs, the changelog and the figures come from, `linkml` can move the LinkML project whose schema the site shows, and `schema` can name the schema file itself. The build looks for each and shows what it finds:

- Each concept in `.lokf/knowledge/` becomes a page under `knowledge/`, with its trust label from `knowledge-report.sh`, its sources and its relations both ways. The bundle also gives the health page, the graph, the four files `lokf export` writes, each concept's Markdown and JSON-LD, the bundle log as an Atom feed, `knowledge/log.xml`, and `badge.json`, labelled `KTL scorecard`: how many of the bundle's concepts a person confirmed, as `n of m`, where `m` counts every concept, a retired one included, as the health line does, in the form a shields.io endpoint badge reads. A README shows it as a badge that links to the health page.
- The README becomes the home page, and its Markdown is served at `index.md`. With no README, the home page opens with the bundle's own introduction.
- A root `SPEC.md` becomes the specification's page, `spec/`, with a line in the guide's part of the navigation. Its Markdown is served at `spec.md`.
- Each page under `docs/` becomes a page under `docs/`, and its Markdown is served at `docs/<name>.md`, with every address made full.
- `docs/<page>.<language>-simple.md` is a retelling of `docs/<page>.md`. Both pages offer each other above their titles, and the retelling has no line in the navigation. A concept tagged `audience-13-18` retells the one concept it is `derivedFrom` in the same way.
- `CHANGELOG.md` becomes a page per release under `changelog/`, which search leaves out.
- `.assets/` gives the figures, under `assets/`.
- `.lokf/ingest.lock.yaml` says where each source the ingest mirrored came from, on its concept's card.
- A LinkML schema at `src/<name>/schema/<name>.yaml`, the same under `.linkml/`, or the file `site.toml`'s `schema` names, gives the Schema part: a page per class, slot, enumeration and type, written by LinkML's `gen-doc`, each also at `elements/<Name>/`, where a schema's w3id rules point. The home page then leads with the schema.
- With no schema of the repository's own, the bundle's part of the navigation has a *Bundle schema* line for the schema the bundle is written in: its domain vocabulary, from `.lokf/schema/catalogue.yaml`, or else LOKF core, from `.lokf/schema/lokf.yaml` or the copy in the `lokf` package. Neither has a Schema part or `elements/` addresses, and the home page does not lead with either.
- An `exhibit.json` card and the finished pages it names give those pages in a frame at `exhibit/`. The navigation and the header name them, and the home page leads with them in place of the schema.[^website-readme-exhibit]
- `.github/workflows/knowledge-federation.yaml` adds, on the graph page, the workspace a domain host's federation serves.

The data is found too: the SQLite databases in `data/`, a database the build makes of the files of each folder of `data/`, and one each of the schema's examples and counter-examples in `tests/data/`. The site serves them under `browse/`, each with a page that shows its tables and rows and runs SQL in the reader's browser, and a database the build made says how many of its files conform to the schema. `browse` in `site.toml` names a folder to serve in place of `data/`, and `browse = "none"` serves no data.

The site has two parts: the guide, which is the repository's own pages, and the knowledge bundle.[^website-readme-two-parts] The navigation lists both, and a closed part says under its name what it holds. The guide's part lists the quick start under Home: a docs page named `quick-start`, `quickstart` or `getting-started`, or the first heading of one of those names. A repository with none has no such line.

The bundle's part of the navigation and its pages have a colour of their own, and each page of the guide or the bundle names its part above its title.

A release page links the repository, the docs and the bundle at the release's tag. The commit that promotes a release's changelog skips CI, so its page appears with the next build: the workflow's weekly run at the latest, or a run by hand.

# Preview it

Install bash, git, uv and npm, then run these from `website/`:

```bash
scripts/build.sh          # dist/, with the search index, then checks every link between its pages
scripts/build.sh serve    # http://localhost:1313/ under baseURL's path, rebuilt as you edit
scripts/build.sh preview  # the site as it will be published, at http://localhost:1313/
```

`PORT=1400 scripts/build.sh serve` uses another port.

Hugo and Pagefind come from PyPI, at the versions `pyproject.toml` names and the hashes `uv.lock` holds. The PyPI package `hugo` is a rebuild of Hugo by another maintainer, hugo-python-distributions. Cytoscape, Mermaid and SQLite's WebAssembly build come from the npm registry. `scripts/vendor.sh`, which the build runs first, fetches each with npm at the version and hash `hugo.toml` names, and keeps it in `assets/vendor/`, which git ignores. Where PyPI is blocked, name a mirror of it in `UV_DEFAULT_INDEX`: the build installs the same files from it, each checked against its hash in `uv.lock`, and leaves `uv.lock` as it is. Where the npm registry is blocked, name a mirror of it in the repository's `.npmrc`.

`serve` shows raw HTML as written and leaves the security policy off, since Hugo's reload script would break it. Its search index is the one built when it started.

# What to edit

- **A page's words:** edit the file it comes from: the README, `SPEC.md`, a page under `docs/`, the schema, or a concept, through the librarian and the curator.
- **The site's own values:** edit `site.toml`: its address, title and description, the repository, and optionally a logo, the folder the README, `SPEC.md`, the docs, the changelog and the figures come from, a LinkML project's folder, the docs pages' groups, more docs folders to leave out, old addresses to redirect, and the data to publish. A comment above each says what it takes.
- **Its look:** edit `assets/css/custom.css`, which is loaded last and is this repository's own. The colours and the trust tones are custom properties at the top of `assets/css/site.css`.

Those two files and the folder's `README.md` are the repository's own. Every other file in `website/` is a copy of the ktl-website skill's template, and the skill's repair replaces it, so change one of those in the skill's templates.

# Security

`scripts/clean-html.py` cleans raw HTML in the repository's Markdown after the build, to the tags GitHub allows in a README. Any other markup, such as a `<meta>` refresh or a `<style>`, is shown as text, and an event handler, a style or a `javascript:` address is dropped. So is a class or a `data-` attribute that the site's own rendering did not write, so a file cannot draw a trust label or name itself in a search filter. A Content-Security-Policy in every page stays as a second guard: a script loads only from the site's own `js/` and `pagefind/` folders, where no repository file is served. From `docs/` and `.assets/` the site serves figures and PDF files alone, and from the bundle its Markdown, so it serves no HTML or XML document, and no file or folder whose name starts with a dot. `scripts/prepare.sh` reads each SVG as XML and stops the build on one that could run a script. An image from another site loads from that site's own address, with no referrer. Raw HTML that GitHub allows can still mislead, such as a link whose words name another address.

A database's page runs SQLite's WebAssembly build from the site's `js/` folder on a copy of the database opened for reading alone, and writes what the database holds as text.

The two typefaces, Source Serif 4 for headings and Atkinson Hyperlegible Next for text, are served from the site under the SIL Open Font License 1.1, whose text is beside them in `static/fonts/`.

# How it is published

`knowledge-website.yaml` runs on a push and on a pull request that touch `website/`, `ktl-website/`, `.lokf/`, `knowledge_bundle/`, `README.md`, `SPEC.md`, `docs/`, `.assets/`, `CHANGELOG.md`, `.linkml/`, a schema under `src/*/schema/`, an exhibit's card `exhibit.json`, the workflow itself or `knowledge-federation.yaml`. It also runs every Monday at 05:23 UTC,[^knowledge-website-cron] and it can be run by hand. A push builds on the default branch only. A pull request gets the same build, link check included, and no deployment.

The workflow has two jobs, for least privilege. `build` checks out the whole history, since the health page's "a source moved" lines come from git. It finds the site's folder, installs `just` when the data is built with it, runs `scripts/build.sh` under a read-only token, and uploads the folder's `dist`. `deploy` runs harden-runner and GitHub's own deploy-pages action, holds the Pages scopes, and warns when a private repository's site is public. It runs for the default branch only, and the scheduled run deploys too, once the repository variable `KNOWLEDGE_WEBSITE_ENABLED` is `true`. Before setting the variable, a maintainer tells Pages once to take its site from Actions, under **Settings > Pages > Source**.

[^website-readme-two-parts]: website/README.md, the paragraph on the site's two parts
[^knowledge-website-cron]: .github/workflows/knowledge-website.yaml, the `schedule` trigger

[^website-readme-exhibit]: website/README.md, the `exhibit.json` row of *What the site shows*
