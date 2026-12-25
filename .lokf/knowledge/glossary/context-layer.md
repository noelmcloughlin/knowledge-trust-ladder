---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/context-layer
title: Context layer
description: A governed layer between an organisation's sources and whoever consumes them, person or agent, that persists from one task to the next. One knowledge bundle is one repository's context layer, and KTL federates many bundles into one layer through domain catalogues.
definition: A governed layer between an organisation's sources (code, documents, diagrams, policies, operational records) and whoever consumes them, a person or an agent, that persists from one task to the next.
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-context-layer-missing
    excerpt: "Knowledge already exists: in code, documents, diagrams, policies, operational records. ... a governed layer between those sources and whoever consumes them, that persists from one task to the next."
  - resource: docs/context-layer.md
    id: context-layer-definition
    excerpt: A *context layer* is a governed layer between an organisation's sources and whoever consumes them, a person or an agent, that persists from one task to the next.
  - resource: docs/context-layer.md
    id: context-layer-domain-owner
    excerpt: A *domain* is a subject area with one accountable owner, and its *domain catalogue* is a thin bundle, in a repository of its own, that selects released bundles, each confirmed by that owner.
  - resource: docs/federation.md
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/context-layer
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
generated:
  by: process:ktl-librarian
  at: "2026-12-25T21:52:39Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

The architecture page says that knowledge already exists, in code, documents, diagrams, policies and operational records. What is missing is a **context layer**: a governed layer between those sources and whoever consumes them, that persists from one task to the next.[^architecture-context-layer-missing] Without it every task starts the same way: find the material, connect it, judge what is still true. The next person or assistant does that work again. `docs/context-layer.md` speaks of an organisation's sources, and of whoever consumes them as a person or an agent.[^context-layer-definition]

One bundle is one repository's context layer. `docs/context-layer.md` places Knowledge Trust Ladder in the industry's talk of context layers, and says why KTL federates bundles through domain catalogues: a domain's catalogue selects released bundles, and the domain's one accountable owner confirms each bundle it admits.[^context-layer-domain-owner] `docs/federation.md` says how a federation is built and run, and what exists and what remains a design ([the curated context layer](../explanation/context-layer.md)).

[^architecture-context-layer-missing]: docs/architecture.md, the paragraph that opens "Knowledge already exists"
[^context-layer-definition]: docs/context-layer.md, the first paragraph
[^context-layer-domain-owner]: docs/context-layer.md, the paragraph that opens "Section 11 of the LOKF specification answers", under "Many bundles federated into one context layer through domain catalogues"
