---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/portability
title: "Portability: what works on each platform"
description: "What the skills keep, lose and use instead on each platform, as the sidecar's `references/portability.md` lists them: Linux, macOS, Windows, other forges, git with no forge, no git, an Obsidian vault, a package mirror or proxy, and Microsoft 365 Copilot; how the preflight says which case a machine is; and what testing a host inherits with its copies, and what stays its own to test."
genre: explanation
resource: skills/ktl-sidecar/references/portability.md
sources:
  - resource: skills/ktl-sidecar/references/portability.md
    id: portability-macos-row
    excerpt: "| macOS | everything, on the stock bash 3.2 | `sha256sum` | `shasum -a 256` |"
  - resource: skills/ktl-sidecar/references/portability.md
    id: portability-python-older-than-3-11
    excerpt: Where python3 is older, as RHEL 9's and Ubuntu 22.04's are, the preflight warns.
  - resource: skills/ktl-sidecar/references/portability.md
    id: portability-sync-conflict-copy
    excerpt: The copy validates and silently merges into the original in the graph; conventions rule 7 reports the duplicate `id` and rule 8 the name.
  - resource: skills/ktl-sidecar/SKILL.md
  - resource: skills/ktl-sidecar/references/prerequisites.md
  - resource: skills/ktl-curator/references/domain-vocabularies.md
  - resource: tests/conftest.py
  - resource: skills/ktl-sidecar/references/portability.md
    id: portability-tested-before-release
    excerpt: A host whose copies are as the sidecar laid them down inherits that testing and need not test the templates again.
  - resource: skills/ktl-sidecar/references/portability.md
    id: portability-test-cannot-prove
    excerpt: A test cannot prove that an agent follows a `SKILL.md`.
about:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/host
  - https://w3id.org/ktl/knowledge/explanation/hosts-and-doorways
  - https://w3id.org/ktl/knowledge/playbooks/docent-in-m365-copilot
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:ecd579c6d24aabaf170b32ca02245b9885fb69b95ce8849dbf61ad3352563bcf"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# One matrix

The sidecar's `references/portability.md` is a matrix of platforms: what works on each, what is lost, and what takes its place. A platform here is the setting the skills run in at a [host](../glossary/host.md): the operating system and its shell, the forge, a synced folder, or an assistant. The matrix covers:

- Linux, git and GitHub, where everything works;
- macOS on its stock bash 3.2, with `shasum -a 256` where `sha256sum` is named;[^portability-macos-row]
- Windows from Git for Windows' bash, with a junction in place of the `ln -s` doorway, or from PowerShell through a one-line launch of that bash;
- GitLab, Codeberg, Forgejo and Gitea, where the GitHub Actions workflows are lost, ktl-website's deploy included, and the page names the three calls that talk to GitHub, which a port rewrites;
- git with no forge, where review happens by the host's own means and the forge-free gate checks confirmations and refutations;
- no git at all, where the platform's version history is the record of who changed what;
- an Obsidian vault as the host, where `knowledge_bundle` is opened as a vault of its own;
- a machine behind a package mirror or a proxy, or with a python3 older than 3.11, such as RHEL 9's or Ubuntu 22.04's[^portability-python-older-than-3-11]: the sidecar's scripts run from `.lokf/.venv` after `uv sync`, the committed lock is made against the index the gate's runner reads, and uv is told to trust the proxy's certificate;
- a Microsoft 365 Copilot declarative agent, which holds the docent, from a snapshot of the bundle packed inside the skill, and the auditor once it exists (see [The docent in Microsoft 365 Copilot](../playbooks/docent-in-m365-copilot.md)).

A SharePoint or OneDrive workspace with no git, whose curators sign in to Microsoft 365, would need an identity of its own. The curator's domain-vocabulary guidance records it as a shape held in reserve.

# Which case a machine is

The preflight the sidecar installs, `.lokf/scripts/knowledge-preflight.sh`, reports which case a machine is. Every skill but ktl-docent runs it first, so a missing tool is named before a step is offered. `.lokf/.gitattributes` keeps a tracked bundle on LF line endings. The conventions script reads a file with CRLF line endings or a byte-order mark as it reads one with LF, and reports a sync client's conflict copy as a duplicate `id`.[^portability-sync-conflict-copy]

# What a host inherits, and what stays its own

The skills repository tests every script and workflow under `templates/` before a release, on throwaway bundles and repositories, at the toolkit version the templates lock. Its contract script holds its own copies byte-identical to the templates, and holds the two hand-kept lists to the LOKF schema: the classes a concept may name, and the relation fields the report counts. A host whose copies are as the sidecar laid them down inherits that testing, and need not test the templates again.[^portability-tested-before-release] Three things stay the host's own: a copy it edited, which the preflight reports as drift; a port of the gate to another forge, with its own tests; and another operating system, since the tests run on Linux while the scripts are written for bash 3.2 and POSIX tools, so run the preflight and the conventions check once there and report a difference as an issue on the skills repository. A test cannot prove that an agent follows a `SKILL.md`: the trust labels, the gate and the curator's verdicts guard against that.[^portability-test-cannot-prove]

[Why the bundle is in a hidden folder](hosts-and-doorways.md) says where the bundle sits on each kind of host, and why.

[^portability-macos-row]: skills/ktl-sidecar/references/portability.md, the table row for macOS
[^portability-python-older-than-3-11]: skills/ktl-sidecar/references/portability.md, the paragraph on Python 3.11 under the package mirror and proxy case
[^portability-sync-conflict-copy]: skills/ktl-sidecar/references/portability.md, the bullet on a sync client's conflict copy
[^portability-tested-before-release]: skills/ktl-sidecar/references/portability.md, the paragraph on what is tested before a release and what stays with the host
[^portability-test-cannot-prove]: skills/ktl-sidecar/references/portability.md, the sentence that a test cannot prove an agent follows a SKILL.md
