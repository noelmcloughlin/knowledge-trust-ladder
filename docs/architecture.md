# Architecture

> [!NOTE]
> This page is for anyone deciding whether to install the skills it describes. A shorter version, for readers aged 13 to 18, is in [architecture.en-simple.md](architecture.en-simple.md).

Knowledge Trust Ladder (KTL) is an architecture inspired by [LOKF](https://lokf.nolan-nichols.com/specification/), by [LinkML](https://linkml.io/linkml/) and by this poem:

> "We lasso the world with networks of silver-coloured Italian hemp,\
> We bind down the world into some sort of order;\
> We balance the earth in a pair of scales of our own devising."\
> — Amy Lowell, *The Congressional Library* (1922)

KTL keeps any repository's scattered knowledge as a **collection**: catalogued, authenticated and explained, with the trust in every claim left visible. Four Agent Skills build and keep it. Registrar automation checks every record and guards every confirmation, in continuous integration (CI) on each pull request, as a museum's registrar keeps its collection's records. The `lokf` toolkit supplies the schema and the tooling. Two Obsidian plugins are optional, for a vault with no CI.

**An agent derives it. Deterministic tools check it. A named person vouches for it. The bundle records which of the three happened to every claim.**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../.assets/knowledge-trust-ladder-card-dark.svg">
    <img src="../.assets/knowledge-trust-ladder-card.svg" alt="Knowledge Trust Ladder: raw sources become a knowledge bundle, kept by five roles: sidecar, librarian, registrar, curator and docent" width="720" />
  </picture>
</p>

## Why libraries have catalogues

Knowledge already exists: in code, documents, diagrams, policies, operational records. What's missing is a [**context layer**](context-layer.md): a governed layer between those sources and whoever consumes them, that persists from one task to the next. Without it every task starts the same way: find the material, connect it, judge what's still true. The next person or assistant does that work again.

A **knowledge bundle** is the catalogue: a plain folder of Markdown concept files that keeps the work instead of discarding it. It is useful only when a reader can tell which entries are sound, and that depends on one question: *who is responsible for the quality of this context?* The trust ladder is the answer, written into each entry: where the entry came from and how far it has been checked, in [plain words](#trust-stays-visible). One bundle is one repository's context layer, and [context-layer.md](context-layer.md) says how a domain catalogue joins several bundles into one layer.

## Prose, Structure, Meaning, Context

A bundle is prose a person reads, structure a schema checks, meaning a graph can query, and context the next task can start from. It is written in **[LOKF](https://pypi.org/project/lokf/)** (Linked Open Knowledge Format), [a semantic profile of OKF](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) whose [specification](https://lokf.nolan-nichols.com/specification/) is [a single LinkML schema](https://github.com/nicholsn/lokf/blob/v0.9.0/lokf.yaml). People, agents and any tool that speaks OKF, JSON Schema, JSON-LD, SHACL or [another supported format](https://linkml.io/linkml/generators/index.html) can read it.

**KTL is an OKF runtime.** OKF sets out to "standardize the small set of frontmatter fields that make an agent-maintained corpus **trustable**, without prescribing any runtime". In KTL those fields are the rungs a claim climbs and the gate that refuses a `human:` confirmation that no person can be tied to. LOKF supplies "a fixed taxonomy of concept types", which OKF leaves to the producer. A domain whose concepts stop fitting it [extends the vocabulary](../skills/ktl-curator/references/domain-vocabularies.md), so its own types are checked rather than tolerated. Whoever uses a claim as context, person or agent, also reads how far it has been checked, whether from one bundle or from [many federated into one layer](context-layer.md#many-bundles-federated-into-one-context-layer-through-domain-catalogues).

## Four skills, three lines of the poem

Each line of the poem is one role's work, and each role has a page of its own.

| The poem | Role | Skill | Runs |
| --- | --- | --- | --- |
| "We lasso the world with networks…" | [**Sidecar**](cast/sidecar.md), *lays the network* | [`ktl-sidecar`](../skills/ktl-sidecar/SKILL.md) | once |
| "We bind down the world into some sort of order" | [**Librarian**](cast/librarian.md), *binds it into order* | [`ktl-librarian`](../skills/ktl-librarian/SKILL.md) | often, including on a schedule |
| "We balance the earth in a pair of scales…" | [**Curator**](cast/curator.md), *holds the scales* | [`ktl-curator`](../skills/ktl-curator/SKILL.md) | a little, regularly |
| the role the poem leaves implicit, because the collection exists for its visitors | [**Docent**](cast/docent.md), *guides the visitors* | [`ktl-docent`](../skills/ktl-docent/SKILL.md) ([examples](examples/docent.md)) | whenever anyone asks |

The **sidecar** installs `.lokf/`, a dot-folder beside the code like `.git/`, kept out of the project's build. The **librarian** records *facts about the repository*, never verdicts about truth. The **curator** records *judgements a person made*, never facts it derived. The **docent** is read-only on the bundle.

**Curator** is the museum sense, the one who authenticates, weighs provenance and decides what goes on exhibit. It is not the data-management sense, which is the **librarian**'s job. The curator is always a person, and the skill and the plugin that carry the name do not reach a verdict of their own.

On a fresh repository they run in order: **sidecar**, then **librarian** filling the bundle with drafts, then **curator**, where a person turns drafts into confirmed knowledge. After that it is a loop: the **librarian** refreshes on a schedule, readers report what the bundle missed, and the **curator** reviews what is new or changed.

### The fifth role, which is not a skill

The **registrar** keeps the records in order: each accession (an item added to the collection) documented, its provenance filed, nothing entered in a form the catalogue can't read. No human has to do this: the `lokf` toolkit checks every change, and CI's [`knowledge-registrar.yaml`](../.github/workflows/knowledge-registrar.yaml) checks every pull request that touches the bundle. It also ties each confirmation that is added or removed to the confirming person's approval or signed commit.

[The registrar's page](cast/registrar.md) lists its parts: `knowledge-apply.sh`, *the pen*, at the librarian's [desk](../.lokf/knowledge/glossary/desk.md), `knowledge-report.sh` at the reader's desk and the curator's, and the gate on each pull request. These are the deterministic tools of the summary at the top of this page: a check gives the same answer every time, which neither the librarian nor the curator can promise.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../.assets/ktl-architecture-dark.svg">
    <img src="../.assets/ktl-architecture.svg" alt="Who writes the bundle and what checks it. Every write goes one of four ways: the librarian writes only patch.yaml, which the pen, knowledge-apply.sh, applies to the bundle; the curator writes a verdict to the concept directly; ktl-prose rewords what an agent wrote; and the KTL Registrar plugin writes a related block and diataxis.md. The docent does not write in the bundle, and knowledge-feedback.sh records a reader's entry in feedback.md, beside it. Below, the gate checks each pull request that touches the bundle, and knowledge-report.sh computes every trust label on each read" width="720" />
  </picture>
</p>

*As a flow diagram, drawn with Archify: [light](../.assets/companions/ktl-architecture.svg), [dark](../.assets/companions/ktl-architecture-dark.svg).*

In [Obsidian](https://obsidian.md/) there is no CI, so two optional plugins work inside the editor. [KTL Registrar](https://w3id.org/ktl/registrar/) does the registrar's work, checking each record as it is typed. [KTL Curator](https://w3id.org/ktl/curator/) is the curator's assistant, and runs this repository's `ktl-curator` review session without an agent ([The bundle in Obsidian](obsidian.md)).

In the **three lines of defence** that regulated industries use, the librarian and the curator are the first line, the registrar the second, and the bundle holds the evidence a third line would need ([three-lines.md](three-lines.md)).

### The fifth skill, which is not a role

[`ktl-prose`](../skills/ktl-prose/SKILL.md) is the **librarian**'s copy editor. It rewords what an agent wrote, in plain English, before a person confirms it. It changes the wording and never a fact, and it is optional ([its page](cast/prose.md)).

### The sixth skill, which publishes the bundle

[`ktl-website`](../skills/ktl-website/SKILL.md) builds a website for the bundle, with a page per concept and its trust label ([its page](cast/website.md)). This repository's [site](https://w3id.org/ktl/) is the template's first copy. The website skill is optional, like `ktl-prose`.

The build looks for each input where a repository keeps it, and shows what it finds. A card named `exhibit.json` adds a tool of the repository's own, such as an upgrade planner. It has a page beside the navigation, a line of its own there, a button in the header, and the head of the home page in place of the LinkML schema ([how](cast/website.md#lead-with-an-exhibit)).

## Trust stays visible

The **curator** reports each concept's trust record in plain words:

- **Confirmed by a person**: a named person checked it against its source.
- **Checked by automation only**: automation re-checked that the source still matches, but a person has not.
- **Nobody has checked this yet**: no check of its text as it stands is recorded. An edit drops a concept to this rung, or to *edited since a person last confirmed it*, until someone checks it again.
- **Still a draft**, **reopened**, **edited since a person last confirmed it**, **past its review date**, **a reader disputed this**, **a source moved since**, **retired** or **retired, replaced by** its successor; and, for prioritising, how many other concepts rely on each one. A question asked after a confirmation reopens a concept and flags what waits. It never drops the rung. Only an edit after the confirmation does that.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../.assets/trust-ladder-dark.svg">
    <img src="../.assets/trust-ladder.svg" alt="The trust ladder, drawn as a ladder of three rungs: nobody has checked this yet, checked by automation only, confirmed by a person. An event raises a concept, an edit drops it, everything else flags it, and a retirement takes it off. The labels that flag a concept are listed below the ladder" width="720" />
  </picture>
</p>

*As a flow diagram, drawn with Archify: [light](../.assets/companions/trust-ladder.svg), [dark](../.assets/companions/trust-ladder-dark.svg).*

The labels are computed from the frontmatter on every read, never stored, so they always agree with what they describe. [The specification](../SPEC.md#8-trust-labels) gives the rule behind each label, and [the ladder](../SPEC.md#3-the-ladder) the four rules that move a concept on it. Each is a signal for the reader to weigh, never a score. The number to watch is **confirmed by a person: n of N**. It is meant to rise slowly, a handful of concepts in a sitting.

## Read on

| | |
| --- | --- |
| A first run, from a repository without a bundle to a confirmed concept and an answer | [first-bundle.md](first-bundle.md) |
| How to install the six skills, which ones to start with, and how to pin them to one release | [install.md](install.md) |
| What each role does, how to ask it, and what checks it | [sidecar](cast/sidecar.md), [librarian](cast/librarian.md), [registrar](cast/registrar.md), [curator](cast/curator.md), [docent](cast/docent.md), [`ktl-prose`](cast/prose.md), [`ktl-website`](cast/website.md) |
| The curated context layer: what it is, how one bundle already is one, and why bundles federate through domain catalogues | [context-layer.md](context-layer.md), and [what the workspace integrates with](context-layer-technology.md) |
| A federation of domain catalogues: catalogues as manifests, tiers as a catalogue of catalogues, how the workspace stays current, what exists and what remains a design, and the decisions an adopter must make | [federation.md](federation.md) |
| Knowledge outside the repository: wiki pages, documents and files in other repositories, mirrored by the ingest so the bundle can cite them | [ingest.md](ingest.md), and [its reference](ingest-reference.md) |
| The specification: the ladder, who writes each record, the eighteen conventions, what counts as a person's confirmation, and how a trust label is computed | [SPEC.md](../SPEC.md) |
| The mechanics: who writes the bundle and what checks it, the four levels of checking, which the plugins run live, how readers and verdicts steer the next run, and what to do when a bundle outgrows LOKF's vocabulary | [how-it-works.md](how-it-works.md) |
| What the project's own words mean, such as *sidecar*, *registrar*, *docent*, *desk* and *the pen* | [the bundle's glossary](../.lokf/knowledge/glossary/index.md) |
| The bundle in Obsidian, and the two plugins | [obsidian.md](obsidian.md) |
| Which uses KTL fits, which it does not, and how to judge one this project never listed | [uses.md](uses.md) |
| Where each role sits in the three lines of defence, and [the model's critics](three-lines.md#what-the-critics-say) | [three-lines.md](three-lines.md) |
| Whether KTL helps a repository whose content is Agent Skills, and what remains to do there | [skills-repositories.md](skills-repositories.md) |
| Knowledge retold for readers aged 8 to 18, for a school or a youth group | [young-readers.md](young-readers.md) |
| Versioning: all six skills are released under one `vMAJOR.MINOR.PATCH`, so a set pinned to one tag agrees with itself | [releasing.md](releasing.md), [CHANGELOG.md](../CHANGELOG.md) |
| Contributing, the repository tree, and reporting a security issue | [CONTRIBUTING.md](../CONTRIBUTING.md), [repository-layout.md](repository-layout.md), [SECURITY.md](../SECURITY.md) |

## Credits

- [Nolan Nichols](https://lokf.nolan-nichols.com/), creator of [LOKF](https://lokf.nolan-nichols.com/specification/) (Linked Open Knowledge Format) and its [toolkit](https://github.com/nicholsn/lokf).
- The [LinkML Community](https://linkml.io/), creators of [LinkML](https://linkml.io/linkml/), the schema language LOKF is written in.
- [Google Cloud](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing), creator of the Open Knowledge Format (OKF) specification that LOKF profiles.
- [Andrej Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), a pattern for building personal knowledge bases with LLMs.
- [WikiSkill](https://arxiv.org/abs/2608.27454) by Tang et al. (Google Research, 2026) and [SkillWiki](https://arxiv.org/abs/2606.16523) by Huang et al. (2026), two papers whose reading changed how the skills learn from readers and verdicts.
- [Archify](https://github.com/tt-a1i/archify) by tt-a1i, under the Apache License 2.0, which draws the flow diagrams in `.assets/companions/`. They embed the JetBrains Mono font, under the SIL Open Font License.

This is an independent project. It is not affiliated with, endorsed by, or an
official distribution of LOKF or of the Open Knowledge Format. "LOKF" and
"Linked Open Knowledge Format" refer to the format and toolkit published by
Nolan Nichols; "OKF" and "Open Knowledge Format" to the specification
published by Google Cloud. Both are used here as descriptors, under their own
open terms.

## License

[Apache License 2.0](../LICENSE).
