---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/lokf
title: LOKF
description: The Linked Open Knowledge Format, the semantic profile of OKF this bundle is written in, which binds every field to a public vocabulary so the bundle projects to RDF.
definition: Linked Open Knowledge Format - a semantic profile of OKF in which every field, type, and relationship is bound to a public vocabulary, so the same Markdown expands losslessly to JSON-LD and RDF.
abbreviation: LOKF
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-lokf-published-by-nolan-nichols
    excerpt: '"LOKF" and "Linked Open Knowledge Format" refer to the format and toolkit published by Nolan Nichols'
  - resource: docs/architecture.md
    id: architecture-okf-published-by-google-cloud
    excerpt: '"OKF" and "Open Knowledge Format" to the specification published by Google Cloud.'
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-okf-prose-lokf-meaning
    excerpt: Plain OKF gives knowledge prose and structure. LOKF adds meaning, which lets standard, schema-generated tooling (JSON Schema, SHACL, SPARQL) validate and query the bundle.
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
definedBy:
  - https://w3id.org/ktl/knowledge/references/lokf-specification
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/okf
  - https://w3id.org/ktl/knowledge/glossary/linkml
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

LOKF's specification is a single LinkML schema, created by Nolan Nichols.[^architecture-lokf-published-by-nolan-nichols] OKF, the specification it profiles, is Google Cloud's.[^architecture-okf-published-by-google-cloud] Plain OKF gives knowledge prose and structure. LOKF adds meaning, which lets standard, schema-generated tooling (JSON Schema, SHACL, SPARQL) validate and query a bundle.[^librarian-skill-okf-prose-lokf-meaning] A bundle can be read by people, agents and any tool that speaks OKF, JSON Schema, JSON-LD, SHACL or another format LinkML generates.

[^architecture-lokf-published-by-nolan-nichols]: docs/architecture.md, the closing paragraph under Credits
[^architecture-okf-published-by-google-cloud]: docs/architecture.md, the closing paragraph under Credits
[^librarian-skill-okf-prose-lokf-meaning]: skills/ktl-librarian/SKILL.md, the opening paragraph
