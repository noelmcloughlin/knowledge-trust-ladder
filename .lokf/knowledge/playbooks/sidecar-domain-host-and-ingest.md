---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/sidecar-domain-host-and-ingest
title: Sidecar files for a domain host and for knowledge outside the repository
description: "What ktl-sidecar adds for a domain host and for a host with knowledge outside its repository: the federation build knowledge-federate.py with its members script and knowledge-federation.yaml (KNOWLEDGE_FEDERATION_ENABLED, the workspace, attestations, what the build refuses), and the ingest with .lokf/ingest.yaml, knowledge-ingest.sh and knowledge-ingest.yaml (KNOWLEDGE_INGEST_ENABLED, the mirror, the git versions an entry needs)."
genre: how-to
resource: skills/ktl-sidecar/references/automation.md
sources:
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation.md
    excerpt: It does not start work after 25 minutes, inside the job's 30, and leaves what it did not reach to the next run.
  - resource: skills/ktl-sidecar/references/prerequisites.md
    id: ktl-sidecar-prerequisites.md
    excerpt: Every `git` entry needs git 2.31 or later, and one that names a host, not an IP address, 2.37 or later unless the manifest allows private addresses or a proxy resolves the name. With an older git the run refuses it.
  - resource: CHANGELOG.md
    id: changelog-ingest-git
    excerpt: such an entry needs git 2.37 or later ... The ingest refuses a `git` entry when git is older than 2.31
  - resource: skills/ktl-sidecar/templates
  - resource: skills/ktl-sidecar/templates/github/knowledge-federation.yaml
    id: knowledge-federation.yaml
    excerpt: a release of this repository, or a dispatch naming one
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

This part of the [ktl-sidecar skill](ktl-sidecar-skill.md) playbook covers the files of a domain host, whose bundle names other bundles, and those of the ingest, which copies knowledge from outside the repository into it.

**A domain host.** `references/automation.md` describes a domain host as one whose bundle names other bundles. Each `MemberBundle` concept names one released zip and its checksum, and a `MemberCatalogue` concept does the same when that bundle is a domain catalogue in turn. A person confirms that it belongs, and the workspace is the graph built from those releases, one named graph per bundle. Nothing in the host's three files runs a model:

- `knowledge-federate.py build --tag <tag>` resolves the members into a lock, fetches each zip over http or https from a public address, and checks it against the checksum its concept names. A local path needs `--allow-local`, and a private address needs a person's `private_addresses: allow` on the top `Catalogue` concept. For a GitHub release the build verifies the attestation, pinned to the member's `knowledge-release.yaml`, or to its `knowledge-federation.yaml` for a workspace, and without `gh` it stops unless run with `--no-attestation`. It refuses a zip holding a symbolic link, a path outside its root, a hidden file such as a `.git` folder, or any file but Markdown and images. It also refuses a distribution name that is not one plain file name, or that does not end `.zip` for a zip and `.jsonld` for a served file, and a member's schema that imports anything but `lokf` and `linkml:` names. A member that releases no zip names the `concepts.jsonld` its site serves instead, and the build checks that file against its checksum.

  The build downloads each zip, schema or served file to a temporary folder, and removes the folder when the run ends, unless `--cache <folder>` names a folder to keep them in. Only `.lokf/.cache/federation/validators.json`, what each served member's site last served, stays on a domain host, for a conditional request (`references/automation.md`, `templates/gitignore`).

  It registers and exports each bundle with the toolkit, and loads one named graph per bundle. The export relabels blank nodes, so the same releases give the same bytes. It gates every typed relation whose target is in no member's namespace, or names no concept of the member whose namespace holds it, as the domain's `unowned_targets` says, then moves `snapshot/` aside and renames `snapshot.new/` into its place. A member whose `sensitivity` is above what the top `Catalogue` concept clears stops the build. So does a confidential member always, and an internal one when the repository is neither private nor internal. A member whose zip is itself a domain is followed, tier by tier, as deep as the top `Catalogue` concept's `max_depth` allows (3 unless set). A bundle two domains name at one release joins once, and named at two releases it stops the build.

  The build takes each member as a person last confirmed it. A moved member no person has confirmed is built at the newest release the default branch held confirmed, while that confirmation stands, and a member no person confirmed is left out. The lock and the workspace index list both as waiting. A retired member or `Catalogue` concept is left out too, and the top `Catalogue` concept's `unowned_targets`, `max_depth` and `sensitivity` count only as a person confirmed them. `--verify-only` runs every step up to the gate in a temporary folder, and its gate judges the workspace the next release build would make.

- `knowledge-federation.yaml` runs the build on each release of the host and deploys the workspace under `/workspace/` of the host's site, once the `KNOWLEDGE_FEDERATION_ENABLED` repository variable is `true`.[^knowledge-federation.yaml] A domain host leaves `KNOWLEDGE_WEBSITE_ENABLED` unset, since this workflow is its one Pages deployer. It builds the host's site as the website workflow does, from `website/` or `ktl-website/`, and the workspace's address defaults to `baseURL` in that folder's `site.toml`. Where `UV_DEFAULT_INDEX`, `UV_INDEX_URL` or `UV_INDEX` names a package mirror, both of its jobs install the toolkit through the site's `scripts/uv-env.sh`.
- `knowledge-federate.py members` is the domain's librarian, a script the librarian workflow runs as `AGENT_CLI`. On a host that carries `knowledge-federation.yaml`, every scheduled run of the librarian goes ahead on the host's own weekday, since its bundle always reads as quiet and the script must run each week to propose a member that moved. It picks each member's newest release that carries a bundle zip, verifies it, and writes the change as operations for the pen. It verifies attestations with the job's read-only token, under `AGENT_USE_JOB_TOKEN` set to `true` and `AGENT_API_KEY_ENV` set to `KNOWLEDGE_FEDERATE_TOKEN`.

  The patch moves the old tag, zip name and release day in the description and the body as well as in the frontmatter. A release pruned from the list has no day, so the day written right after the old tag moves with the tag alone. When the new release's `index.md`, or a served file's `@base`, names another `base_iri`, the patch sets it and moves the old namespace where the text gives it as code, and the question says so. A namespace the build would refuse leaves the member as it is: one that does not end in `/` or `#`, or that nests with the domain's namespace or another member's. A member a person wrote gets the question alone.

  For a served member the request is conditional, with the validators it kept. The librarian workflow starts from a fresh checkout and keeps no cache of them, so each of its runs reads the served file whole (`references/automation.md`).

- `knowledge-federate.py mcp` is the `lokf-registry` MCP server over the snapshot, `serve` the toolkit's SPARQL endpoint and graph page, and `query` a one-off query. `diff <old> <new>` says what changed between two workspaces.

**Knowledge outside the repository.** `.lokf/ingest.yaml` names each source outside the repository, `knowledge-ingest.sh` fetches it and writes it as Markdown under `.lokf/mirror/<entry id>/`, and `.lokf/ingest.lock.yaml` records what was fetched. `knowledge-ingest.yaml` runs weekly and on demand once `KNOWLEDGE_INGEST_ENABLED` is `true`. Its read-only `ingest` job passes the script only the secrets whose names start `KNOWLEDGE_INGEST_`, from the `knowledge-ingest` Environment, and its `publish` job opens one pull request on the branch `knowledge-ingest`, refreshed until it is merged. A scheduled run also prunes a mirror file whose source is gone or has left the selection, that no concept cites, and that an earlier run recorded so.

The ingest checks the address each connection opens, so a name that answers a public address to the check and a private one to the connection reaches nothing unless the manifest allows private addresses (`CHANGELOG.md`). Every `git` entry needs git 2.31 or later, and one that names a host, not an IP address, needs 2.37 or later unless the manifest allows private addresses or a proxy resolves the name.[^changelog-ingest-git] With an older git the run refuses the entry, and the preflight's `ingest` line warns before a run.[^ktl-sidecar-prerequisites.md] The script starts no work after 25 minutes, inside the job's 30, and leaves what it did not reach to the next run.[^automation.md]

[^changelog-ingest-git]: CHANGELOG.md, 0.57.0, Security
[^automation.md]: skills/ktl-sidecar/references/automation.md, the `ingest` job of `knowledge-ingest.yaml`
[^knowledge-federation.yaml]: skills/ktl-sidecar/templates/github/knowledge-federation.yaml, the `build` line of its header
[^ktl-sidecar-prerequisites.md]: skills/ktl-sidecar/references/prerequisites.md, the `ingest` row
