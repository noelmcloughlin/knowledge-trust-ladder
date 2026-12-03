---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/doorway
title: Doorway
description: "`knowledge_bundle`, the link at a host's root that ktl-sidecar creates onto the bundle, so the hidden `.lokf/knowledge` folder has a name a folder picker can see. Obsidian opens the bundle as a vault of its own through it."
definition: The `knowledge_bundle` link at a host's root onto the bundle, which ktl-sidecar creates so the bundle has a name a folder picker can see.
genre: reference
resource: docs/obsidian.md
sources:
  - resource: docs/obsidian.md
    id: obsidian-doorway-beside-lokf
    excerpt: "`ktl-sidecar` creates that doorway beside `.lokf/`, so the bundle has a name a folder picker can see."
  - resource: skills/ktl-sidecar/SKILL.md
    id: sidecar-doorway-commit-or-gitignore
    excerpt: commit it alongside a tracked `.lokf/`, or add `knowledge_bundle` to the root `.gitignore` alongside a gitignored one
  - resource: skills/ktl-docent/references/obsidian.md
    id: docent-obsidian-open-link-itself
    excerpt: "Open the link *itself*, never the host root: a vault opened at the root cannot see a dot-folder or a link that resolves inside it, which is exactly what keeps the workshop clean."
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/hosts-and-doorways
  - https://w3id.org/ktl/knowledge/glossary/sidecar
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
  - https://w3id.org/ktl/knowledge/playbooks/open-bundle-in-obsidian
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

`docs/obsidian.md` calls `knowledge_bundle` the **doorway**. It is the link that `ktl-sidecar` creates at the root of the host (the repository or vault the bundle sits in), beside the sidecar's `.lokf/` folder. The link gives the bundle a name a folder picker can see.[^obsidian-doorway-beside-lokf] ktl-docent's `references/obsidian.md` gives the rule for opening it in Obsidian: open the link itself, never the host root.[^docent-obsidian-open-link-itself] A vault opened at the root lists neither the dot-folder nor the link, which keeps the [workshop](workshop.md) clean.

A host that commits `.lokf/` commits the link too. A host that gitignores `.lokf/` adds the link to the root `.gitignore` instead[^sidecar-doorway-commit-or-gitignore] ([why the bundle is in a hidden folder](../explanation/hosts-and-doorways.md)).

[^obsidian-doorway-beside-lokf]: docs/obsidian.md, step 1, "Open the bundle as a vault"
[^docent-obsidian-open-link-itself]: skills/ktl-docent/references/obsidian.md, step 1
[^sidecar-doorway-commit-or-gitignore]: skills/ktl-sidecar/SKILL.md, the `knowledge_bundle` symlink item in Step 2
