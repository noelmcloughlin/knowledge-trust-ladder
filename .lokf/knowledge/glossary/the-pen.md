---
type: GlossaryTerm
id: https://w3id.org/ktl/knowledge/glossary/the-pen
title: The pen
description: "The name for `knowledge-apply.sh`, the only way ktl-librarian writes the bundle: it applies the operations in `.lokf/patch.yaml`, stamps `generated`, keeps the index in step, and refuses a `human:` actor."
definition: The name the docs give `knowledge-apply.sh`, the script through which ktl-librarian writes every change to the bundle. The librarian describes each change as an operation in `.lokf/patch.yaml`, and the pen checks every operation and writes the files, or writes nothing.
genre: reference
resource: skills/ktl-sidecar/templates/scripts/knowledge-apply.sh
sources:
  - resource: docs/architecture.md
  - resource: docs/how-it-works.md
    id: how-it-works-pen-name
    excerpt: "`knowledge-apply.sh` applies it, and is called *the pen* because the librarian writes the bundle only through it."
  - resource: docs/how-it-works.md
    id: how-it-works-four-writers
    excerpt: "Four writers change the bundle, each in one way only, and programs check every write: the agents that derive concepts, the curator, the copy editor `ktl-prose` and the KTL Registrar plugin."
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-feedback-ten-per-patch
    excerpt: which the script moves out of feedback.md; ten to a patch at most
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-exit-code-2
    excerpt: "`2`: no bundle, no patch file, a file that is not YAML, a `--handoff` file that cannot be written, or no runner"
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-retired-successor-keys
    excerpt: "`set` or `unset` carrying `isReplacedBy`, `superseded_by` or `relations`, in any letter case, on a concept a person retired: its successor is that person's word;"
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-long-body
    excerpt: After an apply, or a dry run, the script names each concept whose body a `create`, a `patch` or a `rewrite` leaves over 32768 bytes, with its size. It does not refuse the operation.
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-refutations-it-ends
    excerpt: After an apply, or a dry run, the script names each concept whose refutation the patch ends, with who refuted it and the day. Any edit ends a refutation, so check that yours answers its `reason`.
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
  - https://w3id.org/ktl/knowledge/explanation/why-a-registrar-role
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "accedfcde60fc494b7cb97388d2e8ca1539ccf2f"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-26T22:47:58Z"
---

# Overview

*The pen* is the name the docs give `knowledge-apply.sh`.[^how-it-works-pen-name] ktl-librarian never edits a file under `.lokf/knowledge/` by hand. It describes each change as an operation in `.lokf/patch.yaml`, and the pen checks every operation and writes the files, or refuses the whole file.

The pen:

- stamps `generated` from the clock;
- keeps a concept's `description` equal to its two index bullets;
- files each line in `log.md`;
- removes a frontmatter key with `unset`, and gives a concept another class with `retype`, keeping its id, its body and its index bullets;
- writes another `revision` on the librarian's own records with `repin`, once a rebase, an amend or a squash has replaced the commit, or a first one where those records have none, and changes no day, no text and no person's event;
- runs `lokf validate` on every concept a patch would write, with `--dry-run` too, when `.lokf/.venv` holds the toolkit;
- names each concept that the patch edits and a current `refuted` event records as wrong, with who refuted it and the day, since any edit ends a refutation;[^patch-md-refutations-it-ends]
- names each concept whose body a `create`, a `patch` or a `rewrite` leaves over 32768 bytes, with its size, and does not refuse the operation;[^patch-md-long-body]
- moves a feedback entry the librarian handled into `.lokf/questions.md`, ten to a patch at most.[^patch-md-feedback-ten-per-patch]

It refuses a `human:` actor, a rewrite of text a person wrote, and the deletion of a concept a person confirmed, refuted or left a note on. It also refuses a patch after which any concept it writes would hold a person's record other than the one the file held. That record is each mapping whose `by` names a person, under any key and with every key it holds, so an exclusion a person decided keeps its `resource` and `reason`. It is also each person's note, with the indented lines under it and in the order the file held.

The pen also refuses a `question` or a `delete` on a concept a person retired, one with `status: deprecated`, and a `set` or `unset` that touches its `isReplacedBy`, `superseded_by` or `relations`, since its successor is that person's word.[^patch-md-retired-successor-keys] It refuses a `log` line that starts with `**Curation**` or `**Deprecation**`, the two lines ktl-curator writes for a person. It refuses a path that is `index.md` or `log.md`.

The pen keeps the keys it stamps, such as `status` and `verified`, in any letter case. One spelling in other letters passes: a slot that the domain vocabulary declares in exactly those letters on the concept's class, as a published schema's `Status` is, with a value that names no person. With a folder's last concept, the pen removes the folder's section in the root index, its `index.md` and the folder itself, unless another index links the folder.

In the scheduled run, the wrapper applies the patch file after the agent has finished, and refuses a run in which the agent changed any other file. In the agent's step the pen only checks the patch: the wrapper sets `KNOWLEDGE_PEN_DRY_RUN_ONLY`, so a run without `--dry-run` exits 2 and leaves the patch file for the wrapper. A patch may also carry `handoff`, up to ten lines for the person reviewing the change, in the librarian's own words. The pen holds each to one line of printable text and writes none of it to the bundle. The scheduled pull request shows them under *From the librarian*.

The pen exits 0 when it applied the patch, or with `--dry-run` would apply it. It exits 1 with its findings, and writes nothing. It exits 2 when there is no bundle, no patch file, a file that is not YAML or no runner, and on a run without `--dry-run` in the agent's step of a scheduled run.[^patch-md-exit-code-2]

The pen is the librarian's only way to write the bundle, and the bundle has three other writers, as `docs/how-it-works.md` says.[^how-it-works-four-writers] A person writes the curator's verdicts through ktl-curator or the KTL Curator plugin. ktl-prose rewords the body of a concept that an agent wrote and no person confirmed. The KTL Registrar plugin writes a `<!-- lokf:related -->` block into a concept's body, and the root `diataxis.md`. The docent does not write in the bundle. The architecture page names the pen as the registrar for the librarian.

[^how-it-works-pen-name]: docs/how-it-works.md, the librarian's bullet under Who writes the bundle, and what checks it
[^how-it-works-four-writers]: docs/how-it-works.md, the first paragraph under Who writes the bundle, and what checks it
[^patch-md-feedback-ten-per-patch]: skills/ktl-librarian/references/patch.md, the comment on `from_feedback` in the format block
[^patch-md-exit-code-2]: skills/ktl-librarian/references/patch.md, the `2` bullet under Exit codes

[^patch-md-retired-successor-keys]: skills/ktl-librarian/references/patch.md, the refusal on a concept a person retired

[^patch-md-long-body]: skills/ktl-librarian/references/patch.md, *A long body* under What the script does for you
[^patch-md-refutations-it-ends]: skills/ktl-librarian/references/patch.md, *Refutations it ends* under What the script does for you
