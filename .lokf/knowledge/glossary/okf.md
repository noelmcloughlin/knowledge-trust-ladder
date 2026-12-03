---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/okf
title: OKF
description: The Open Knowledge Format, Google's specification for a folder of Markdown concept files with YAML frontmatter, which LOKF profiles.
definition: Open Knowledge Format - Google's specification for a folder of Markdown concept files with YAML frontmatter, where the file path is the concept ID and `type` is the only strictly required field.
abbreviation: OKF
genre: reference
resource: skills/ktl-librarian/SKILL.md
generated:
  by: process:ktl-librarian
  at: "2026-12-03T13:10:51Z"
status: draft
definedBy:
  - https://w3id.org/ktl/knowledge/references/okf-specification
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
sources:
  - resource: docs/architecture.md
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-semantic-profile-of-okf
    excerpt: LOKF is a **semantic profile of OKF**
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-stay-permissive
    excerpt: "**Stay permissive.** A consumer never rejects a concept for a missing optional field, an unknown `type`, an unknown key or a broken link."
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-lokf-valid-okf
    excerpt: Every LOKF bundle is also a valid OKF bundle
---

# Overview

OKF is the specification that LOKF profiles.[^librarian-skill-semantic-profile-of-okf] Its defining trait is permissiveness: a consumer must not reject a bundle for missing optional fields, unknown types, unknown keys, or broken cross-links.[^librarian-skill-stay-permissive] Every LOKF bundle is also a valid OKF bundle.[^librarian-skill-lokf-valid-okf]

[^librarian-skill-semantic-profile-of-okf]: skills/ktl-librarian/SKILL.md, the opening paragraph
[^librarian-skill-stay-permissive]: skills/ktl-librarian/SKILL.md, Golden Rule 7
[^librarian-skill-lokf-valid-okf]: skills/ktl-librarian/SKILL.md, the Scope note
