---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/context-layer
title: "The curated context layer: one bundle, and a federation of domain catalogues"
description: "What a context layer is, and why one KTL bundle is already one repository's context layer and where it stops. How bundles federate into one through domain catalogues: thin LOKF bundles that select releases, tiers as catalogues of catalogues and the diamond rule, a workspace with one named graph per bundle served over SPARQL and MCP, and the products it can use."
genre: explanation
resource: docs/context-layer.md
sources:
  - resource: docs/context-layer.md
    id: context-layer-unblocked-four-properties
    excerpt: "four non-negotiable properties: heterogeneous source ingestion, on-demand surfacing, cross-source conflict resolution, and per-query permission enforcement"
  - resource: docs/federation.md
    id: federation-max-depth
    excerpt: "`max_depth` on its `Catalogue` concept is how many tiers the build follows, 3 unless set."
  - resource: docs/federation.md
    id: federation-private-member-fetch
    excerpt: Section 11.5 leaves fetching a member from a private repository to a later version, since credentials never enter the manifest. Here a member concept names only the release address, and `gh` fetches the release of a private or internal GitHub repository with a credential the host holds ... A private bundle on another forge joins from a local path, in a build a person runs with `--allow-local`.
  - resource: docs/federation.md
    id: federation-pre-built-not-pre-loaded
    excerpt: The MCP server gives the index first and lets the reader traverse on demand ... The SPARQL endpoint and a stored query load every graph before the first answer.
  - resource: docs/context-layer-technology.md
    id: context-layer-technology-managed-sparql
    excerpt: Managed SPARQL exists on AWS, through Amazon Neptune and marketplace offerings such as GraphDB's, and natively on neither Azure nor Google Cloud
  - resource: docs/context-layer-technology.md
    id: context-layer-technology-unity-ontology
    excerpt: Its open prototype imports an RDF file, in which "OWL classes and properties become typed pages, and SKOS concepts become default pages", so a bundle goes in through ... (../skills/ktl-curator/references/queries.md#the-bundle-in-skos-terms) and not as `lokf convert` writes it.
  - resource: docs/architecture.md
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
  - https://w3id.org/ktl/knowledge/glossary/context-layer
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/intended-uses
  - https://w3id.org/ktl/knowledge/explanation/domain-vocabularies
  - https://w3id.org/ktl/knowledge/explanation/three-lines-of-defence
references:
  - https://w3id.org/ktl/knowledge/references/lokf-specification
  - https://w3id.org/ktl/knowledge/references/okf-specification
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:09Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

Three pages place Knowledge Trust Ladder (KTL) in the industry's talk of a **context layer**: a governed layer between an organisation's sources and whoever consumes them, a person or an agent, that persists from one task to the next. `docs/context-layer.md` says what a context layer is, what one bundle provides and why KTL federates bundles through domain catalogues. `docs/federation.md`, *A federation of domain catalogues*, says how a federation is built and run, and `docs/context-layer-technology.md`, *What the workspace integrates with*, names the products a workspace can use. The architecture page links the first from "Why libraries have catalogues" and from "Prose, Structure, Meaning, Context". [ktl-federation](https://w3id.org/ktl/federation/) is the first domain host.

# One bundle is one repository's context layer

Unblocked names four properties of a context layer: "heterogeneous source ingestion, on-demand surfacing, cross-source conflict resolution, and per-query permission enforcement".[^context-layer-unblocked-four-properties] Atlan adds multi-domain federation, in which "Each domain owns its definitions but contributes to one graph", and the page sets that beside Zhamak Dehghani's "federated computational governance". Google Cloud's Open Knowledge Format (OKF) chose "Format, not platform". It left open the work KTL exists for: what counts as trusted knowledge, how updates are reviewed, and what a consumer does with an unknown type or stale context.

A table on the page sets those properties against a bundle. The librarian derives each concept from a source it names, and a reader opens `index.md` first. The curator records a person's verdict on a conflict inside one bundle, and between bundles a domain's owner arbitrates. Every concept carries `generated` and `verified` events, and each trust label is computed on read. The bundle has no permissions of its own, since the repository's access control is the bundle's. So one bundle is already one repository's context layer, with per-query permission left to whatever hosts it.

# Many bundles federated into one layer through domain catalogues

OKF says nothing about one bundle naming another, a catalogue of bundles, or what a reader may see across a trust boundary, and its trackers ask for all three. Section 11 of the LOKF specification answers with a registry of bundles keyed by `base_iri`, through which any IRI resolves to the bundle that owns it by the longest match. The toolkit's `lokf registry` commands keep the registry offline, and the sidecar's `knowledge-federate.py` supplies the federated store of section 11.4. KTL adds who answers for the set:

- **A domain catalogue** is a thin LOKF bundle in a repository of its own, whose concepts are the member bundles that a domain, a subject area with one accountable owner, admits. Each member names one release by its zip and checksum, or by the `concepts.jsonld` its site serves. A one-file domain vocabulary defines `Catalogue`, `MemberBundle` and `MemberCatalogue`. Nothing is copied upward, and a person's confirmation of a member attests that it belongs and that the catalogue's claims across bundles hold.
- **Tiers.** A member that is itself a domain catalogue is followed into the same workspace. Every catalogue bounds a workspace of its own, and confirming a catalogue member attests the delegation, not what its members say. Under the diamond rule, a bundle that two catalogues name at one release joins once, and at different releases the build stops. `max_depth` on the top catalogue sets how many tiers the build follows, 3 unless set.[^federation-max-depth]
- **The workspace** is a materialised view of the top catalogue, rebuilt on each release by `knowledge-federate.py build`, and no agent runs. The build locks each release and fetches it over http or https from a public address. It checks each zip against its checksum and, on GitHub, against an attestation signed by the member's own release workflow, and refuses a zip holding a link, a hidden file or any file but Markdown and images. It stops on a member's schema that imports anything but `lokf` and `linkml:` names. It then loads one named graph per bundle, and gates every link between bundles against the registry. It writes the new workspace beside the old, then moves the old aside and renames the new into its place. These are two renames, not one atomic step, so a reader that opens the workspace between them finds none and must try again. A build that stops short of the swap leaves the old workspace in place. A member whose file cannot be fetched is held at its last good state. A reader reaches the workspace over the `lokf-registry` MCP server or a SPARQL endpoint. The MCP server gives the index first and lets the reader traverse on demand, and the SPARQL endpoint loads every graph before the first answer.[^federation-pre-built-not-pre-loaded] Trust labels are computed when the query runs.

The federation page sorts what exists from what remains a design. Section 11.5 leaves fetching a member from a private repository to a later version. On GitHub, `gh` fetches the release of a private or internal repository with a credential the host holds, and a private bundle on another forge joins from a local path, in a build a person runs with `--allow-local`.[^federation-private-member-fetch] Per-query permission stays with the store and the artifact repository. An adopter decides whether to pin or float, how pinning compounds across tiers, how to keep IRIs stable, who arbitrates, what vocabulary fits, what a member adds, and who may see what. The `sensitivity` gate of section 11.5 admits an internal member only to a workspace built in a private or internal repository, and a confidential one to none.

# What the workspace integrates with

`docs/context-layer-technology.md` maps each role to what KTL does today and where a product fits. Any artifact repository that stores a file and sends a webhook on arrival can hold the releases. The workspace's `graph.nq` loads with its named graphs into every SPARQL 1.1 store the page surveyed, among them Oxigraph, Apache Jena Fuseki, GraphDB, Stardog, OpenLink Virtuoso and Amazon Neptune. Managed SPARQL exists on AWS, and natively on neither Azure nor Google Cloud.[^context-layer-technology-managed-sparql] Catalogues that take tables read what `lokf tables` writes. Unity Ontology, which the page lists with Databricks Unity Catalog, has an open prototype that imports an RDF file. In that file "OWL classes and properties become typed pages, and SKOS concepts become default pages", so a bundle goes in through its SKOS reading, which the curator's queries page gives, and not as `lokf convert` writes it.[^context-layer-technology-unity-ontology] The agent surface is the sidecar's MCP server or a store's own. Graph-building retrieval frameworks extract a graph of their own from text and consume no bundle's graph, though they can read its Markdown.

[^context-layer-unblocked-four-properties]: docs/context-layer.md, the first paragraph under "What people mean by a context layer"
[^federation-max-depth]: docs/federation.md, rule 4 of the tiers, "The depth is the top catalogue's to set"
[^federation-private-member-fetch]: docs/federation.md, the paragraph after the table under "What exists, and what remains a design"
[^context-layer-technology-managed-sparql]: docs/context-layer-technology.md, the paragraph under "RDF stores with SPARQL"

[^federation-pre-built-not-pre-loaded]: docs/federation.md, the paragraph "Pre-built is not pre-loaded" under "How the workspace stays current"
[^context-layer-technology-unity-ontology]: docs/context-layer-technology.md, the Databricks Unity Catalog row of the table under "Catalogues and semantic layers"
