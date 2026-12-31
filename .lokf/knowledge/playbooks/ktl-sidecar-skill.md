---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
title: ktl-sidecar skill
description: "Procedure that creates a .lokf/ sidecar from bundled templates, or repairs a missing or broken sidecar file, in seven steps: the tooling, docs, a dummy skeleton and the knowledge_bundle doorway link, then optionally the CI workflows, and a hand-off to ktl-librarian. Three parts hold what the workflows need: the automation with its variables and secrets, the files of a domain host and of the ingest, and the upkeep of an installed sidecar."
genre: how-to
resource: skills/ktl-sidecar/SKILL.md
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:17Z"
status: draft
hasPart:
  - https://w3id.org/ktl/knowledge/playbooks/open-bundle-in-obsidian
  - https://w3id.org/ktl/knowledge/playbooks/docent-in-m365-copilot
  - https://w3id.org/ktl/knowledge/playbooks/sidecar-automation
  - https://w3id.org/ktl/knowledge/playbooks/sidecar-domain-host-and-ingest
  - https://w3id.org/ktl/knowledge/playbooks/sidecar-upkeep
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
definedBy:
  - https://w3id.org/ktl/knowledge/references/agent-skills-specification
references:
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
  - https://w3id.org/ktl/knowledge/explanation/hosts-and-doorways
sources:
  - resource: skills/ktl-sidecar/SKILL.md
  - resource: skills/ktl-sidecar/scripts/fill-placeholders.py
  - resource: skills/ktl-sidecar/references/portability.md
  - resource: skills/ktl-sidecar/references/m365.md
  - resource: skills/ktl-sidecar/references/automation.md
  - resource: skills/ktl-sidecar/references/gate.md
  - resource: skills/ktl-sidecar/references/prerequisites.md
  - resource: skills/ktl-sidecar/references/repository-settings.md
  - resource: .lokf/scripts/knowledge-preflight.sh
  - resource: https://github.com/noelmcloughlin/knowledge-trust-ladder/commit/8fcdd867e45528a21f20f177fb63306afe8d278d
  - resource: skills/ktl-sidecar/templates
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T20:18:06Z"
  - by: human:noelmcloughlin
    at: "2026-11-13T14:52:01Z"
    revision: "38892f8d2d5af8495e2b17d503f1f6dba9fd45ba"
  - by: human:noelmcloughlin
    at: "2026-11-13T15:24:57Z"
    revision: "38892f8d2d5af8495e2b17d503f1f6dba9fd45ba"
  - by: human:noelmcloughlin
    at: "2026-11-19T21:45:54Z"
    revision: "9c26b363f49c00834b20581e068e9221345285df"
stale_after: 2027-11-19
---

# Overview

ktl-sidecar runs **once** per repository, or to repair a missing or broken sidecar file. A repair rewrites only the missing or broken file, and never overwrites concept files. It never authors concepts. It has seven steps, 0 to 6:

- **Step 0.** Run the preflight from the host repository's root and gather the host project's facts. The preflight says what the machine can do, and the layout is the same on every host: `.lokf/knowledge` is the real folder (see [Hosts and doorways](../explanation/hosts-and-doorways.md)).
- **Step 1.** Copy each file from `templates/` then fill the placeholders with `scripts/fill-placeholders.py`, never through sed. The script stops before it writes a file on an empty value, a line break, a slug, a date or an owner type of another form, or a base IRI that is no `http` address ending with `/`. It writes each value into frontmatter and `pyproject.toml` as an escaped, double-quoted string, so a colon or a quote in a description stays text. The files include `.lokf/.gitattributes`, which keeps the bundle on LF.
- **Step 2.** Add three root-level pointers: `llms.txt`, a README aside, and a `knowledge_bundle` symlink onto `.lokf/knowledge` for people, folder pickers and Obsidian (see [Open the knowledge bundle in Obsidian](open-bundle-in-obsidian.md)).
- **Step 3.** Verify no placeholder survives.
- **Step 4.** Validate.
- **Step 5.** Optionally install the CI automation: the workflows, the scripts and the `m365/` folder. The step's lint advice names nine `scripts/*.sh` and six `.github/workflows/*.yaml`. A domain host, whose bundle names other bundles, also gets `.lokf/schema/catalogue.yaml`, `.lokf/scripts/knowledge-federate.py` and `.github/workflows/knowledge-federation.yaml`. Wherever the librarian workflow is, the step also installs `knowledge-sync.yaml`, `.lokf/scripts/knowledge-sync.sh` and a pull request template, which keep the copies and the skills pin at the newest release of the skills repository. A host with knowledge outside its repository also gets `.lokf/ingest.yaml`, `.lokf/scripts/knowledge-ingest.sh` with its Python half, `knowledge-ingest.yaml` and a pull request template.
- **Step 6.** Hand off to ktl-librarian. Install all four skills. ktl-prose, for plain English, and ktl-website, for a site, are optional, and the preflight lists all six.

Step 0 also settles two things. The bundle's base IRI, which every concept's id starts with, is never the code-host repository URL: that path space is not the project's, so the ids could never resolve. And Step 0 decides whether `.lokf/` is committed or gitignored. Committing it is the default every KTL skill assumes. Gitignoring it is equally valid, for a personal bundle or under a policy against committing agent-authored content, and changes four things:

- every file is still created;
- the commit in Step 4 is skipped, and so is Step 5 apart from the scripts and the `m365/` folder its table installs anyway;
- the `knowledge_bundle` symlink from Step 2 goes into the root `.gitignore`;
- the Step 6 hand-off says so.

The conventions script's Python half is among those scripts, since the `.sh` fails without it, and so is the apply script's `knowledge-apply.py`, the librarian's only pen. Three of the scripts and the `m365/` folder are installed even when the rest of Step 5 is skipped, since they need neither git nor GitHub:

- the preflight;
- the feedback recorder;
- the report script `knowledge-report.sh`, which computes each trust label, the health line, the librarian's work list and whether any work waits. It also computes the curator's queue, with how many other concepts rely on each concept, and it counts the tracked files no concept names;
- the Microsoft 365 Copilot skills' builder with its instructions.

The forge-free provenance gate needs git and gpg or ssh-keygen. The skill's frontmatter declares what it needs in the Agent Skills `compatibility` field, as every skill here does.

ktl-docent runs its own copies of the feedback recorder and the report script, never the ones Step 5 installs. The installed feedback recorder serves a person and an earlier ktl-docent, and ktl-curator and ktl-librarian quote the installed report script.

The skill keeps its detail in six reference pages:

- `references/portability.md` is a matrix, host by host: git or none, GitHub, GitLab, Codeberg, Forgejo or Gitea, Linux, macOS, Windows and PowerShell, synced folders, an Obsidian vault and a Microsoft 365 Copilot declarative agent. It also says what the skills repository tests before a release. A host whose copies are as the sidecar installed them need not test the templates again. A copy the host edited, a port to another forge or shell, and another operating system stay the host's.
- `references/m365.md` says what Copilot allows a custom skill, what the Agents Toolkit checks, and which roles can run there. The docent and a future auditor run there as snapshot skills. The sidecar and librarian do not run there. The curator does not run there until it has a write action and an identity other than a forge login ([The docent in Microsoft 365 Copilot](docent-in-m365-copilot.md)).
- `references/automation.md` says what the librarian, wrapper, release and feedback files do and how to set them up, and the federation workflow and script of a domain host.
- `references/gate.md` covers the registrar workflow and the forge-free gate.
- `references/repository-settings.md` says how `ktl gh`, a command of the `ktl` package, sets the repository variables, the secrets and the settings that the Step 5 workflows read, from the catalogue `repository-settings.json` beside it ([The ktl command](ktl-command.md)).
- `references/prerequisites.md` gives each preflight line in plain words: what it means, what it stops, who fixes it and what to send them, for a person who cannot act on it themselves. The contract holds it to every line the preflight can print as missing or a warning. It explains the `ingest` line too.

Every file the skill writes is copied from `templates/`.

Three parts of this concept hold the detail of Step 5 and of an installed sidecar:

- [Sidecar automation: the gate, the scheduled librarian and the release](sidecar-automation.md) holds what the gate and its conventions check, and how to turn on the scheduled librarian and the release workflow, with each variable and secret.
- [Sidecar files for a domain host and for knowledge outside the repository](sidecar-domain-host-and-ingest.md) holds the federation build of a domain host and the ingest.
- [Sidecar upkeep: the sync, package mirrors, old Pythons and preflight warnings](sidecar-upkeep.md) holds the sync that keeps a sidecar current, and what the preflight says behind a package mirror or with an old python3.
