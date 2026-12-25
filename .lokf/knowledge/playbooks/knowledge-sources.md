---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/knowledge-sources
title: Knowledge sources
description: Map of the repository locations this bundle was derived from, and how to re-check each on a future refresh.
genre: how-to
resource: .
generated:
  by: process:ktl-librarian
  at: "2026-12-25T22:43:46Z"
  revision: "65ba0ed95e410820e575153ba98eed6e11dd9bfa"
status: draft
verified:
  - by: human:noelmcloughlin
    at: "2026-09-10T00:00:00Z"
  - by: process:ktl-librarian
    at: "2026-11-30T16:51:22Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T00:43:23Z"
  - by: human:noelmcloughlin
    at: "2026-11-13T14:50:55Z"
stale_after: 2027-11-13
sources:
  - resource: README.md
  - resource: docs/federation.md
  - resource: docs/repository-layout.md
    id: repository-layout.md
    excerpt: docent-eval.yml the docent holdout, run through `claude plugin eval` weekly and by hand under a cost cap; never on a pull request
  - resource: docs/examples
  - resource: docs/ingest.md
  - resource: docs/ingest-reference.md
  - resource: skills/ktl-librarian/references/ingest.md
  - resource: skills/ktl-sidecar/templates/ingest.yaml
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-ingest.sh
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-ingest.py
  - resource: skills/ktl-sidecar/templates/github/knowledge-ingest.yaml
  - resource: skills/ktl-sidecar/templates/github/knowledge-ingest-pull-request.md
  - resource: skills/ktl-sidecar/templates/knowledge-sync.manifest
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-sync.sh
  - resource: skills/ktl-sidecar/templates/github/knowledge-sync.yaml
  - resource: skills/ktl-sidecar/templates/github/knowledge-sync-pull-request.md
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-federate.py
  - resource: skills/ktl-sidecar/templates/github/knowledge-federation.yaml
  - resource: .github/ISSUE_TEMPLATE
  - resource: .github/pull_request_template.md
  - resource: .github/dependabot.yml
  - resource: .vendor/package.json
  - resource: .github/workflows/knowledge-registrar.yaml
  - resource: CHANGELOG.md
    id: changelog-docent-holdout
    excerpt: "`tests/docent-holdout.yaml` pairs the eight captured questions with the concept each answer should rest on"
  - resource: CHANGELOG.md
    id: changelog-daily-sync
    excerpt: Each host checks for a new release once a day, by itself.
  - resource: docs/architecture.en-simple.md
  - resource: website
  - resource: skills/ktl-website/templates/website
  - resource: .lokf/curators
  - resource: tests
  - resource: pytest.ini
  - resource: .assets
  - resource: .markdownlint-cli2.jsonc
  - resource: lychee.toml
  - resource: LICENSE
  - resource: llms.txt
  - resource: .gitignore
  - resource: scripts/companion-diagrams.mjs
  - resource: docs/threat-model.md
    id: threat-model-docent-holdout
    excerpt: The questions and the concept each expects live in `tests/docent-holdout.yaml`, outside `.lokf/`, so the docent never reads a question beside its answer.
  - resource: evals
  - resource: justfile
  - resource: .github/workflows/docent-eval.yml
  - resource: .release/package.json
  - resource: .release/package-lock.json
  - resource: .github/docent-eval/package.json
  - resource: .github/docent-eval/package-lock.json
  - resource: docs/cast
  - resource: docs/uses.md
  - resource: docs/young-readers.md
  - resource: docs/first-bundle.md
  - resource: skills/ktl-sidecar/scripts/fill-placeholders.py
exclusions:
  - resource: uv.lock
    reason: a generated dependency lock mirroring pyproject.toml, not knowledge about the repository.
---

# Sources swept for this bootstrap discovery pass

| Source | Yields | Re-check by |
| --- | --- | --- |
| `skills/*/SKILL.md` | the six skill Playbooks | re-read each router; a changed step list, guardrail, or frontmatter `description` is a drift signal |
| `skills/*/references/*.md`, `skills/ktl-prose/scripts/prose-check.py`, `skills/ktl-prose/assets/voa-word-book.txt`, `skills/ktl-docent/scripts/*.sh`, `skills/ktl-sidecar/scripts/fill-placeholders.py` | detail behind each skill Playbook; the prose skill's check script, which `playbooks/ktl-prose-skill.md` describes; and ktl-docent's own copies of `knowledge-report.sh` and `knowledge-feedback.sh`, which `playbooks/ktl-docent-skill.md` describes; the references include the librarian's `agent-skills.md` and `retellings.md` and the prose skill's `young-readers.md`; `voa-word-book.txt` is the word list `prose-check.py` reads under a band of readers; `fill-placeholders.py` is the script ktl-sidecar's Step 1 runs to fill its templates' placeholders | diff against the claims in the corresponding concept body; check 11a holds the docent's two scripts byte-identical to their templates |
| `skills/ktl-sidecar/templates/` | what the sidecar skill actually writes: the toolkit dependency and its `[build]` extra, the `justfile` with its `schema` variable for a domain vocabulary, `.gitattributes`, `gitignore`, `llms.txt`, `queries.http`, the two READMEs, the `knowledge/` skeleton, the scripts (preflight, conventions and its Python half, librarian wrapper, apply and its Python half, report, provenance gate, feedback recorder, the federation build `knowledge-federate.py`, the sync `knowledge-sync.sh` and the ingest `knowledge-ingest.sh` and its Python half), the workflows (registrar, librarian and release; `knowledge-federation.yaml` with a domain host's `catalogue.yaml`; `knowledge-sync.yaml`; `knowledge-ingest.yaml`; the last two each with a pull request template), `knowledge-sync.manifest`, the list of what a sync keeps current, `ingest.yaml`, the ingest's manifest, and `m365/`: the Copilot skills' builder and the docent's instructions for Copilot | diff `pyproject.toml` (the `lokf` floor and the `ktl` pin), the `justfile` recipes against `explanation/domain-vocabularies.md`, and the template lists in the skill's Step 1 and Step 5 tables |
| `skills/ktl-website/templates/`, `skills/ktl-website/scripts/website-preflight.sh` | what the website skill lays down in a host: the Hugo site under `templates/website/`, which this repository's own `website/` copies, and the deploy workflow `knowledge-website.yaml`; and the preflight it runs in place. `playbooks/ktl-website-skill.md` carries them | diff the step list, the rule for the site's folder, the four placeholders and the three files a host owns against the concept; the site's code, its layouts, content adapters, assets, static files and scripts, is consciously excluded as concepts, as under `website/`; the template's `README.md` and `site.toml` hold the placeholders Step 1 substitutes, and they and `assets/css/custom.css` belong to the host once written; every other file is copied to `website/` byte for byte, which check 11w holds |
| `skills/ktl-sidecar/templates/knowledge-sync.manifest`, `skills/ktl-sidecar/templates/scripts/knowledge-sync.sh`, `skills/ktl-sidecar/templates/github/knowledge-sync.yaml`, `knowledge-sync-pull-request.md` | how a host keeps its sidecar current by itself: the manifest that lists each template, its copy and the rule for it, which the sync script, the preflight and contract check 11 read; the sync script, which a host's own `knowledge-sync.yaml` or a person runs; and the workflow, which now runs each day,[^changelog-daily-sync] that keeps one pull request refreshed to the newest release. `playbooks/releasing.md` and `playbooks/repository-validation.md` describe them | diff the manifest's rules against check 11 in `playbooks/repository-validation.md`, and the workflow's schedule and the script's steps against `playbooks/releasing.md`; this repository has nothing to sync itself to, so it carries no copy |
| `docs/ingest.md`, `docs/ingest-reference.md`, `skills/ktl-librarian/references/ingest.md`, `skills/ktl-sidecar/templates/ingest.yaml`, `skills/ktl-sidecar/templates/scripts/knowledge-ingest.sh`, `knowledge-ingest.py`, `skills/ktl-sidecar/templates/github/knowledge-ingest.yaml`, `knowledge-ingest-pull-request.md` | the ingest that mirrors knowledge from outside the repository: the manifest `.lokf/ingest.yaml`, the script that writes each source as Markdown under `.lokf/mirror/` with `.lokf/ingest.lock.yaml` recording what was fetched, the workflow that opens one pull request with what changed, and the librarian's page on reading and citing the mirror; the ingest restores a lost mirror file and prunes on a schedule. `playbooks/knowledge-outside-the-repository.md` carries it | diff the four kinds of source, the manifest's refusals, the workflow's jobs and secrets and the librarian's rules for the mirror against that concept; this repository has no `.lokf/ingest.yaml`, so it carries no copy |
| `README.md`, `docs/architecture.md`, `docs/install.md`, `docs/repository-layout.md` | project identity: the README is a doorway that keeps the poem, the opening paragraph, the agents note and the cast table, and points to the website at `https://w3id.org/ktl/` and to the site's pages for the quick start and `docs/architecture.md`, which holds the four-role narrative, the trust ladder, the reading list and the credits; the install commands, prerequisites table and pinning rule, on their own page with the quick start; the repository tree, likewise on its own page | diff the roles table and the `Read on` table on `docs/architecture.md`; diff `docs/install.md` against `references/gh-skill-cli.md` and `references/open-skills-cli.md`; diff the tree against the working copy |
| `SPEC.md` | the KTL specification, version 0.2: the rules KTL adds to a LOKF bundle, which are the ladder, who writes each record, the eighteen conventions, what counts as a person's confirmation and how each trust label is computed. `references/ktl-specification.md` carries it | diff the version line, the section list and section 12's table of copies against the concept; contract check 24 holds the copies of its rules in the scripts and the skills' pages to it, so re-check `glossary/trust-label.md` and `glossary/the-pen.md` when a rule changes |
| `docs/architecture.en-simple.md` | a retelling of `docs/architecture.md` for readers aged 13 to 18, which that page links | consciously excluded as a concept: a retelling says nothing the page it retells does not say; re-check that it still links `docs/architecture.md` and that `docs/architecture.md` still links it |
| `docs/m365.md`, `skills/ktl-sidecar/references/m365.md` | `playbooks/docent-in-m365-copilot.md`: getting, building and adding the docent's Copilot skill, and why only read-only roles go there; the reserved Microsoft 365 identity shape lives in the curator's `domain-vocabularies.md`, carried by `explanation/domain-vocabularies.md` | diff the routes, the builder's limits and the role table against the concept; diff `.lokf/m365/ktl-docent-m365.md`'s trust-label table against `glossary/trust-label.md` (check 17 already holds it to ktl-docent's); re-read Microsoft's custom-skills page for changed limits while the feature is in preview |
| `docs/how-it-works.md`, `docs/obsidian.md` | the mechanics `docs/architecture.md` delegates: who writes the bundle and what checks it, the four levels of checking and the domain-vocabulary escape hatch. `obsidian.md` is the human guide to opening the bundle as a vault of its own with the two plugins. `how-it-works.md` also says how readers and verdicts steer the next run, with what KTL took from the WikiSkill and SkillWiki papers | diff the four-levels table against `glossary/trust-label.md` and `ktl-curator/references/domain-vocabularies.md`; diff `obsidian.md`'s two-vault steps against `playbooks/open-bundle-in-obsidian.md` and `ktl-docent/references/obsidian.md`, which must agree with it |
| `.claude-plugin/plugin.json`, `marketplace.json` | the Claude Code plugin route to the skills, six of them with `ktl-website`, as `docs/install.md` counts, carried by `explanation/why-a-distribution-repository.md` | diff the install commands in `docs/install.md` against that concept; check 3c holds the two keyword lists identical |
| `CONTRIBUTING.md` | the contributing playbook | diff the layout table and the pre-PR checklist; the release-process and signing detail live in `docs/releasing.md`/`docs/signing-commits.md` instead, and a word-budget check (`validate-repository.sh` check 10) holds this file to 1000 words |
| `docs/releasing.md`, `docs/signing-commits.md` | the release-process detail (`CONTRIBUTING.md` used to carry it) that `playbooks/releasing.md` and `policies/versioning.md`'s bump rule now derive from; `docs/signing-commits.md` backs the one-sentence summary in `playbooks/contributing.md`, no concept of its own | diff `playbooks/releasing.md` and `policies/versioning.md`'s Conventional-Commits table against `docs/releasing.md`'s |
| `docs/three-lines.md` | the roles placed in the three lines of defence, what an auditor can check, the critics, quoted, and what a bundle answers and leaves open, and what remains to do and who does it | diff `explanation/three-lines-of-defence.md`; confirm every external link on the page still resolves and still says what is quoted, and that the verdict table's links still meet their headings |
| the WikiSkill paper (Tang et al., 2026) and the SkillWiki paper (Huang et al., 2026) | `explanation/wikiskill.md` and `explanation/skillwiki.md`, the record of what KTL took from each paper, citing the paper, `CHANGELOG.md` and the skill files where each change lives. `docs/how-it-works.md` holds what KTL took from the two papers, and `docs/wikiskill.md` and `docs/skillwiki.md` are gone | re-check each change a concept lists against `CHANGELOG.md` and the skill files it cites |
| `docs/skills-repositories.md` | whether KTL helps a repository whose content is Agent Skills, with two runs and what remains to do | diff `explanation/skills-repositories.md`; re-check the run on `anthropics/skills` |
| `docs/context-layer.md`, `docs/context-layer-technology.md`, `docs/federation.md` | what a context layer is, one bundle as one repository's layer, and why KTL federates bundles through domain catalogues. `docs/federation.md`, *A federation of domain catalogues*, holds the whole federation design, from catalogues as manifests to the decisions an adopter makes, and the technology page, *What the workspace integrates with*, names the products a workspace can use. `explanation/context-layer.md` summarises the three pages, the glossary term defines the layer, and `playbooks/domain-bundle.md` cites the federation page | diff the concept; re-check a vendor's page only where the concept states what it says |
| `website/`, `.github/workflows/knowledge-website.yaml` | the Hugo site built from the README, `docs/`, the bundle, `CHANGELOG.md` and whatever else it finds, and the workflow that publishes it to GitHub Pages, which `playbooks/website.md` describes. Both are copies of ktl-website's templates. Check 11w holds the workflow and every file of the site byte-identical to its template, except the three files that belong to each host once written, `site.toml`, `README.md` and `assets/css/custom.css`, and holds `README.md` to its template with this repository's values filled in | diff `website/README.md` and the workflow's triggers and jobs against the concept; the site's code, its layouts, content adapters, assets, static files and scripts, is consciously excluded as concepts, and so is the build's configuration, `hugo.toml`, `pyproject.toml` and its lock, and `.gitignore`; `playbooks/website.md` describes `site.toml`, the site's own values |
| `SECURITY.md` | the slim security policy (reporting, supported versions, a surface table) | diff the surface table and the reporting/supported-versions text |
| `docs/threat-model.md` | the shared threat model, the reasoning behind each `SECURITY.md` - repository hardening, the `human:` attribution gate, prompt-injection guards | diff `policies/threat-model.md`; its section headings are deep-linked by the sibling repositories, the two plugins' `SECURITY.md` and ai-linkmo among them, and check 9 records each anchor, so a heading rename here is a breaking change there |
| `AI_COVENANT.md`, `CODE_OF_CONDUCT.md` | governance policies | diff each; both are adapted from upstream documents that may themselves change |
| `.github/workflows/validate.yml`, `publish.yml` | the validation and releasing playbooks | diff job names, triggers, and the pinned action SHAs |
| `.github/workflows/semantic-release.yml`, `.github/scripts/changelog-release.mjs`, `.releaserc.json`, `.release/package.json`, `package-lock.json` | the version-and-changelog automation `playbooks/releasing.md` and `policies/versioning.md` describe, and the release tools `semantic-release.yml` installs with `npm ci`, every package pinned, as `docs/repository-layout.md` says | diff the `release` job's steps, the script's `verifyRelease`/`generateNotes` behaviour, and `.releaserc.json`'s `releaseRules` (which commit types map to which bump) and the preset it names, since the default Angular preset reads no `!` after the type, against the concept's Overview; the `release` job runs behind the `release` Environment, as `publish.yml` does, while the `plan` job runs on every pull request with no environment |
| `pyproject.toml`, `src/ktl/`, `alias/`, `.github/workflows/pypi.yml`, `.pypi/` | the `ktl` package on PyPI: `pyproject.toml` builds it from the skills and `.claude-plugin/` verbatim and the command in `src/ktl/`; `alias/` is the `knowledge-trust-ladder` package, which holds no code and installs `ktl` at the same version; `pypi.yml` builds both from a release tag and uploads them; `.pypi/` holds the build backend by hash, as `docs/repository-layout.md` says. `playbooks/ktl-command.md` and `playbooks/releasing.md` carry them | diff the verbs in `src/ktl/README.md` against `playbooks/ktl-command.md`, and `pypi.yml`'s steps and its `PYPI_RELEASE_ENABLED` switch against `playbooks/releasing.md` |
| `.github/repository-settings.json`, `skills/*/references/repository-settings.json`, `.github/workflows/scorecard.yml`, `codeql.yml` | what the workflows need from GitHub, which `ktl gh` reads from each catalogue, and this repository's own hardening: the OpenSSF Scorecard, which publishes the score the README's badge shows, and CodeQL on the Python, the JavaScript and the workflows. `playbooks/ktl-command.md` carries the catalogues, and `policies/threat-model.md` the two workflows | diff each catalogue's kinds and levels against `playbooks/ktl-command.md`; re-check that `policies/threat-model.md` still names each workflow's triggers and permissions |
| `.github/workflows/knowledge-registrar.yaml`, `knowledge-librarian.yaml`, `knowledge-release.yaml`, `.lokf/scripts/knowledge-librarian.sh`, `knowledge-conventions.sh`, `knowledge-conventions.py`, `knowledge-preflight.sh`, `knowledge-provenance.sh`, `knowledge-feedback.sh`, `knowledge-apply.sh`, `knowledge-apply.py`, `knowledge-report.sh`, `.lokf/scripts/knowledge-runs.py`, `.lokf/schema/run-record.yaml`, `.lokf/m365/knowledge-m365.sh`, `ktl-docent-m365.md`, `.lokf/.gitattributes`, `.lokf/.gitignore` | this repository's dogfooded copies of the workflow templates, scripts and attributes the sidecar skill ships | diff each against its counterpart under `skills/ktl-sidecar/templates/`; all eighteen are kept byte-identical (check 11 and the preflight report any drift). The librarian workflow's install step is skipped here by an `if` on the repository name, since this repository publishes the skills it uses and the wrapper finds them under bare `skills/`. Any difference is a template bump not yet copied across |
| `.lokf/curators/*.asc`, `*.pub` | the curator public keys `knowledge-provenance.sh` verifies `human:` confirmations against (the first is `noelmcloughlin.asc`) | consciously excluded as concepts: key material, not knowledge; re-check that `playbooks/ktl-curator-skill.md` and `policies/threat-model.md` still describe the directory as the gate reads it |
| `.github/ISSUE_TEMPLATE/bug_report.md` and `feature_request.md`, `.github/pull_request_template.md`, `.github/dependabot.yml`, `.vendor/package.json` | contributor intake forms and pin maintenance, with the website's libraries listed for Dependabot to watch | consciously excluded as concepts: they are intake forms and maintenance configuration, not knowledge about the repository; re-check only that each template still names all six skills and that its `AI_COVENANT.md` link is absolute |
| `scripts/*.sh` | what the validation playbook claims CI enforces, and `smoke-test-website.sh`, which `validate.yml`'s `smoke-test-website` job runs | re-read the assertions; a new check is a gap in the playbook |
| `tests/*.py`, `tests/requirements.in`, `tests/requirements.txt`, `pytest.ini` | the behavioural tests of the sidecar scripts and the prose checker; `validate.yml` runs them in its `test-scripts` job and `publish.yml` runs them in its read-only `verify` job before a release; both install the test packages by hash from `tests/requirements.txt`, compiled from `tests/requirements.in` | consciously excluded as concepts; re-check that `playbooks/repository-validation.md` still names the job that runs them and the contract checks that moved there |
| `tests/conformance/reader/`, `tests/test_conformance.py` | a bundle with one concept per trust label, and `expected.json`, what a program must report of it; the test holds `knowledge-report.sh` to those values, as `docs/repository-layout.md` says | consciously excluded as concepts: the bundle is a fixture with fictional services, not knowledge about this repository; re-check that `references/ktl-specification.md` and `playbooks/repository-validation.md` still name the folder and the test |
| `evals/`, `tests/docent-holdout.yaml`, `tests/docent-holdout-schema.yaml`, `tests/test_docent_holdout.py`, `justfile`, `.github/workflows/docent-eval.yml`, `.github/docent-eval/` | the docent holdout: the eight captured docent questions and the concept each answer should rest on,[^changelog-docent-holdout] as data, with its LinkML shape; the same questions as `claude plugin eval` cases; the test that checks that each expected concept still exists and that `evals/` asks the same questions; the root `justfile`'s `docent-eval` and `docent-holdout` recipes; the workflow that runs the suite weekly and by hand under a cost cap, never on a pull request; and the `package.json` and `package-lock.json` under `.github/docent-eval/`, which pin by hash the Claude Code that workflow installs with `npm ci`[^repository-layout.md] | consciously excluded as concepts: the questions and the concept each expects are kept outside `.lokf/`, so the docent never reads a question beside its answer,[^threat-model-docent-holdout] and no concept names a question or the concept it expects; `policies/threat-model.md` and `policies/security.md` carry the workflow's guards; re-check that `evals/scaffold-bundle.sh` still copies the bundle alone |
| `CHANGELOG.md` | what changed between releases | read the `[Unreleased]` section for behaviour changes not yet reflected in concepts |
| external URLs cited across the repo | the seven Reference concepts; the commit-analyzer's README and default release rules and the Conventional Commits preset's parser, which `policies/versioning.md` and `playbooks/releasing.md` cite; and the toolkit's `cli.py`, which `references/lokf-toolkit.md` cites | confirm each still resolves and still says what the concept claims |
| `.assets/*.svg`, `.assets/companions/`, `scripts/companion-diagrams.mjs` | the social-preview card, which `docs/architecture.md` shows, the project's logo mark, and the diagrams `docs/` pages embed. `.assets/companions/` holds the Archify flow diagrams that some figures link beside them, each a light and a dark SVG drawn from its `.archify.json`, and `scripts/companion-diagrams.mjs` draws them again when a maintainer runs it by hand, as `docs/repository-layout.md` says | consciously excluded as concepts: the card and the mark carry no knowledge, and each diagram, a companion too, draws what the page that embeds or links it says; re-check only that each diagram still matches that page |
| `.markdownlint-cli2.jsonc`, `lychee.toml` | the Markdown lint and link-check configuration that `validate.yml`'s `validate-markdown` job reads | consciously excluded as concepts; re-check that `playbooks/repository-validation.md` still names the job that runs them |
| `LICENSE`, `llms.txt`, `.gitignore`, `docs/examples/first-bundle.md`, `docent.md`, `curator.md`, `docent-after-curation.md` and `prose.md` | licensing boilerplate, the agent-facing pointer file, the repository's ignore rules, and captured skill transcripts (a first run of the four roles on a small repository, the docent's answers, a ktl-curator review session on this bundle and the docent's answers after it, and ktl-prose's runs for younger readers) | consciously excluded as concepts: `LICENSE` is the licence's standard text, `llms.txt` restates the README's note for agents, `.gitignore` is configuration, and the examples are captured output, not facts about the repository; re-check that `llms.txt` still matches what the "Agents:" callout in `README.md` tells agents, and that `docs/examples/docent.md`'s trust-label claims still match `glossary/trust-label.md` |
| `docs/cast/*.md`, `docs/uses.md`, `docs/young-readers.md`, `docs/first-bundle.md` | the role pages the architecture page links to, carried by the glossary terms for each role (`glossary/librarian.md`, `glossary/curator.md`, `glossary/docent.md`, `glossary/desk.md`) and `explanation/why-four-roles.md`; what KTL is for and is not, carried by `explanation/intended-uses.md`; the retelling use for younger readers, carried by `explanation/young-readers.md`; and a first run's walkthrough, carried by `tutorials/first-bundle.md` | diff each role page against its glossary term and `explanation/why-four-roles.md`; diff `docs/uses.md` against `explanation/intended-uses.md`; diff `docs/young-readers.md` against `explanation/young-readers.md`; diff `docs/first-bundle.md` against `tutorials/first-bundle.md` |

# Notes for the next run

- **This map keeps no account of a run.** Each row names a source, what it yields and how to re-check it, as ktl-librarian's `references/bootstrap.md` defines the map. What a run did goes in its `log` lines and its hand-off.
- **No `Service`, `Dataset`, `Table`, `Metric` or `AttestedComputation` concept exists**, and that is correct. This repository holds documentation, agent skills and CI, and publishes a static website: it runs no API, stores no data and defines no measured quantity. `playbooks/website.md` covers the website.
- **No `Person` or `Organization` concept.** The maintainer is recorded once, as the bundle's `publisher` in `index.md`, and no concept links to a person.
- **`base_iri` is `https://w3id.org/ktl/knowledge/`**, a persistent namespace the project controls. Every concept's `@id` is made under it, and the w3id rule redirects each one to the concept's page on the site, its JSON-LD or its Markdown file. KTL Federation names this bundle by it, so the namespace stays constant across releases, as `docs/federation.md` asks of a member.

[^changelog-docent-holdout]: CHANGELOG.md, 0.58.0, Added
[^repository-layout.md]: docs/repository-layout.md, the lines for `.github/workflows/docent-eval.yml`, `.github/docent-eval/`, `tests/`, `evals/` and `justfile`
[^threat-model-docent-holdout]: docs/threat-model.md, The docent eval

[^changelog-daily-sync]: CHANGELOG.md, 0.70.3, Changed

## Open questions

- 2026-12-25, human:noelmcloughlin: sent back on one point. Check 11w in `scripts/validate-repository.sh` says three files belong to each host once written: `site.toml`, `README.md` and `assets/css/custom.css`. The `skills/ktl-website/templates/` row says every file but the template's `README.md` and `site.toml` is copied to `website/` byte for byte, which leaves out `custom.css`, and the `website/` row says check 11w holds both copies byte-identical, which leaves out all three.
