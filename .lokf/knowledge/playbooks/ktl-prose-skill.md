---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-prose-skill
title: ktl-prose skill
description: The librarian's copy editor. It rewords the body of a concept an agent wrote, in plain English, before a person confirms it, changing the wording and never a fact or a frontmatter byte, and its script proves that only the wording changed.
genre: how-to
resource: skills/ktl-prose/SKILL.md
sources:
  - resource: skills/ktl-prose/SKILL.md
    id: prose-skill-split-40-150
    excerpt: Split a sentence past 40 words and a paragraph past 150
  - resource: skills/ktl-prose/references/rules.md
    id: prose-rules-thirteen-before-after
    excerpt: It gives each rule with a before and an after, says why the rule holds, and says when it gives way. ... Two sections apart from the thirteen say what a concept's genre asks, and where a line ends in the source.
  - resource: skills/ktl-prose/references/limits.md
  - resource: skills/ktl-prose/references/sources.md
  - resource: skills/ktl-prose/references/other-files.md
  - resource: skills/ktl-prose/references/young-readers.md
  - resource: skills/ktl-prose/scripts/prose-check.py
  - resource: docs/architecture.md
    id: architecture-fifth-skill-prose
    excerpt: The fifth skill, which is not a role ... It changes the wording and never a fact, and it is optional
  - resource: CHANGELOG.md
  - resource: skills/ktl-prose/assets/voa-word-book.txt
references:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
  - https://w3id.org/ktl/knowledge/policies/threat-model
dependsOn:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
definedBy:
  - https://w3id.org/ktl/knowledge/references/agent-skills-specification
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:12bafc9f89426847f64f225e6f82f835b116dd343a0db93d287bc943d9034bf4"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
---
# Overview

A museum edits its labels before the exhibition opens. `ktl-prose` does that for the `.lokf/` knowledge bundle: it rewords what the librarian wrote, in plain English, before a person confirms it. It changes the wording and never a fact. A curator can only confirm a claim they can read. The skill is a copy editor, not an author. The librarian stays the maker of every concept it derived, so `generated` keeps naming it and keeps its `revision`, and `log.md` and git record the rewording. The architecture page calls it the fifth skill, which is not a role, and says it is optional.[^architecture-fifth-skill-prose]

# The rules

`references/rules.md` gives thirteen rules, each with a before and an after.[^prose-rules-thirteen-before-after]

1. Put the actor first and the verb early.
2. Give every sentence a verb.
3. Keep one idea to a sentence and one topic to a paragraph, and split a sentence past forty words or a paragraph past 150.[^prose-skill-split-40-150]
4. Say the step, then the reason.
5. Do not use a dash as punctuation.
6. Turn a long aside into a sentence of its own.
7. Turn a run of conditions into a list.
8. Use the same word for the same thing.
9. Choose the plain word, say literally what happens, and keep each technical term exact.
10. Cut words, and sentences, that carry nothing.
11. Say what is, and what to do.
12. Open each page by saying who it is for.
13. Report what you cannot fix.

`references/rules.md` also gives a method for a paragraph with two topics, the rule before its exception, pointing words as names, and the quiet figures of motion. It names the dead sentence, which repeats what the page already says or gives a reason the reader can supply, and "either way" with no alternatives the reader can find. It also names two cases only the author can settle: a quantity no source on the page gives, and a phrase that stands for a list the text never gives (`CHANGELOG.md`).

A last section of `references/rules.md`, apart from the thirteen, says where a line ends in the source. In the bundle that is one line for each paragraph and each list item, as ktl-librarian writes it. Outside the bundle the host's layout holds: one line per paragraph, one sentence per line, or a fixed column. A file's layout changes only when the person asks.

# Which concepts it may reword

It rewords only a body an agent wrote that no person has confirmed. It never rewords:

- `index.md`, `log.md` or `diataxis.md`;
- a concept whose `generated.by` starts `human:`;
- a concept with a `human:` event under `revised`;
- a concept with a `human:` event under `verified`;
- a retired concept;
- a concept with a current `refuted` event, which is one that a later edit has not ended;
- a concept whose frontmatter the script cannot read.

A concept with no `generated.by` is reworded only when a person names it. Naming a confirmed concept does not unlock it, because a confirmation is a person's time spent against a source and a rewording must not spend it. Such an edit would also leave the concept reading as confirmed, and `knowledge-conventions.sh` fails it under its rule 13.

# What a rewording never changes

- A fact, a name, a number, a command or a piece of code.
- A link target, a wikilink, or a heading.
- Text in quotation marks.
- An RFC 2119 keyword, or the strength of an instruction.
- Any byte of frontmatter.
- The `lokf:related` region, the `## Open questions` section, and every fenced block.

# Steps

0. **Preflight**: run the preflight and the conventions script first. The skill never opens `.lokf/feedback.md`.
1. **Report**, always and read-only. `prose-check.py --bundle .lokf/knowledge` says which files may be reworded. The style checks `dash`, `long`, `paragraph`, `sentences` and `words` run over those, with `unseen` for a character no reader sees. `sentences` reports a paragraph of more than eight sentences, and the listed words include "outright" and "at all". Under rule 11 the words also include "stops without", which states a need as what happens without the thing; the script skips it before "notice", "warning" or a word ending in "ing". Rule 11 also asks for a negative on its verb, so the script reports "adds no rule" and suggests "does not add a rule". It leaves "has no" and "there is no" alone. The script runs through `uv run`, or a python3 of 3.11 or later, never bare `python`. Then the agent reads every one of those files, cleared or not. Only a reader sees a late verb, a reason before its step, two names for one thing, a figure the script does not list, a sentence the page already says, or a count only the author knows. The report quotes in full every sentence the agent would cut, so that the person answers once.
2. **Reword**, only in a live session on a request addressed to the skill. Keep the earlier text, work one file at a time, change the wording only, lay out what it rewords the way the file's project does, and leave what cannot be fixed.
3. **Check** what a script can, with `prose-check.py --against HEAD` or `--before <copy>`. A finding names something a rewording never changes, such as a number, a link, a code span or a claim that turned over, and the agent undoes it. A note asks the agent to look again, and never changes the exit status. `references/limits.md` lists every finding and note, and what no script sees.
4. **Log** one **Prose** line in `log.md`.
5. **Hand off** a change scoped to `.lokf/`. Give the counts before and after, the words before and after from the script's `OK` line, each sentence left alone, each concept skipped, each note the script gave with the decision on it, and what no script proved: that the meaning held. End with a **For the CURATOR** section.

The comparison stops a sentence that turned over: a word given way to its opposite, such as `enabled` to `disabled`, or a negative gained or lost with every other word in place. It reads a list item and a table row as a sentence each (`CHANGELOG.md`). It also stops a word given way to the same word with a negating prefix, such as `confirmed` to `unconfirmed`, and one number word given way to another. It stops two runs of words that changed places, and a number, a link or a code span that changed places with one in another sentence or row.

A note gives the line where it can. `strength` names a word of strength that came or went, `word` one word that gave way to another, `order` the same words in a new order, and `link-text` a link whose words changed. `page-words` lists the words the page lost and gained, and `sentence-gone` marks a sentence few of whose words came through. A pass says that what the script reads came through, not that the meaning held. `references/sources.md` holds where the rules come from, and what the sources say about line breaks.

# Outside the bundle

The bundle is where the skill works. A person may still name another Markdown file. `references/other-files.md` says what never to touch, such as the released sections of a changelog unless the person asks, how to list the concepts derived from that file, and what a rewording costs them. It also says how to find the host's layout.

The script reads a script too. Given a `.sh`, `.bash`, `.py`, `.yaml`, `.yml` or `.toml` file, or a justfile, it reads the `#` comments and, in Python, the docstrings, each block of comment lines as a paragraph. It never reads the code. `references/other-files.md` makes the block a change touches, not the lines it adds, the unit of a comment review. The script also reads a comment's layout as a person does. It reads a table of options row by row, and does not read a command after a colon or a `Usage` line. `--against` compares a script as its comments.

# Younger readers

A text for a younger reader is a retelling, not a rewording. It leaves detail out and explains terms, so it is a new file. In the bundle, ktl-librarian writes it and this skill checks it. Outside the bundle, this skill writes it beside a file a person names, such as `README.en-simple.md` beside `README.md`. It adds one sentence to the original that points to it.

A pass for dyslexic readers is a rewording at tighter limits. `references/young-readers.md` gives the two bands of age, 8 to 12 and 13 to 18, and the pass for dyslexic readers, with the limits of each. The script supports the work:

- `prose-check.py --audience 8-12`, `13-18` or `dyslexia` sets the band's limits, counts the sentences in each paragraph, and notes the page's Automated Readability Index. A page that opens "This page is for readers aged 13 to 18." is held to that band with no flag.
- Under a band, the script reports `i.e.`, `vs`, `cf.`, `etc.` and `via`. It also notes the words a page uses that the VOA Learning English word book does not hold. The word book is in the public domain and sits in the skill's `assets/` folder with its credit.
- `--derived-from ADULT YOUNG` reports a number, link, code span, quotation, HTML tag or fenced block that the retelling holds and the text it retells does not, and notes what it left out.
- `--bundle` reports the band the curation policy's `Younger readers:` line declares, as `audience: 8-12`, or `audience: none declared`.

[^architecture-fifth-skill-prose]: docs/architecture.md, *The fifth skill, which is not a role*
[^prose-rules-thirteen-before-after]: skills/ktl-prose/references/rules.md, the opening paragraph
[^prose-skill-split-40-150]: skills/ktl-prose/SKILL.md, rule 3 of the rules list
