---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/trust-label
title: Trust label
description: The plain words the skills use for how far a concept has been checked, derived from its frontmatter on every read and never stored.
definition: The plain-language phrase a skill uses for how far a concept has been checked - "confirmed by a person", "checked by automation only", "nobody has checked this yet" - derived from frontmatter, never stored.
genre: reference
resource: skills/ktl-curator/references/trust-fields.md
generated:
  by: process:ktl-librarian
  at: "2026-12-30T02:40:38Z"
  revision: "sha256:d7469ef27b1021b2225408b6bb838611e67023e631d71ff422766721d1cf7f0d"
definedBy: []
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T01:06:43Z"
  - by: human:noelmcloughlin
    at: "2026-10-19T20:36:44Z"
  - by: human:noelmcloughlin
    at: "2026-11-12T20:48:50Z"
    revision: "7339a7009322e249bf9b04e485cef7e94747a39b"
stale_after: 2028-11-12
status: draft
references:
  - https://w3id.org/ktl/knowledge/references/okf-specification
sources:
  - resource: skills/ktl-curator/references/trust-fields.md
    id: trust-fields-review-instant
    excerpt: A review date is past from its instant. Compare a bare date with today's date in UTC, as strings. Compare a value that carries a time with the time now, both in UTC.
---

# Overview

The labels restate OKF 0.3 section 5's trust fields in words a non-specialist can act on. `knowledge-report.sh` computes them each time from `verified`, `status`, `generated.at`, `revised.at` and `stale_after`. The last edit of a concept is the later of `generated.at` and `revised.at`, because LOKF lets a producer record a later edit as `revised.at` and leave `generated.at` alone. It also uses the relation fields for reliance. It computes each one from frontmatter and git history, *doesn't fit the known vocabulary* and *not tied to a signed commit* among them.

- Any `verified` actor prefixed `human:` means confirmed by a person.
- Events by non-human actors alone mean checked by automation.
- No `verified` key, or one with no events, means nobody has checked it.
- `status: draft` with no `human:` `verified` event means still a draft.
- `status: draft` with a `human:` `verified` event means reopened: the pen's `question` and the curator's send-back set it. The label gives the earliest open question asked on or after the confirmation's day, or else the earliest of all, with its asker and how many wait in all. The confirmation still counts as one, so the rung stays.

`knowledge-report.sh` reads `resource`, `sources[].resource` and git history for the label *a source moved since the confirmation*. It compares what git holds for a source at `HEAD` with what the commit that recorded the confirmation held. It does not compare the order of the two commits, so a change that a merge brings in after the confirmation counts. The concept's own line says *a source moved since*, names the first such source and counts the others. A source that is not a file of the repository, such as a web address, an absolute path or a DOI, is not compared, and the report lists apart each confirmed concept that names one.

It reads `.lokf/feedback.md` for the label *a reader disputed this*: a waiting `**Disagreement**` that names the concept, never on a retired concept. It reads a retired concept's `isReplacedBy` for the successor it names, and a `**Deprecation**` line in `log.md` names none. It reads `derivedFrom` for the label *derived from a concept edited since its confirmation*.

A `revision` on an event is shown beside that event's date. Its absence means unrecorded, never unchanged, so it changes no label. When a confirmation carries a `revision` that names a commit this history holds, the script compares the concept's `resource`, or else the first entry of its `sources`, with that commit for the label *a source moved since the confirmation*. When the `revision` is a `sha256:` digest, the script compares it with the file as the newest commit holds it, so a source changed after the person was shown it has moved, whichever commit changed it. It compares every other source with the commit that recorded the confirmation.

Every concept is counted under exactly one of *confirmed by a person*, *edited since confirmed*, *checked by automation only*, *nobody has checked* and *retired*. A concept edited since its confirmation is not counted as confirmed. The other labels overlap those five: a concept can be confirmed by a person *and* past its review date. Nothing is scored and nothing is stored: the spec keeps scores out of frontmatter.

A question asked after a confirmation reopens a concept and flags what waits. It never drops the rung: only an edit after the confirmation does that. The health line counts the two apart: *Drafts* for a concept no person has confirmed, and *Reopened* for one a person confirmed and a question has since put back to `status: draft`.

A concept is past its review date from the instant that `stale_after` names, whatever offset it is written with.[^trust-fields-review-instant] A bare date is that day at 00:00 in UTC. A value that does not read as a date is past too, and the label shows it as written.

[^trust-fields-review-instant]: skills/ktl-curator/references/trust-fields.md, the note on datetimes

## Open questions

- 2026-12-30, process:ktl-curator: sent back on two points of wording. No fact is in question. Remove these phrases. 1. "so those five add up to the number of concepts": "exactly one of" already says that. 2. "because the person confirmed an earlier text": "edited since its confirmation" already says that.
