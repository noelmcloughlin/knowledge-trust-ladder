---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/accession
title: Accession
description: A museum's word for an item added to its collection, which the registrar keeps documented with its provenance filed; in the bundle, each concept added is one.
definition: A museum's word for an item added to its collection. The registrar keeps each accession documented and its provenance filed.
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-registrar-accession
    excerpt: each accession (an item added to the collection) documented, its provenance filed, nothing entered in a form the catalogue can't read
  - resource: docs/architecture.md
    id: architecture-registrar-ci-check
    excerpt: the `lokf` toolkit checks every change ... (../.github/workflows/knowledge-registrar.yaml) checks every pull request that touches the bundle
  - resource: skills/ktl-librarian/references/golden-rules.md
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/registrar
  - https://w3id.org/ktl/knowledge/glossary/collection
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

An *accession* is a museum's word for an item added to its collection. The architecture page uses it where it says what the registrar does: the registrar "keeps the records in order: each accession (an item added to the collection) documented, its provenance filed, nothing entered in a form the catalogue can't read".[^architecture-registrar-accession]

In the bundle, the item added is a concept. Its record is its frontmatter: the `sources` it derives from, and the `generated` stamp that says who or what produced its content, and when. The `lokf` toolkit checks every change, and CI's `knowledge-registrar.yaml` checks every pull request that touches the bundle.[^architecture-registrar-ci-check]

[^architecture-registrar-accession]: docs/architecture.md, the paragraph on the registrar
[^architecture-registrar-ci-check]: docs/architecture.md, the paragraph on the registrar, its second sentence
