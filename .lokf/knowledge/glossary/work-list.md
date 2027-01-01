---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/work-list
title: Work list
description: "What `knowledge-report.sh worklist` prints for ktl-librarian before each refresh, from frontmatter and git, in paths, dates and sizes only: the concepts whose sources moved since they were derived or last checked, the notes a person left and the librarian's own open questions. It also counts the reader feedback that waits."
definition: The list `knowledge-report.sh worklist` computes from frontmatter and git, which ktl-librarian starts every refresh from.
genre: reference
resource: skills/ktl-librarian/SKILL.md
sources:
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-source-moved
    excerpt: A source moved when the newest commit holds other content for it than the commit that recorded your stamp or the latest check. For a scheduled run's stamp, that is the commit it read.
  - resource: docs/how-it-works.md
    id: how-it-works.md
    excerpt: the concepts whose sources or bodies moved since their last stamp, ordered by history and never by a clock
  - resource: docs/how-it-works.md
    id: how-it-works-refuted-and-long-body
    excerpt: and each concept its work list names as refuted ... The librarian's work list names each concept whose body is over 32 KiB, which is how it finds a concept to split.
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
  - https://w3id.org/ktl/knowledge/glossary/librarian
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:5b0aac6e7917b4225cc9613bc8d2670e22fc0973a6a14283d30942a311a4fcb9"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T20:18:06Z"
---

# Overview

ktl-librarian starts every refresh from the **work list**, which `bash .lokf/scripts/knowledge-report.sh worklist` prints. A program has already found which concepts' sources moved since they were derived or last checked, which notes a person left, and which of those a later confirmation answered. It counts the reader entries that wait and names the concepts readers keep asking about, in paths, dates and sizes only.

A source moved when the newest commit holds other content for it than the commit that recorded the [librarian](librarian.md)'s stamp or the latest check. For a scheduled run's stamp, that is the commit the run read.[^librarian-skill-source-moved] `docs/how-it-works.md` says a run is bounded: the librarian starts from the work list, which lists the concepts whose sources or bodies moved since their last stamp, ordered by history and never by a clock.[^how-it-works.md] Its table of checks says each scheduled refresh starts from the excerpts their files no longer hold and the sources `knowledge-report.sh` finds have moved. The same script computes each trust label from the frontmatter on every read, for the docent's answers, the curator's report and the librarian's work list (`docs/how-it-works.md`).

The work list also names concepts as refuted, which means that a person or a program found them wrong, and the librarian re-derives each one. It names each concept whose body is over 32 KiB, which is how the librarian finds a concept to split.[^how-it-works-refuted-and-long-body]

[^how-it-works.md]: docs/how-it-works.md, *A run is bounded*, and the table under *Four levels of checking*

[^librarian-skill-source-moved]: skills/ktl-librarian/SKILL.md, step 1 of the steady-state refresh
[^how-it-works-refuted-and-long-body]: docs/how-it-works.md, *The librarian reads the verdicts first* and *What a person confirmed is retired, not deleted*
