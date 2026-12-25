# A domain catalogue: confirming that a bundle belongs

This page is for the **curator** of a domain host: a repository whose bundle is a *domain catalogue*, which names other repositories' knowledge bundles, and whose releases build the workspace a reader queries across all of them. The design is the skills repository's [federation page](https://w3id.org/ktl/docs/federation/); the first such host is [ktl-federation](https://github.com/noelmcloughlin/ktl-federation). What follows is what its concepts are, what a confirmation of one attests, and what moves them.

## The four concept types

`templates/catalogue.yaml` in ktl-sidecar, laid down as `.lokf/schema/catalogue.yaml` with `schema := "schema/catalogue.yaml"` in the justfile, adds five classes over LOKF core. `lokf validate` checks them like any other.

- **`Catalogue`** (a `Dataset`, `dcat:Catalog`): the domain catalogue itself, which lists the bundles a domain admits, with one accountable owner. One concept, under `domains/`, named for the domain, as in `domains/ktl-federation`, and never for its position: the same catalogue is where its own build starts and a member of another catalogue. Its `unowned_targets` is the build's gate policy: `fail` stops the build on a typed relation whose target lies in none of the members' namespaces, or does not name a concept of the member whose namespace holds it; `report` lists it and goes on. Its `max_depth` is how many tiers of members the build follows when a member is itself a domain catalogue, 3 unless set. Its `sensitivity` is the most sensitive member you clear the workspace to hold, `public` unless set; `internal` lets internal members join, and only in a private or internal repository. The build reads all three as you last confirmed them, and uses the defaults until you have.
- **`MemberBundle`** (a `Dataset`): one bundle the domain admits, under `members/`. It names the bundle's `base_iri`, the release `version` it pins, the `release` page, and one `distribution` whose `access_url` is the release's zip and whose `checksum` is that zip's digest. For a bundle that does not release a zip, the distribution is the `concepts.jsonld` its site serves, with `media_type: application/ld+json` and that file's checksum. Its `version` is the day the file last changed, or the day it was read when the site does not say. The distribution's `name` ends `.zip` for a zip and `.jsonld` for a served file, or the build refuses the concept. A second distribution names the schema released beside the zip (`schema-<tag>-<name>.yaml`), when the member's justfile names one; the build then validates the bundle against it rather than LOKF core alone. The build stops at a schema that imports anything but `lokf` and `linkml:` names, such as an address or a file path. `isPartOf` names the domain concept. Its `sensitivity` is how sensitive the bundle's subject is: `public` unless set, `internal`, or `confidential`, which does not join a workspace.
- **`MemberCatalogue`** (a `MemberBundle`, which the workspace lists as a `dcat:Catalog`): a member whose bundle is itself a domain catalogue. The build follows its members into the same workspace, tier by tier, as deep as `max_depth` allows. A `MemberBundle` whose zip turns out to hold a `Catalogue` concept is followed too, and the lock marks it as a catalogue.
- **`ReleaseDistribution`** (a `Distribution`): the zip with its `checksum`, a `ReleaseChecksum`. A `ReleaseChecksum` is LOKF's `Checksum` with `algorithm: sha256`, the one algorithm the build reads, and a `checksum_value` of 64 hex digits, as the release's `.sha256` file gives it. The domain vocabulary refuses the checksum as one string, `sha256:` and the digits, though the build still reads it in a member catalogue's older releases.

**In Obsidian.** List `Catalogue`, `MemberBundle` and `MemberCatalogue` under *Settings → Type vocabulary → Known LOKF types* in both KTL Curator and KTL Registrar, the same list in each. Neither plugin can read `.lokf/schema/catalogue.yaml`, because the vault is the bundle's own folder and the schema sits outside it. Until the classes are listed, KTL Registrar warns on every catalogue and member concept, and KTL Curator counts each against *Vocabulary fit*. `ReleaseDistribution` and `ReleaseChecksum` do not need an entry, because they are the types of a member's `distribution` and its checksum, and a concept's `type` never names either. The librarian's [domain-vocabulary.md](../../ktl-librarian/references/domain-vocabulary.md) says what the setting changes and what an edited list costs.

A member names the newest release that carries a `knowledge-*.zip`, because a release whose bundle did not change carries none. Nothing is copied from a member into the catalogue: a member's new release changes nothing until a person confirms a member concept that names it.

The worked example is ktl-federation's `members/knowledge-trust-ladder.md`:

```yaml
type: MemberBundle
genre: reference
id: https://w3id.org/ktl/federation/knowledge/members/knowledge-trust-ladder
title: Knowledge Trust Ladder knowledge bundle
resource: https://github.com/noelmcloughlin/knowledge-trust-ladder/releases/tag/v0.43.0
base_iri: https://w3id.org/ktl/knowledge/
version: v0.43.0
release: https://github.com/noelmcloughlin/knowledge-trust-ladder/releases/tag/v0.43.0
distribution:
  - name: knowledge-v0.43.0-knowledge-trust-ladder.zip
    access_url: https://github.com/noelmcloughlin/knowledge-trust-ladder/releases/download/v0.43.0/knowledge-v0.43.0-knowledge-trust-ladder.zip
    media_type: application/zip
    checksum:
      algorithm: sha256
      checksum_value: a0a80fc411c23597968699716278d04918b795530f1fe55825709453eb6b8083
isPartOf:
  - https://w3id.org/ktl/federation/knowledge/domains/ktl-federation
```

## What a confirmation attests

Confirming a member concept is the ordinary confirm, in a signed commit the registrar's `provenance` job backs. It attests two things, and the note should say so: that this bundle belongs under the catalogue's admission rule, and that any claim the catalogue makes across bundles holds. It does not vouch for the member's own concepts; each member keeps its own trust labels, computed from its own events when the workspace is read. It does admit the addresses the member claims: the build routes each explicit `id` outside the member's `base_iri` to that member, and lokf refuses one inside another member's namespace or LOKF's own.

A confirmation belongs to the concept's `id`. A concept moved to a new id waits for a confirmation of its own, and the `provenance` job reads an event copied across as a new confirmation.

Before confirming, open the release the concept names and check three things: the zip and its `.sha256` are attached, the digest in `.sha256` is the `checksum_value` in the concept, and the release's repository is the one the `base_iri` belongs to. The members script checked the zip's checksum and attestation when it wrote the change, and the pull request's hand-off lines say so. For a `MemberCatalogue`, check its `workspace-<tag>.zip` the same way. For a member its site serves, compare the digest of the file the concept names with its `checksum_value`: `curl -s <access_url> | sha256sum`, or `shasum -a 256` on macOS. When the bundle's subject is not public, set its `sensitivity` before you confirm.

`knowledge-federate.py build --verify-only` checks the zip again before the merge, and also that its `index.md` names the member's `base_iri`. It then runs the gate as the next release build would. So a link into a namespace that no member owns, or into a member that no person has confirmed yet, fails before the merge. Its output also says which members that build would leave out or build at an earlier release. On GitHub the federation workflow's `check` job runs it on a pull request that touches the domain catalogue. GitHub holds each run on a pull request that the librarian's job token opened until a person approves it, so there it runs once you approve its runs, or when you push your confirmation. Elsewhere, run it yourself. `gh attestation verify <zip> --repo <owner>/<repo>` checks an attestation by hand. For a release made before its repository moved to another owner, use `--owner <old-owner>` with `--signer-workflow <old-owner>/<repo>/.github/workflows/knowledge-release.yaml`, as the build does when `--repo` answers 404.

A catalogue states its admission rule in its policy concept. A member:

- is released with the sidecar's release workflow;
- validates on LOKF core or on a schema the bundle publishes;
- has a stable `base_iri` under an authority its publisher controls, so no two members' namespaces nest;
- has one accountable owner.

A `.example` namespace fails the third.

## A member that is a domain catalogue

Every catalogue bounds a workspace of its own. The catalogue a build starts from is that build's top, and the same catalogue may be a member of another; a catalogue may not name itself or a catalogue above it. Confirming a `MemberCatalogue` attests that the catalogue belongs under the admission rule and who answers for it: the owner of that domain, whose own confirmations cover its members. It does not vouch for the members below it. A member that waits for a confirmation in that catalogue's release joins at the release that catalogue's own build took. The build reads that release from the lock in the catalogue's `workspace-<tag>.zip`, which the `MemberCatalogue` names with its checksum, so your confirmation covers that checksum too. Without that workspace, the member is left out above, since a zip has no history to find the release confirmed before.

The diamond rule: two catalogues may name the same bundle. When both name the same release, the bundle joins once, and the lock records both catalogues. When they name different releases, the build stops, because one named graph holds one release. It stays stopped until the two owners agree on one release and both pin it. A model many domains share, an upper ontology such as gist or a domain model, is reached by several paths as a matter of course. The workspace index's "Named by" column says which catalogue's concept named each bundle.

## Cross-bundle claims

A claim the catalogue makes across bundles is a concept with typed relations whose targets are full IRIs in the members' namespaces, such as a glossary term `definedBy` one member's concept and `relatedTo` another's. It is the domain owner's arbitration, as the federation page's "who arbitrates" decision describes, so the librarian proposes it as a question and the curator confirms it. The build resolves every such target against the registry: one that no member owns, or one that does not name a concept of the member whose namespace holds it, fails the build under `fail`.

## What moves a member

The catalogue's librarian is a script, `knowledge-federate.py members`, which the sidecar's librarian workflow runs as `AGENT_CLI`, with the job's read-only token for the attestations ([automation.md](../../ktl-sidecar/references/automation.md#knowledge-federationyaml-the-workspace-of-a-domain-host) has the variables). It lists each member's releases, picks the newest that carries a bundle zip, verifies its checksum and attestation, and writes the move as a `patch` with a `question` for the pen. The pen restamps `generated`, so the member reads "edited since a person confirmed it" until you confirm the new release, and the health line counts it among what moved. Until then the build keeps the release you last confirmed, and the workspace index lists the move under *Waiting for a person*. Accepting the move is the same confirm again, after the same three checks; declining it is a note on the concept, or closing the pull request.

A new release may name another namespace. The script then moves the member's `base_iri` too, and the question says so, because each of its concepts has a new IRI and a link into the old namespace counts as unowned. Before you confirm, check that the new namespace belongs to the member, as its repository or site shows.

For a member its site serves, the script compares the file the site serves now with the checksum, and proposes the new one. Its version is the day the file changed, or the day it was read when the site does not say.

At a release, a member's file may not be fetched: its address does not answer, or serves other bytes than the ones you confirmed. The build then holds the member as the previous release's workspace holds it, and the index lists it under *Held at its last good state*. A member that workspace never held is left out, under *Left out until its file can be fetched*. Nothing waits for you there: the next release builds it again once its file can be fetched, and the members script proposes a served member's newest file. A release zip that serves other bytes than you confirmed is different: the build stops unless an earlier build fetched that very release, because the checksum is wrong or the asset was replaced.

A new member starts the same way. `knowledge-federate.py members --add <owner>/<repo>` verifies that repository's newest bundle release, reads its `base_iri`, title and description from the zip, refuses a namespace that nests with a member's, and writes a `create` with a `question` for the pen. When that release is itself a domain catalogue, the concept is a `MemberCatalogue`, and its body says how many members the build will follow. The concept arrives as a draft; your confirmation admits it. Until then the build leaves it out, and a link into its namespace counts as unowned. `members --add <address>` drafts a member the same way from the `concepts.jsonld` a site serves, for a bundle that does not release a zip.

A member leaves when you *Retire* its concept. The concept stays for links and history with `status: deprecated`, the next build leaves its bundle out of the workspace, and the members script does not propose a move for it. The build passes over a retired `Catalogue` concept the same way, so a renamed catalogue's old concept can stay beside the new one. A `status` that OKF does not define, such as `archived`, leaves a concept out the same way. Sending a member back keeps it at the release you confirmed, because your confirmation stands; retire it to take it out. A confirmation you remove, in a commit you sign, does not count for an earlier release either.

## Reading the workspace

The workspace is served under `/workspace/` of the host's site, its `index.md` first, and attached to each release as `workspace-<tag>.zip`. The index lists the members, their versions, which catalogue named each and their health lines at the release, and counts the links between members, the value test's second half. `queries/labels.rq` computes every concept's trust label with the bundle that asserted it, and `queries/moved.rq` lists the members that moved since the catalogue's last confirmation. `queries/unowned.rq` lists the targets that the gate finds in none of the members' namespaces, and `queries/links.rq` counts the links between members, a reified `relations` entry as the slot it names.

Three ways to read it, each from the host's sidecar environment, with `--snapshot` naming an unpacked workspace, a `workspace-<tag>.zip`, or the site that serves it, such as `https://w3id.org/ktl/federation/workspace/`:

- **An agent, over MCP.** `uv run --project .lokf .lokf/scripts/knowledge-federate.py mcp` is the `lokf-registry` server the LOKF specification's section 11.4 describes. `resolve_iri` says which bundle owns an IRI and what concept it names. `neighbors` and `subgraph` give a neighbourhood bounded in hops and size. `federated_sparql` queries the union with `GRAPH ?g` binding the asserting bundle, and takes a stored query by name, such as `labels.rq`. `read_document` returns a concept as released with its trust summary. The server's instructions are the workspace index, so an agent reads it before anything else. It loads a member's graph when a walk first reaches its namespace, so a question about one bundle leaves the rest unloaded. `--member <slug>` serves those bundles alone, as a store grants a reader some named graphs. Register it as any stdio server: the command above, with the host as the working directory.
- **A person, over SPARQL.** `knowledge-federate.py serve` opens the toolkit's SPARQL endpoint and graph page over the union of the graphs. On the host's site, the graph page's *The workspace* view draws `graph.json`: every bundle in a colour of its own, with the links between bundles dashed.
- **A read-only endpoint from a container**, for a team: load `graph.nq` once and serve it with the Oxigraph server image, which answers queries and refuses updates.

  ```bash
  podman run --rm -v "$PWD/snapshot:/snapshot:ro" -v oxigraph-data:/data ghcr.io/oxigraph/oxigraph:0.5.11 load --location /data --file /snapshot/graph.nq
  podman run -d -p 7878:7878 -v oxigraph-data:/data:ro ghcr.io/oxigraph/oxigraph:0.5.11 serve-read-only --location /data --bind 0.0.0.0:7878 --union-default-graph
  ```

  `docker` takes the same arguments. The endpoint is then `http://localhost:7878/query`; `GRAPH ?g { ... }` still names the asserting bundle, and `--union-default-graph` lets a query without `GRAPH` see every bundle. Nothing is hosted by default: that is the team's decision, and the container is the whole setup.
