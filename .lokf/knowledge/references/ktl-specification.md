---
type: Reference
id: https://w3id.org/ktl/knowledge/references/ktl-specification
title: KTL specification
description: "The Knowledge Trust Ladder (KTL) specification, `SPEC.md`, version 0.2, a draft: the rules KTL adds to a LOKF bundle. It states the ladder, who writes each record, the eighteen conventions, what counts as a person's confirmation, how each trust label is computed, and what conformance means."
genre: reference
resource: SPEC.md
sources:
  - resource: SPEC.md
    id: spec.md
    excerpt: "**Version 0.2, a draft.** It is written for OKF 0.2 and LOKF 0.2, the versions a bundle declares in its root `index.md`."
  - resource: SPEC.md
    id: spec-eighteen-conventions
    excerpt: A bundle that KTL keeps also holds to these eighteen conventions, which `knowledge-conventions.sh` checks.
  - resource: SPEC.md
    id: spec-stricter-conventions
    excerpt: Conventions 2, 3, 8, 10 and 18 are stricter than the format.
  - resource: SPEC.md
    id: spec-mirror-and-lock
    excerpt: An item's `status` says how the last run that reached the item ended ... The mirror and the lock sit in the sidecar, beside the bundle, and are not part of it. A bundle that is exported or copied out of its repository carries the path of a copy, as a `resource`. It does not carry the copy, its header or the lock
  - resource: SPEC.md
    id: spec-refuted-send-back
    excerpt: Of the verdicts of 5.3, only *Wrong, send back* writes a `refuted` event, and the pen refuses one from an agent (5.2). ... Where the note says what is wrong with the concept, appends a `human:<id>` event to `refuted`
  - resource: SPEC.md
    id: spec-refuted-same-evidence
    excerpt: A person's `refuted` event makes the same claim with the opposite finding, and a gate holds it to the same evidence.
  - resource: SPEC.md
    id: spec-refutation-and-queue
    excerpt: The rung stays. A later confirmation does not end a refutation, and an edit does. ... A concept whose passages all hold comes after the others of the first group when the moved source is its only reason to be in that group.
  - resource: SPEC.md
    id: spec-resource-own-convention
    excerpt: A program reads it by the rules that OKF 0.3 gives a reader of a bundle of either version. Opening a concept's `resource`, a file of the repository, is KTL's own convention and not one of those rules.
  - resource: SPEC.md
    id: spec-copies-section-4-1
    excerpt: "| 4.1 | `knowledge-ingest.py`, the ingest | ... Check 24 does not read the two pages of section 4.1."
  - resource: skills/ktl-website/references/inputs.md
about:
  - https://w3id.org/ktl/knowledge/glossary/trust-ladder
  - https://w3id.org/ktl/knowledge/glossary/trust-label
  - https://w3id.org/ktl/knowledge/glossary/the-pen
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
  - https://w3id.org/ktl/knowledge/glossary/sidecar
references:
  - https://w3id.org/ktl/knowledge/references/okf-specification
  - https://w3id.org/ktl/knowledge/references/lokf-specification
  - https://w3id.org/ktl/knowledge/policies/threat-model
  - https://w3id.org/ktl/knowledge/policies/versioning
  - https://w3id.org/ktl/knowledge/playbooks/repository-validation
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
  - https://w3id.org/ktl/knowledge/playbooks/ktl-docent-skill
  - https://w3id.org/ktl/knowledge/playbooks/sidecar-automation
  - https://w3id.org/ktl/knowledge/playbooks/ktl-website-skill
  - https://w3id.org/ktl/knowledge/playbooks/knowledge-outside-the-repository
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:12Z"
  revision: "sha256:cac26bfc75d5339ac185f52a0b88aece4cd13df201813de2106daa3b06f58b1a"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-26T23:26:38Z"
---

# Overview

`SPEC.md`, at the repository's root, is the Knowledge Trust Ladder (KTL) specification. It is version 0.2, a draft, written for OKF 0.2 and LOKF 0.2, the versions a bundle declares in its root `index.md`.[^spec.md] It states the rules that KTL adds to a [LOKF](lokf-specification.md) knowledge bundle. It is for anyone who writes a program that reads or writes a bundle KTL keeps, and for anyone who must say what *confirmed by a person* means there.

The page calls KTL an [OKF](okf-specification.md) runtime. OKF defines the format and prescribes no runtime, and LOKF gives each field of that format its meaning. The specification defines no field, type or relation, and a field KTL needs is asked of LOKF. It states what neither specification states, and what more than one program applies. How each role does its work is in that role's skill, and is no part of the page.

# What it states

- **The ladder** (section 3). A concept that is not retired stands on one of three rungs: nobody has checked this yet, checked by automation only, and confirmed by a person. Four rules move a concept on the [trust ladder](../glossary/trust-ladder.md): an event raises it, an edit drops it, everything else flags it, and a retirement takes it off. No rung and no label is stored.
- **The sidecar's files** (section 4). A program finds the bundle, the patch file, the reader feedback, the ledger of questions, the curators' keys and the mirror at fixed paths. `index.md` and `log.md` are reserved in every folder of the bundle, and `diataxis.md` at the bundle's root alone. Section 4.1 covers the mirror and the ingest's lock. The lock gives each item a `status` that says how the last run that reached the item ended: `ok`, `gone`, `unlisted`, `failed`, `refused` or `skipped`. The mirror and the lock are not part of the bundle. A bundle that is exported carries the path of a copy, and does not carry the copy, its header or the lock.[^spec-mirror-and-lock]
- **Who writes what** (section 5). Every write to the bundle goes one of four ways: an agent's patch file, which [the pen](../glossary/the-pen.md) applies, the curator's verdict, ktl-prose's rewording of a body, and the KTL Registrar plugin's block and map. The section defines the actors, the pen's operations and the refusals that keep a person's record, the curator's verdicts, and the shape of a reader's entry and of a ledger line. Of the verdicts, only *Wrong, send back* writes a `refuted` event, and only where the person's note says what is wrong with the concept. The pen refuses one from an agent.[^spec-refuted-send-back]
- **The conventions** (section 6). A bundle KTL keeps holds to eighteen conventions beyond the format, which `knowledge-conventions.sh` checks.[^spec-eighteen-conventions] Conventions 2, 3, 8, 10 and 18 are stricter than the format,[^spec-stricter-conventions] so a bundle written to the letter of OKF may fail them. The page calls that a policy of the gate, and no defect in the bundle.
- **A person's confirmation** (section 7). A `human:<id>` event claims that a named person checked a concept against its source, and nothing in the format proves the claim. A gate accepts it only with evidence from outside the bundle: an approving review from that account that still stands, or that person's signature on each commit that added or removed the event. A repository that cannot sign and has nobody else to approve may turn on a third route, the attestation. A person's record is never removed without that person. A person's `refuted` event makes the same claim with the opposite finding, and a gate holds it to the same evidence.[^spec-refuted-same-evidence]
- **Trust labels** (section 8). The section gives the rule and the fields for each [trust label](../glossary/trust-label.md), the inputs a label is computed from, and the order of the curator's queue. A program computes each label on every read. A current `refuted` event adds *a person refuted this* or *automation refuted this* to the label. The rung stays: a later confirmation does not end a refutation, and an edit does. In the queue's first group, a concept whose quoted passages all hold comes after the others when the moved source is its only reason to be in that group.[^spec-refutation-and-queue]
- **Conformance** (section 10). The section says when a bundle, a program that writes a bundle, a gate and a program that reports trust conform. `tests/conformance/reader/` holds a bundle with one concept for each label that needs neither git nor today's date, and `expected.json` beside it holds what such a program reports of it.

Sections 3 to 8 and section 10 are rules. The examples, section 9 and section 12 explain and add no rule. Section 9 covers security, and points to [the threat model](../policies/threat-model.md) for each measure and its reasons.

# Versions

The version of the page is `<major>.<minor>`, as OKF's and LOKF's are, and it matches theirs. A program reads a bundle that KTL keeps by the rules that OKF 0.3 gives a reader of a bundle of either version. Opening a concept's `resource`, a file of the repository, is KTL's own convention and not one of those rules.[^spec-resource-own-convention] KTL's releases, `vMAJOR.MINOR.PATCH`, are a separate track, which the [versioning policy](../policies/versioning.md) covers. A release may change a rule of the page, and the changelog records each change. A convention keeps its number, and a new one takes the next number, because other pages cite the numbers.

# The copies of its rules

The page is the source for its rules. Each skill is installed alone, so the scripts and the skills' reference pages carry copies, and section 12 names each copy and what applies the rule:

- Section 4.1 is applied by the ingest, `knowledge-ingest.py`, and copied in `docs/ingest-reference.md` and `skills/ktl-librarian/references/ingest.md`, which the playbook [Knowledge outside the repository](../playbooks/knowledge-outside-the-repository.md) covers.[^spec-copies-section-4-1]
- Section 5.2 is applied by the pen, `knowledge-apply.sh`, and copied in `skills/ktl-librarian/references/patch.md`, which the [ktl-librarian playbook](../playbooks/ktl-librarian-skill.md) covers.
- Section 5.3 is applied by ktl-curator and the KTL Curator plugin, and copied in `skills/ktl-curator/references/review-session.md`, which the [ktl-curator playbook](../playbooks/ktl-curator-skill.md) covers.
- Section 5.4 is applied by `knowledge-feedback.sh` and the pen, and copied in `skills/ktl-docent/references/feedback.md`, which the [ktl-docent playbook](../playbooks/ktl-docent-skill.md) covers.
- Sections 6 and 7 are applied by `knowledge-conventions.sh`, the `provenance` job of `knowledge-registrar.yaml` and `knowledge-provenance.sh`, and copied in `skills/ktl-sidecar/references/gate.md`, which [Sidecar automation](../playbooks/sidecar-automation.md), a part of the ktl-sidecar playbook, covers.
- Section 8 is applied by `knowledge-report.sh` and the KTL Curator plugin, and copied in `skills/ktl-curator/references/trust-fields.md`.

Contract check 24, in `scripts/validate-repository.sh`, holds four copies to the page word for word: the conventions in the script's header, the operations and the refusals in patch.md, and the label table and the queue's order in trust-fields.md. The [repository validation playbook](../playbooks/repository-validation.md) lists the check. `tests/test_conformance.py` holds `knowledge-report.sh` to the expected values of section 10. Check 24 does not read the two pages of section 4.1.[^spec-copies-section-4-1]

The project's website shows a root `SPEC.md` as the page `/spec/`, which the [ktl-website playbook](../playbooks/ktl-website-skill.md) describes.

[^spec.md]: SPEC.md, the line under the title

[^spec-eighteen-conventions]: SPEC.md, the first paragraph of section 6
[^spec-stricter-conventions]: SPEC.md, the closing paragraph of section 6

[^spec-mirror-and-lock]: SPEC.md, section 4.1, the sentence before the table of statuses and the closing paragraph
[^spec-refuted-send-back]: SPEC.md, the closing paragraph of section 5 before 5.1, and the *Wrong, send back* row of the table in section 5.3
[^spec-refuted-same-evidence]: SPEC.md, the first paragraph of section 7
[^spec-refutation-and-queue]: SPEC.md, the *Refuted* row of the table in section 8, and the closing paragraph of section 8.2
[^spec-resource-own-convention]: SPEC.md, the line under the title
[^spec-copies-section-4-1]: SPEC.md, the first row of the table in section 12, and the paragraph after the table
