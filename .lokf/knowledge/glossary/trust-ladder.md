---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/trust-ladder
title: Trust ladder
description: "Knowledge Trust Ladder's answer to who is responsible for the quality of the context: written into each concept, where it came from and how far it has been checked, as three rungs a claim climbs from nobody has checked this yet to confirmed by a person."
definition: The answer, written into each entry of the bundle, to who is responsible for the quality of the context. It says where the entry came from and how far it has been checked, in plain words.
genre: reference
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture-okf-runtime-trustable
    excerpt: 'OKF''s fourth goal reads: "Standardize the small set of frontmatter fields that make an agent-maintained corpus **trustable**. Do not prescribe a runtime."'
  - resource: docs/architecture.md
    id: architecture-trust-ladder-figure-rungs
    excerpt: "The trust ladder, drawn as a ladder of three rungs: nobody has checked this yet, checked by automation only, confirmed by a person. An event raises a concept, an edit drops it, everything else flags it, and a retirement takes it off."
  - resource: docs/architecture.md
    id: architecture-labels-signal-not-score
    excerpt: Each is a signal for the reader to weigh, never a score.
  - resource: docs/how-it-works.md
    id: how-it-works-refutation-beside-rung
    excerpt: "The concept's label adds *a person refuted this*, or *automation refuted this*, and the day ... The rung stays, and a confirmation does not end the refutation: an edit does."
relatedTo:
  - https://w3id.org/ktl/knowledge/glossary/trust-label
  - https://w3id.org/ktl/knowledge/glossary/health-line
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:12Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2027-01-01T11:46:17Z"
---

# Overview

The architecture page says a catalogue is useful only when a reader can tell which entries are sound, and that this depends on one question: *who is responsible for the quality of this context?* The **trust ladder** is the answer, written into each entry: where the entry came from and how far it has been checked, in plain words.

Its rungs are frontmatter fields. The page calls Knowledge Trust Ladder (KTL) an OKF runtime. It quotes OKF's fourth goal: "Standardize the small set of frontmatter fields that make an agent-maintained corpus **trustable**. Do not prescribe a runtime."[^architecture-okf-runtime-trustable] In KTL those fields are the rungs a claim climbs, with a gate that refuses a `human:` confirmation no person can be tied to. The page's figure draws the ladder with three rungs: nobody has checked this yet, checked by automation only, and confirmed by a person. An event raises a concept, an edit drops it, everything else only flags it, and a retirement takes it off the ladder.[^architecture-trust-ladder-figure-rungs] The figure lists the labels that flag a concept below the ladder. A question asked after a confirmation reopens the concept and flags what waits, but never drops the rung. Only an edit after the confirmation does that.

A refutation flags a concept too. `docs/how-it-works.md` says that the concept's label adds *a person refuted this*, or *automation refuted this*, and the day. The rung stays, and a confirmation does not end the refutation: an edit does.[^how-it-works-refutation-beside-rung]

The curator reports each concept's place on the ladder in plain words, as a [trust label](trust-label.md) computed from the frontmatter on every read and never stored. The architecture page says each label is a signal for the reader to weigh, never a score.[^architecture-labels-signal-not-score] It points to [the KTL specification](../references/ktl-specification.md) for the rule behind each label, and for the four rules that move a concept on the ladder.

[^architecture-okf-runtime-trustable]: docs/architecture.md, the paragraph that starts KTL is an OKF runtime
[^architecture-trust-ladder-figure-rungs]: docs/architecture.md, the alt text of the trust ladder figure under Trust stays visible
[^architecture-labels-signal-not-score]: docs/architecture.md, the paragraph after the trust ladder figure

[^how-it-works-refutation-beside-rung]: docs/how-it-works.md, *A refutation shows beside the rung*
