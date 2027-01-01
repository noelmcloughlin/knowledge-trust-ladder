---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/sidecar-upkeep
title: "Sidecar upkeep: the sync, package mirrors, old Pythons and preflight warnings"
description: How knowledge-sync.yaml and knowledge-sync.sh keep an installed sidecar's copies and its ktl pin at the newest release, with the KNOWLEDGE_SYNC_TOKEN the pull request needs, and what the preflight warns of behind a package mirror such as Nexus or Artifactory, with a python3 older than 3.11, or when a pin, a lock, a copy of LOKF core or a schema line is out of step.
genre: how-to
resource: skills/ktl-sidecar/references/automation.md
sources:
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation.md
    excerpt: a fine-grained personal access token (Settings, Developer settings, Personal access tokens, Fine-grained tokens) for this repository alone, with the repository permissions Contents, Pull requests and Workflows set to read and write, and an expiry you will renew.
  - resource: skills/ktl-sidecar/references/portability.md
  - resource: skills/ktl-sidecar/references/prerequisites.md
    id: ktl-sidecar-prerequisites.md
    excerpt: A `lokf` command given no `--schema` reads the first, and so does a recipe when the line is empty. The release, the website and the librarian read only the second.
  - resource: skills/ktl-sidecar/references/prerequisites.md
    id: prerequisites-toolkit-row
    excerpt: Whether `uv` and the `lokf` toolkit are installed, and whether git holds the lock file the gate installs them from.
  - resource: skills/ktl-sidecar/references/prerequisites.md
    id: prerequisites-core-row
    excerpt: A copy of LOKF core that a domain vocabulary imports, `.lokf/schema/lokf.yaml` or `.lokf/lokf.yaml`, is from another `lokf` release than the one `.lokf/uv.lock` pins.
  - resource: .lokf/scripts/knowledge-preflight.sh
  - resource: skills/ktl-sidecar/templates
  - resource: skills/ktl-sidecar/templates/github/knowledge-sync.yaml
    id: knowledge-sync.yaml
    excerpt: each day at 04:10 UTC, so a release reaches this host within a day
isPartOf:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
references:
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
---

# Overview

This part of the [ktl-sidecar skill](ktl-sidecar-skill.md) playbook covers the sync that keeps a sidecar current, and what the preflight says behind a package mirror or with an old python3.

**Keeping the sidecar current.** `knowledge-sync.yaml` runs each day and on demand.[^knowledge-sync.yaml] The workflow file holds only triggers, permissions, Environments and secrets, and each step's logic is in `knowledge-sync.sh`, under `--workflow <step>`. Its `earlier` job reads the `ktl` pin in `.lokf/pyproject.toml` and asks the host's package index for the newest `ktl` that the host's `requires-python` allows, with `uv pip compile`. When the pin is behind, its read-only `sync` job runs the host's own `knowledge-sync.sh`. The script moves the pin and runs `uv lock`, then installs that `ktl` package at the lock's hash, unbuilt, into a temporary folder and reads its `knowledge-sync.manifest` there. It writes the release's templates over the host's copies and writes the changelog entry. Where the host carries `.lokf/schema/lokf.yaml`, it writes the `lokf.yaml` of the `lokf` release the lock pins over it. It points the link to LOKF's schema in `.lokf/README.md` at the commit tagged with the `lokf` floor. Its report names a copy that differed from its template at the old pin as a local edit the sync overwrote, and a host script or workflow that no line of the manifest lists. It also names a runner or a package index that a replaced workflow set for itself, with the repository variable that keeps each over a sync. `KNOWLEDGE_RUNNER` takes a label or JSON, such as `{"group": "<name>"}` for a runner group, and `KNOWLEDGE_UV_INDEX` names the package index uv reads in every job. Its read-only `lock` job checks the patch with the default branch's copy of the script, which refuses a patch that touches anything but the sidecar's copies, the site's copies, LOKF core, `CHANGELOG.md` and the pin's two files, `.lokf/pyproject.toml` and `.lokf/uv.lock`. In `.lokf/README.md` it takes one list item alone, which links LOKF's schema at a commit and names the `lokf` floor, in place of another. It also refuses a patch that moves the pin to another release than the run's, or that deletes, renames or links a file. It runs `uv lock` from the default branch's lock and refuses a patch whose lock differs. Its `publish` job makes the script's checks again and takes the lock on that job's word, so the job that holds the token does not run uv or reach an index. It keeps every workflow as the default branch has it, and holds the workflow changes the release brought for a person to read and apply. A host with a website gets the site's copies too, in `website/` or in `ktl-website/` where `website/` was another site's, and never the three files the host owns: `site.toml`, `README.md` and `assets/css/custom.css`.

It then pushes the branch `knowledge-sync`, leased to the commit the `earlier` job read, and opens one pull request there, refreshed until it is merged, with the `KNOWLEDGE_SYNC_TOKEN` secret from the `knowledge-sync` Environment. The checks of a pull request opened with the job's own `GITHUB_TOKEN` wait for a person to approve them. So the secret is a fine-grained personal access token for this repository alone, with the repository permissions Contents, Pull requests and Workflows set to read and write, and an expiry its owner renews.[^automation.md] It needs Workflows because a refresh moves the branch across any workflow change merged since. A GitHub App's installation token, made in a step of the host's own before `publish` pushes, serves the same. Without the secret the run attaches its change and opens nothing. A person applies the held workflow changes on the branch after reading them, and no job waits for an approval. The skills repository never starts this workflow: a release reaches each host within a day, or sooner when a person starts the workflow by hand.

A sidecar from before the pin gets one: the sync adds the `ktl` pin and raises the `requires-python` floor and the `lokf` and `rust-just` lines of `.lokf/pyproject.toml` to the release's, under the manifest's `pinned` rule, while it keeps the host's own name, description and index and a line already above the release's; a line written another way than the template writes it is left alone and reported. `knowledge-sync.sh --dry-run` reports what a sync would copy, add and write. `knowledge-sync.sh --versions` prints the release installed, the one the script came with and the newest this host can take from the index uv reads. `latest` in place of a tag syncs to the newest, which is what a request to refresh a sidecar means, and a sync to an older release names the newest. A host with no git, or a gitignored `.lokf/`, is synced in place instead, with the diff written to a file, and `--in-place` does the same beside other work in the tree; `uv.lock` and any binary file are kept as they were beside that diff, and beside a gitignored `.lokf/` the sync writes no changelog entry and adds no workflow.

**Behind a package mirror, or with an old python3.** A company package index, such as Nexus or Artifactory, often serves no upload times. The scripts carry no `exclude-newer` date of their own, and `uv sync` in `.lokf/` still installs the toolkit there, through `uv run` after it (`references/portability.md`). Where a person's own uv settings apply an `exclude-newer` date, the pen, the conventions check and the ingest lift it for each package uv names that the script pins with `==`, and keep the version. Every script needs Python 3.11 or later; where python3 is older, as RHEL 9's and Ubuntu 22.04's are, the preflight warns. When its runner cannot start, the conventions check says so and exits 2, rather than reporting findings against the bundle.

The preflight asks the package index uv reads: PyPI, or the mirror that `UV_DEFAULT_INDEX` or a `uv.toml` names. It prints only that index's host, on the `network` line. Its `lock` line warns when `.lokf/uv.lock` was made against another index, since `uv sync --locked` then fails and `uv sync` rewrites every address in the lock to the mirror's. So the committed lock is made where the gate's runner installs from. A proxy that inspects TLS gets its certificate trusted by uv through `UV_SYSTEM_CERTS=true` (`references/portability.md`, `references/prerequisites.md`).

The sidecar's `pyproject.toml` names `rust-just==1.47.0`, so the workflows run the `just` that `uv.lock` pins, checked by hash. A host that has not added it gets the same version fetched by name, and the preflight's `just-pin` line says to run `uv add rust-just==1.47.0` in `.lokf/`. `references/automation.md` lists the recipe runner as a fourth pin no update tool moves, kept in step with the workflows' `uvx --from rust-just==` fallback.

The preflight warns on its `python` line when python3 is older than 3.11, and on its `root` line when it screened the skill's own folder rather than the repository. Its `revisions` line warns when a `revision` in the bundle names a commit that the history of `HEAD` does not hold, as after a rebase, an amend or a squash. Its `rules` line names the files that say how a commit is made in the repository, and says to make no commit where they and what a session adds to a commit disagree. Its `scripts` line reads `missing` when uv, or `.lokf/.venv`, cannot install the pen's and the conventions script's own packages, which stops ktl-librarian writing and the gate's conventions check running. Its `toolkit` line says whether uv and the `lokf` toolkit are installed, and whether git holds `.lokf/uv.lock`, the lock file the gate installs them from[^prerequisites-toolkit-row]. It also reads `missing` where git tracks `.lokf/.venv`: `uv sync` writes that folder and git ignores it, so a commit brought the tracked one, and the preflight does not start a program of it. Its `core` line warns when a copy of LOKF core that a domain vocabulary imports, `.lokf/schema/lokf.yaml` or `.lokf/lokf.yaml`, is from another `lokf` release than the one `.lokf/uv.lock` pins.[^prerequisites-core-row] Its `schema` line warns when `[tool.lokf] schema` names another file than the justfile's `schema :=` line. A `lokf` command given no `--schema` reads the first, and so does a recipe when the line is empty, while the release, the website and the librarian read only the second.[^ktl-sidecar-prerequisites.md]

The preflight also lists KTL skills installed for one user, under `~/.copilot/skills/`, `~/.claude/skills/` or `~/.agents/skills/`. Those serve that user's live sessions, but the scheduled librarian runs on a fresh runner and needs a copy in the repository (`references/prerequisites.md`).

[^automation.md]: skills/ktl-sidecar/references/automation.md, the sync's *Setting it up*
[^ktl-sidecar-prerequisites.md]: skills/ktl-sidecar/references/prerequisites.md, the `schema` row
[^prerequisites-core-row]: skills/ktl-sidecar/references/prerequisites.md, the `core` row
[^knowledge-sync.yaml]: skills/ktl-sidecar/templates/github/knowledge-sync.yaml, the schedule

[^prerequisites-toolkit-row]: skills/ktl-sidecar/references/prerequisites.md, the `toolkit` row
