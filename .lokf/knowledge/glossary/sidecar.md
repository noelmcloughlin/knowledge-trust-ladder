---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/sidecar
title: Sidecar
description: "`.lokf/`, the folder beside a project's code that holds the bundle and the tooling that checks it, kept out of the project's build; also the role, and the ktl-sidecar skill, that installs it."
definition: The `.lokf/` folder beside a project's code, like `.git/`, which holds the bundle and the tooling that validates it and is kept out of the project's build. The ktl-sidecar skill, the first role to run, installs it from bundled templates.
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-sidecar-dot-folder
    excerpt: The **sidecar** installs `.lokf/`, a dot-folder beside the code like `.git/`, kept out of the project's build.
  - resource: docs/architecture.md
    id: architecture-roles-table-sidecar
    excerpt: "[**Sidecar**](cast/sidecar.md), *lays the network*"
  - resource: skills/ktl-sidecar/SKILL.md
  - resource: skills/ktl-sidecar/templates/README.md
    id: sidecar-readme-not-the-build
    excerpt: It does not touch the app build; it is independent tooling you can run on its own.
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
  - https://w3id.org/ktl/knowledge/explanation/hosts-and-doorways
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

The *sidecar* is `.lokf/`, a dot-folder beside a project's code, like `.git/`, and kept out of the project's build.[^architecture-sidecar-dot-folder] The README it carries says it "does not touch the app build; it is independent tooling you can run on its own".[^sidecar-readme-not-the-build] It holds the bundle at `.lokf/knowledge/`, the scripts that check and write the bundle, and their docs. A `knowledge_bundle` link beside it names the bundle for folder pickers that hide dot-folders.

The same word names the first role in the architecture page's table, which *lays the network*,[^architecture-roles-table-sidecar] and the `ktl-sidecar` skill that plays it. The skill installs `.lokf/` from bundled templates once, and later repairs a broken sidecar file.

[^architecture-sidecar-dot-folder]: docs/architecture.md, the paragraph after the table of roles
[^sidecar-readme-not-the-build]: skills/ktl-sidecar/templates/README.md, the first paragraph
[^architecture-roles-table-sidecar]: docs/architecture.md, the Sidecar row of the table of roles
