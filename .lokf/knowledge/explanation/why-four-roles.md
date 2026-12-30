---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/why-four-roles
title: Why four skill roles rather than one skill
description: Why the work is split into four skills, sidecar, librarian, curator and docent, named for the library and museum professions and run first in order and then as a loop, beside a fifth role that is not a skill (the registrar) and two optional skills beside the roles (ktl-prose, and ktl-website, which publishes the bundle).
genre: explanation
resource: docs/architecture.md
sources:
  - resource: docs/architecture.md
    id: architecture.md
    excerpt: The **librarian** records *facts about the repository*, never verdicts about truth. The **curator** records *judgements a person made*, never facts it derived.
  - resource: docs/architecture.md
    id: architecture-docent-visitors
    excerpt: the role the poem leaves implicit, because the collection exists for its visitors
  - resource: docs/architecture.md
    id: architecture-deterministic-tools
    excerpt: a check gives the same answer every time, which neither the librarian nor the curator can promise
  - resource: docs/cast/sidecar.md
  - resource: docs/cast/curator.md
  - resource: docs/cast/prose.md
  - resource: docs/cast/website.md
  - resource: skills/ktl-sidecar/SKILL.md
    id: sidecar-skill-runs-once
    excerpt: "**This skill** runs **once**, to create `.lokf/` or to **repair** a missing or broken sidecar file (anything in the Step 1/5 tables). It never authors real concepts."
  - resource: skills/ktl-sidecar/SKILL.md
    id: sidecar-skill-model
    excerpt: a small/mid-tier model is enough here
  - resource: skills/ktl-librarian/SKILL.md
  - resource: skills/ktl-docent/SKILL.md
  - resource: docs/three-lines.md
    id: three-lines.md
    excerpt: "Maker and checker: the agent cannot vouch, and the person does not derive."
  - resource: docs/obsidian.md
generated:
  by: process:ktl-librarian
  at: "2026-12-30T03:12:54Z"
  revision: "cc2df04809fffe777b4d3a88b9baba58d2aaf984"
status: draft
about:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
  - https://w3id.org/ktl/knowledge/playbooks/ktl-docent-skill
references:
  - https://w3id.org/ktl/knowledge/glossary/trust-label
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/why-a-registrar-role
  - https://w3id.org/ktl/knowledge/playbooks/ktl-prose-skill
  - https://w3id.org/ktl/knowledge/explanation/three-lines-of-defence
verified:
  - by: process:ktl-librarian
    at: "2026-12-26T22:47:58Z"
  - by: human:noelmcloughlin
    at: "2026-10-19T20:46:38Z"
  - by: human:noelmcloughlin
    at: "2026-11-13T14:56:10Z"
    revision: "38892f8d2d5af8495e2b17d503f1f6dba9fd45ba"
stale_after: 2027-11-13
---

# Overview

The work is split so that the agent that derives a claim is not the one that vouches for it. `docs/three-lines.md` calls the two sides maker and checker: "the agent cannot vouch, and the person does not derive".[^three-lines.md] The librarian is the maker. It records facts about the repository, never verdicts about truth. The curator is the checker. A named person decides, and the skill records that judgement, never a fact it derived.[^architecture.md]

The other two skills stand outside that pair, each for a different job.

The docent is there for the reader. `docs/architecture.md` calls it "the role the poem leaves implicit, because the collection exists for its visitors".[^architecture-docent-visitors] It sits where the reader does and is read-only on the bundle. It reports a miss or a disagreement to the librarian as untrusted input.

The sidecar installs the tools and the gate. Two things set it apart from the librarian. It runs once, or again to repair a file, and never writes a real concept, while the librarian runs often to write them.[^sidecar-skill-runs-once] Its skill says a small or mid-tier model is enough, since it copies templates and fills in placeholders, and calls the librarian "the opposite case".[^sidecar-skill-model]

Programs play a fifth role, the registrar: "a check gives the same answer every time, which neither the librarian nor the curator can promise".[^architecture-deterministic-tools]

The architecture page names five roles, and four of them are skills. Its section is "Four skills, three lines of the poem", after the three lines of Amy Lowell's *The Congressional Library* it opens with. The fifth role, the **registrar**, is not a skill. It is the `lokf` toolkit, CI's gate, `knowledge-apply.sh` at the librarian's desk and `knowledge-report.sh` at the reader's desk and the curator's ([why a registrar role](why-a-registrar-role.md)). In Obsidian, where there is no CI, the optional KTL Registrar plugin does the registrar's work, checking each record as it is typed.

The page also names a fifth skill, which is not a role: `ktl-prose`, the librarian's copy editor, which rewords what an agent wrote, in plain English, before a person confirms it. It changes the wording and never a fact, and it is optional. Its own page, `docs/cast/prose.md`, says it never changes frontmatter, or a concept a person wrote or confirmed ([ktl-prose skill](../playbooks/ktl-prose-skill.md)).

The page names a sixth skill too, `ktl-website`, which builds a website for the bundle, with a page per concept and its trust label. This repository's site is the template's first copy. It is optional, like `ktl-prose`. Its own page, `docs/cast/website.md`, adds a health page, a knowledge graph and search by trust and type, and a workflow that publishes the site to GitHub Pages ([ktl-website skill](../playbooks/ktl-website-skill.md)).

Each skill takes one line of the poem, or the role the poem leaves implicit. The page's table says how often each runs, and each role has a page of its own under `docs/cast/`:

- **Sidecar** *lays the network*, once: installs `.lokf/`, a dot-folder beside the code like `.git/`, kept out of the project's build. Its own page says it also writes the `knowledge_bundle` link beside it, and runs again only to repair a file.
- **Librarian** *binds it into order*, often, including on a schedule: derives concepts from the repository with their sources, classifies and relates them, and hands off for review. Like a real librarian it catalogues without vouching: facts about the repository, never verdicts about truth.
- **Curator** *holds the scales*, a little, regularly: a person's assistant that shows what needs a look, puts the source next to the claim, and records the person's verdict. Curator is the museum sense (the one who authenticates, weighs provenance and decides what goes on exhibit), not the data-management sense, which is the librarian's job. The curator is always a person, and the skill and the plugin that carry the name do not reach a verdict of their own.
- **Docent** *guides the visitors*, whenever anyone asks: answers from the bundle with each concept's trust label, and records what the bundle missed for the librarian's next run. Like a real docent it explains the exhibition without moving anything on the shelves: read-only on the bundle.

On a fresh repository they run in order: sidecar, then librarian filling the bundle with drafts, then curator, where a person turns drafts into confirmed knowledge. After that it is a loop: the librarian refreshes on a schedule, readers report what the bundle missed, and the curator reviews what is new or changed.

In the three lines of defence that regulated industries use, the librarian and the curator are the first line, the registrar the second, and the bundle holds the evidence a third line would need ([three lines of defence](three-lines-of-defence.md)).

Each handoff is written down:

- the pen marks what the librarian creates `status: draft`;
- a curator's `verified` event by a `human:` actor confirms it;
- the librarian consumes the docent's `.lokf/feedback.md` entries on its next run.

[^three-lines.md]: docs/three-lines.md, the *First* row of the table
[^architecture.md]: docs/architecture.md, *Four skills, three lines of the poem*
[^architecture-docent-visitors]: docs/architecture.md, the *Docent* row of the table in *Four skills, three lines of the poem*
[^architecture-deterministic-tools]: docs/architecture.md, *The fifth role, which is not a skill*
[^sidecar-skill-runs-once]: skills/ktl-sidecar/SKILL.md, *Scope*
[^sidecar-skill-model]: skills/ktl-sidecar/SKILL.md, the *Model* note

## Open questions

- 2026-12-30, human:noelmcloughlin: sent back. The concept gives a reason for separating the librarian from the curator, and for the registrar. For the sidecar and the docent it still says what they do, not why each is a separate role. The nearest reason is in `docs/architecture.md`, which calls the docent "the role the poem leaves implicit, because the collection exists for its visitors". The concept does not quote that.
