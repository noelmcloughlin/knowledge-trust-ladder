---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-website-skill
title: ktl-website skill
description: Procedure that installs a Hugo website for the knowledge bundle in `website/`, or in `ktl-website/` where `website/` is another site's, from bundled templates. The site finds the README, a root `SPEC.md`, the docs, retellings, the changelog, the figures, a LinkML schema, an `exhibit.json` card and a domain host's workspace with no setting, shows a page per concept with its trust label, a health page and the knowledge graph, and builds with uv and npm. A workflow publishes it to GitHub Pages once `KNOWLEDGE_WEBSITE_ENABLED` is set; the skill also repairs or updates a site it installed, moves its earlier Astro site to Hugo, and hands the maintainer the steps that retire an mkdocs site it replaces.
genre: how-to
resource: skills/ktl-website/SKILL.md
sources:
  - resource: skills/ktl-website/SKILL.md
    id: skill.md
    excerpt: The navigation lists the site's two parts, the guide and the knowledge bundle.
  - resource: skills/ktl-website/references/customising.md
  - resource: skills/ktl-website/references/deploy.md
  - resource: skills/ktl-website/references/inputs.md
    id: inputs.md
    excerpt: The guide's part lists the quick start under Home, drawn with the emphasis the bundle's graph has.
  - resource: skills/ktl-website/references/prerequisites.md
    id: prerequisites.md
    excerpt: "A `source` that is not a folder: the build. ... A `schema` that is not a file: the build."
  - resource: skills/ktl-website/scripts/website-preflight.sh
  - resource: skills/ktl-website/templates/github/knowledge-website.yaml
  - resource: skills/ktl-website/templates/website
  - resource: scripts/validate-repository.sh
  - resource: .github/workflows/validate.yml
  - resource: scripts/smoke-test-website.sh
    id: smoke-test-website.sh
    excerpt: "the site four times: once with a README, docs pages, a changelog, ... a domain vocabulary alone, and once with an exhibit's card and its pages."
  - resource: docs/architecture.md
  - resource: docs/cast/website.md
  - resource: CHANGELOG.md
dependsOn:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/website
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
definedBy:
  - https://w3id.org/ktl/knowledge/references/agent-skills-specification
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:19Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T20:18:06Z"
---

# Overview

ktl-website installs a website for the knowledge bundle in the repository it is invoked from: a Hugo site under `website/`, built from the bundle and from whatever else the repository holds. The site shows a page per concept with the trust label `knowledge-report.sh` gives it, a health page, a knowledge graph, and search that filters by trust and type. It serves the four files `lokf export` writes under `/knowledge/`, and `/badge.json`, labelled `KTL scorecard`. The badge file says how many of the bundle's concepts a person confirmed, as `n of m`, where `m` counts every concept, a retired one included, as the health line does. It has the form a shields.io endpoint badge reads, for a README to show. The architecture page names it the sixth skill, optional like `ktl-prose`, and links this repository's own site, at `https://w3id.org/ktl/`, as the template's first copy.

It runs once, to install the site, or again to repair or update it. It writes nothing into the bundle, the README, the docs or the changelog. ktl-sidecar runs first, since the site builds from the sidecar's scripts and toolkit. ktl-librarian and ktl-curator change what the pages say. Every file is copied from the skill's `templates/`, never retyped. The build needs uv, npm, git and a POSIX shell.

# What the site finds by itself

No setting names what the site shows. `site.toml`'s `source` can move where the README, `SPEC.md`, the docs, the changelog and the figures come from. `linkml` can move the LinkML project whose schema the site shows, and `schema` can name the schema file itself, in the repository or inside a Python package. The build otherwise looks for each input and shows what it finds:

- `.lokf/knowledge/`: the bundle's pages, the health page and the graph. The build needs it.
- `README.md`: the home page. Without one, the home page opens with the bundle's own introduction.
- `SPEC.md`: the Specification page, `/spec/`, as written, titled by its first `#` heading and laid out as a docs page is. The navigation lists it as *Specification*, under *Home* in the Guide part. Its Markdown is served at `/spec.md`, `llms.txt` lists it, and a link to `SPEC.md` goes to the page.
- `docs/**.md`: the Guide part, a page per file, each also served as Markdown at `/docs/<name>.md` with every address made full.
- `docs/<page>.<language>-simple.md`: a retelling, which `docs/<page>.md` offers above its title. A concept that names its readers in `audience` or in a tag such as `audience-13-18` retells the one concept it is `derivedFrom`.
- `src/<name>/schema/<name>.yaml`, at the root or under `.linkml/`: the Schema part, written by LinkML's `gen-doc` with the LinkML that `.lokf/uv.lock` already pins. Each element also answers at `/elements/<Name>/`, the address mkdocs gave it and the one a schema's w3id rules point at, and the home page leads with the schema.
- `.lokf/schema/catalogue.yaml`, else LOKF core, `.lokf/schema/lokf.yaml` or the copy in the `lokf` package: with no schema of the repository's own, the bundle's part of the navigation has a *Bundle schema* line for the bundle's domain vocabulary or LOKF core. There is no Schema part, and the home page does not lead with it.
- An `exhibit.json` card: the finished pages of a tool of the repository's own, such as an upgrade planner. The site shows them in a frame at `/exhibit/`. The navigation has a line for them below the guide, the header a button, and the home page leads with them in place of the schema. With more than one card, the home page leads with none until `exhibit` in `site.toml` names one, and `exhibit = "none"` leaves the exhibit out.
- `CHANGELOG.md`: a page per release.
- `.assets/`: the figures.
- `.lokf/ingest.lock.yaml`: a mirrored source's origin, version and day of fetching, on its concept's card.
- `.github/workflows/knowledge-federation.yaml`: the workspace, on the graph page.

The site has two parts a reader must tell apart, the guide and the knowledge bundle. The navigation lists both.[^skill.md] A closed part says under its name what it holds. The bundle's part has a colour of its own, and each page of either part names its part above its title.

The data is found too. The site serves the SQLite databases in `data/`. Where the repository has a LinkML schema of its own, the build also makes a database of the files of each folder of `data/`, and one each of the schema's examples and counter-examples in `tests/data/valid` and `tests/data/invalid`. LinkML's validator reads every file of a made database, and the data page says how many conform to the schema. A folder of more than 25 MB is left out and listed with a link to the repository. `browse` in `site.toml` names a folder to serve in place of `data/`, and `browse = "none"` serves no data. With none of these the site has no data page and fetches no SQLite. The site serves the databases under `/browse/`, each with a page of its own, and a table named after a class of the schema links to the class's page. On that page SQLite's WebAssembly build opens a copy of the database in the reader's browser, for reading alone. The page shows its tables and rows, with a search, filters, a count of each value of a column and a box for SQL. The build fetches SQLite once and checks it by hash, so the page loads nothing from another site.

The guide's part lists the quick start under *Home*, drawn with the emphasis the bundle's graph has, where the repository has a docs page or a heading of that name.[^inputs.md] The home page has no buttons, and ends with a link to the first docs page.

`references/inputs.md` gives the rule for each input. It also says that raw HTML in any Markdown the site renders is cleaned after the build, by `scripts/clean-html.py`, to the tags GitHub allows in a README, with a Content-Security-Policy in every page as a second guard. An SVG that holds a script, an event handler or a `javascript:` address stops the build. After the build, `scripts/check-links.py` fails it on a link between the site's own pages that does not resolve.

# The site's folder

A folder is this skill's when it holds `site.toml` and `hugo.toml`. The preflight's `website` line settles which folder a run uses, and the first rule that holds decides:

- When `website/` is this skill's, the skill repairs or updates the site there.
- When `ktl-website/` is this skill's, the site is there, since `website/` was another site's when the skill first ran.
- When `website/site.config.mjs` exists, it is the skill's earlier Astro site, which Step 1 moves to Hugo in place.
- When `website/` exists otherwise, it is another site's, and the skill installs into `ktl-website/`.
- When neither folder exists, the skill installs into `website/`.

Three files are the repository's own once written, and a repair never replaces them: `site.toml`, `README.md` and `assets/css/custom.css`. The skill stops when the sidecar's preflight reports the bundle unhealthy.

# Steps

It has eight steps, 0 to 6 with a 5b:

- **Step 0.** Run `scripts/website-preflight.sh`, which runs the sidecar's own preflight inside it. It says whether another publisher already holds the repository's Pages, the address Pages serves the site at, which folder the site is in or goes in, and which inputs the site will find. It reads `source`, `linkml` and `schema` from `site.toml` as the build does, and warns when `source` does not name a folder of the repository or `schema` does not name a file of it, since the build stops on either.[^prerequisites.md] Its `data` line says what the site will serve as data, and its `rules` line names the files that say how a commit is made in the repository. Its `mkdocs` line says whether an mkdocs site is there for the website to replace. Its `npm` line names the registry the build fetches the libraries from, and is a warning where npm is missing and the site committed its copies under `assets/vendor/`. Resolve five placeholders: `<REPO_OWNER>` and `<REPO_NAME>` from the origin remote, never from a person's name; `<SITE_URL>` from the preflight's `address` line, which reads the Pages API's `html_url` once Pages is on, so a custom domain or a private site's own domain is the site's address; and `<PROJ_NAME>` and `<PROJ_DESC>`, the site's title and description. When the site replaces an mkdocs site, read `mkdocs.yml` once, by eye, for a `[params.redirects]` entry for each page its `nav` names and the folders `exclude_docs` names for `docsExclude`.
- **Step 1.** Copy `templates/website` to the site's folder, and substitute the placeholders in `site.toml` and `README.md` through Python, never sed. The script writes each value into `site.toml` as an escaped TOML string, and stops before it writes either file on a value with a line break or a character that does not print, or a `<SITE_URL>` that is no http or https address ending with `/`. Then edit `site.toml` only for what the preflight settled: `branch` and a logo. Set `browse` only when the person names a folder of databases, or `none` to serve no data. A repair copies each template that is missing or differs, one file at a time. With the person's agreement, an earlier Astro site's values move into `site.toml` and its old files are removed, as `references/customising.md` lists.
- **Step 2.** Add an exclusion for `website/(dist|generated|resources|\.venv)/` to each Markdown lint, link check or spell check configuration, and change nothing else at the root. Where the repository runs Dependabot, suggest the `uv` entry for the site's folder in one line.
- **Step 3.** Verify with `grep` that no placeholder survives in `site.toml` or `README.md`. The build refuses a `site.toml` that still holds one.
- **Step 4.** Build with `bash website/scripts/build.sh`. It runs `scripts/prepare.sh`, which runs `lokf export`, `gen-doc` for a schema and the report script from `.lokf/`'s own environment. Then it runs Hugo and Pagefind, which uv installs from PyPI at the versions the site's `uv.lock` holds. The raw-HTML cleaning and the link check run last. `build.sh serve` serves the site locally and rebuilds it on each edit. With no uv, report the build as skipped.
- **Step 5.** Optionally copy the deploy workflow, `knowledge-website.yaml`. Skip it when `.lokf/` is gitignored or the repository is not on GitHub.
- **Step 5b.** When the preflight's `mkdocs` line found `mkdocs.yml`, give the maintainer the retirement list in `references/deploy.md`, and run none of its Pages or branch steps. In order, the list says to remove both publishers, remove what only mkdocs used, switch Pages to Actions, check the kept addresses, and delete the `gh-pages` branch last, where the preflight's `branch` line says origin has one. With the maintainer's agreement, put the list's file changes on the site's branch, and say once that the pull request preview is lost.
- **Step 6.** Hand off: the site's folder, the guessed values, the build's result, which parts the site found and the files that would add the rest, what was left alone, the preflight's last line, and the site's `/knowledge/` address as a candidate `base_iri`.

`references/customising.md` describes the values in `site.toml`. Four are required: `baseURL`, `title`, `params.description` and `params.repo`. The others are optional: the branch, the release tag, a logo, `source`, `linkml`, `schema` and `schemaProject`, `exhibit`, `docsExclude`, `docsGroups`, `redirects`, `browse` and `browseBuild`, and another npm package for a library a page runs, such as the whole of Mermaid. `hugo.toml` beside it holds what is the same on every site, and a value in `site.toml` wins. `references/prerequisites.md` gives each preflight line in plain words, and the contract's check 12w holds that page to every line the preflight can print as missing or a warning.

# Deployment

The workflow has two jobs. `build` checks the repository out with its full history, finds the site's folder, `website/` or `ktl-website/`, and runs its `scripts/build.sh`. When `browseBuild` runs `just`, a step before the build installs the copy `.lokf/uv.lock` pins. The job uploads the folder's `dist` as the Pages artifact, and holds `contents: read` and no secret. Third-party code runs in that job only, beside the repository's own.

`deploy` runs harden-runner, a `gh api` call that warns when a private repository's site is public, and GitHub's own `deploy-pages` action, in the `github-pages` environment, which GitHub limits to the default branch when it creates it. It runs on the default branch only, and only once the repository variable `KNOWLEDGE_WEBSITE_ENABLED` is `true`. Until then the workflow builds on every pull request that touches the site's inputs and deploys nothing. It also runs every Monday from the default branch, so a change elsewhere, such as a promoted changelog, reaches the site with that weekly run.

A domain host deploys the site from its federation workflow, from the release's tag as well as the default branch, so its `github-pages` Environment admits release tags too. `uvx ktl gh enable website --run` switches Pages on, sets the variable and starts the first run, where Pages is off and no other publisher remains.

The variable goes under Repository variables, never on an environment, because the deploy job's `if:` sees only repository and organization variables. The maintainer sets it, and tells Pages once to take its site from Actions. The skill gives the two commands and does not run them. A repository whose Pages another publisher already holds keeps the variable unset until that publisher is retired, since two publishers overwrite each other's site. A domain host leaves the variable unset, because its federation workflow builds the site and deploys it with the workspace beside it.

On another forge, the same `bash website/scripts/build.sh` runs in that forge's CI, and the forge publishes `website/dist`. Behind a proxy, the build fetches from three places, and each has a setting. With a mirror of PyPI named in `UV_DEFAULT_INDEX`, `scripts/uv-env.sh` installs Hugo, Pagefind and the toolkit in `.lokf/` from it, at the versions and hashes the locks pin, so no lock is written again. Where the machine has no Python at 3.11 or later, uv downloads one from github.com. The workflow's `setup-uv` step fetches uv from there too, so a runner that cannot reach github.com needs uv on its image. Each job looks for uv first and keeps the runner's own.

The libraries a page runs are Cytoscape, Mermaid and SQLite's WebAssembly build. Each is a file of an npm package, at the version and SHA-256 `hugo.toml` names. `scripts/vendor.sh`, which `build.sh` runs first, fetches each package with `npm pack`, from the registry npm reads with the repository's root as its project. It keeps the file in the site's `assets/vendor/`, which git ignores, and keeps a file already there at its hash. The repository's `.npmrc`, or `npm_config_registry`, names a company's registry. A registry that serves another file stops the build. A registry that npm cannot reach stops the build with npm's own reason, such as a certificate it does not trust. A registry that asks for a login takes it from the runner's own npm settings, since the `build` job holds no secret. A runner with no npm builds from copies committed with `git add -f website/assets/vendor`, each checked against the same hash.

The site serves Mermaid's tiny build, which draws no mindmap or architecture diagram and no KaTeX. The build's log names a page that holds a mindmap or an architecture diagram. `site.toml`'s `params.vendor.mermaid` names the whole of Mermaid in its place, and `scripts/vendor.sh` reads that value as Hugo does.

# In this repository

This repository's own `website/` is the template's first copy, and `.github/workflows/knowledge-website.yaml` is the workflow's. The contract's check 11w holds every template byte-identical to its copy, apart from the three files the repository owns, and fails a tracked file under `website/` that has no template. The `smoke-test-website` job builds the template four times, on a host made from the sidecar's dummy skeleton. The first build has a README, docs pages, a changelog, a root `SPEC.md`, figures, a LinkML schema, retellings, the federation workflow, a mirrored source and data. The second has none of them, the third has a domain vocabulary alone, and the fourth has an exhibit's card and its pages.[^smoke-test-website.sh]

[^skill.md]: skills/ktl-website/SKILL.md, *What the site finds by itself*
[^inputs.md]: skills/ktl-website/references/inputs.md, *The two parts*
[^smoke-test-website.sh]: scripts/smoke-test-website.sh, the header comment

[^prerequisites.md]: skills/ktl-website/references/prerequisites.md, the `readme` and `schema` rows
