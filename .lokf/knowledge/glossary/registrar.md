---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/registrar
title: Registrar
description: "The person in a museum who keeps the collection's records, and Knowledge Trust Ladder's fifth role, which programs play: the `lokf` toolkit, the gate `knowledge-registrar.yaml` (or `knowledge-provenance.sh` on another forge or none), the pen and the report script."
definition: In a museum, the person who keeps the collection's records. In Knowledge Trust Ladder, the role that keeps the bundle's records in order and ties each confirmation to the person who gave it, which no person has to play.
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-registrar-keeps-records
    excerpt: "The **registrar** keeps the records in order: each accession (an item added to the collection) documented, its provenance filed, nothing entered in a form the catalogue can't read."
  - resource: docs/architecture.md
    id: architecture-registrar-gate-ties-confirmations
    excerpt: checks every pull request that touches the bundle. It also ties each confirmation or refutation by a person that is added or removed to that person's approval or signed commit.
  - resource: docs/how-it-works.md
    id: how-it-works-provenance-other-forge
    excerpt: On another forge, or with none, `knowledge-provenance.sh` checks the signature on each person's confirmation or refutation against the keys under `.lokf/curators/` instead.
  - resource: docs/how-it-works.md
    id: how-it-works-gate-holds-refuted-event
    excerpt: The gate holds a person's `refuted` event to that person, as it holds a confirmation.
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/why-a-registrar-role
  - https://w3id.org/ktl/knowledge/glossary/the-pen
  - https://w3id.org/ktl/knowledge/glossary/desk
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-26T00:45:34Z"
---

# Overview

A *registrar* is the person in a museum who keeps the collection's records. The architecture page names Knowledge Trust Ladder's fifth role after it: the registrar "keeps the records in order: each accession (an item added to the collection) documented, its provenance filed, nothing entered in a form the catalogue can't read".[^architecture-registrar-keeps-records]

No person has to play the role. The `lokf` toolkit checks every change, and CI's `knowledge-registrar.yaml` checks every pull request that touches the bundle. The workflow also ties each confirmation that is added or removed to that person's approval or signed commit.[^architecture-registrar-gate-ties-confirmations] The gate holds a person's `refuted` event, which records that the person found a concept wrong, to that person, as it holds a confirmation.[^how-it-works-gate-holds-refuted-event] On another forge, or with none, `knowledge-provenance.sh` checks the signature on each person's confirmation or refutation against the keys under `.lokf/curators/` instead.[^how-it-works-provenance-other-forge] At the librarian's desk the registrar is `knowledge-apply.sh`, the pen, and at the reader's desk and the curator's it is `knowledge-report.sh`. In Obsidian, the KTL Registrar plugin checks each record as it is typed.

[^architecture-registrar-keeps-records]: docs/architecture.md, the first sentence under The fifth role, which is not a skill
[^architecture-registrar-gate-ties-confirmations]: docs/architecture.md, the rest of the first paragraph under The fifth role, which is not a skill
[^how-it-works-provenance-other-forge]: docs/how-it-works.md, the paragraph after the list of writers

[^how-it-works-gate-holds-refuted-event]: docs/how-it-works.md, *A refutation shows beside the rung*
