---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/domain-vocabularies
title: "When the built-in vocabulary stops fitting: domain vocabularies"
description: "How a bundle in a specialised or regulated domain goes beyond LOKF's core classes: the signs a domain vocabulary is due, a LinkML file importing LOKF's, kept in `.lokf/schema/`, named by one `schema` variable in the sidecar's justfile and checked with `lokf validate --schema`, a copy adapted there from a LinkML project's domain schema, the `catalogue.yaml` the sidecar ships for a bundle that federates other bundles, reusing a domain's own schema such as the AI Risk Ontology through `lokf adapt`, the Microsoft 365 identity shape held in reserve, and who raises, decides and applies it."
genre: explanation
resource: skills/ktl-curator/references/domain-vocabularies.md
sources:
  - resource: skills/ktl-curator/references/domain-vocabularies.md
    id: domain-vocabularies-m365-reserve
    excerpt: Nothing writes such a verdict yet (a Copilot curator needs a write action that does not exist) and nothing checks one (the gate reads `human:` only), so no schema is built.
  - resource: skills/ktl-curator/references/domain-vocabularies.md
    id: domain-vocabularies-m365-shape
    excerpt: It carries an `assurance` from `attested`, `delegated-me`, `directory-lookup`, `platform-history`, `unverified` and `anonymous`, and a revision as the item's `etag` plus a content digest. Its `by:` sits under a scheme of its own, `entra:<tenant>/<object>`, so a reader never mistakes it for a forge login.
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-closed-classes
    excerpt: "**Every class is closed.** A concept fails its class on any key the class does not declare, so a built-in class plus one key of your own is not valid."
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-exact-type
    excerpt: "**`type` names the class exactly.** Each class's schema pins `type` to its own name"
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-folder
    excerpt: "Every file of the vocabulary goes in that folder: this copy, the domain vocabulary and each file it imports."
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
    id: domain-vocabulary-root-file
    excerpt: "The line names the root: the file whose imports reach `lokf` and every other file, directly or in turn."
  - resource: skills/ktl-sidecar/templates/justfile
  - resource: docs/architecture.md
    id: architecture-fixed-taxonomy
    excerpt: LOKF supplies "a fixed taxonomy of concept types", which OKF leaves to the producer.
references:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
  - https://w3id.org/ktl/knowledge/references/linkml
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/three-lines-of-defence
  - https://w3id.org/ktl/knowledge/playbooks/docent-in-m365-copilot
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
generated:
  by: process:ktl-librarian
  at: "2026-12-30T03:02:44Z"
  revision: "cc2df04809fffe777b4d3a88b9baba58d2aaf984"
status: draft
verified:
  - by: human:noelmcloughlin
    at: "2026-11-12T20:37:20Z"
    revision: "12d91cac03649375c1a0a547cfb4d5987f20c558"
  - by: process:ktl-librarian
    at: "2026-12-26T22:47:58Z"
  - by: human:noelmcloughlin
    at: "2026-11-14T13:03:09Z"
    revision: "a59f341512edc066c35ae85005e11a47ece3719a"
  - by: human:noelmcloughlin
    at: "2026-12-26T00:13:17Z"
    revision: "69ed2587c16c7b4dca97150e72c42e6bdf221ae3"
stale_after: 2028-12-26
---

# Overview

LOKF has a small vocabulary, which keeps bundles portable: a short list of classes, the typed relations and a handful of trust fields. `docs/architecture.md` says that LOKF supplies "a fixed taxonomy of concept types", which OKF leaves to the producer.[^architecture-fixed-taxonomy] It also says that a domain whose concepts stop fitting it extends the vocabulary, so its own types are checked rather than tolerated.

Two skill references cover the subject. `ktl-curator`'s `references/domain-vocabularies.md` says when a domain vocabulary is due, who decides, and what shape is held in reserve for Microsoft 365. `ktl-librarian`'s `references/domain-vocabulary.md` is the recipe: where the files live and how the check works.

**The signs.** A domain vocabulary is due when any of these holds:

- The curator's *vocabulary fit* line keeps growing. It counts concepts whose `type` is outside the known classes. Golden Rule 7 tolerates such a type, but its meaning is not agreed.
- Concepts gain many producer-defined keys, such as `dosage`, `jurisdiction` or `failure_mode`, that no validator checks.
- The domain is one where a wrong or ambiguous field has consequences: medicine, law, finance, safety engineering, anything regulated.

**How it works.** The bundle keeps the OKF and LOKF mechanics and gains a domain vocabulary: a LinkML file of its own that imports LOKF's, checked with `lokf validate --schema <file>`. `ktl-librarian`'s recipe gives two rules that shape the file:

- "Every class is closed."[^domain-vocabulary-closed-classes] A concept fails on any key its class does not declare, so a built-in class plus an extra key is not valid. Subclass the built-in (`is_a: Reference`) and declare the key, or add a class of your own (`is_a: Concept`).
- "`type` names the class exactly."[^domain-vocabulary-exact-type] A record of a subclass writes the subclass name, not the parent's.

**Where it lives.** `ktl-librarian`'s recipe puts every file of the vocabulary in `.lokf/schema/`: a pinned copy of `lokf.yaml`, the domain vocabulary and each file it imports.[^domain-vocabulary-folder] The folder may hold several files, in subfolders too. One variable, `schema`, in the sidecar's justfile names the root: the file whose imports reach `lokf` and every other file, directly or in turn.[^domain-vocabulary-root-file] The `lokf-validate`, `lokf-check-refs`, `lokf-convert` and `lokf-serve` recipes pass it as `--schema`, and the registrar, librarian and release workflows run those recipes.

A *domain schema* is a different file. It models a domain, and it stays in the LinkML project that owns it, in the host's repository or another. In the host's repository its folder is `src/<slug>/schema/` for a project at the root, or `.linkml/src/<slug>/schema/` for a sidecar. The linkml-sidecar skill installs either. The librarian runs `lokf adapt` on a published release of the schema and puts the copy in `.lokf/schema/`. The `schema` variable names the copy, never the project's own file. Until it does, a `.lokf/` beside a schema project is a bundle about the repository.

The two Obsidian plugins are told the new classes through their *Known LOKF types* setting. Neither plugin can read the schema itself.

When the `lokf` floor moves, or `.lokf/uv.lock` pins another `lokf` release, the pinned `lokf.yaml` is copied again from the installed package in the same change, and `just lokf-validate` is run again. A sync makes that copy by itself. The preflight's `core` line warns when the copy and the lock differ.

The sidecar already depends on `lokf[build]`, so the LinkML generators are installed and a domain vocabulary costs one file. When the classes it needs amount to a model of the domain, write that model as a domain schema, in a LinkML project of its own with lint, tests and a docs site. The linkml-sidecar skills install such a project at the root of a new repository, beside the bundle, or around a schema the repository already holds.

`convert`, `query`, `serve` and `export` take `--schema` as `validate` does, so the graph names each class and slot the vocabulary declares under its own IRI. A key that is not declared in any schema still projects in LOKF's namespace. An undeclared type projects as `lokf:Concept`, with the name kept in `schema:additionalType`.

The sidecar includes one domain vocabulary: `catalogue.yaml`, in ktl-sidecar's templates, for a bundle whose concepts are other bundles. The curator's `domain-bundle.md` is its page, and `ktl-librarian`'s recipe points a domain bundle at both.

**When the domain already has a schema**, reuse it. For AI governance, `ktl-curator`'s page names IBM AI Atlas Nexus's [AI Risk Ontology](https://ibm.github.io/ai-atlas-nexus/ontology/), a LinkML schema covering risks, controls, obligations, taxonomies, incidents and evaluations. It also names [ai-linkmo](https://github.com/noelmcloughlin/ai-linkmo) as a reference implementation over it, with a LOKF sidecar beside it. Which schema to adapt, if any, is the team's call.

A domain vocabulary imports the copy of a published domain schema that `lokf adapt` makes, never the schema itself. LinkML merges every imported name into one namespace without a warning and keeps the last definition, so the schema's own `id`, `type`, `name` or `Person` would replace LOKF's. The `adapt` command changes three things in the copy:

- It replaces the schema's identifier and type slots with LOKF's.
- It renames every other shared name and keeps its IRI.
- It re-roots the schema's top classes on `Concept`, so a concept can name them as its type.

A host may import more than one such copy through a composite domain vocabulary. The `schema :=` line names the composite, and the release attaches it as one file with the copies merged in.

A published schema usually lacks the bundle's half: who encoded a record, from which edition, who confirmed it, and when to look again. Whether those fields belong on the domain's own records is left to the domain's owners and to OKF as it evolves.

**A shape held in reserve: Microsoft 365 provenance.** `ktl-curator`'s page records this one. A host whose curators work in Microsoft 365 Copilot rather than a forge does not have a `gh` login or a signed commit to stand behind a `human:` verdict. Nothing writes such a verdict yet, because a Copilot curator needs a write action that does not exist. Nothing checks one either, because the gate reads `human:` only. So no schema is built.[^domain-vocabularies-m365-reserve] The page records the shape so that the decision is not made twice:

- a subclass of the verification event carrying `tenant_id` and `object_id`, the Entra tenant and user object;
- an `assurance` level: `attested`, `delegated-me`, `directory-lookup`, `platform-history`, `unverified` or `anonymous`;
- a revision as the item's `etag` plus a content digest;
- `by:` under a scheme of its own, `entra:<tenant>/<object>`, so a reader never mistakes it for a forge login.[^domain-vocabularies-m365-shape]

The shape waits for the curator's write path.

A domain vocabulary may bind a slot to an external code list, such as SNOMED CT. Neither LOKF's schema nor `lokf validate` checks that the term still exists. `linkml-term-validator` can, as an additional, optional gate. When it cannot reach the ontology service, treat that as a result of its own that does not pass.

**Roles stay as they are.** The curator raises the question, as a report line and a conversation. The team decides whether a domain vocabulary, a small piece of governed software, is worth owning. The librarian applies it. Until then a misfit concept is still knowledge, just not yet checkable knowledge, since the spec says consumers MUST NOT reject unknown types. It is also still outside what `lokf validate` checks, so the registrar gate stays red.

[^architecture-fixed-taxonomy]: docs/architecture.md, the paragraph on KTL as an OKF runtime
[^domain-vocabulary-closed-classes]: skills/ktl-librarian/references/domain-vocabulary.md, *What the validator expects*
[^domain-vocabulary-exact-type]: skills/ktl-librarian/references/domain-vocabulary.md, *What the validator expects*
[^domain-vocabulary-folder]: skills/ktl-librarian/references/domain-vocabulary.md, step 1 of *The recipe*
[^domain-vocabulary-root-file]: skills/ktl-librarian/references/domain-vocabulary.md, step 4 of *The recipe*
[^domain-vocabularies-m365-reserve]: skills/ktl-curator/references/domain-vocabularies.md, *A shape held in reserve: Microsoft 365 provenance*
[^domain-vocabularies-m365-shape]: skills/ktl-curator/references/domain-vocabularies.md, *A shape held in reserve: Microsoft 365 provenance*

## Open questions

- 2026-12-30, human:noelmcloughlin: sent back. Refresh this concept from its sources. Check three parts against them and make the concept say the same: where the vocabulary lives (`.lokf/schema/`), the Microsoft 365 shape, and how it works ("Every class is closed", "`type` names the class exactly"). Quote the correct skill reference for each, from ktl-curator, ktl-librarian or both.
