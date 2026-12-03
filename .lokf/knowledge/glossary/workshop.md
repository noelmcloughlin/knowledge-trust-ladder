---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/workshop
title: Workshop
description: In the two-vault arrangement for Obsidian, the vault a person already has, in which nothing is moved or migrated. The bundle opens beside it as the exhibition, a small vault of its own, and the two never index the same file.
definition: The vault a person already has, in which nothing is moved or migrated, beside the bundle opened as the exhibition.
genre: reference
resource: docs/obsidian.md
sources:
  - resource: docs/obsidian.md
    id: obsidian-workshop-not-migrated
    excerpt: The Obsidian vault you already have is the **workshop**, and nothing in it is moved or migrated.
  - resource: skills/ktl-docent/references/obsidian.md
    id: docent-obsidian-open-link-itself
    excerpt: "Open the link *itself*, never the host root: a vault opened at the root cannot see a dot-folder or a link that resolves inside it, which is exactly what keeps the workshop clean."
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/exhibition
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
  - https://w3id.org/ktl/knowledge/playbooks/open-bundle-in-obsidian
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-14T22:54:18Z"
---

# Overview

`docs/obsidian.md` names two vaults. The vault a person already has is the **workshop**, and nothing in it is moved or migrated.[^obsidian-workshop-not-migrated] The bundle is the [exhibition](exhibition.md): the checked part of what the workshop knows, and the part that teammates, CI and agents read. It opens as a small vault of its own, and the two never index the same file ([open the knowledge bundle in Obsidian](../playbooks/open-bundle-in-obsidian.md)).

Opening the bundle through its [doorway](doorway.md), never at the host's root, is what keeps the workshop clean, as ktl-docent's `references/obsidian.md` says.[^docent-obsidian-open-link-itself]

[^obsidian-workshop-not-migrated]: docs/obsidian.md, the first paragraph of *Two vaults*
[^docent-obsidian-open-link-itself]: skills/ktl-docent/references/obsidian.md, step 1 of *The answer*
