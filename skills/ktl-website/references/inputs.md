# What the site reads from the repository

Every page comes from a file the repository already holds, so a change to the site is a change to that file. This page lists each input and the rule applied to it, so a page that looks wrong can be traced to its source. Nothing is copied into the site's folder before a build: Hugo reads the files where they are, through the mounts in `hugo.toml`. Only `scripts/prepare.sh` runs first, and what it writes into `generated/` is never committed. After Hugo, `scripts/clean-html.py` cleans each page's raw HTML and `scripts/check-links.py` checks its links.

A file the repository lacks is passed over without a setting: its mount finds nothing, and the part of the site built from it is not drawn.

## The bundle

- `.lokf/knowledge/index.md`: its frontmatter (`base_iri`, `license`, `publisher`, `description`) fills the table on the bundle's overview page, and its text is that page's. The build needs this file.
- Each concept file becomes a page at `/knowledge/<id>/`. Its frontmatter is read as data, so a concept that sets `url`, `aliases`, `draft` or `layout` changes nothing. An id with a capital keeps it in the address. The page shows the concept's type, genre and tags, its definition, its checks, its review date, its sources with any `excerpt`, and its licence or the bundle's. A source under `.lokf/mirror/` names where the ingest fetched it, the source's version and the day, from the committed `.lokf/ingest.lock.yaml`; the confidential cache's lock is never read. The typed relations come from the `graph.json` that `lokf export` writes, both ways, not from the frontmatter.
- Each folder of the bundle is a group in the navigation, from its `index.md`. A new folder does not need a line anywhere.
- Three names are not concepts, by the rule `knowledge-report.sh` follows: `index.md` and `log.md` in any folder, which the lokf toolkit reserves, and `diataxis.md` at the bundle's root, where the KTL Registrar plugin writes its map. A `log.md` in a folder and the root's `diataxis.md` have no page. The plugin writes the map with no `type`, so `lokf export` leaves it out of the four export files. A map that an older plugin wrote has a `type` and becomes a node, until the plugin refreshes it. Each is served as Markdown, and a link to one goes to GitHub. A `diataxis.md` in a folder is a concept like any other.
- A concept's neighbours are listed beside its words: the concepts that point at it, then the concepts it points at, each with its trust dot and the relation.
- `.lokf/knowledge/log.md`: the bundle log page, and `/knowledge/log.xml`, an Atom feed of its newest thirty days, a day being a `## YYYY-MM-DD` section. Every page names the feed in its head.
- `.lokf/scripts/knowledge-report.sh labels` and `health`: the trust label on each concept page and the numbers the health page charts. The site never derives a label itself, and the build stops on a concept with no label.
- `lokf export`, from the sidecar's own environment under the justfile's domain vocabulary: `concepts.jsonld`, `graph.json`, `graph.nt` and `datasets.jsonld` under `/knowledge/`, with every bundle `.md` file as it is in the repository and one `.jsonld` per concept. The graph page draws `graph.json`, and `/graph/?concept=<id>` opens it on that concept.

## The home page

- `README.md`, as written, its `#` title included. Its frontmatter is read as data, so no key in it can move or hide the page. Its Markdown is served at `/index.md`, as a docs page's is. With no README, the page opens with the site's title, its description and the bundle's own introduction.
- A repository with a LinkML schema of its own leads with it: the schema's title and description, and how many classes, slots, enumerations and types it has, each count a link to the page of that kind. A reader can fold the lead away, and the browser keeps it folded. The schema the bundle is written in never leads the page. It is a line of the bundle's part of the navigation, as *The schema's pages* below says.
- A repository with an exhibit leads with it in place of the schema: finished pages of its own, such as an upgrade planner, a timetable or a calculator. The page `/exhibit/` shows them in a frame beside the navigation. They have a line of their own in the navigation, below the guide, and a button in the header, each named by the card's `kind`, else its `title`. On that page the parts of the navigation are closed. The files are served under `/exhibit/pages/`, and `/exhibit/#<page>` opens one of them. The address keeps the frame's place, so a reload or a shared link opens it again. A tool that moves without loading a page keeps its place after `#` or `?`, or at the path of a file it holds, since the site reopens the place by loading it, and the site's host serves no page at any other path. The Display menu's Light or Dark reaches a page that offers both schemes, by `color-scheme: light dark`, as that page's own `color-scheme`. Its `prefers-color-scheme` still reads the system, since a browser does not pass a frame's scheme to it. The card is a file named `exhibit.json` in any folder but the site's own and one whose name starts with a dot, and one git ignores is not read:

  ```json
  {
    "kind": "Upgrade planner",
    "title": "Plan an upgrade",
    "lead": "Say which version you run, and see the steps to the newest one.",
    "pages": "dist",
    "build": "npm ci && npm run build",
    "counts": [{"number": 12, "label": "components", "page": "components.html"}],
    "links": [{"label": "every release", "page": "releases.html"}]
  }
  ```

  `title` and `lead` are required. `pages` is the folder of the finished pages, from the card's own folder, and is that folder when left out. It holds an `index.html`. When it does not, `prepare.sh` runs `build` in the card's folder first. The workflow's checkout holds nothing the tool installed, so `build` installs before it builds. The build stops when the command adds, changes or removes a file the site reads from the disk: one in `docs/`, `.assets/`, `.lokf/knowledge/` or `website/`, or the README, `SPEC.md` or the changelog. Each `page` is a file of the exhibit. Every file of `pages` is served but dot files and `node_modules`, so name a folder that holds the finished pages alone. Where git tracks its `index.html`, the build never runs, and a file git ignores there, such as a local setting, is left out too. The build names each page that loads a script or a stylesheet from another site, which would learn the address of each reader who opens it, and goes on. An `exhibit.json` that the build writes among the pages gives every value but `pages` and `build`.
- The build runs `build` for the card `site.toml`'s `exhibit` names alone. A card the search found is not built, since a card in a vendored folder could run any command: when its pages are not there, the build stops and names the line to add.
- With more than one card, `prepare.sh` names them and the home page leads with none, until `site.toml`'s `exhibit` names one by its path from the root. `exhibit = "none"` leaves the exhibit out. The build stops on a card that is not valid, that names a folder outside the repository or the whole of it, or whose pages hold a symbolic link. A file the search finds that is no JSON object giving a `title`, a `lead`, `pages` or a `build`, such as a test's data, is passed over with a note, and so is a symbolic link that leads out of the repository. Name a card as `exhibit` in `site.toml` to have the build stop on any fault in it.
- The page has no buttons. The navigation lists both parts of the site, and the page ends with a link to the first docs page.

## The two parts

- The guide is the home page, the specification and the docs pages. The knowledge bundle is the bundle's own page, its groups and concepts, the health page, the graph and the log. The changelog, the data and the page for a missing address are in neither.
- The two keep apart by colour and by words. The bundle's part of the navigation and its pages take the bundle's colour, `--bundle` in `site.css`, where the rest of the site has `--brand`. The line under the header is in the colour of the page's part.
- A page of either part names its part above its title, the home page too. The name links that part's first page, except on that page. On a page of the schema the bundle is written in, the line says so. The line draws the part's icon on a narrow screen alone, since on a wide one the navigation's open heading beside it shows the same icon.
- In the navigation, a closed part says under its name what it holds: *The repository in its own words* for the guide, and for the bundle how many concepts it has, *each labelled with who has checked it*.
- The guide's part lists the quick start under Home, drawn with the emphasis the bundle's graph has. Nothing sets it. It is a docs page named `quick-start`, `quickstart` or `getting-started`, or else the first heading of one of those names, or *Get started*, looked for in the install page, then in each docs page, then in the README. A site with none has no such line.
- Every page links back to the repository: the header's button, or on a narrow screen, where the header has no room for it, the last line of the menu. Each says GitHub for a repository on GitHub, and Repository on another forge.
- A schema of the repository's own is a third part, in the guide's colour. Its pages name it in the line above their titles.

## The specification

- A root `SPEC.md` becomes the page `/spec/`, as written, titled by its first `#` heading and laid out as a docs page is, with the list of its sections and an *Edit this page* link. Its frontmatter is read as data, as the README's is. The navigation lists it as *Specification*, under *Home* in the Guide part. With no `SPEC.md`, none of this is drawn.
- Its Markdown is served at `/spec.md`, as a docs page's is, and `llms.txt` lists it. A link to `SPEC.md` goes to the page, and a relative link inside the file is resolved from the repository's root, as the README's is.

## The docs pages

- Each `.md` file under `docs/` becomes a page at `/docs/<name>/`, in lower case. A folder's `index.md` is that folder's own page. A file or folder whose name starts with a dot is left out, and so is a folder `docsExclude` names.
- The title is the frontmatter's `title`, or the file's first `#` heading. Other frontmatter keys do not reach Hugo. Under a frontmatter title, a file whose sections start at `#` has them drawn a level down, and one whose sections start at `##` keeps them, so no page skips a level below its title.
- Each page's Markdown is served at `/docs/<name>.md`: the file from its `#` title down, with every link, image and raw-HTML address made a full one, so it reads the same away from the site. Fenced code is left as written. The page's head names the file as its `text/markdown` alternate, and `llms.txt` lists it.
- A figure or a PDF file of the folder is served as it is: a file whose name ends in `.avif`, `.gif`, `.ico`, `.jpeg`, `.jpg`, `.pdf`, `.png`, `.svg` or `.webp`, in capitals or not. No file of another kind is served, since a browser would run an HTML or XML document, whatever its name ends in, as a page of the site's origin. A link to one goes to the file on GitHub. The same holds for `.assets/`, and the bundle serves its Markdown alone.
- The pages sit in groups in the navigation, found or set as [customising.md](customising.md) says.

## Retellings

- A docs file named `<page>.<language>-simple.md` retells `<page>.md` beside it. Both pages offer *Full* and the retelling above their titles. The retelling's button reads *For readers aged 13 to 18* when the file says "This page is for readers aged 13 to 18.", and *In shorter words* otherwise.
- A concept retells the one concept it is `derivedFrom` when it names its readers, in `audience` or in a tag such as `audience-13-18`.
- A retelling has no line in the navigation, and a page with no retelling does not show a choice.

## The schema's pages

- The schema is the file `site.toml`'s `schema` names, when it is set: a path from the root, or `pkg:<package>/<path>` for a schema inside a Python package, found without importing it in the environment of the uv project `schemaProject` names. Otherwise it is the first `src/<name>/schema/<name>.yaml` whose folder and file share a name, in `site.toml`'s `linkml` folder, at the root, then under `.linkml/`.
- With none, it is the schema the bundle is written in: the domain vocabulary in `.lokf/schema/catalogue.yaml`, or in `.lokf/schema/domain.yaml`, the name it had before, on a host whose bundle federates others, or else LOKF core, `.lokf/schema/lokf.yaml` or the copy in the `lokf` package that `.lokf/uv.lock` pins. Its overview says so and names LOKF's version, and its elements have no `/elements/<Name>/` address, since their identifiers resolve elsewhere. It describes the bundle and not the repository, so it has no part of the navigation and no button: the bundle's part has one line for it, *Bundle schema*, its pages are in the bundle's colour, and its overview lists its elements.
- `prepare.sh` runs LinkML's `gen-doc` on it, with the LinkML that `.lokf/uv.lock` already pins, so the site does not add a tool for it. Each class, slot, enumeration and type has `gen-doc`'s own page under `/schema/classes/`, `/schema/slots/`, `/schema/enums/` and `/schema/types/`, its name's case kept: a class has its Mermaid diagram, its slots with the inherited ones, where it is used, its mappings, and its YAML as written and as induced. Imports are read, so a type such as `string` has a page.
- Each element also answers at `/elements/<Name>/`, whatever its kind, which sends the browser on to its page. That is the address mkdocs gave it and the one a schema's w3id rules point at, so it does not need a setting. `/elements/` itself goes to the overview.
- The overview shows an entity-relationship diagram of the whole schema, which `gen-erdiagram` writes. When that diagram is too large for Mermaid to draw, the overview shows it without attributes, and when that too is too large, the class hierarchy. The schema file is served beside the pages, with each local file it imports at the same relative path, so the served copy loads as the repository's does.
- `gen-doc` writes for mkdocs, so its frontmatter and search wrapper are removed and each `<details>` is given the blank lines that make its YAML a code block.
- Search covers the schema's overview, classes and enumerations, and leaves its slots and types out.

## The workspace

- A repository with `.github/workflows/knowledge-federation.yaml` is a domain host, whose workflow serves the host's workspace at `workspace/` beside the site. Its graph page offers *The workspace*, under the heading *Context workspace*: each member bundle in a room of its own, with the links between bundles dashed. On any other repository the choice is greyed.

## The data

- The site serves the repository's data under `/browse/` as SQLite databases: those the repository holds, and those the build makes of its data files and of its schema's examples. A repository with none of them has no data pages. `browse = "none"` in `site.toml` serves no data.
- The repository's own databases are each `.sqlite`, `.sqlite3` or `.db` file directly in `data/`, or in the folder `site.toml`'s `browse` names from the repository's root. Nothing else in the folder is served. When the folder `browse` names holds no database, `prepare.sh` first runs `browseBuild` from the repository's root. The build stops when that command adds, changes or removes a file the site reads from the disk, as it does for an exhibit's `build`.
- With no `browse`, `scripts/data-db.py` makes a database of the YAML and JSON files directly in `data/`, and one of each folder in it, where the repository has a LinkML schema of its own to read them by. A file is an object of the class its name begins with, up to the first hyphen. A file with no class in its name is an object of the class its type designator names, or else of the first class LinkML's validator passes it as, of those whose slots hold all its keys.
- A folder of `data/` whose files are larger than 25 MB together makes no database, since a browser holds a whole database in memory, and the page at `/browse/` links the folder on the forge. A folder with no object of a class makes none either.
- Where the schema shown is in a LinkML project of the repository, the one that holds `src/<name>/schema/`, `data-db.py` makes a database of the project's `tests/data/valid`, the schema's examples, and one of `tests/data/invalid`, its counter-examples, whatever `browse` names. Each file is an example of the class its name begins with, as `linkml-run-examples` reads it. `tests/data/problem/` is not read.
- A database the build makes has a `files` table, which says of each file its class, whether it conforms to the schema and what LinkML's validator found in it, and a table for each class, with a row for each object of the class: the file's own and each one inlined in it. The check is the one `linkml-validate` runs, in which a slot the class does not have is a problem. The database's description says how many files conform.
- Where a table is named after a class of the repository's schema, whatever the case of its letters, the data pages say so and link the class's page.
- The Datasette metadata beside them, `metadata.yaml`, `metadata.yml` or `metadata.json`, is served as `metadata.json` without its `plugins` settings. No page reads them, and they can hold a credential.
- Two metadata files stop the build, and so does a database with a journal beside it that is not empty, since a copy of it could be torn.
- The page at `/browse/` gives each database a section, titled and described from the metadata's `databases` entry when it has one, with its size, a download link and a link to the database's own page. The navigation lists the page before the changelog.
- A database's page is at `/browse/<name>/`, named after its file in lower case, with a hyphen for each run of other characters. It shows the database in the reader's browser. SQLite's own WebAssembly build opens a copy of the file there, for reading alone, and nothing the reader does leaves the browser. The build is two libraries of `hugo.toml`, `sqlite3` and `sqlite3-wasm`, fetched once at build time and checked by hash, so the page loads nothing from another site. A site with no data never fetches them. The page names the release of SQLite that runs it, and the list of the databases links SQLite Wasm's own pages.
- The page lists the tables and views with a count of each one's rows. A table's rows come a hundred to a page, with a search, filters, a sort on each column's heading and a count of each value of a column. A value that names a row of another table links to that row, under the row's label. A row has a page of its own, which lists the rows of other tables that point at it. The SQL tab runs the reader's own statement. A table's rows and a statement's rows download as CSV.
- Each view has an address, so a link opens it again: `#/<table>?owner=Acme&_sort_desc=cost`, or `#/<table>/<key>` for one row. The options are Datasette's: `_search`, `_sort`, `_sort_desc`, `_page`, `_facet`, and a filter as `<column>=<value>` or `<column>__<how>=<value>`, where `<how>` is `exact`, `not`, `contains`, `startswith`, `gt`, `gte`, `lt`, `lte`, `isnull` or `notnull`. `#/?sql=<statement>` puts a statement in the SQL box, where it waits for the reader to run it.
- From the metadata the page reads a database's `title`, `description`, `source`, `source_url`, `license` and `license_url`, and for each of its `tables` the `description`, `hidden`, `label_column`, `sort`, `sort_desc`, `facets` and `columns`. `hidden` keeps a table out of the list and no reader out of the table: the whole file is public.
- A search uses a table's FTS5 index where it has one, and finds each word and each word's beginning. Any other table is searched for the words in every column. SQLite's build has no FTS3 or FTS4, so an index of those kinds is not listed, and the table it covers is searched as one with none.
- The reader's browser downloads the whole file before the page shows a table, and holds it in memory.

## Diagrams and figures

- A ```` ```mermaid ```` block on any page, quoted or not, is drawn in the reader's browser, by Mermaid's tiny build, which draws no mindmap or architecture diagram and no KaTeX: [customising.md](customising.md) names the whole of Mermaid in its place. The script that draws it loads only on a page that has one.
- The figures and PDF files of `.assets/` are served under `/assets/`. A click on a figure opens it over the page, as large as the window allows.
- An SVG that holds a script, an event handler or a `javascript:` address stops the build, since a browser opens an SVG as a page of its own. `scripts/check-svg.py` reads each as XML, so a prefix, a character reference or a name in capitals hides nothing. The build stops too on a `foreignObject` or XHTML element, a `data:` address a browser opens as a page, a DOCTYPE, an `xml-stylesheet` instruction, a file that is not well-formed XML, and a compressed `.svgz`.
- An image from another site loads from that site's own address. The page does not send a referrer with the request.

## Links

- A relative link or image in any Markdown the site renders is resolved against the file it was written in, and a path that starts with `/` against the repository's root, as GitHub reads it. It goes to the page built from the file it names, to the figure or PDF file under `/assets/` or `/docs/`, or to the file on GitHub at the commit the site was built from. A `knowledge_bundle/...` path reads as `.lokf/knowledge/...`. A link to a release's heading in the changelog, as GitHub names it, goes to that release's page.
- An Obsidian `[[wikilink]]` in a concept becomes a link to the concept whose id is the name, or ends in `/name`, when exactly one does. Otherwise the text stays as written. The match is by pattern, so one inside a code span is rewritten too.
- A link to a concept shows the concept's trust label and definition on hover or focus.
- Raw HTML's relative `src`, `srcset` and `href` addresses resolve as a Markdown link's do. After the build, `scripts/clean-html.py` cleans it to the tags GitHub allows in a README: a tag GitHub allows keeps the attributes it allows, an address that is not `http`, `https`, `mailto`, a path or a fragment is dropped, and any other markup, such as a `<meta>` refresh or a `<style>`, is shown as text and named on the build's log. Comments go, and every element is closed. A class or a `data-` attribute stays only where the site's own rendering wrote it: on a heading's link, a diagram, an alert, a link's preview, a footnote and highlighted code. So a file cannot draw a trust label, name itself in a search filter or word a preview, in its text or in the list of a page's sections. An `<input>` stays only as a task list's checkbox. A Content-Security-Policy in every page stays as a second guard: a script loads only from the site's own `js/` and `pagefind/` folders. A Markdown link whose address is not `http`, `https`, `mailto` or a path goes nowhere.
- A Hugo shortcode, `{{< name >}}` or `{{% name %}}`, is shown as written, in a code block or out of one.
- After the build, `scripts/check-links.py` fails it when a link between the site's own pages, a link to a heading or a page's social card does not resolve, or when a link that starts with `/` falls outside the site's path. It reads the full addresses in `llms.txt`, `llms-full.txt` and every Markdown file the site serves. Links that leave the site are not checked.

## The changelog

- Keep a Changelog headings, `## [x.y.z] - YYYY-MM-DD`, become one page per release under `/changelog/version/`. What is under `## [Unreleased]` stays on the changelog's own page, under an Unreleased heading. The changelog is last in the navigation.
- A release whose tag git has links the repository, the docs folder and `.lokf/knowledge/` at that tag on GitHub, and the release itself. The tag is `releaseTag` with the release's number in place of `{version}`.

## `llms.txt` and `llms-full.txt`

- `/llms.txt` opens with the site's description, then lists the four export files, the data page and the schema file when there are, the home page, the specification and each docs page by its Markdown file, and every concept with its Markdown file and its trust label.
- `/llms-full.txt` holds every concept's text in one file, each under its address, trust label, type and definition, with every link a full address and its headings under the concept's title.

## `badge.json`

- `/badge.json` says how many of the bundle's concepts a person confirmed, as `n of m`, where `m` counts every concept, a retired one included, as the health line and the health page count them, under the label `KTL scorecard` and the mark of the Knowledge Trust Ladder (KTL), in the form a shields.io endpoint badge reads. A README shows the image `https://img.shields.io/endpoint?url=<site>/badge.json` and links it to `<site>/health/`, where `<site>` is the site's address.

## What search leaves out

- The release pages, the schema's slots and types, and a concept's record card apart from its definition. The card's type, genre and trust label are the Type, Genre and Trust filters beside the search box.
- The exhibit's own pages, which the site did not write, so none of them can name itself in a filter. The site's page at `exhibit/` is found by the exhibit's title and lead.
