---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/domain-schema
title: Domain schema
description: "A LinkML schema that models a domain, owned by a LinkML project in `src/<slug>/schema/` or `.linkml/src/<slug>/schema/`. It never imports LOKF's schema: a bundle borrows its classes through the domain vocabulary that `lokf adapt` writes from it into `.lokf/schema/`."
definition: A LinkML schema that models a domain; a LinkML project owns it, and it never imports LOKF's schema.
genre: reference
resource: docs/how-it-works.md
sources:
  - resource: docs/how-it-works.md
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-folder-row
    excerpt: "| Folder | `src/<slug>/schema/`, or `.linkml/src/<slug>/schema/` | `.lokf/schema/` |"
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-published-release
    excerpt: Take a published release of it, not the project's working copy
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-names-lokf-0-10
    excerpt: From lokf 0.10.0, LOKF's specification uses both names as this page does; earlier releases called the vocabulary a *LOKF domain schema*.
  - resource: skills/ktl-curator/references/domain-vocabularies.md
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/domain-vocabularies
  - https://w3id.org/ktl/knowledge/glossary/domain-vocabulary
  - https://w3id.org/ktl/knowledge/glossary/linkml
  - https://w3id.org/ktl/knowledge/glossary/lokf
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

A **domain schema** is a [LinkML](linkml.md) schema that models a domain: what the domain's data looks like. A LinkML project owns it, in `src/<slug>/schema/` or `.linkml/src/<slug>/schema/`[^domain-vocabulary-folder-row], in this repository or another, and it never imports [LOKF](lokf.md)'s schema.

A bundle never names a domain schema on its `schema :=` line. The librarian takes a published release of the schema, not the project's working copy,[^domain-vocabulary-published-release] and `lokf adapt` writes a copy of it into `.lokf/schema/`, and the bundle's [domain vocabulary](domain-vocabulary.md) imports that copy or is that copy. A file that imports `lokf` belongs in `.lokf/schema/`, and a domain schema never does. LOKF's specification uses the same two names from lokf 0.10.0; earlier releases called the bundle's file a *LOKF domain schema*, which is the other file.[^domain-vocabulary-names-lokf-0-10]

When the classes a bundle needs amount to a model of the domain, the curator's `domain-vocabularies.md` says to write that model as a domain schema, in a LinkML project with lint, tests and a docs site, and adapt it into the bundle. The linkml-sidecar skills install such a project, at the root of a new repository or beside the bundle, or around a schema the repository already holds. They never write in `.lokf/`. A domain that already has one, such as AI governance with IBM AI Atlas Nexus's AI Risk Ontology, is reused that way rather than described again.

[^domain-vocabulary-folder-row]: skills/ktl-librarian/references/domain-vocabulary.md, the table row for Folder
[^domain-vocabulary-published-release]: skills/ktl-librarian/references/domain-vocabulary.md, step 4, on naming the domain vocabulary
[^domain-vocabulary-names-lokf-0-10]: skills/ktl-librarian/references/domain-vocabulary.md, the paragraph after the table
