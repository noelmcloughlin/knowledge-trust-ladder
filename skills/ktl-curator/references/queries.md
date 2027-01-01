# The same labels as SPARQL (optional)

This page is for people and programs that ask the bundle a question in SPARQL. Nothing in the **curator** skill requires these queries: the report is computed from frontmatter. They are here because the questions are natural graph questions once the bundle is projected.

Two commands run a query, each from `.lokf/` and each with the LOKF prefixes preset:

- `uv run lokf query knowledge "$(cat rung.rq)" --format tsv` runs the query saved as `rung.rq` on the bundle folder and prints a tab-separated table. It needs no endpoint.
- `just lokf-serve` serves a SPARQL endpoint at `http://127.0.0.1:8000/sparql`.

> Written from the LOKF schema's declared slot URIs (`verified` ->
> `lokf:verified`, its `by`/`at` -> `prov:wasAssociatedWith` /
> `prov:endedAtTime`; `refuted` -> `lokf:refuted`, with the same `by`/`at`;
> `generated` -> `prov:wasGeneratedBy`; `timestamp` ->
> `schema:dateModified`; `status` ->
> `schema:creativeWorkStatus`; `stale_after` -> `schema:expires`; `title` ->
> `schema:name`). Check them against your own `just lokf-convert` output
> once.

Only a current event sets the rung: one not earlier than the last edit, the later of `generated` and `revised`. With no `generated`, the older `timestamp` takes its place. A time counts only when it reads as OKF section 5 writes one, a date or a date and time with an offset, so each query casts it to `xsd:dateTime`, which fails for a day the calendar lacks. When the time of an edit does not read, no event is current.

A `refuted` event does not set the rung, and counts whatever its actor. It is current unless its time reads and is earlier than the last edit, so one with no time is current, and each one is current when the time of an edit does not read.

## The rung of each concept

One query gives every concept's rung, refutation and draft state, by the rules of the report, with the times they rest on. The `?refuted` column reads *a person refuted this* or *automation refuted this* for a concept that is not retired and holds a current `refuted` event, and `?lastRefuted` gives the latest time of such an event. Where a `status` is none of `draft`, `stable` and `deprecated`, the `?draft` column names it as the label does, as *status archived* for a value of one word. Uncomment a `FILTER` line at its end to list one rung, such as *nobody has checked this yet*, the refuted concepts, or the reopened drafts. The report counts a concept *edited since automation last checked it* under *nobody has checked this yet*.

```sparql
SELECT ?c ?title ?rung ?refuted ?draft ?lastConfirmed ?lastChecked ?lastRefuted ?edited
WHERE {
  ?c schema:name ?title . FILTER(isIRI(?c))
  OPTIONAL { ?c schema:creativeWorkStatus ?status }
  OPTIONAL { SELECT ?c (MAX(?t) AS ?edited) (MAX(?bad) AS ?untimed)
             WHERE { { ?c prov:wasGeneratedBy|lokf:revised ?e OPTIONAL { ?e prov:endedAtTime ?at } }
                     UNION { ?c schema:dateModified ?at FILTER NOT EXISTS { ?c prov:wasGeneratedBy ?made } }
                     BIND(UCASE(STR(?at)) AS ?s)
                     BIND(IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), xsd:dateTime(CONCAT(?s, "T00:00:00Z")),
                          IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$"),
                             xsd:dateTime(?s), ?none)) AS ?t)
                     FILTER(BOUND(?e) || BOUND(?t))
                     BIND(IF(BOUND(?t), 0, 1) AS ?bad) }
             GROUP BY ?c }
  OPTIONAL { SELECT ?c (MAX(?t) AS ?lastConfirmed)
             WHERE { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
                     FILTER(REGEX(STR(?by), "^human:\\S+$"))
                     BIND(UCASE(STR(?at)) AS ?s)
                     BIND(IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), xsd:dateTime(CONCAT(?s, "T00:00:00Z")),
                          IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$"),
                             xsd:dateTime(?s), ?none)) AS ?t) }
             GROUP BY ?c }
  OPTIONAL { SELECT ?c (MAX(?t) AS ?lastChecked)
             WHERE { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
                     FILTER(REGEX(STR(?by), "^([^\\s:/]+:\\S+|[^\\s/]+/[^\\s/]+)$"))
                     BIND(UCASE(STR(?at)) AS ?s)
                     BIND(IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), xsd:dateTime(CONCAT(?s, "T00:00:00Z")),
                          IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$"),
                             xsd:dateTime(?s), ?none)) AS ?t) }
             GROUP BY ?c }
  OPTIONAL { SELECT ?c (MAX(?mine) AS ?refuter) (MAX(?tp) AS ?byPerson) (MAX(?ta) AS ?byAutomation)
             WHERE { ?c lokf:refuted ?r . OPTIONAL { ?r prov:wasAssociatedWith ?by } OPTIONAL { ?r prov:endedAtTime ?at }
                     BIND(UCASE(STR(?at)) AS ?s)
                     BIND(IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), xsd:dateTime(CONCAT(?s, "T00:00:00Z")),
                          IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$"),
                             xsd:dateTime(?s), ?none)) AS ?t)
                     OPTIONAL { SELECT ?c (MAX(?t) AS ?last) (MAX(?bad) AS ?undated)
                                WHERE { { ?c prov:wasGeneratedBy|lokf:revised ?e OPTIONAL { ?e prov:endedAtTime ?at } }
                                        UNION { ?c schema:dateModified ?at FILTER NOT EXISTS { ?c prov:wasGeneratedBy ?made } }
                                        BIND(UCASE(STR(?at)) AS ?s)
                                        BIND(IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), xsd:dateTime(CONCAT(?s, "T00:00:00Z")),
                                             IF(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$"),
                                                xsd:dateTime(?s), ?none)) AS ?t)
                                        FILTER(BOUND(?e) || BOUND(?t))
                                        BIND(IF(BOUND(?t), 0, 1) AS ?bad) }
                                GROUP BY ?c }
                     FILTER(!BOUND(?t) || !BOUND(?last) || COALESCE(?undated = 1, false) || ?t >= ?last)
                     BIND(COALESCE(IF(REGEX(STR(?by), "^human:\\S+$"), 1, 0), 0) AS ?mine)
                     BIND(COALESCE(IF(?mine = 1, ?t, ?none), "0001-01-01T00:00:00Z"^^xsd:dateTime) AS ?tp)
                     BIND(COALESCE(IF(?mine = 0, ?t, ?none), "0001-01-01T00:00:00Z"^^xsd:dateTime) AS ?ta) }
             GROUP BY ?c }
  BIND(COALESCE(?untimed = 1, false) AS ?unknown)
  BIND(BOUND(?lastConfirmed) && !?unknown AS ?person)
  BIND(IF(COALESCE(STR(?status), "") = "deprecated", "retired",
       IF(?person && COALESCE(?edited > ?lastConfirmed, false), "edited since a person last confirmed it",
       IF(?person, "confirmed by a person",
       IF(!?unknown && BOUND(?lastChecked) && COALESCE(!BOUND(?edited) || ?lastChecked >= ?edited, false), "checked by automation only",
       IF(!?unknown && BOUND(?lastChecked), "edited since automation last checked it",
          "nobody has checked this yet"))))) AS ?rung)
  BIND(IF(!BOUND(?refuter) || ?rung = "retired", "", IF(?refuter = 1, "a person refuted this", "automation refuted this")) AS ?refuted)
  BIND(IF(?refuter = 1, ?byPerson, ?byAutomation) AS ?refutedLast)
  BIND(IF(?refuted != "" && ?refutedLast > "0001-01-01T00:00:00Z"^^xsd:dateTime, ?refutedLast, ?none) AS ?lastRefuted)
  BIND(IF(COALESCE(STR(?status), "") = "draft", IF(?person, "reopened", "still a draft"),
       IF(COALESCE(STR(?status), "stable") IN ("stable", "deprecated", ""), "",
          CONCAT("status ", IF(STRLEN(STR(?status)) <= 40 && !REGEX(STR(?status), "[^A-Za-z0-9._-]"), STR(?status), "that does not read")))) AS ?draft)
  # FILTER(?rung = "nobody has checked this yet" || ?rung = "edited since automation last checked it")
  # FILTER(?refuted != "")
  # FILTER(?draft = "reopened")
}
ORDER BY ?rung ?title
```

A reopened draft is one a person has confirmed. The open questions themselves are body text, not frontmatter, so the graph does not hold them; `knowledge-report.sh questions` lists each with its day and asker.

A program that needs each concept's label as data reads the `?rung`, `?refuted` and `?draft` columns of this query's table. `knowledge-report.sh labels` prints the same labels as one line of prose for each concept.

## Past its review date

A review date that does not read as a date is never fresh, so the query lists it too. One that reads is past from its instant, as the report reads it, whatever offset it is written with. A bare date is that day at 00:00 in UTC.

```sparql
SELECT ?c ?title ?due
WHERE { ?c schema:name ?title ; schema:expires ?due .
        BIND(UCASE(STR(?due)) AS ?s)
        BIND(COALESCE(REGEX(?s, "^[0-9]{4}-[0-9]{2}-[0-9]{2}(T[0-9]{2}:[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9]))?$")
                      && STR(xsd:date(SUBSTR(?s, 1, 10))) != "", false) AS ?dated)
        BIND(IF(STRLEN(?s) = 10, CONCAT(?s, "T00:00:00Z"), ?s) AS ?when)
        FILTER(!?dated || COALESCE(xsd:dateTime(?when) <= NOW(), true)) }
ORDER BY ?due
```

## Still a draft / Retired

```sparql
SELECT ?c ?title ?status
WHERE { ?c schema:name ?title ; schema:creativeWorkStatus ?status .
        FILTER(STR(?status) IN ("draft", "deprecated")) }
ORDER BY ?status ?title
```

## Most relied-upon (inbound typed relations)

```sparql
SELECT ?target (COUNT(DISTINCT ?s) AS ?reliedOnBy)
WHERE {
  { ?s ?p ?named .
    FILTER(?p IN (dcterms:isPartOf, schema:hasPart, dcterms:references,
                  dcterms:requires, prov:wasDerivedFrom, schema:about,
                  schema:sameAs, dcterms:relation, rdfs:isDefinedBy,
                  dcterms:source, lokf:measures, schema:memberOf,
                  org:member, dcterms:isReplacedBy)) }
  UNION
  { ?s lokf:relations ?relation . ?relation rdf:object ?named }
  FILTER(isIRI(?s) && isIRI(?named))
  # A target written as a path keeps its `.md` in the graph.
  BIND(IRI(REPLACE(STR(?named), "[.]md$", "")) AS ?target)
  ?target schema:name ?title .
  FILTER(?s != ?target)
  FILTER NOT EXISTS { ?s schema:creativeWorkStatus "deprecated" }
  FILTER NOT EXISTS { ?target schema:creativeWorkStatus "deprecated" }
}
GROUP BY ?target
ORDER BY DESC(?reliedOnBy) ?target
```

Each citing concept counts once, a concept never counts for itself, and a retired concept counts on neither side, as `knowledge-report.sh` counts. A target written as a path counts, and so does a relation under `relations`. Two things still differ:

- **A link in a body.** The toolkit writes a link from one concept's body to another as `dcterms:relation`, as it writes a `relatedTo` entry. The query counts it. The report reads the frontmatter alone, and does not.
- **A slot of a domain vocabulary.** The report counts a relation that a concept states in such a slot. The query names the predicates of LOKF's own relation fields, and does not count it.

Join this with "nobody has checked this yet" to get the report's highest-leverage unchecked concepts.

## The bundle in SKOS terms

A catalogue or a glossary tool that imports SKOS concepts reads a bundle through this query. It writes each concept that is not deprecated as a `skos:Concept`, with these statements:

- the title as `skos:prefLabel` and the description as `skos:definition`;
- the body as `dcterms:description`;
- each abbreviation of a glossary term as `skos:altLabel`;
- each relation to another concept that is not deprecated as `skos:related`;
- the concept's `resource` and each of its sources as `dcterms:source`.

A source that is a repository path needs a web address before its link opens the file. Set `?base` to the address of the repository's files, with a slash at the end.

```sparql
PREFIX schema:  <http://schema.org/>
PREFIX skos:    <http://www.w3.org/2004/02/skos/core#>
PREFIX dcterms: <http://purl.org/dc/terms/>
CONSTRUCT {
  ?concept a skos:Concept ;
      skos:prefLabel ?title ;
      skos:definition ?description ;
      dcterms:description ?body ;
      skos:altLabel ?alias ;
      skos:related ?other ;
      dcterms:source ?source .
}
WHERE {
  ?concept schema:name ?title ; schema:text ?body .
  FILTER(isIRI(?concept))
  FILTER NOT EXISTS { ?concept schema:creativeWorkStatus "deprecated" }
  {
    ?concept schema:description ?description .
  } UNION {
    ?concept schema:alternateName ?alias .
  } UNION {
    ?concept ?relation ?other .
    ?other schema:text ?otherBody .
    FILTER(isIRI(?other) && ?other != ?concept)
    FILTER NOT EXISTS { ?other schema:creativeWorkStatus "deprecated" }
  } UNION {
    VALUES ?base { "https://example.org/repository/blob/main/" }
    ?concept schema:isBasedOn?/schema:url ?url .
    # The toolkit writes a repository path in one of two forms: resolved against
    # the concept's own folder, or as it stands when it starts with a dot or
    # holds a space.
    BIND(REPLACE(STR(?concept), "[^/]*$", "") AS ?folder)
    BIND(IF(STRSTARTS(STR(?url), ?folder), STRAFTER(STR(?url), ?folder), STR(?url)) AS ?address)
    BIND(IRI(IF(REGEX(?address, "^[A-Za-z][A-Za-z0-9+.-]*:"), ?address, CONCAT(?base, REPLACE(?address, " ", "%20")))) AS ?source)
  }
}
```

With the query saved as `skos.rq`, this command writes the result as Turtle:

```bash
uv run lokf query knowledge "$(cat skos.rq)" --format ttl > concepts-skos.ttl
```

The result does not keep the kind of a relation: `dependsOn`, `isPartOf` and each other kind become `skos:related`. It does not keep the `generated` record or the `verified` events either. Where the reader of the result needs the trust label, join the table of [the rung query](#the-rung-of-each-concept) on the concept's IRI.
