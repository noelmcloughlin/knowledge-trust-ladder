---
type: Policy
id: https://w3id.org/ktl/knowledge/policies/threat-model-repository-hardening
title: "Threat model: repository hardening, schema builds and releases"
description: "The part of the shared threat model on how the repositories are built and released: pinned actions, empty default permissions, harden-runner, the librarian's six jobs and its pen, each secret in an Environment, signed build provenance on release files, what a domain host's federation build refuses, the skills release and PyPI jobs, Scorecard and CodeQL, and a schema repository's own build, release and upstream-watch workflows."
genre: reference
resource: docs/threat-model.md
sources:
  - resource: docs/threat-model.md
    id: docs-threat-model.md
    excerpt: "Its only write is to open, comment on or close its own issue, with `issues: write`."
  - resource: docs/threat-model.md
    id: threat-model-agent-cli
    excerpt: The repository variable `AGENT_CLI` names the agent's command. The wrapper splits it into words and runs them with no shell, so a metacharacter in it is passed as an argument and never run.
  - resource: docs/threat-model.md
    id: threat-model-federation-jobs
    excerpt: "Only `attach` and `deploy` can write: `attach` to the release, and `deploy` to the Pages site, one deploy at a time. `attach` checks the workspace zip against the checksum `build` wrote, which catches a fault in the transfer: `build` decides what `attach` signs."
  - resource: docs/threat-model.md
    id: threat-model-proxy
    excerpt: Neither checks a name that resolves only at the proxy. The ingest's git uses the proxy the ingest chose, or none, whatever git's own configuration says.
  - resource: docs/threat-model.md
    id: threat-model-codeql
    excerpt: In `knowledge-trust-ladder` and each repository with a bundle but the five forks, `codeql.yml` reads the Python, the JavaScript and the workflows on each pull request, each push to the default branch and weekly, and each finding becomes a code scanning alert. The forks keep their upstream's scans.
  - resource: docs/threat-model.md
    id: threat-model-skill-pin
    excerpt: "**The skill a scheduled run installs is pinned by hash.** A person merges every change to that pin and its lock, so the instructions an agent follows unattended are the ones a person accepted."
  - resource: docs/threat-model.md
    id: threat-model-release-from-main
    excerpt: "`semantic-release.yml` previews each pull request with `--dry-run`. Its `release` job runs only on a push to `main`, in the `release` Environment."
  - resource: docs/threat-model.md
    id: threat-model-schema-pypi
    excerpt: Schema repositories do not publish to PyPI. Two carry `pypi-publish.yaml`, which would publish by trusted publishing with no stored token. It stays off until the repository variable `PYPI_RELEASE_ENABLED` is `true`, and both set it to `false`.
  - resource: skills/ktl-sidecar/references/automation.md
  - resource: skills/ktl-librarian/references/patch.md
  - resource: docs/releasing.md
  - resource: .github/workflows/pypi.yml
  - resource: scripts/validate-repository.sh
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-conventions.sh
  - resource: .github/workflows/codeql.yml
  - resource: .github/workflows/scorecard.yml
  - resource: skills/ktl-sidecar/templates/github/knowledge-librarian.yaml
  - resource: SECURITY.md
isPartOf:
  - https://w3id.org/ktl/knowledge/policies/threat-model
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:f691a57a1a57555d2fd84633c80e2a2011f5649c12f81b9c434ce558799fac3c"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T21:01:37Z"
---

# Overview

This part of the [threat model](threat-model.md) covers how the repositories are built and released: the hardening measures, the librarian's pen, and a schema repository's builds and releases.

**Repository hardening**:

- Actions are pinned to commit SHAs everywhere, including the seven workflow templates under `skills/ktl-sidecar/templates/github/` and `skills/ktl-website/templates/github/`. Dependabot bumps the workflow pins, and the templates are bumped by hand, since Dependabot scans only `.github/workflows/`.
- `permissions: {}` is at the top of every workflow.
- The agent step runs the reviewed wrapper in the repository. The workflow triggers only on `schedule` and `workflow_dispatch`, and `KNOWLEDGE_LIBRARIAN_ENABLED` turns it on. The repository variable `AGENT_CLI` names the agent's command. The wrapper splits it into words and runs them with no shell, so a metacharacter in it is passed as an argument and never run.[^threat-model-agent-cli] The variable still chooses the program that runs in `refresh`, so it is treated as code: only someone who administers the repository can change it. A domain host's members script takes the job token as `KNOWLEDGE_FEDERATE_TOKEN`, removes it from its own environment, and hands it to `gh` alone, to verify attestations.
- harden-runner runs in audit mode as the first step of every job.
- Release files carry a signed build provenance. `knowledge-release.yaml` writes a `.sha256` file beside each file it attaches, and an attestation of the file's build provenance, signed by the release workflow. The Obsidian plugins' `release.yml` attests `main.js` and `styles.css` and opens a draft release that a person publishes. Anyone can check a file with `gh attestation verify`. The release carries the attestation too, as `provenance-<tag>-<name>.intoto.jsonl`, so `gh attestation verify --bundle` with that file checks a file without GitHub's attestation API.
- The librarian is split into six jobs, so the write token and the agent never meet. The `earlier` job's token can read pull requests and nothing else. The read-only `refresh` job runs the agent and hands on the patch file the agent wrote, and nothing it made from it. The `apply` job, under `contents: read` on a runner the agent never shared, writes that file with the default branch's pen and toolkit, validates the result and hands it on as a patch. Only the agent-free `publish` and `keep` jobs can write. The read-only `record` job writes the run record from the words, numbers and digests the other jobs report, and `keep` commits it to the branch `knowledge-run-records` without checking anything out. A ruleset named "run records", which `ktl gh apply` creates, refuses that branch's deletion and a force push, while letting `keep` add a commit. The records do not go through a pull request, so a clone's default branch holds only those an earlier pull request merged. The work list reads the records on that branch and on the default branch. So someone who can push to the first, or merge a record into the second, can add a source to the list or hide one from it. Trust labels do not read the records. The agent's one credential is the `AGENT_API_KEY` secret or, with `AGENT_USE_JOB_TOKEN`, the job's own token, holding `contents: read` and `copilot-requests: write`. It is exported into the agent's environment only, under a credential-shaped name the wrapper checks.
- Every secret but one lives in an Environment limited to the refs its jobs run on. The librarian's agent key, the sync token and the ingest credentials each belong in the Environment of the one workflow that reads them, `knowledge-librarian`, `knowledge-sync` or `knowledge-ingest`, since a repository secret can be read by a workflow on any branch, and a workflow file runs on a push to the branch that carries it, with a `permissions:` key that can raise its own token. The templates still read a same-named repository secret too, so a host works while it moves them. Every host should move them. A private repository on GitHub Free has no Environments, and its secrets stay readable from any branch there. One read-only token stays a repository secret by design: a domain host's copy of `KNOWLEDGE_FEDERATE_TOKEN` for the federation's `check` job.
- A host's sync runs no code from the release, and the branch it pushes carries no workflow the release wrote. `knowledge-sync.yaml`'s `sync` job reads the release as data, under `contents: read` and with no git credential on disk. Its one secret is a private index's credential, where the host has one. A second read-only job, `lock`, checks the patch with the default branch's copy of the script, has uv resolve its lock again from the index, and refuses a patch whose lock differs. Its `publish` job, which holds the token that can write, does not run uv or reach an index. It applies only the copies, the pin's two files, the changelog and the README's link to LOKF's schema, and holds the release's workflow changes for a person.
- The release workflow is split the same way. A `pack` job installs the toolkit and validates under `contents: read`. An `attach` job runs no third-party packages, holds `contents: write`, and checks each file, the bundle's zip, the domain vocabulary, the evidence table and any Copilot skill's zip, against the checksum `pack` made before it attests and uploads it. The release step moves the template's skill pin, and the sidecar's `knowledge-sync.yaml` moves a host's, through a pull request.
- No agent's job saves a cache that a trusted job restores. setup-uv saves its cache under a key that names no job, and uv trusts the wheels it unpacked there without hashing them again. So the jobs that run an agent, the librarian's `refresh` and `docent-eval.yml`, take no uv cache and no npm cache. The jobs whose result is trusted take no uv cache either: the librarian's `apply`, the release's `pack`, the registrar's gate and `knowledge-trust-ladder`'s `publish.yml`.
- A domain host's federation build reads the members' releases and never runs them. It fetches only the files the member concepts name, over http or https from a public address. A local path needs `--allow-local`, and a private address needs a person's `private_addresses: allow` on the Catalogue concept, or pull requests fail. Each connection to a member checks the address it opens, so a name that answers a public address to the check and a private one to the connection (DNS rebinding) reaches nothing. Through a proxy, the proxy resolves each name that the federation build and the ingest fetch, so only the check before the request applies, and the proxy must refuse a private address itself. Neither checks a name that resolves only at the proxy, and the ingest's git uses the proxy the ingest chose, or none, whatever git's own configuration says.[^threat-model-proxy] Every address that is not public counts as private, the shared address space 100.64.0.0/10 among them. It checks each file against the checksum a person confirmed. For a GitHub release it checks the attestation too, signed by the member's own release workflow, and it stops without `gh`. It refuses a zip holding a symbolic link, a path outside its root, a hidden file such as a `.git` folder, any file but Markdown and images, or more than a size limit unpacked. That leaves out every file a browser runs when the workspace's site serves it, an SVG image among them, and a `pyproject.toml`, which names a schema the toolkit would load. It also refuses a distribution name that is not one plain file name, or that does not end `.zip` for a zip and `.jsonld` for a served file. LinkML resolves the imports of a member's schema itself, with none of these checks, so the script reads the schema first and refuses one that imports anything but `lokf` and `linkml:` names, or that declares the `linkml` prefix as another namespace. It runs the host's report on each member with git pointed at no repository. A member of a member is confirmed by that member catalogue, not by the host's person, so it brings content, not code. In `knowledge-federation.yaml`, the `check` and `build` jobs hold only a read token, which reaches `gh` alone. Only `attach` and `deploy` can write: `attach` to the release, and `deploy` to the Pages site, one deploy at a time. `attach` checks the workspace zip against the checksum `build` wrote, which catches a fault in the transfer: `build` decides what `attach` signs.[^threat-model-federation-jobs]
- Every workflow write to `main` waits for the `release` Environment. Required reviewers on it wait until releases have downstream users, so until then a qualifying merge releases with no person's step. `ktl gh check --strict` reports a `release` Environment that has none. Release tooling is installed with `--ignore-scripts`: `knowledge-trust-ladder` installs it with `npm ci` from `.release/package-lock.json`, which holds each package's hash.
- The skills release runs its checks in a job that cannot write. In `knowledge-trust-ladder`, `publish.yml`'s `verify` job runs the contract and the test suite, with the packages the tests install, under `contents: read`. The `publish` job needs it and holds the write token, and runs neither. `gh skill publish` tags the head of `main`, so `publish` stops unless `main` is still the commit `verify` checked, and then checks that the tag names that commit. Under CI the contract fails when a tool one of its checks needs is missing, so a release skips none. `tests/requirements.txt` is compiled from `tests/requirements.in` with every hash, and that job and `validate.yml` install it with `uv pip install --require-hashes`, since `uv run --with-requirements` checks none.
- The skills reach PyPI from a job that cannot build, built by one that cannot upload. `pypi.yml`'s `build` job makes the `ktl` package and its alias under `contents: read`. Its `upload` job holds only the OIDC token and uploads by trusted publishing, and its `attach` job adds each file's checksum and the files' signed provenance to the release. The `ktl skills` command only copies and compares the skills. `ktl gh` calls the GitHub CLI with the user's own login, prints each change before it makes it, and hands each secret to `gh` on standard input.
- `main` blocks deletion, force-pushes and non-linear history, and nothing more, since a stricter ruleset would also reject the release job's commit.
- Secret scanning and push protection are on. They are GitHub settings nothing in CI can assert, so keeping them on is a maintainer responsibility.
- The OpenSSF Scorecard checks these measures each week. In `knowledge-trust-ladder`, `scorecard.yml` runs it on each push to `main`, weekly and by hand, and publishes the result, which the README's badge shows.
- No tracked file holds a character a reader cannot see, which `knowledge-trust-ladder`'s contract checks.
- CodeQL scans the code. In `knowledge-trust-ladder` and each repository with a bundle but the five forks, `codeql.yml` reads the Python, the JavaScript and the workflows on each pull request, each push to the default branch and weekly, and each finding becomes a code scanning alert. The forks keep their upstream's scans.[^threat-model-codeql]
- The skill a scheduled run installs is pinned by hash. A host's `.lokf/pyproject.toml` pins the `ktl` package at one release, and `.lokf/uv.lock` holds its files' hashes, which the librarian's `uv sync --locked` checks. A person merges every change to the two, so the instructions an agent follows unattended are the ones a person accepted.[^threat-model-skill-pin]
- Every workflow that installs the lokf toolkit does so with `uv sync --locked`. So each file is checked against the hash `.lokf/uv.lock` records, and a lock that is missing or out of date fails the job.
- The Python halves of the conventions script and the pen name one PyYAML release.
- Where there is no Python, ktl-librarian and ktl-sidecar read LOKF's schema from GitHub by commit, never by tag, so the file cannot change under them. The contract in `knowledge-trust-ladder` fails a tag or a branch in that URL, and two pages that pin different commits.

**The librarian's pen**: the librarian writes the bundle only through `knowledge-apply.sh`. ktl-librarian describes each change as an operation in `.lokf/patch.yaml`, and the script stamps `generated`. It refuses an operation that would name a person as its actor. It refuses to rewrite text a person wrote, or to delete a concept a person confirmed, refuted or left a note on. It writes nothing unless every operation passes. The pen also compares each concept it is about to write with the file it read. It refuses the patch when a person's event or note would differ, however the operations spelt it.

In a scheduled run the agent's one output is the patch file, and the `apply` job writes it with the default branch's pen, so the agent never writes the bundle itself. `publish` checks the patched tree for the same refusals with `knowledge-provenance.sh --unattended`. `docs/threat-model.md` lists the pen under repository hardening.

**Schema builds and releases.** A schema repository in the lmodel organisation runs these workflows beside the knowledge-bundle ones, and no LLM, AI agent or AI tool runs in any of them. The build and test workflow, `main.yaml`, only reads: it runs with `contents: read` and `persist-credentials: false`, installs the project with `uv sync --locked`, lints the schema, checks that the generated files match it, and runs the tests. `semantic-release.yml` previews each pull request with `--dry-run`, and its `release` job runs only on a push to `main`, in the `release` Environment.[^threat-model-release-from-main]

A schema repository's release is a GitHub Release, not a package. `knowledge-release.yaml` attaches the domain vocabulary as `schema-<tag>-<name>.yaml`, the knowledge bundle as a zip, its evidence table as `evidence-<tag>-<name>.tsv` and any Microsoft 365 Copilot skill as a zip, each with its `.sha256` file and a signed build provenance. No schema repository publishes to PyPI: two carry `pypi-publish.yaml`, which stays off until the repository variable `PYPI_RELEASE_ENABLED` is `true`, and both set it to `false`.[^threat-model-schema-pypi] Where a repository attaches a LOKF copy of its schema (`lokf-copy-release.yaml`), a read-only `build` job checks the copy, and only a separate `attach` job can write. `upstream-watch.yaml` runs weekly and by hand, never on a pull request, and its only write is to open, comment on or close its own issue.[^docs-threat-model.md]

[^docs-threat-model.md]: docs/threat-model.md, *Schema builds and releases*, the bullet on the upstream watch

[^threat-model-agent-cli]: docs/threat-model.md, *Repository hardening*, the bullet on the agent step
[^threat-model-federation-jobs]: docs/threat-model.md, *Repository hardening*, the last paragraph of the bullet on a domain host's federation build
[^threat-model-proxy]: docs/threat-model.md, *Repository hardening*, the paragraph on each connection to a member
[^threat-model-codeql]: docs/threat-model.md, *Repository hardening*, the bullet on CodeQL
[^threat-model-skill-pin]: docs/threat-model.md, *Repository hardening*, the bullet on the skill a scheduled run installs
[^threat-model-release-from-main]: docs/threat-model.md, *Schema builds and releases*, the bullet on a release cut only from `main`
[^threat-model-schema-pypi]: docs/threat-model.md, *Schema builds and releases*, the bullet on a release as a GitHub Release
