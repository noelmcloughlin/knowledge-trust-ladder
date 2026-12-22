# The same labels as SPARQL (optional)

This page is for people who run `just lokf-serve`. That serves a SPARQL endpoint at `http://127.0.0.1:8000/sparql` with the LOKF prefixes preset, so no `PREFIX` lines are needed. Nothing in the **curator** skill requires these queries: the report is computed from frontmatter. They are here because the questions are natural graph questions once the bundle is projected.

> Written from the LOKF schema's declared slot URIs (`verified` ->
> `lokf:verified`, its `by`/`at` -> `prov:wasAssociatedWith` /
> `prov:endedAtTime`; `generated` -> `prov:wasGeneratedBy`; `status` ->
> `schema:creativeWorkStatus`; `stale_after` -> `schema:expires`; `title` ->
> `schema:name`). Check them against your own `just lokf-convert` output
> once. Engines differ on date/dateTime comparisons, so review dates are
> compared as `YYYY-MM-DD` strings below, and event times as whole strings.

Only a current event sets the rung: one not earlier than the last edit, the later of `generated` and `revised`. Each query below finds that edit as `?edited`. A retired concept matches them too, so leave out `status: deprecated` where it matters.

## Nobody has checked this yet

```sparql
SELECT ?c ?title
WHERE { ?c schema:name ?title . FILTER(isIRI(?c))
        OPTIONAL { SELECT ?c (MAX(?t) AS ?edited)
                   WHERE { { ?c prov:wasGeneratedBy/prov:endedAtTime ?t } UNION { ?c lokf:revised/prov:endedAtTime ?t } }
                   GROUP BY ?c }
        FILTER NOT EXISTS { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
                            FILTER(!BOUND(?edited) || STR(?at) >= STR(?edited)) }
        FILTER NOT EXISTS { ?c lokf:verified ?h . ?h prov:wasAssociatedWith ?hb ; prov:endedAtTime ?ht .
                            FILTER(STRSTARTS(STR(?hb), "human:")) } }
ORDER BY ?title
```

## Checked by automation only

```sparql
SELECT ?c ?title
WHERE { ?c schema:name ?title .
        OPTIONAL { SELECT ?c (MAX(?t) AS ?edited)
                   WHERE { { ?c prov:wasGeneratedBy/prov:endedAtTime ?t } UNION { ?c lokf:revised/prov:endedAtTime ?t } }
                   GROUP BY ?c }
        FILTER EXISTS { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
                        FILTER(!BOUND(?edited) || STR(?at) >= STR(?edited)) }
        FILTER NOT EXISTS { ?c lokf:verified ?h . ?h prov:wasAssociatedWith ?hb ; prov:endedAtTime ?ht .
                            FILTER(STRSTARTS(STR(?hb), "human:")) } }
ORDER BY ?title
```

## Confirmed by a person (latest confirmation)

```sparql
SELECT ?c ?title (MAX(?at) AS ?lastConfirmed)
WHERE { ?c schema:name ?title ; lokf:verified ?v .
        ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
        FILTER(STRSTARTS(STR(?by), "human:"))
        OPTIONAL { SELECT ?c (MAX(?t) AS ?edited)
                   WHERE { { ?c prov:wasGeneratedBy/prov:endedAtTime ?t } UNION { ?c lokf:revised/prov:endedAtTime ?t } }
                   GROUP BY ?c }
        FILTER(!BOUND(?edited) || STR(?at) >= STR(?edited)) }
GROUP BY ?c ?title
ORDER BY ?lastConfirmed
```

## Edited since a person last confirmed it

```sparql
SELECT ?c ?title ?edited ?lastConfirmed
WHERE {
  ?c schema:name ?title .
  { SELECT ?c (MAX(?t) AS ?edited)
    WHERE { { ?c prov:wasGeneratedBy/prov:endedAtTime ?t } UNION { ?c lokf:revised/prov:endedAtTime ?t } }
    GROUP BY ?c }
  { SELECT ?c (MAX(?at) AS ?lastConfirmed)
    WHERE { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
            FILTER(STRSTARTS(STR(?by), "human:")) }
    GROUP BY ?c }
  FILTER(STR(?edited) > STR(?lastConfirmed))
}
ORDER BY DESC(?edited)
```

## Edited since automation last checked it

```sparql
SELECT ?c ?title ?edited ?lastChecked
WHERE {
  ?c schema:name ?title .
  { SELECT ?c (MAX(?t) AS ?edited)
    WHERE { { ?c prov:wasGeneratedBy/prov:endedAtTime ?t } UNION { ?c lokf:revised/prov:endedAtTime ?t } }
    GROUP BY ?c }
  { SELECT ?c (MAX(?at) AS ?lastChecked)
    WHERE { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at . }
    GROUP BY ?c }
  FILTER(STR(?edited) > STR(?lastChecked))
  FILTER NOT EXISTS { ?c lokf:verified ?h . ?h prov:wasAssociatedWith ?hb ; prov:endedAtTime ?ht .
                      FILTER(STRSTARTS(STR(?hb), "human:")) }
}
ORDER BY DESC(?edited)
```

The report counts such a concept under *nobody has checked this yet*.

## Past its review date

A review date that does not read as a date is never fresh, so the query lists it too.

```sparql
SELECT ?c ?title ?due
WHERE { ?c schema:name ?title ; schema:expires ?due .
        FILTER(!REGEX(STR(?due), "^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])")
               || SUBSTR(STR(?due), 1, 10) <= SUBSTR(STR(NOW()), 1, 10)) }
ORDER BY ?due
```

## Still a draft / Retired

```sparql
SELECT ?c ?title ?status
WHERE { ?c schema:name ?title ; schema:creativeWorkStatus ?status .
        FILTER(STR(?status) IN ("draft", "deprecated")) }
ORDER BY ?status ?title
```

## Reopened (a draft a person had confirmed)

```sparql
SELECT ?c ?title (MAX(?at) AS ?lastConfirmed)
WHERE { ?c schema:name ?title ; schema:creativeWorkStatus "draft" ; lokf:verified ?v .
        ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at .
        FILTER(STRSTARTS(STR(?by), "human:")) }
GROUP BY ?c ?title
ORDER BY ?lastConfirmed
```

The open questions themselves are body text, not frontmatter, so the graph does not hold them; `knowledge-report.sh questions` lists each with its day and asker.

## Most relied-upon (inbound typed relations)

```sparql
SELECT ?target (COUNT(DISTINCT ?s) AS ?reliedOnBy)
WHERE { ?s ?p ?target .
        FILTER(?p IN (dcterms:isPartOf, schema:hasPart, dcterms:references,
                      dcterms:requires, prov:wasDerivedFrom, schema:about,
                      schema:sameAs, dcterms:relation, rdfs:isDefinedBy,
                      dcterms:source))
        FILTER(?s != ?target) }
GROUP BY ?target
ORDER BY DESC(?reliedOnBy)
```

Each citing concept counts once, and a concept never counts for itself, as `knowledge-report.sh` counts. Join this with "nobody has checked this yet" to get the report's highest-leverage unchecked concepts.
