---
type: Reference
id: https://w3id.org/ktl/knowledge/references/lokf-toolkit
title: LOKF toolkit (lokf on PyPI)
description: The lokf Python package, which validates, converts and serves a LOKF bundle and is the dependency the scaffolded .lokf/pyproject.toml declares.
genre: reference
resource: https://pypi.org/project/lokf/
generated:
  by: process:ktl-librarian
  at: "2026-12-26T22:47:58Z"
status: draft
definedBy:
  - https://w3id.org/ktl/knowledge/references/lokf-specification
relatedTo:
  - https://w3id.org/ktl/knowledge/references/linkml
verified:
  - by: process:ktl-librarian
    at: "2026-12-07T17:02:16Z"
sources:
  - resource: https://pypi.org/project/lokf/
  - resource: https://github.com/nicholsn/lokf/blob/5202660950def40259dcc8509662bf2593b3a1ef/src/lokf/cli.py
  - resource: skills/ktl-librarian/SKILL.md
    id: librarian-skill-schema-floor
    excerpt: use the raw schema from the commit tagged `v0.12.0`, which matches the `>=0.12.0` floor ktl-sidecar installs
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-source-id-in-concept
    excerpt: "Within a concept one `id` names one `resource` and at most one `excerpt`: lokf names the source's node `<concept IRI>#<id>`."
  - resource: CHANGELOG.md
    id: changelog-daily-sync
    excerpt: Each host checks for a new release once a day, by itself.
  - resource: docs/context-layer.md
  - resource: docs/federation.md
    id: federation-register-and-export
    excerpt: Each release is unpacked, or written out from its `concepts.jsonld`, then registered with `lokf registry add` and exported with `lokf export`.
  - resource: docs/context-layer-technology.md
  - resource: skills/ktl-curator/references/domain-vocabularies.md
  - resource: skills/ktl-sidecar/templates/pyproject.toml
    id: sidecar-pyproject-rust-just
    excerpt: '"rust-just==1.47.0",'
  - resource: skills/ktl-sidecar/templates/justfile
  - resource: skills/ktl-website/templates/website/scripts/lokf-export.py
    id: lokf-export.py
    excerpt: The toolkit reserves index.md and log.md alone, so its export would write the map as a node.
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-federate.py
    id: knowledge-federate.py
    excerpt: The toolkit reserves index.md and log.md alone, so `lokf export` would write the map as a node.
---

# Overview

The toolkit is the implementation, not the specification. `lokf validate` checks frontmatter and bundle shape against the generated JSON Schema. It takes the schema from `--schema`, else from the `[tool.lokf] schema` of the nearest `pyproject.toml` above the bundle, else from a `lokf.yaml` in the current folder or an ancestor, else from the copy inside the installed package. With `--schema <file>.yaml` it checks against a domain vocabulary that imports LOKF's instead, and the extension recipe depends on that flag. The package includes its SHACL shapes, and `lokf validate --shacl` runs them with the `[shacl]` extra, which the sidecar installs. So the checks the sidecar runs are `lokf validate` (JSON Schema), `--check-refs`, `--check-excerpts`, `--check-ids` and, where `uv.lock` holds the extra, `--shacl`.

`lokf convert` projects to RDF as Turtle, N-Triples, JSON-LD, RDF/XML, N3 or TriG, and `lokf export` writes the four files a bundle publishes, `graph.nt` among them. `lokf serve` exposes a SPARQL endpoint, `lokf query` runs a SPARQL query against the bundle, and `lokf mcp` serves it over the Model Context Protocol (MCP). `convert`, `query`, `serve` and `export` take `--schema` as `validate` does, and project each class and slot a domain vocabulary declares under its own IRI. `lokf tables` writes CSV, Parquet or SQLite: one table per concept type plus a `relations` table. For BigQuery or Athena it writes the Parquet and prints the external-table statements that register it.

`lokf registry init`, `add`, `list` and `resolve` keep a registry of bundles offline. A domain catalogue's federation build registers each member release with `lokf registry add` and exports it with `lokf export`.[^federation-register-and-export] The build reads a member's schema first, and stops on one that imports anything but `lokf` and `linkml:` names, since LinkML would fetch or read any other import itself. The toolkit reserves only `index.md` and `log.md`, so the website's build[^lokf-export.py] and the federation build[^knowledge-federate.py] run `lokf export` with a root `diataxis.md` not read as a concept (`CHANGELOG.md`). The command line also carries `new`, `propose`, `vocab`, `adapt` and `skills`, and the package has a `[tables]` extra, which adds pandas and pyarrow, beside `[build]`. PyPI lists 0.12.0 as the latest release.

`lokf validate --check-refs` finds typed-relation targets in the bundle's own namespace with no matching concept, and leaves targets outside its `base_iri` alone. This repository's `just lokf-check-refs` recipe calls it and passes `--check-excerpts`, which finds each `sources[].excerpt` in its local file and counts an excerpt on a URL without fetching it. It also passes `--shacl` where `uv.lock` holds pyshacl, and `--check-ids`, which fails two files that declare one IRI, such as a sync client's conflict copy. `--check-refs` takes the relation slots from the schema, so a domain vocabulary's own slots are covered without the recipe restating a predicate list.

`lokf validate` also warns, without failing, when one source node carries different excerpts, since the SHACL shapes allow a node one excerpt. The toolkit names a source's node `<concept IRI>#<id>`, so an `id` is local to its concept, and two concepts may use one `id` for different sources.[^gate-source-id-in-concept] At the gate, conventions rule 16 fails an `id` that names two resources or two excerpts within a concept.

Scaffolded bundles depend on `lokf[build,shacl]>=0.12.0`, a floor and not a pin. They also depend on `rust-just==1.47.0`,[^sidecar-pyproject-rust-just] so that `uv.lock` checks the recipe runner by hash and `uv run just` runs it. They pin `ktl`, the package that carries the skills, at one release: the librarian workflow installs `ktl-librarian` from it, and the sync, which runs each day, moves the pin.[^changelog-daily-sync] The `[build]` extra installs the full `linkml` package: the whole generator suite, not just the runtime. So a scaffolded sidecar already has the LinkML generators for a domain vocabulary, with no extra installation.

Where Python is unavailable, the skills fall back to a structural cross-check against the raw schema, which is not a validation run. They read it from the commit tagged `v0.12.0`, which matches the `lokf` floor:[^librarian-skill-schema-floor] `raw.githubusercontent.com/nicholsn/lokf/68d754cc39b206d7b3d06e1a2e197ea14f5386d9/lokf.yaml`. The URL names that commit, never a tag or `main`, because a tag can be moved. The pin moves with the floor, so the fallback cross-checks against the schema that the installed toolkit enforces. That file is byte-identical to the schema inside the `lokf` 0.12.0 wheel, which `uv sync --locked` checks against `.lokf/uv.lock` wherever Python is present.

ktl-librarian checks the toolkit's version in a live session. It asks the index that `uv sync` reads for a newer `lokf` than the `>=` floor in `.lokf/pyproject.toml`, through `uv lock --dry-run --upgrade-package lokf`. For a minor or patch release it raises the floor, runs `uv sync` and validates again. For a major release, or a changelog that breaks something or is out of reach, it asks the person first. It never bumps `linkml` on its own.

[^lokf-export.py]: skills/ktl-website/templates/website/scripts/lokf-export.py, the module's docstring

[^knowledge-federate.py]: skills/ktl-sidecar/templates/scripts/knowledge-federate.py, the docstring of `leave_out_root_map`

[^changelog-daily-sync]: CHANGELOG.md, 0.70.3, Changed
[^gate-source-id-in-concept]: skills/ktl-sidecar/references/gate.md, convention 16

[^federation-register-and-export]: docs/federation.md, step 4 of the build, *Register and export*
[^librarian-skill-schema-floor]: skills/ktl-librarian/SKILL.md, the Sources note
[^sidecar-pyproject-rust-just]: skills/ktl-sidecar/templates/pyproject.toml, the `dependencies` list
