# When the built-in vocabulary stops fitting

This page is for the **curator** and the team: it says how to tell that the core vocabulary has stopped fitting a bundle, and what a domain vocabulary involves.

LOKF has a small vocabulary: a short list of classes, the typed relations, and a handful of trust fields. That is enough for most repositories and is what keeps bundles portable. It is not enough forever.

## The signs

- The report's **vocabulary fit** line keeps growing. It counts concepts whose `type` isn't one of the core classes, tolerated as generic concepts (Golden Rule 7) but with no agreed meaning. Once a domain vocabulary is added to `just lokf-validate`, the line counts only what falls outside core *and* domain, and stops growing.
- Concepts sprout many producer-defined keys (`dosage`, `contraindication`, `jurisdiction`, `failure_mode`) that no validator checks and no other bundle understands.
- The domain is one where a wrong or ambiguous field has consequences: medicine, law, finance, safety engineering, anything regulated.

## What to do about it (loose guidance)

Keep the OKF/LOKF mechanics: one Markdown file per concept, frontmatter, the trust fields, the bundle-root header. Give the bundle a *domain vocabulary*: the classes and keys it needs beyond LOKF's, declared in a file of its own. LOKF's schema is written in [LinkML](https://linkml.io/linkml/), and a LinkML file can import another and add classes and slots. The same LinkML tooling then generates the JSON Schema, JSON-LD context, and SHACL shapes for the extended vocabulary. Check the [linkml](https://linkml.io) and [`lokf` project](https://github.com/nicholsn/lokf) for the supported extension path before designing one. Don't invent a mechanism. The path that exists today is `lokf validate --schema <file>` with a LinkML file that imports LOKF's. The recipe is the **librarian**'s [domain-vocabulary.md](../../ktl-librarian/references/domain-vocabulary.md).

## You already have the tooling

The scaffolded sidecar depends on `lokf[build]`. That `[build]` extra pulls in the `linkml` package: the full generator suite, not just the runtime. So a domain vocabulary does not need a new installation. From `.lokf/schema/`, where its files sit, with the vocabulary in `<slug>.yaml`:

```bash
uv run gen-json-schema <slug>.yaml > <slug>.schema.json   # what validators check
uv run gen-pydantic    <slug>.yaml > <slug>_models.py     # typed Python models
uv run gen-doc -d docs <slug>.yaml                        # browsable reference docs
uv run gen-shacl       <slug>.yaml                        # shapes for the projected graph
```

The same file serves the people who think in JSON, Python, or docs pages and the people who think in graphs. That is the point of writing it in LinkML rather than in any one of those. If your sidecar pins plain `lokf` without the `[build]` extra, add the extra rather than installing `linkml` separately, so the two stay version-compatible. When the classes you need amount to a model of the domain, write that model as a *domain schema*, in a LinkML project of its own with lint, tests and a docs site, and adapt it into the bundle. The [linkml-sidecar](https://github.com/lmodel/schema-sidecar) skills install such a project, at the root of a new repository or beside the bundle, or around a schema the repository already holds. A domain schema never imports LOKF: once it is published, `lokf adapt` writes the bundle's copy from it.

## When the domain already has a schema

Some regulated domains already have a domain schema, a LinkML model of their own. AI governance has the [AI Risk Ontology](https://ibm.github.io/ai-atlas-nexus/ontology/) from IBM AI Atlas Nexus, written independently of LOKF and with its own generated tooling. It covers risks, controls, obligations, taxonomies, incidents and evaluations. [ai-linkmo](https://github.com/noelmcloughlin/ai-linkmo) is a reference implementation over it, with a LOKF sidecar beside it. Where that is the case, do not re-describe the domain in classes of your own.

A domain vocabulary can bring that schema's classes in beside LOKF's and let a concept name a control or an obligation by the identifier the domain already uses. It imports the copy `lokf adapt` makes, never the schema itself, and a host may import more than one such copy. The **librarian**'s [Adapting a published schema](../../ktl-librarian/references/domain-vocabulary.md#adapting-a-published-schema) shows how, and the two rules that still apply because every class is closed.

Each copy is pinned to one release of its schema. Moving to a newer release is a change for a person to review, as moving the `lokf` floor is. Take the new release's copy, check it, and re-run `just lokf-validate`, since a renamed slot or class fails the concepts that use it.

The sidecar includes one domain vocabulary: `catalogue.yaml`, for a bundle that federates other bundles ([domain-bundle.md](domain-bundle.md)). The cost is unchanged: one file, generated by the `[build]` extra.

What such a schema usually lacks is the other half of a bundle's concern: who encoded a record, from which edition, who confirmed it, when to look again. OKF v0.2 defines those fields for documents, not for domain data. Whether they belong on a domain's own records is a question for the domain's owners and for the OKF specification as it evolves. A bundle does not settle it on its own.

## A shape held in reserve: Microsoft 365 provenance

A host whose curators work in Microsoft 365 Copilot rather than a forge has no `gh` login and no signed commit to stand behind a `human:` verdict. Nothing writes such a verdict yet (a Copilot curator needs a write action that does not exist) and nothing checks one (the gate reads `human:` only), so no schema is built. The shape it would take is recorded here so the decision is not re-made.

It is a subclass of the verification event carrying `tenant_id` and `object_id` (the Entra tenant and user object, which outlive a display name or email). It carries an `assurance` from `attested`, `delegated-me`, `directory-lookup`, `platform-history`, `unverified` and `anonymous`, and a revision as the item's `etag` plus a content digest. Its `by:` sits under a scheme of its own, `entra:<tenant>/<object>`, so a reader never mistakes it for a forge login. It waits for the curator's write path; the docent and the auditor read `verified` as it is.

## Validating values against an external vocabulary

A domain vocabulary often binds a slot to codes from an external controlled vocabulary: a `diagnosis` slot's permissible values `meaning`-bound to SNOMED CT terms, say. That binding is a LinkML concern. Neither LOKF's schema nor `lokf validate` checks it. Schema validation confirms the *shape* is right, not that a bound term still exists, isn't obsolete, or carries the label a concept assumes.

[`linkml-term-validator`](https://github.com/linkml/linkml-term-validator) checks that gap. Backed by the [Ontology Access Kit](https://github.com/INCATools/ontology-access-kit), it queries the live ontology behind a `meaning:` binding and reports whether the term still exists, isn't deprecated, and matches the expected label. Run it as an additional, optional gate alongside `lokf validate`, never a replacement for it. Treat "the ontology service was unreachable" as its own non-passing result rather than a silent pass. It only applies once a domain vocabulary introduces a binding like this. A bundle using LOKF's built-in vocabulary alone has nothing for it to check.

Roles stay as they are:

- **The curator raises it.** A rising vocabulary-fit count, or a critical domain, is a report line and a conversation with the team. It is not something this skill fixes.
- **The team decides** whether a domain vocabulary is worth owning (it is a small piece of governed software).
- **The librarian applies it**, validating concepts against the extended vocabulary through the same `lokf` toolkit: [how](../../ktl-librarian/references/domain-vocabulary.md).

Until then, tolerate the misfits: the spec says consumers MUST NOT reject unknown types. A misfit concept is still knowledge. It just isn't yet *checkable* knowledge.
