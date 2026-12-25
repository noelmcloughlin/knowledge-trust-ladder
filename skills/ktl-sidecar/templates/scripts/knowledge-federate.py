#!/usr/bin/env python3
# The federation build of a domain host. It builds the workspace from the
# domain bundle, proposes moving the domain's members to newer releases, and
# reads the workspace. A domain is a thin LOKF bundle whose concepts are
# other bundles. Each is a `MemberBundle`, or a `MemberCatalogue` when that
# bundle is a domain in turn, and names one released zip and its checksum.
# For a bundle that releases no zip, the concept names the concepts.jsonld
# that the bundle's site serves, with that file's checksum. The schema is
# .lokf/schema/catalogue.yaml, and the design is at
# https://w3id.org/ktl/docs/federation/. A bundle released before the
# schema took that name types its concepts `Domain` and `MemberDomain`, and
# the build reads those names as it reads the new ones.
#
# The build resolves the members into a lock, and fetches and verifies each
# file. It registers and exports each bundle with the lokf toolkit, loads one
# named graph per bundle, gates the links between bundles, and swaps the new
# workspace for the old. It takes each member, and the top Catalogue concept's
# settings, as a person last confirmed them. It follows a member that is a
# domain in turn as deep as the top Catalogue concept's `max_depth` allows. It
# runs no agent, and it never writes to the bundle.
#
# Run it from the host's sidecar environment, so it uses the lokf and
# pyoxigraph the host's lock names and installs nothing of its own:
#
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py build --tag v0.2.0
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py build --verify-only
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py members
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py serve
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py query snapshot/queries/labels.rq
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py mcp
#   uv run --project .lokf .lokf/scripts/knowledge-federate.py diff OLD NEW
#
# `build` writes snapshot.new/. Once the gate passes, it moves snapshot/
# aside and renames snapshot.new/ to snapshot/. A reader never sees half a
# workspace: one that opens it between the two renames finds none and must
# try again. A failed build leaves the previous snapshot in place. Given
# `--previous`, the workspace the release before built, the build holds a
# member whose confirmed file cannot be fetched as that workspace holds it.
# A pull request's check runs `--verify-only`, which takes the member
# concepts as they stand, runs every step up to the gate in a temporary
# folder, and writes nothing.
#
# `members` is the domain's librarian, a script and not a model. It proposes
# moving each member to its newest release or served file, as operations in
# .lokf/patch.yaml for the pen (knowledge-apply.sh), so that the sidecar's
# librarian workflow can run it as AGENT_CLI. `members --add owner/repo`
# drafts a member concept from a repository's newest bundle release, and
# `members --add <address>` from the concepts.jsonld a site serves.
#
# `serve`, `query` and `mcp` read the workspace that `--snapshot` names: a
# folder, a workspace-<tag>.zip, or the site that serves it. `--member`
# limits a reader to some bundles. `serve` and `query` use the toolkit's
# store and server, and `mcp` is the `lokf-registry` server of section 11.4
# of the LOKF specification. `diff` says what changed between two
# workspaces, for a release's notes.
#
# The snapshot holds index.md, llms.txt, workspace.lock.yaml,
# lokf-registry.yaml, registry.jsonld, graph.nq, graph.json (for a site's
# graph page), gate-report.md and queries/*.rq. Under export/<slug>/ it
# holds the four files lokf export writes. Under
# bundles/<slug>/.lokf/knowledge/ it holds each release, unpacked or written
# out, and read-only.
#
# gh verifies attestations, and fetches a member in a private or internal
# GitHub repository, which answers 404 to a request without a credential.
# This script gives gh the token in KNOWLEDGE_FEDERATE_TOKEN, as GH_TOKEN,
# and sends no credential in a request of its own.
"""The federation build, the domain's librarian, and a reader over the snapshot."""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import hashlib
import functools
import http.client
import ipaddress
import itertools
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

import yaml

NAME = "knowledge-federate"
ACTOR = "process:knowledge-federate"
USER_AGENT = "knowledge-federate (https://github.com/noelmcloughlin/knowledge-trust-ladder)"
DEFAULT_MAX_BYTES = 200 * 1024 * 1024
# The most files a bundle zip may hold. A bundle holds a file a concept, so
# this is far above any real one, and it keeps a zip of many tiny entries
# from filling the disk's inodes within --max-bytes.
MAX_ENTRIES = 100_000
# A distribution's name becomes a file name in the workspace, so it is one
# plain segment: no folder, no leading dot, nothing a shell or a path reads.
# It ends .jsonld for a served file and .zip for a zip, since the workspace's
# site serves the file under that name.
PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
# A member's zip may hold concepts and the images they show, as the release
# workflow packs them. Any other file is refused: the workspace's site would
# serve it, and the toolkit loads the schema a pyproject.toml names.
BUNDLE_SUFFIXES = (".md", ".gif", ".jpeg", ".jpg", ".png", ".webp")
NO_BUNDLE_FILE = "is neither Markdown (.md) nor an image (.gif, .jpeg, .jpg, .png, .webp), the files a bundle zip holds"
# A member's schema may import LOKF core, placed beside it, and LinkML's own
# schemas. LinkML would fetch or read any other import with none of these
# checks.
SCHEMA_IMPORT = re.compile(r"lokf|linkml:[A-Za-z][A-Za-z0-9_]*")
LINKML_PREFIX = "https://w3id.org/linkml/"


def bundle_file(name: str) -> bool:
    """Whether a path in a bundle is a file a member's zip may hold."""
    return pathlib.PurePosixPath(name).suffix.lower() in BUNDLE_SUFFIXES


def plain(text, limit: int = 200) -> str:
    """Text from a member's files as one line a reader sees: each run of white space one space, no control or format character, at most `limit` characters. A member's index title and licence go into the workspace index, which the MCP server gives a reader as its instructions, so neither may add a line."""
    seen = "".join(ch for ch in str(text or "") if unicodedata.category(ch) not in ("Cc", "Cf", "Zl", "Zp") or ch in "\t\n\r ")
    return " ".join(seen.split())[:limit]


def cell(text, limit: int = 200) -> str:
    """`plain` text for a cell of a Markdown table or the words of a link: a pipe, a bracket and a backtick lose their meaning."""
    return re.sub(r"([|\[\]`<>\\])", r"\\\1", plain(text, limit))


def angled(iri) -> str:
    """An address as a Markdown autolink, or as `cell` text when it holds what an address cannot: white space or an angle bracket."""
    return f"<{iri}>" if re.fullmatch(r"[^\s<>]+", str(iri or "")) else cell(iri)
# The librarian wrapper passes no credential under a name gh reads, so the
# job's token arrives under this one. It is removed from this process's
# environment here, and only gh is given it, never lokf or another command.
JOB_TOKEN = os.environ.pop("KNOWLEDGE_FEDERATE_TOKEN", "")
# Where a member may be fetched from: by default only http and https to a
# public address, since a check fetches the address a pull request proposes
# before any person has read it. --allow-local adds local paths and private
# addresses, and a confirmed `private_addresses: allow` on the top Catalogue
# concept adds private addresses.
ALLOW_LOCAL = False
ALLOW_PRIVATE = False
# How many tiers of members a build follows unless the top Catalogue concept's
# `max_depth` says otherwise; the domain's own members are tier 1.
DEFAULT_MAX_DEPTH = 3
# A bundle's sensitivity, lowest first: the words knowledge-ingest.py uses
# for what a repository may hold, here for what a workspace may.
SENSITIVITY = ("public", "internal", "confidential")
# The media type of the concepts.jsonld a bundle that releases no zip serves.
SERVED_TYPE = "application/ld+json"
DCAT = "http://www.w3.org/ns/dcat#"
VOID = "http://rdfs.org/ns/void#"
DCTERMS = "http://purl.org/dc/terms/"
SPDX = "http://spdx.org/rdf/terms#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDF_TYPE = RDF + "type"
XSD = "http://www.w3.org/2001/XMLSchema#"
LOKF_NS = "https://w3id.org/lokf/"
# Relation slots whose target is documented as an outside resource, so a
# target no member owns is correct usage there, not a link the gate judges
# (the toolkit's --check-refs reads them the same way).
EXTERNAL_OK = {"definedBy", "source"}
# A checksum as a member concept or a lock gives it. The digest names the
# file in the cache, so a checksum of any other form is refused before it
# is used, or a path in it could reach outside the cache.
CHECKSUM = re.compile(r"^sha256:[0-9a-fA-F]{64}$")
GITHUB_RELEASE = re.compile(
    r"^https://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)/releases/download/(?P<tag>[^/]+)/(?P<asset>[^/]+)$"
)
# An owner and a repository as gh is given them. GITHUB_RELEASE takes a
# dot in an owner and the names . and .. for a repository, and either
# would make a path of the GitHub API name another resource.
GITHUB_OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
GITHUB_REPO = re.compile(r"(?!\.{1,2}$)[A-Za-z0-9_.-]+")


def named_digest(checksum) -> str:
    """The sha256 digest a distribution's checksum names, lowercase, or "" when it names none.

    LOKF writes a checksum as {algorithm: sha256, checksum_value: <hex>}.
    A member catalogue's older release may name the string sha256:<hex> in its
    member concepts, so the build reads both forms.
    """
    if isinstance(checksum, dict):
        checksum = f"{checksum.get('algorithm')}:{checksum.get('checksum_value')}"
    checksum = str(checksum or "")
    return checksum[7:].lower() if CHECKSUM.fullmatch(checksum) else ""


def sha256_checksum(sha: str) -> dict:
    """A distribution's checksum as LOKF writes it."""
    return {"algorithm": "sha256", "checksum_value": sha}


class Failed(Exception):
    """A finding that stops the build; the message says what and where."""


class Unobtainable(Failed):
    """The bytes a person confirmed are not where the member concept says: the address does not answer, or serves other bytes now.

    Only this failure lets the build hold a member at its last good state.
    `other_bytes` is true when the address served other bytes, and `access`
    when it refused the request or served a page in place of the file, so
    that a credential might get the file.
    """

    def __init__(self, msg: str, other_bytes: bool = False, access: bool = False):
        super().__init__(msg)
        self.other_bytes = other_bytes
        self.access = access


def say(msg: str) -> None:
    print(f"{NAME}: {msg}", flush=True)


def warn(msg: str) -> None:
    print(f"{NAME}: {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# the host and its domain bundle
# ---------------------------------------------------------------------------
def find_root(given: str | None) -> pathlib.Path:
    """The repository root: the directory holding .lokf/knowledge/index.md, given or found above the current one."""
    if given:
        root = pathlib.Path(given).resolve()
        if not (root / ".lokf" / "knowledge" / "index.md").is_file():
            raise Failed(f"{root} has no .lokf/knowledge/index.md")
        return root
    here = pathlib.Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / ".lokf" / "knowledge" / "index.md").is_file():
            return candidate
    raise Failed("no .lokf/knowledge/index.md here or above; pass --root")


def read_frontmatter(path: pathlib.Path) -> dict:
    """A concept's frontmatter as the toolkit reads it (its parser, so a bare `verified` mapping and OKF aliases read the same)."""
    from lokf.parse import parse_concept

    return parse_concept(str(path))


class Member:
    """One MemberBundle or MemberCatalogue concept, resolved: where its zip is and what it must be."""

    def __init__(self, concept_path: pathlib.Path, data: dict, parent_iri: str, tier: int, ancestors: tuple[str, ...] = (), concept_iri: str = ""):
        self.concept_path = concept_path
        self.slug = concept_path.stem
        self.data = data
        # `parents` holds the domain concepts that name this bundle, and
        # `concepts` the member concepts, which the lock records so that a
        # domain above can find each by its IRI. `ancestors` holds the
        # base_iris of the domains above, the build's first, so that a
        # domain that names one of them is refused.
        self.parents = [parent_iri]
        self.concepts = [concept_iri] if concept_iri else []
        self.ancestors = tuple(ancestors)
        self.tier = tier
        # A MemberCatalogue says the zip is a domain. A MemberBundle whose zip
        # holds one is followed too, and is_domain then says so in the lock.
        self.declared_domain = str(data.get("type") or "") in MEMBER_CATALOGUE_TYPES
        self.is_domain = self.declared_domain
        self.base_iri = str(data.get("base_iri") or "")
        self.version = str(data.get("version") or "")
        self.release = str(data.get("release") or "")
        self.title = str(data.get("title") or self.slug)
        # The version the concept names now, when the build takes an earlier
        # one a person confirmed; empty when it takes the concept as it stands.
        self.waits = ""
        # How sensitive the bundle's subject is, as the member concept says,
        # public unless it says otherwise.
        self.sensitivity = str(data.get("sensitivity") or "public")
        dists = data.get("distribution") or []
        if not isinstance(dists, list) or not dists or not all(isinstance(d, dict) for d in dists):
            raise Failed(f"{concept_path}: a MemberBundle names its zip under distribution, a list of mappings")
        dist = dists[0]
        self.zip_url = str(dist.get("access_url") or "")
        self.zip_name = str(dist.get("name") or pathlib.PurePosixPath(urllib.parse.urlparse(self.zip_url).path).name)
        if not PLAIN_NAME.fullmatch(self.zip_name):
            raise Failed(f"{concept_path}: distribution.name must be one plain file name, not {self.zip_name!r}")
        # The first distribution is what the build fetches: the release's
        # zip, or the concepts.jsonld a site serves (section 11.1 of the LOKF
        # specification). The build writes that file out as the bundle it was
        # exported from, so the rest of the build reads it as a zip's.
        self.served = self.zip_name.endswith(".jsonld") or str(dist.get("media_type") or "") == SERVED_TYPE
        # The workspace's site serves the file under this name: x.html would
        # be a page, whatever the media type says.
        if not self.zip_name.endswith(".jsonld" if self.served else ".zip"):
            raise Failed(f"{concept_path}: distribution.name must end {'.jsonld, as a served file' if self.served else '.zip, as a release zip'} does, not {self.zip_name!r}")
        # Why the build holds the member as the previous workspace held it,
        # when the bytes a person confirmed could not be fetched; empty
        # otherwise. `named_sha256` keeps the digest the concept names when
        # the member is held at an earlier release.
        self.held = ""
        self.named_sha256 = ""
        # True when a check takes the member as a pull request proposes it,
        # which no person has confirmed yet. Such a member is never held or
        # left out, since the check is there to fetch what a person is asked
        # to confirm.
        self.proposed = False
        self.sha256 = named_digest(dist.get("checksum"))
        if not self.sha256:
            raise Failed(f"{concept_path}: distribution.checksum must name a sha256 digest of 64 hex digits, not {dist.get('checksum')!r}")
        if not self.base_iri or not self.zip_url:
            raise Failed(f"{concept_path}: base_iri and distribution.access_url are required")
        # A further distribution ending .yaml is the bundle's schema, which
        # knowledge-release.yaml attaches beside the zip. The build validates
        # the bundle against it instead of LOKF core alone. One named
        # workspace-*.zip is the workspace a member catalogue built for that
        # release, whose lock says which release of each member it took.
        self.schema_url = self.schema_name = self.schema_sha256 = ""
        self.workspace_url = self.workspace_name = self.workspace_sha256 = ""
        for extra in dists[1:]:
            url = str(extra.get("access_url") or "")
            name = str(extra.get("name") or pathlib.PurePosixPath(urllib.parse.urlparse(url).path).name)
            if not PLAIN_NAME.fullmatch(name):
                raise Failed(f"{concept_path}: a further distribution's name must be one plain file name, not {name!r}")
            if name.endswith((".yaml", ".yml")) and not self.schema_url:
                self.schema_url, self.schema_name = url, name
                self.schema_sha256 = self.further_digest(extra, "schema", name)
            elif name.startswith("workspace-") and name.endswith(".zip") and not self.workspace_url:
                self.workspace_url, self.workspace_name = url, name
                self.workspace_sha256 = self.further_digest(extra, "workspace", name)
        m = None if self.served else GITHUB_RELEASE.match(self.zip_url)
        self.github = (m.group("owner"), m.group("repo"), m.group("tag")) if m else None
        if self.github:
            owner, repo, tag = self.github
            self.source_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{tag}/.lokf/knowledge"
            self.repo = f"git+https://github.com/{owner}/{repo}.git@{tag}"
            # A person confirms one release, and the schema and the workspace
            # are attached to it beside the zip, so a further distribution
            # from another release, or another repository, is a mistake.
            for what, url in (("schema", self.schema_url), ("workspace", self.workspace_url)):
                other = GITHUB_RELEASE.match(url) if url else None
                if other and (other.group("owner"), other.group("repo"), other.group("tag")) != self.github:
                    raise Failed(f"{concept_path}: the {what} distribution is from release {other.group('tag')} of {other.group('owner')}/{other.group('repo')}, "
                                 f"and the zip from {tag} of {owner}/{repo}; a member names the files of one release")
        else:
            # A served bundle's site serves each concept's Markdown beside
            # the file, as a KTL site does. A release elsewhere has no public
            # copy of its sources.
            self.source_base = self.zip_url.rsplit("/", 1)[0] if self.served and self.zip_url.startswith(("http://", "https://")) else ""
            self.repo = None

    def further_digest(self, dist: dict, what: str, name: str) -> str:
        """The sha256 digest a further distribution's checksum names. Like the zip's checksum, it must name one."""
        sha = named_digest(dist.get("checksum"))
        if not sha:
            raise Failed(f"{self.concept_path}: the {what} distribution {name} needs a checksum naming a sha256 digest of 64 hex digits, not {dist.get('checksum')!r}")
        return sha

    def lock_entry(self) -> dict:
        entry = {
            "slug": self.slug,
            "title": self.title,
            "base_iri": self.base_iri,
            "version": self.version,
            ("served" if self.served else "zip"): self.zip_url,
            "sha256": self.sha256,
            "member_of": sorted(self.parents),
            "concepts": sorted(self.concepts),
            "tier": self.tier,
            "kind": "domain" if self.is_domain else "bundle",
            "sensitivity": self.sensitivity,
        }
        if self.release:
            entry["release"] = self.release
        if self.schema_url:
            entry["schema"] = {"url": self.schema_url, "sha256": self.schema_sha256}
        if self.workspace_url:
            entry["workspace"] = {"url": self.workspace_url, "sha256": self.workspace_sha256}
        if self.github:
            entry["repository"] = f"{self.github[0]}/{self.github[1]}"
        if self.source_base:
            entry["source_base"] = self.source_base
        if self.held:
            entry["held"] = self.held
        return entry


# The classes of the catalogue vocabulary that type a concept, with the names
# the schema gave them before, which a released zip keeps for good.
CATALOGUE_TYPES = ("Catalogue", "Domain")
MEMBER_CATALOGUE_TYPES = ("MemberCatalogue", "MemberDomain")


def read_domain(knowledge: pathlib.Path):
    """The Catalogue concepts and the member concepts (MemberBundle or MemberCatalogue) of one bundle folder, each one that is not current left out, under the schema's old names too."""
    from lokf.model import load_bundle

    bundle = load_bundle(knowledge)
    domains, members = [], []
    for c in bundle.concepts:
        if c.type not in (*CATALOGUE_TYPES, "MemberBundle", *MEMBER_CATALOGUE_TYPES):
            continue
        # YAML reads false and 0 as values, and each is a status OKF does not define.
        status = c.data.get("status")
        status = "" if status is None else str(status).lower() if isinstance(status, bool) else str(status)
        if status == "deprecated":
            # A retired concept stays for links and history and takes no
            # part: a renamed domain's old concept is no second top, and a
            # retired member is neither built nor moved.
            say(f"{bundle.iri(c)}: retired (status: deprecated), left out")
            continue
        if status not in ("", "draft", "stable"):
            # OKF 0.3 (5.4) reads a status outside its list as not stable,
            # and a consumer that keeps to current knowledge leaves the
            # concept out, as a retired one is.
            say(f"{bundle.iri(c)}: status {' '.join(status.split())!r} is none of draft, stable and deprecated, so it is not current; left out")
            continue
        (domains if c.type in CATALOGUE_TYPES else members).append(c)
    return bundle, domains, members


def nested_type(top) -> str:
    """The class that types a member which is a catalogue in turn, by the name the host's own vocabulary has for it: a host whose top concept is still a Domain has not moved to catalogue.yaml, and its schema declares MemberDomain alone."""
    return "MemberDomain" if top.type == "Domain" else "MemberCatalogue"


def top_domain(bundle, domains):
    """The one Catalogue concept no other Catalogue in the bundle contains: the top of a build that starts here, whatever catalogue names this bundle in turn."""
    if not domains:
        raise Failed(f"{bundle.root}: no concept of type Catalogue; this bundle is not a domain catalogue")
    iris = {bundle.iri(d) for d in domains}
    tops = [d for d in domains if not any(t in iris for t in (d.data.get("isPartOf") or []))]
    if len(tops) != 1:
        raise Failed(f"{bundle.root}: expected one top Catalogue concept, found {len(tops)}")
    return tops[0]


# A person's actor as OKF section 7 writes one and lokf reads it: the whole
# value is `human:` and an id with no space in it.
PERSON = re.compile(r"human:\S+")


def person_events(data: dict) -> list[tuple[str, str, dt.datetime | None]]:
    """Each person's `verified` event of a concept: its actor, its time as written, and its time read, None when that does not parse."""
    events = data.get("verified")
    events = [events] if isinstance(events, dict) else events if isinstance(events, list) else []
    return [(e["by"], str(e.get("at") or "").strip(), when(e.get("at")))
            for e in events if isinstance(e, dict) and isinstance(e.get("by"), str) and PERSON.fullmatch(e["by"])]


def event_key(event: tuple[str, str, dt.datetime | None]) -> tuple[str, str]:
    """One event as a value to compare, its time in UTC, so a file written again with the same time spelled another way still matches."""
    by, written, at = event
    return by, at.astimezone(dt.timezone.utc).isoformat() if at else written


def confirming_events(data: dict) -> list[tuple[str, str, dt.datetime | None]]:
    """The person's events that confirm a concept as it stands: those whose time reads and is not earlier than its last change.

    That is the current event of OKF 0.3 section 5.3, by the rule
    knowledge-report.sh uses. When the time of a change does not read, no
    event is current.
    """
    edited, unreadable = last_change(data)
    if unreadable:
        return []
    return [e for e in person_events(data) if e[2] is not None and (edited is None or e[2] >= edited)]


def confirmed_text(concept, iri: str, path_iri: str, history: bool) -> tuple[dict | None, str]:
    """The concept as a person last confirmed it, or None, with a line that says how it was found or why not.

    When no person confirmed the text as it stands, `history` allows the
    newest text a person confirmed in the first-parent history of this path,
    so a text that stood only on a side branch never counts. That text must
    have the concept's IRI (`id`, else `path_iri`), since a confirmation
    belongs to the concept it names. One of its confirming events must still
    stand now: a person who removed their event withdrew it from every
    earlier text. The walk stops where the path held another concept, none,
    or a retired one, since only a person's confirmation brings back a
    member that left.
    """
    if confirmed_by_person(concept.data):
        return concept.data, ""
    if not history:
        return None, "no person has confirmed it in that domain's release, whose zip holds no history to find an earlier confirmation"
    git = shutil.which("git")
    if not git:
        return None, "no person has confirmed it as it stands, and git is not here to find an earlier confirmation"
    path = pathlib.Path(concept.path).resolve()
    top = subprocess.run([git, "-C", str(path.parent), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        return None, "no person has confirmed it as it stands, and its folder has no git history to find an earlier confirmation"
    toplevel = pathlib.Path(top.stdout.strip()).resolve()
    rel = path.relative_to(toplevel).as_posix()
    standing = {event_key(e) for e in person_events(concept.data)}
    log = subprocess.run([git, "-C", str(toplevel), "log", "--first-parent", "--format=%H", "--", rel], capture_output=True, text=True)
    here = path.read_bytes()
    withdrawn = False
    with tempfile.TemporaryDirectory(prefix="federate-history-") as tmp:
        older = pathlib.Path(tmp) / path.name
        for commit in log.stdout.split() if log.returncode == 0 else []:
            shown = subprocess.run([git, "-C", str(toplevel), "show", f"{commit}:{rel}"], capture_output=True)
            if shown.returncode != 0:
                break  # the commit that removed the file: what came before is a concept that left
            if shown.stdout == here:
                continue  # the text as it stands, already read
            older.write_bytes(shown.stdout)
            try:
                data = read_frontmatter(older)
            except (ValueError, yaml.YAMLError):
                break  # a text the toolkit does not read as a concept confirms none
            if (data.get("id") or path_iri) != iri or str(data.get("status") or "") == "deprecated":
                break
            if confirmed_by_person(data):
                if any(event_key(e) in standing for e in confirming_events(data)):
                    return data, f"as a person confirmed it at commit {commit[:12]}"
                withdrawn = True
    if withdrawn:
        return None, "the person who confirmed an earlier text has removed that confirmation"
    shallow = subprocess.run([git, "-C", str(toplevel), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True).stdout.strip() == "true"
    return None, "no person has confirmed it" + (" in the history this shallow clone holds" if shallow else "")


def as_built(released: tuple[dict, str] | None, iri: str, concept: dict) -> tuple[dict | None, str]:
    """A member catalogue's member as that domain's build took it, from the lock in the workspace it released, or None.

    `released` is that lock and the workspace's file name. The entry is
    found by the member concept's IRI, which a lock records from format 3 on.
    """
    if released is None:
        return None, "no person has confirmed it in that domain's release, whose zip holds no history to find an earlier confirmation"
    lock, name = released
    if str(lock.get("knowledge_federate_lock") or "") in ("1", "2"):
        return None, f"no person has confirmed it in that domain's release, and the lock in {name} predates format 3, so it names no member concept"
    entry = next((m for m in lock.get("members") or [] if iri in (m.get("concepts") or [])), None)
    if entry is None:
        return None, f"no person has confirmed it in that domain's release, and the lock in {name} lists no release of it"
    return entry_data(entry, concept.get("title")), f"as that domain's own build took it, which the lock in {name} records"


def entry_data(entry: dict, title) -> dict:
    """The frontmatter a member concept at a lock entry's release would hold, so the build fetches and checks that release as it does any member's."""
    url = str(entry.get("zip") or entry.get("served") or "")
    dists = [{"name": pathlib.PurePosixPath(urllib.parse.urlparse(url).path).name, "access_url": url, "checksum": sha256_checksum(entry.get("sha256"))}]
    if entry.get("served"):
        dists[0]["media_type"] = SERVED_TYPE
    for extra in (entry.get("schema"), entry.get("workspace")):
        if isinstance(extra, dict):
            dists.append({"name": pathlib.PurePosixPath(urllib.parse.urlparse(str(extra.get("url") or "")).path).name,
                          "access_url": extra.get("url"), "checksum": sha256_checksum(extra.get("sha256"))})
    data = {"type": "MemberCatalogue" if entry.get("kind") == "domain" else "MemberBundle", "title": title,
            "base_iri": entry.get("base_iri"), "version": entry.get("version"), "release": entry.get("release"), "distribution": dists}
    if entry.get("sensitivity"):
        data["sensitivity"] = entry["sensitivity"]
    return data


def take_confirmed(bundle, concepts, history: bool, waiting: list[dict], released: tuple[dict, str] | None = None) -> list[tuple[pathlib.Path, dict, str, str]]:
    """Each member concept as a person last confirmed it, and a line in `waiting` for each one that is not, or not as it stands.

    Each comes with its IRI, and with the version its concept names now when
    it is built at an earlier one, so an error can say what waits. Without
    `history` (a member catalogue's zip), one that waits is taken from the lock
    in `released`, when that lock records it.
    """
    taken = []
    for c in concepts:
        iri, proposed = bundle.iri(c), str(c.data.get("version") or "")
        data, how = confirmed_text(c, iri, bundle.resolve(c.concept_id), history)
        if data is None and not history:
            data, how = as_built(released, iri, c.data)
        note = {"concept": iri, "base_iri": str(c.data.get("base_iri") or ""), "proposed": proposed}
        if data is None:
            say(f"{iri}: left out, because {how}; it joins once a person confirms it" + ("" if history else " and that domain releases again"))
            waiting.append({**note, "built": None})
            continue
        moved = ""
        if data is not c.data:
            moved = proposed or "a newer release"
            say(f"{iri}: {moved} waits for a person's confirmation; built at {data.get('version') or 'the release'}, {how}")
            # The entry names the namespace the build takes, since a move
            # may change it, and the build finds a member held or left out
            # by that namespace.
            waiting.append({**note, "base_iri": str(data.get("base_iri") or ""), "built": str(data.get("version") or "")})
        taken.append((c.path, data, moved, iri))
    return taken


def repository_visibility(root: pathlib.Path, given: str) -> str:
    """The host repository's visibility: --visibility, else what gh says when it can, else unknown, which counts as public."""
    if given:
        return given
    gh = shutil.which("gh")
    if gh:
        done = subprocess.run([gh, "repo", "view", "--json", "visibility", "--jq", ".visibility"], cwd=str(root), capture_output=True, text=True, env=gh_env())
        if done.returncode == 0 and done.stdout.strip().lower() in ("public", "private", "internal"):
            return done.stdout.strip().lower()
    return "unknown"


def sensitivity_refusal(member, clearance: str, visibility) -> str:
    """Why a member may not join this workspace for its sensitivity, or nothing when it may.

    Section 11.5 of the LOKF specification has a registry refuse a member its
    owner has not cleared, because metadata cleared piece by piece can
    identify someone when aggregated. The clearance is the top Catalogue
    concept's `sensitivity`, as a person confirmed it. A confidential bundle
    joins no workspace, and an internal one only a workspace built in a
    private or internal repository.
    """
    s = member.sensitivity
    if s not in SENSITIVITY:
        return f"{member.slug}: sensitivity must be public, internal or confidential, not {s!r}"
    if s == "confidential":
        return f"{member.slug}: its sensitivity is confidential, and a confidential bundle joins no workspace"
    if SENSITIVITY.index(s) > SENSITIVITY.index(clearance):
        return (f"{member.slug}: its sensitivity is {s}, and the domain has cleared {clearance} only; a person clears {s} "
                f"by confirming `sensitivity: {s}` on the Catalogue concept, or the member leaves")
    if s == "internal":
        seen = visibility()
        if seen not in ("private", "internal"):
            said = "has an unknown visibility, which counts as public" if seen == "unknown" else f"is {seen}"
            return (f"{member.slug}: its sensitivity is internal, and this repository {said}, so the release that carries the workspace would be too; "
                    "build it in a private or internal repository, and pass --visibility where gh cannot say")
    return ""


def stricter(member: Member, standing: dict) -> None:
    """Take the sensitivity a member concept says as it stands when it is higher than the one a person confirmed.

    A person's confirmation is asked before a bundle may join more widely,
    never before it may join less widely, so a raised sensitivity counts at
    once.
    """
    said = str(standing.get("sensitivity") or "public")
    if member.sensitivity in SENSITIVITY and said in SENSITIVITY and SENSITIVITY.index(said) > SENSITIVITY.index(member.sensitivity):
        say(f"{member.slug}: its concept as it stands says sensitivity {said}, which counts at once, before a person confirms it")
        member.sensitivity = said


def waits_note(member) -> str:
    """For a member built at the release a person last confirmed: what its concept names now, and what admits it."""
    if not member.waits:
        return ""
    return f"; {member.slug} is built at {member.version}, the release a person last confirmed, and its concept now names {member.waits}, which joins once a person confirms it"


# ---------------------------------------------------------------------------
# fetching and verifying a release zip
# ---------------------------------------------------------------------------
def private_host(host: str | None) -> bool:
    """Whether a host name is, or resolves to, a loopback, private, link-local, reserved or otherwise not global address."""
    if not host:
        return False
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except (socket.gaierror, UnicodeError):
        return False  # a name that does not resolve is no address; the request fails on its own
    return any(private_address(address) for address in addresses)


def private_address(address: str) -> bool:
    """Whether an address is anything but a public one.

    is_private leaves out the shared address space, 100.64.0.0/10, which
    carrier NAT, a Tailscale network and Alibaba Cloud's metadata service
    (100.100.100.200) use. So an address that is not global is refused too.
    """
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
            or ip.is_unspecified or not ip.is_global)


def connect_public(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
    """Open a connection as socket.create_connection does, to an address that was checked, unless the build may reach the host's own network.

    refuse_private checks a member's host before the request, and the
    connection resolves the name again. A name whose answer changes between
    the two (DNS rebinding) would pass the check, so this resolves the name
    once and connects to the address it checked.
    """
    if ALLOW_PRIVATE:
        return socket.create_connection(address, timeout, source_address)
    host, port = address
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for *_, sockaddr in infos:
        if private_address(sockaddr[0]):
            raise Failed(f"{host} resolves to {sockaddr[0]}, a private address, which a member is not fetched from unless a "
                         "person confirms private_addresses: allow on the Catalogue concept, or the build runs with --allow-local")
    last: OSError | None = None
    for family, kind, proto, _, sockaddr in infos:
        sock = socket.socket(family, kind, proto)
        try:
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as e:
            sock.close()
            last = e
    raise last or OSError(f"{host} resolves to no address")


class PublicHTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect_public


class PublicHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect_public


# Through a proxy the connection is to the proxy, which resolves the
# member's name itself, so only the check before the request applies.
class PublicHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(http.client.HTTPConnection if req.has_proxy() else PublicHTTPConnection, req)


class PublicHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        proxied = req.has_proxy() or req._tunnel_host
        return self.do_open(http.client.HTTPSConnection if proxied else PublicHTTPSConnection, req, context=self._context)


def allow_private_from(top, domain_iri: str, bundle, confirmed: dict | None) -> None:
    """Let the build reach private addresses when a person confirmed `private_addresses: allow` on the top Catalogue concept.

    Unlike the other settings, a check (--verify-only) does not take it as
    it stands: a pull request that sets it would open the runner's network
    to a member the same pull request proposes.
    """
    global ALLOW_PRIVATE
    if confirmed is None:
        confirmed, _ = confirmed_text(top, domain_iri, bundle.resolve(top.concept_id), True)
    policy = str((confirmed or {}).get("private_addresses") or "refuse")
    if policy not in ("refuse", "allow"):
        raise Failed(f"{top.path}: private_addresses must be refuse or allow, not {policy!r}")
    if policy == "allow":
        ALLOW_PRIVATE = True
        say(f"{domain_iri}: a person confirmed private_addresses: allow, so members may be fetched from the host's own network")
    elif str(top.data.get("private_addresses") or "refuse") == "allow":
        say(f"{domain_iri}: its private_addresses: allow waits for a person's confirmation; members at private addresses are not fetched")


def refuse_private(url: str) -> None:
    """Refuse a member's address that is, or resolves to, a private one, unless the build may reach the host's own network."""
    if ALLOW_PRIVATE:
        return
    host = urllib.parse.urlparse(url).hostname
    if private_host(host):
        raise Failed(f"{url}: {host} is a private address, which a member is not fetched from unless a person confirms "
                     "private_addresses: allow on the Catalogue concept, or the build runs with --allow-local")


class Redirects(urllib.request.HTTPRedirectHandler):
    """The redirects a download follows: five at most, each to http or https, never from https to http, and never from a public address to a private one.

    A release URL redirects to the host that stores its asset. A check
    fetches the address a pull request proposes before any person has
    confirmed it, so a redirect may not lead into the runner's network.
    """

    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlparse(req.full_url), urllib.parse.urlparse(newurl)
        if new.scheme not in ("http", "https") or (old.scheme == "https" and new.scheme != "https"):
            raise urllib.error.HTTPError(newurl, code, f"a redirect from {old.scheme} to {new.scheme or 'no scheme'} is refused", headers, None)
        if private_host(new.hostname) and not private_host(old.hostname):
            raise urllib.error.HTTPError(newurl, code, f"a redirect from {old.hostname} to {new.hostname}, a private address, is refused", headers, None)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(Redirects())
# A member's address, which refuse_private checked, is checked again at the
# connection. A workspace that a reader names may be on the reader's network.
MEMBER_OPENER = urllib.request.build_opener(Redirects(), PublicHTTPHandler(), PublicHTTPSHandler())


def http_fetch(url: str, accept: str | None = None, headers: dict | None = None, max_bytes: int | None = None,
               timeout: int = 60, member: bool = False) -> tuple[int, dict, bytes]:
    """GET an http(s) URL: its status, its headers named in lower case, and its body, read no further than max_bytes.

    A conditional request the server answers 304 comes back with no body,
    since urllib raises it as an error. Any other error status raises.
    """
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **({"Accept": accept} if accept else {}), **(headers or {})})
    try:
        resp = (MEMBER_OPENER if member else OPENER).open(req, timeout=timeout)  # noqa: S310 - a URL a person confirmed, or the workspace a reader names
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return 304, {k.lower(): v for k, v in e.headers.items()}, b""
        raise
    with resp:
        chunks, total = [], 0
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            total += len(chunk)
            if max_bytes is not None and total > max_bytes:
                raise Failed(f"{url}: more than {max_bytes} bytes, which --max-bytes refuses")
            chunks.append(chunk)
        # The address that answered, after any redirect, beside the headers.
        return resp.status, {**{k.lower(): v for k, v in resp.headers.items()}, ":url": resp.geturl()}, b"".join(chunks)


def http_get(url: str, accept: str | None = None, timeout: int = 60, max_bytes: int | None = None, member: bool = False) -> bytes:
    return http_fetch(url, accept=accept, timeout=timeout, max_bytes=max_bytes, member=member)[2]


def fetch(url: str, dest: pathlib.Path, max_bytes: int = DEFAULT_MAX_BYTES) -> tuple[str, str]:
    """Copy a local path or file:// URL, or download an http(s) URL, to dest, refusing one of more than max_bytes before it is all read.

    Returns the address that answered, after any redirect, and the media
    type it gave, each empty for a local file.
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme in ("", "file"):
        if not ALLOW_LOCAL:
            raise Failed(f"{url}: a member is fetched over http or https; a local path or file:// address needs --allow-local")
        src = pathlib.Path(urllib.request.url2pathname(parsed.path) if parsed.scheme == "file" else url)
        if not src.is_file():
            raise Unobtainable(f"{url}: no such file")
        if src.stat().st_size > max_bytes:
            raise Failed(f"{url}: more than {max_bytes} bytes, which --max-bytes refuses")
        shutil.copyfile(src, dest)
        return "", ""
    if parsed.scheme not in ("http", "https"):
        raise Failed(f"{url}: only http(s), file:// and local paths are fetched")
    refuse_private(url)
    # A server error, a rate limit, a timeout or a dropped connection is
    # tried again twice, a second and then two seconds later, so a moment's
    # outage neither holds a member nor stops a release. Any other answer
    # counts the first time.
    last: Exception | None = None
    for attempt in range(3):
        try:
            _, headers, body = http_fetch(url, max_bytes=max_bytes, member=True)
            dest.write_bytes(body)
            return str(headers.get(":url") or url), str(headers.get("content-type") or "")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Unobtainable(f"{url}: could not be fetched, because access was refused ({e})", access=True) from e
            if e.code < 500 and e.code != 429:
                raise Unobtainable(f"{url}: could not be fetched ({e})", access=e.code == 404) from e
            last = e
        except (OSError, http.client.HTTPException) as e:  # URLError, a timeout and a dropped connection are each an OSError
            last = e
        if attempt < 2:
            time.sleep(1 << attempt)
    raise Unobtainable(f"{url}: could not be fetched ({last})") from last


def digest(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_zip(path: pathlib.Path, max_bytes: int) -> None:
    """Refuse a zip that could reach outside the bundle or exhaust the disk, before anything in it is read."""
    with zipfile.ZipFile(path) as zf:
        if len(zf.infolist()) > MAX_ENTRIES:
            raise Failed(f"{path.name}: holds {len(zf.infolist())} entries, more than the {MAX_ENTRIES} a bundle zip may")
        total = 0
        for info in zf.infolist():
            name = info.filename
            total += info.file_size
            if total > max_bytes:
                raise Failed(f"{path.name}: unpacks to more than {max_bytes} bytes")
            if name.startswith(("/", "\\")) or ".." in pathlib.PurePosixPath(name).parts or "\\" in name:
                raise Failed(f"{path.name}: entry {name!r} leaves the archive root")
            if any(part.startswith(".") for part in pathlib.PurePosixPath(name).parts):
                raise Failed(f"{path.name}: entry {name!r} is hidden, which a bundle zip never carries (a .git folder there would be run by git)")
            if not info.is_dir() and not bundle_file(name):
                raise Failed(f"{path.name}: entry {name!r} {NO_BUNDLE_FILE}; "
                             "the workspace's site would serve it, and the toolkit reads a pyproject.toml in a bundle")
            if not name.startswith("knowledge/"):
                raise Failed(f"{path.name}: entry {name!r} is outside knowledge/, the root the release workflow packs")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise Failed(f"{path.name}: entry {name!r} is a symbolic link, which a bundle zip never carries")


def gh_env() -> dict | None:
    """The environment gh runs in: this one, with the job's token as GH_TOKEN when it came."""
    return {**os.environ, "GH_TOKEN": JOB_TOKEN} if JOB_TOKEN else None


@functools.cache
def gh_has_credential(gh: str) -> bool:
    if JOB_TOKEN or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        return True
    return subprocess.run([gh, "auth", "status"], capture_output=True, text=True).returncode == 0


# The workflows that sign what a build fetches: a bundle's zip and schema
# are attested by its release workflow, a domain's workspace by its
# federation workflow. An attestation made by any other workflow in the
# repository does not count, because gh checks the signer by these paths.
RELEASE_WORKFLOW = ".github/workflows/knowledge-release.yaml"
FEDERATION_WORKFLOW = ".github/workflows/knowledge-federation.yaml"
# gh matches --signer-workflow exactly from 2.102.0; before it, as a prefix
# and with its dots as any character. The flag itself came in 2.51.0.
GH_EXACT_SIGNER = (2, 102, 0)


@functools.cache
def gh_version(gh: str) -> tuple[int, ...]:
    done = subprocess.run([gh, "--version"], capture_output=True, text=True)
    m = re.search(r"gh version (\d+)\.(\d+)\.(\d+)", done.stdout or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def verify_attestation(path: pathlib.Path, owner: str, repo: str, workflow: str = RELEASE_WORKFLOW) -> str:
    """gh attestation verify, pinned to the workflow that signs the file; the verdict as one line."""
    gh = shutil.which("gh")
    if not gh:
        raise Failed(f"{path.name}: gh is not installed, so the attestation of {owner}/{repo} cannot be checked; "
                     "install gh, or pass --no-attestation to build without it")
    version = gh_version(gh)
    if version < (2, 51, 0):
        raise Failed(f"{path.name}: gh {'.'.join(map(str, version))} cannot pin the workflow that signed an attestation; "
                     "install gh 2.102.0 or later, or pass --no-attestation")
    if not gh_has_credential(gh):
        raise Failed(f"{path.name}: gh has no credential to verify the attestation of {owner}/{repo}. "
                     "In the librarian workflow, set the repository variables AGENT_USE_JOB_TOKEN to true and "
                     "AGENT_API_KEY_ENV to KNOWLEDGE_FEDERATE_TOKEN; elsewhere, run gh auth login, or pass --no-attestation")
    signer = f"{owner}/{repo}/{workflow}"
    done = subprocess.run([gh, "attestation", "verify", str(path), "--repo", f"{owner}/{repo}", "--signer-workflow", signer],
                          capture_output=True, text=True, env=gh_env())
    moved = ""
    if done.returncode != 0 and "HTTP 404" in (done.stderr or done.stdout) and version >= GH_EXACT_SIGNER:
        # A repository moved to another owner answers 404 for the attestations
        # made before the move; its old owner still lists them.
        done = subprocess.run([gh, "attestation", "verify", str(path), "--owner", owner, "--signer-workflow", signer],
                              capture_output=True, text=True, env=gh_env())
        moved = f", found under {owner}, as a repository that moved keeps its earlier attestations there"
    if done.returncode != 0:
        # A private repository's release workflow attests nothing unless it is told to.
        private = (f". The release of {owner}/{repo} was read through gh, as a private repository's is, and such a repository's release workflow attests "
                   "only where its variable KNOWLEDGE_ATTEST_PRIVATE is true, which needs GitHub Enterprise Cloud") if (owner, repo) in THROUGH_GH else ""
        where = f", under {owner} too" if moved else ""
        raise Failed(f"{path.name}: gh attestation verify failed for {signer}{where}: {(done.stderr or done.stdout).strip()[:300]}{private}")
    loose = "" if version >= GH_EXACT_SIGNER else f", matched loosely by gh {'.'.join(map(str, version))}; 2.102.0 matches it exactly"
    return f"attested by {workflow.rsplit('/', 1)[-1]} of {owner}/{repo}{moved}{loose}"


# ---------------------------------------------------------------------------
# a release asset of a private repository, through gh
# ---------------------------------------------------------------------------
# The status gh api ends a refusal with, as in "gh: Not Found (HTTP 404)".
GH_STATUS = re.compile(r"\(HTTP (\d{3})\)\s*$")
# The repositories whose release gh had to fetch in this run. Their other
# files are asked of gh at once, since the address a member concept names
# answers the same way for every file of one repository.
THROUGH_GH: set[tuple[str, str]] = set()
# What a host does for a member in a private or internal repository.
PRIVATE_HINT = ("a member in a private or internal repository is read through gh, with a credential that can read that repository: run gh auth login, "
                "or in a workflow store such a token as the secret KNOWLEDGE_FEDERATE_TOKEN, since the job's own token reads its own repository alone")


def release_asset(url: str) -> tuple[str, str, str, str] | None:
    """The owner, repository, tag and asset a GitHub release download address names, or None for any other address.

    The four make a path of the GitHub API, which gh asks with a credential.
    So an address is no release address when its parts could name another
    resource there: a query or a fragment, an owner or a repository GitHub
    would not name, or a tag of dots or with a slash.
    """
    m = GITHUB_RELEASE.match(url)
    if not m or "?" in url or "#" in url:
        return None
    owner, repo = m.group("owner"), m.group("repo")
    tag, asset = urllib.parse.unquote(m.group("tag")), urllib.parse.unquote(m.group("asset"))
    if not GITHUB_OWNER.fullmatch(owner) or not GITHUB_REPO.fullmatch(repo):
        return None
    if tag in (".", "..") or "/" in tag or "/" in asset or not tag.isprintable() or not asset.isprintable():
        return None
    return owner, repo, tag, asset


def gh_ready() -> str | None:
    """gh, when it is installed and holds a credential, else None."""
    gh = shutil.which("gh")
    return gh if gh and gh_has_credential(gh) else None


def gh_api(gh: str, endpoint: str, accept: str, dest: pathlib.Path | None = None, timeout: int = 60) -> tuple[int, bytes, str]:
    """One request to the GitHub API through gh: the status, the answer, and what gh said of a refusal.

    Only gh holds the credential. It is told the host by name, so the
    credential goes to github.com whatever host gh asks by default, and to
    no host a redirect leads to. The status is 0 when gh gave none: it could
    not connect, or it ran out of time.
    """
    args = [gh, "api", endpoint, "--hostname", "github.com", "-H", f"Accept: {accept}"]
    try:
        if dest is None:
            done = subprocess.run(args, capture_output=True, env=gh_env(), timeout=timeout)
        else:
            with dest.open("wb") as out:
                done = subprocess.run(args, stdout=out, stderr=subprocess.PIPE, env=gh_env(), timeout=timeout)
    except subprocess.TimeoutExpired:
        return 0, b"", f"gh gave no answer in {timeout} seconds"
    if done.returncode == 0:
        return 200, done.stdout or b"", ""
    said = " ".join((done.stderr or b"").decode("utf-8", "replace").split())[:300]
    m = GH_STATUS.search(said)
    return (int(m.group(1)) if m else 0), b"", said or "gh said nothing"


def gh_api_patient(gh: str, endpoint: str, accept: str, dest: pathlib.Path | None = None, timeout: int = 60) -> tuple[int, bytes, str]:
    """gh_api, tried again twice after a server error, a rate limit or no answer, as fetch tries a download again."""
    answer = 0, b"", ""
    for attempt in range(3):
        answer = gh_api(gh, endpoint, accept, dest, timeout)
        if answer[0] and answer[0] < 500 and answer[0] != 429:
            break
        if attempt < 2:
            time.sleep(1 << attempt)
    return answer


@functools.cache
def gh_release(gh: str, owner: str, repo: str, tag: str) -> tuple[int, dict, str]:
    """A release as the GitHub API gives it, asked through gh once in a run: the status, the release, and what gh said of a refusal."""
    status, body, said = gh_api_patient(gh, f"repos/{owner}/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}", "application/vnd.github+json")
    if status != 200:
        return status, {}, said
    try:
        release = json.loads(body)
    except ValueError:
        release = None
    if not isinstance(release, dict):
        return 0, {}, "the answer is no release"
    return 200, release, ""


def refused_credential(what: str, owner: str, repo: str, said: str) -> Failed:
    """The finding for a credential GitHub refused. It stops the build, since no member that needs the credential can be fetched until the host renews it."""
    return Failed(f"{what}: GitHub refused the credential gh holds, asked for {owner}/{repo} ({said}); renew the token the build is given as "
                  "KNOWLEDGE_FEDERATE_TOKEN, or run gh auth login")


def fetch_through_gh(gh: str, url: str, asset: tuple[str, str, str, str], sha256: str, dest: pathlib.Path, max_bytes: int, what: str, first: str) -> None:
    """Fetch a GitHub release asset through gh to dest and check it against sha256.

    `first` says what the address itself answered, for the finding. The
    release's record is read before the file, so an asset larger than
    max_bytes, or one whose recorded digest is not the one named, is refused
    with nothing downloaded.
    """
    owner, repo, tag, name = asset
    before = f"{first}; " if first else f"{url}: "
    status, release, said = gh_release(gh, owner, repo, tag)
    if status == 401:
        raise refused_credential(what, owner, repo, said)
    if status != 200:
        hint = ""
        if status == 404:
            hint = f". GitHub answers 404 both for a release that is not there and for a repository the credential may not read, and {PRIVATE_HINT}"
        raise Unobtainable(f"{before}gh could not read release {tag} of {owner}/{repo} ({said}){hint}")
    found = next((a for a in release.get("assets") or [] if isinstance(a, dict) and a.get("name") == name), None)
    if found is None or not isinstance(found.get("id"), int):
        raise Unobtainable(f"{before}release {tag} of {owner}/{repo} carries no file named {name}")
    if isinstance(found.get("size"), int) and found["size"] > max_bytes:
        raise Failed(f"{url}: more than {max_bytes} bytes, which --max-bytes refuses")
    recorded = named_digest(found.get("digest"))
    if recorded and recorded != sha256:
        raise Unobtainable(f"{what}: {url} has sha256 {recorded} in GitHub's record of the release, not the {sha256} the member concept names", other_bytes=True)
    status, _, said = gh_api_patient(gh, f"repos/{owner}/{repo}/releases/assets/{found['id']}", "application/octet-stream", dest, timeout=600)
    if status == 401:
        raise refused_credential(what, owner, repo, said)
    if status != 200:
        raise Unobtainable(f"{before}gh could not fetch {name} from release {tag} of {owner}/{repo} ({said})")
    if dest.stat().st_size > max_bytes:
        raise Failed(f"{url}: more than {max_bytes} bytes, which --max-bytes refuses")
    got = digest(dest)
    if got != sha256:
        raise Unobtainable(f"{what}: {url} has sha256 {got}, not the {sha256} the member concept names", other_bytes=True)
    THROUGH_GH.add((owner, repo))


def other_file(url: str, dest: pathlib.Path, got: str, sha256: str, answered: tuple[str, str], what: str, zipped: bool) -> Unobtainable:
    """The finding for a file whose digest is not the one named.

    An address that answers with a page, where a sign-in, a proxy or an
    error stands in for the file, did not give the file, and the finding
    says so instead of reporting a wrong checksum or a replaced asset.
    """
    final, media = answered
    with dest.open("rb") as f:
        start = f.read(4)
    page = media.split(";", 1)[0].strip().lower() in ("text/html", "application/xhtml+xml")
    if page or (zipped and start not in (b"PK\x03\x04", b"PK\x05\x06")):
        where = f" from {final}" if final and final != url else ""
        return Unobtainable(f"{what}: {url} answered with {media or 'no media type'}{where}, which is not the {'zip' if zipped else 'file'} the member concept names: "
                            "a sign-in, proxy or error page stands in for it", access=True)
    return Unobtainable(f"{what}: {url} has sha256 {got}, not the {sha256} the member concept names", other_bytes=True)


def fetch_checked(url: str, sha256: str, dest: pathlib.Path, max_bytes: int, what: str, zipped: bool) -> None:
    """Fetch a file a member concept names to dest, and check it against the checksum the concept names.

    The address is asked first, with no credential, as any reader asks it.
    A private or internal GitHub repository gives no release asset there, so
    when the address does not give the confirmed file, gh fetches a GitHub
    release asset from the API, if it holds a credential. The checksum
    decides on both paths, and a public member never meets the credential.
    """
    asset = release_asset(url)
    try:
        first: Unobtainable | None = None
        if asset is None or asset[:2] not in THROUGH_GH:
            try:
                answered = fetch(url, dest, max_bytes)
                got = digest(dest)
                if got == sha256:
                    return
                first = other_file(url, dest, got, sha256, answered, what, zipped)
            except Unobtainable as e:
                first = e
        gh = gh_ready() if asset else None
        if gh:
            fetch_through_gh(gh, url, asset, sha256, dest, max_bytes, what, str(first or ""))
            return
        if asset and first is not None and first.access:
            raise Unobtainable(f"{first}. If {asset[0]}/{asset[1]} is private or internal: {PRIVATE_HINT}") from first
        raise first if first is not None else Unobtainable(f"{url}: could not be fetched")
    except Failed:
        dest.unlink(missing_ok=True)
        raise


def part_file(cache: pathlib.Path, sha256: str) -> pathlib.Path:
    """A new file in the cache for one download, so that two runs sharing the cache never write the same one. The finished file is renamed into place."""
    fd, name = tempfile.mkstemp(dir=cache, prefix=f"{sha256}.", suffix=".part")
    os.close(fd)
    return pathlib.Path(name)


def obtain(member: Member, cache: pathlib.Path, max_bytes: int, attest: bool) -> tuple[pathlib.Path, str]:
    """The member's zip or served file, in the cache under its digest, checked against the checksum, the zip rules and the attestation."""
    cache.mkdir(parents=True, exist_ok=True)
    cached = cache / f"{member.sha256}{'.jsonld' if member.served else '.zip'}"
    if not cached.is_file():
        tmp = part_file(cache, member.sha256)
        try:
            fetch_checked(member.zip_url, member.sha256, tmp, max_bytes, member.slug, zipped=not member.served)
            tmp.replace(cached)
        finally:
            tmp.unlink(missing_ok=True)
    elif digest(cached) != member.sha256:
        cached.unlink()
        raise Failed(f"{member.slug}: the cached copy no longer matches its digest; removed, run again")
    if member.served:
        return cached, "checksum matches; a served file, which carries no release attestation"
    try:
        check_zip(cached, max_bytes)
    except zipfile.BadZipFile as e:
        raise Failed(f"{member.slug}: {member.zip_name} matches its checksum but is no readable zip ({e})") from e
    verdict = "checksum matches"
    if member.github and attest:
        verdict += "; " + verify_attestation(cached, member.github[0], member.github[1])
    elif member.github:
        verdict += "; attestation not checked (--no-attestation)"
    return cached, verdict


# What unpacking a zip that passed check_zip may still raise: a corrupt or
# cut entry, a compression method or an encryption Python cannot read, or a
# disk that is full or refuses a name.
UNREADABLE_ZIP = (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, ValueError, OSError)


def unpack(zip_path: pathlib.Path, into: pathlib.Path) -> pathlib.Path:
    """Unpack knowledge/ to into/.lokf/knowledge, the layout the sidecar's scripts read, and return that folder."""
    target = into / ".lokf"
    target.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(target)
    except UNREADABLE_ZIP as e:
        raise Failed(f"{zip_path.name}: could not be unpacked ({type(e).__name__}: {e})") from e
    knowledge = target / "knowledge"
    if not (knowledge / "index.md").is_file():
        raise Failed(f"{zip_path.name}: no knowledge/index.md inside")
    return knowledge


# A concept's path as a served file may give it: segments of characters a
# file name may hold, since each concept becomes a file under the bundle.
SERVED_ID = re.compile(r"^[^\x00-\x1f\x7f\\:*?\"<>|]+$")


def write_out(served: pathlib.Path, into: pathlib.Path, member: Member) -> pathlib.Path:
    """A served concepts.jsonld written out as the bundle lokf export read: each concept as Markdown under into/.lokf/knowledge, with an index.md naming its base_iri.

    A concept's path is its IRI less the @base of the file's @context, the
    bundle's base_iri. A concept outside that base names no path, so its
    bundle joins by a release zip instead. The file is kept beside the
    folder, so that a later build can hold the member at this state.
    """
    name = member.zip_name
    try:
        doc = json.loads(served.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise Failed(f"{member.slug}: {name} is not JSON ({e})") from e
    graph = doc.get("@graph") if isinstance(doc, dict) else None
    if not isinstance(graph, list):
        raise Failed(f"{member.slug}: {name} holds no @graph of concepts, which lokf export writes")
    contexts = doc.get("@context")
    base = next((c["@base"] for c in (contexts if isinstance(contexts, list) else [contexts]) if isinstance(c, dict) and "@base" in c), None)
    if base != member.base_iri:
        raise Failed(f"{member.slug}: {name} says base_iri {base!r} in its @context, the member concept says {member.base_iri!r}")
    knowledge = into / ".lokf" / "knowledge"
    knowledge.mkdir(parents=True, exist_ok=True)
    written: set[str] = set()
    for i, concept in enumerate(graph):
        iri = concept.get("id") if isinstance(concept, dict) else None
        if not isinstance(iri, str) or not iri.startswith(base) or iri == base:
            raise Failed(f"{member.slug}: concept {i} of {name}, {iri!r}, lies outside the base_iri {base}, so the file names no path for it; "
                         "a bundle with such a concept joins by a release zip")
        rel = iri[len(base):]
        if (not SERVED_ID.fullmatch(rel) or any(part in ("", ".", "..") for part in rel.split("/"))
                or rel.rsplit("/", 1)[-1] in ("index", "log") or rel in written):
            raise Failed(f"{member.slug}: {name} names the concept {iri}, whose path {rel!r} is no file a bundle can hold")
        written.add(rel)
        path = knowledge / f"{rel}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(concept_markdown(concept), encoding="utf-8")
    meta = {"base_iri": base, "title": member.title}
    if member.data.get("license"):
        meta["license"] = member.data["license"]
    (knowledge / "index.md").write_text(
        "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=1_000_000) + "---\n\n"
        + f"# {member.title}\n\nWritten out from <{member.zip_url}>, the {name} this bundle's site serves, at sha256 {member.sha256}.\n",
        encoding="utf-8")
    shutil.copyfile(served, into / ".lokf" / name)
    return knowledge


# The release page of a GitHub repository, as --release-base names it.
GITHUB_RELEASE_PAGE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/releases/tag/?$")


def open_previous(where: str, domain_base: str, release_base: str, attest: bool, visibility):
    """The workspace the release before built, and its lock, for a member whose confirmed bytes cannot be fetched now.

    It must be this domain's workspace. A workspace-<tag>.zip from a GitHub
    release of a public repository must also carry that repository's
    attestation, since a zip member is taken from it without its checksum.
    Without a workspace that passes, a member that cannot be fetched stops
    the build.
    """
    if where.startswith(("http://", "https://")):
        # A site lists no files, so a zip member could not be taken from it.
        warn(f"--previous {where}: takes a workspace folder or a workspace-<tag>.zip, not a site; a member whose release cannot be fetched stops the build")
        return None
    try:
        source = Snapshot(where, need="workspace.lock.yaml")
        lock = yaml.safe_load(source.text("workspace.lock.yaml") or "")
    except (Failed, yaml.YAMLError) as e:
        warn(f"--previous {where}: {e}; a member whose release cannot be fetched stops the build")
        return None
    if not isinstance(lock, dict) or lock.get("domain_base_iri") != domain_base:
        warn(f"--previous {where}: not a workspace of the domain under {domain_base}; a member whose release cannot be fetched stops the build")
        return None
    page = GITHUB_RELEASE_PAGE.match(release_base or "")
    if source.zip_path and attest and page and visibility() not in ("private", "internal"):
        try:
            verify_attestation(source.zip_path, page.group(1), page.group(2), FEDERATION_WORKFLOW)
        except Failed as e:
            warn(f"--previous {where}: {e}; a member whose release cannot be fetched stops the build")
            return None
    say(f"the previous workspace, {source.label}, holds {len(lock.get('members') or [])} member(s), for one whose release cannot be fetched")
    return source, lock


def previous_entry(lock: dict, base_iri: str) -> dict | None:
    """The previous workspace's lock entry for a member, by its base_iri, or None when that workspace did not hold it."""
    return next((m for m in lock.get("members") or [] if isinstance(m, dict) and m.get("base_iri") == base_iri and m.get("slug")), None)


def hold(member: Member, source, entry: dict, into: pathlib.Path, why: str, waiting: list[dict]) -> Member | None:
    """The member as the previous workspace held it, from that workspace's lock entry; None when that workspace lacks its files.

    That workspace holds only releases a person confirmed, so the member
    joins at the one it holds. When that is an earlier one, the reason names
    the release the concept names now. A served member's file is checked
    again against its digest, and a zip member's unpacked folder is taken
    whole, as the attested workspace carries it.
    """
    if entry.get("sha256") == member.sha256:
        held = member
    else:
        held = Member(member.concept_path, entry_data(entry, member.title), member.parents[0], member.tier, member.ancestors)
        held.parents, held.concepts, held.slug, held.sensitivity = member.parents, member.concepts, member.slug, member.sensitivity
        held.waits, held.named_sha256 = member.waits, member.sha256
    reason = why[len(member.slug) + 2:] if why.startswith(member.slug + ": ") else why
    folder = f"bundles/{entry['slug']}/.lokf/"
    if held.served:
        kept = source.read(folder + held.zip_name)
        if kept is None or hashlib.sha256(kept).hexdigest() != held.sha256:
            return None
        with tempfile.TemporaryDirectory(prefix="federate-held-") as tmp:
            copy = pathlib.Path(tmp) / held.zip_name
            copy.write_bytes(kept)
            write_out(copy, into, held)
    else:
        files = source.files(folder)
        if folder + "knowledge/index.md" not in files:
            return None
        for rel in files:
            # The previous workspace may hold a file check_zip refuses, when
            # a script that took any file built it.
            if rel.startswith(folder + "knowledge/") and not bundle_file(rel):
                raise Failed(f"{member.slug}: the previous workspace holds {rel}, which {NO_BUNDLE_FILE}, so the member is not held")
            target = into / ".lokf" / Snapshot.inside(rel[len(folder):])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(rel) or b"")
    held.held = reason if held is member else f"its concept names {member.version}, which could not be fetched: {reason}"
    for w in waiting:  # a member that waits for a person is built at the held release now
        if w.get("base_iri") == held.base_iri and w.get("built"):
            w["built"] = held.version
    return held


def obtain_file(url: str, sha256: str, cache: pathlib.Path, what: str, max_bytes: int = DEFAULT_MAX_BYTES) -> pathlib.Path:
    """A released file other than the zip, in the cache under its digest, checked against the checksum the member names."""
    cache.mkdir(parents=True, exist_ok=True)
    suffix = pathlib.PurePosixPath(urllib.parse.urlparse(url).path).suffix or ".bin"
    cached = cache / f"{sha256}{suffix}"
    if cached.is_file() and digest(cached) == sha256:
        return cached
    tmp = part_file(cache, sha256)
    try:
        fetch_checked(url, sha256, tmp, max_bytes, what, zipped=suffix == ".zip")
        tmp.replace(cached)
    finally:
        tmp.unlink(missing_ok=True)
    return cached


def toolkit_schema() -> pathlib.Path:
    """The lokf.yaml packaged with the installed toolkit, the file a host pins beside its own schema."""
    import lokf

    found = next(pathlib.Path(lokf.__file__).parent.rglob("lokf.yaml"), None)
    if found is None:
        raise Failed("the installed lokf package carries no lokf.yaml")
    return found


def schema_prefixes(prefixes) -> list[tuple[str, str]] | None:
    """Each prefix a schema declares with the namespace it stands for, in either form LinkML reads; None when `prefixes` has neither form."""
    if prefixes is None:
        return []
    if isinstance(prefixes, dict):
        entries = list(prefixes.items())
    elif isinstance(prefixes, list) and all(isinstance(value, dict) for value in prefixes):
        entries = [(value.get("prefix_prefix"), value) for value in prefixes]
    else:
        return None
    pairs: list[tuple[str, str]] = []
    for key, value in entries:
        names, reference = [key], value
        if isinstance(value, dict):
            names, reference = [key, value.get("prefix_prefix", key)], value.get("prefix_reference")
        pairs.extend((str(name), str(reference)) for name in names)
    return pairs


def check_member_schema(schema: pathlib.Path, slug: str, name: str) -> None:
    """Refuse a member's released schema whose imports would have LinkML fetch an address or read a file the member chose.

    Reads the file as plain YAML before the toolkit loads it, and takes
    `lokf` and `linkml:` imports alone. The `linkml` prefix, in any case,
    must name LinkML's namespace, since LinkML expands an import through the
    schema's `prefixes`. `source_file` must be one plain file name, since
    LinkML resolves `lokf` beside it.
    """
    try:
        doc = yaml.safe_load(schema.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError, RecursionError) as e:
        raise Failed(f"{slug}: the schema {name} is not YAML ({' '.join(str(e).split())[:200]})") from e
    if not isinstance(doc, dict):
        raise Failed(f"{slug}: the schema {name} is not a mapping, which a LinkML schema is")
    imports = doc.get("imports")
    imports = [] if imports is None else imports if isinstance(imports, list) else [imports]
    for imported in imports:
        if not isinstance(imported, str) or not SCHEMA_IMPORT.fullmatch(imported):
            raise Failed(f"{slug}: the schema {name} imports {plain(imported)!r}; a member's schema imports `lokf` and `linkml:` names alone, "
                         "because the toolkit would fetch or read any other import with none of the build's checks")
    pairs = schema_prefixes(doc.get("prefixes"))
    if pairs is None:
        raise Failed(f"{slug}: the schema {name} gives `prefixes` as neither a mapping nor a list of prefixes")
    for prefix, reference in pairs:
        if prefix.lower() == "linkml" and reference != LINKML_PREFIX:
            raise Failed(f"{slug}: the schema {name} declares the prefix {plain(prefix)!r} as {plain(reference)!r}; "
                         f"it stands for {LINKML_PREFIX} alone, because a `linkml:` import is resolved through it")
    source = doc.get("source_file")
    if source is not None and not (isinstance(source, str) and PLAIN_NAME.fullmatch(source)):
        raise Failed(f"{slug}: the schema {name} sets source_file to {plain(source)!r}; "
                     "it names one plain file or is left out, because an import is resolved beside it")


def member_schema_file(member: Member, cache: pathlib.Path, attest: bool, bundle_dir: pathlib.Path, max_bytes: int = DEFAULT_MAX_BYTES) -> pathlib.Path | None:
    """The schema released with a member's bundle, verified and placed beside the unpacked bundle with the toolkit's lokf.yaml, or None.

    A host's schema imports `lokf` by that name and keeps a pinned copy
    beside it (the librarian's domain-vocabulary.md), so the released schema
    is given the same neighbour here and validates as in its repository.
    The toolkit loads the schema to validate against it, so one whose
    imports reach past `lokf` and LinkML's own schemas stops the build, as
    one that fails its checksum does.
    """
    if not member.schema_url:
        return None
    schema = bundle_dir / ".lokf" / member.schema_name
    # A member held at its last good state brings the copy the previous
    # build placed here, checked against the same digest.
    if member.held and schema.is_file() and digest(schema) == member.schema_sha256:
        check_member_schema(schema, member.slug, member.schema_name)
    else:
        cached = obtain_file(member.schema_url, member.schema_sha256, cache, member.slug, max_bytes)
        if member.github and attest:
            verify_attestation(cached, member.github[0], member.github[1])
        check_member_schema(cached, member.slug, member.schema_name)
        shutil.copyfile(cached, schema)
    shutil.copyfile(toolkit_schema(), schema.parent / "lokf.yaml")
    return schema


WORKSPACE_LOCK = "workspace/workspace.lock.yaml"


def released_lock(member: Member, domain_iri: str | None, cache: pathlib.Path, max_bytes: int, attest: bool) -> tuple[dict, str] | None:
    """The lock in the workspace a member catalogue released, checked, with the workspace's file name; None when its concept names none.

    The zip is checked against its checksum and attestation, as a bundle zip
    is, and only its lock is read. The lock must name the member's base_iri
    and, when `domain_iri` is given, that Catalogue concept from the member's
    zip, so that one domain's workspace never stands in for another's. The
    members script unpacks no zip on a move, so it checks only the base_iri.
    """
    if not member.workspace_url:
        return None
    cached = obtain_file(member.workspace_url, member.workspace_sha256, cache, member.slug, max_bytes)
    if member.github and attest:
        verify_attestation(cached, member.github[0], member.github[1], FEDERATION_WORKFLOW)
    try:
        with zipfile.ZipFile(cached) as zf:
            info = zf.getinfo(WORKSPACE_LOCK)
            if info.file_size > max_bytes:
                raise Failed(f"{member.slug}: {WORKSPACE_LOCK} in {member.workspace_name} is more than {max_bytes} bytes")
            lock = yaml.safe_load(zf.read(info)) or {}
    except (KeyError, zipfile.BadZipFile, yaml.YAMLError) as e:
        raise Failed(f"{member.slug}: {member.workspace_name} holds no readable {WORKSPACE_LOCK} ({e})") from e
    if not isinstance(lock, dict):
        raise Failed(f"{member.slug}: {WORKSPACE_LOCK} in {member.workspace_name} is not a lock")
    if lock.get("domain_base_iri") != member.base_iri or (domain_iri is not None and lock.get("domain") != domain_iri):
        expected = f"<{domain_iri}> under {member.base_iri}" if domain_iri else member.base_iri
        raise Failed(f"{member.slug}: {member.workspace_name} is the workspace of <{lock.get('domain')}> under {lock.get('domain_base_iri')}, not of {expected}, the domain this member names")
    return lock, member.workspace_name


# ---------------------------------------------------------------------------
# the build
# ---------------------------------------------------------------------------
def run_lokf(args: list[str], cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess:
    """One lokf command, run in this process through lokf's command line.

    A new process for each bundle would import lokf and LinkML again, which
    takes most of a build. This script imports lokf already, so nothing new
    runs in it. `cwd` stands in for the directory a process would start in,
    which `--schema` resolves a schema's imports against.
    """
    import contextlib
    import io
    import traceback

    try:
        import click
        from lokf.cli import app
        from typer.main import get_command
    except ModuleNotFoundError as e:
        raise Failed(f"lokf is not installed here ({e.name}); run this script with `uv run --project .lokf`") from e
    out, err = io.StringIO(), io.StringIO()
    here = os.getcwd()
    try:
        if cwd is not None:
            os.chdir(cwd)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rv = get_command(app).main(args=list(args), prog_name="lokf", standalone_mode=False)
                code = rv if isinstance(rv, int) else 0
            except click.ClickException as e:
                e.show(file=err)
                code = e.exit_code
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
            except Exception:
                err.write(traceback.format_exc())
                code = 1
    finally:
        os.chdir(here)
    return subprocess.CompletedProcess(["lokf", *args], code, out.getvalue(), err.getvalue())


def relabel_with_rdfc(g):
    """Copy a graph with canonical blank-node labels, preserving its triples.

    The labels come from pyoxigraph's RDFC-1.0, which resolves ties that
    refinement alone cannot (long paths and symmetric cycles) and runs in
    near-linear time, where rdflib's ``to_canonical_graph`` is quadratic in
    blank nodes. ``GraphStore.from_registry`` uses the same algorithm, so a
    member exported here is already in the form the registry gives it.
    """
    import pyoxigraph as ox
    from rdflib import BNode, Graph, URIRef
    from rdflib.graph import DATASET_DEFAULT_GRAPH_ID

    blanks: dict = {}
    terms: dict = {}  # pyoxigraph term -> the rdflib term it came from

    def to_ox(term):
        if isinstance(term, BNode):
            return blanks.setdefault(term, ox.BlankNode())
        if isinstance(term, URIRef):
            node = ox.NamedNode(str(term))
        else:
            datatype = None if term.language or term.datatype is None else ox.NamedNode(str(term.datatype))
            node = ox.Literal(str(term), language=term.language, datatype=datatype)
        terms.setdefault(node, term)
        return node

    def to_rdflib(term):
        return BNode(term.value) if isinstance(term, ox.BlankNode) else terms[term]

    dataset = ox.Dataset(ox.Quad(to_ox(s), to_ox(p), to_ox(o)) for s, p, o in g)
    dataset.canonicalize(ox.CanonicalizationAlgorithm.RDFC_1_0)

    out = Graph(identifier=DATASET_DEFAULT_GRAPH_ID)
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns)
    for quad in dataset:
        out.add((to_rdflib(quad.subject), to_rdflib(quad.predicate), to_rdflib(quad.object)))
    return out


def label_blank_nodes_fast() -> bool:
    """Have lokf export label blank nodes with relabel_with_rdfc, while the toolkit labels them with rdflib's canonicaliser.

    The toolkit's `lokf.rdf.relabel_bnodes` calls rdflib's
    `to_canonical_graph`, which is quadratic in blank nodes. relabel_with_rdfc
    is the function lokf pull request 187 proposes, word for word. The
    export runs in this process (run_lokf), and `serialize_graph` looks the
    function up by name, so setting the name here is enough. Once the lock
    pins a lokf whose function no longer names `to_canonical_graph`, both
    can go.
    """
    import lokf.rdf

    stock = getattr(lokf.rdf, "relabel_bnodes", None)
    if "to_canonical_graph" not in getattr(getattr(stock, "__code__", None), "co_names", ()):
        return False
    lokf.rdf.relabel_bnodes = relabel_with_rdfc
    return True


def leave_out_root_map() -> bool:
    """Have lokf read no concept from the diataxis.md at a bundle's root.

    KTL Registrar keeps its map there, and the conventions, the report and
    the pen read it as no concept. The toolkit reserves index.md and log.md
    alone, so `lokf export` would write the map as a node. Each lokf command
    looks `lokf.model.load_bundle` up by name when it runs, so wrapping the
    function here is enough. A diataxis.md in a folder stays a concept.
    """
    import lokf.model

    stock = lokf.model.load_bundle
    if getattr(stock, "leaves_out_root_map", False):
        return False

    def load_bundle(path):
        bundle = stock(path)
        bundle.concepts = [c for c in bundle.concepts if c.concept_id != "diataxis"]
        return bundle

    load_bundle.leaves_out_root_map = True
    lokf.model.load_bundle = load_bundle
    return True


def public_url(root: pathlib.Path, given: str | None) -> str:
    """Where the snapshot is served: --public-url, else the website's address + /workspace, else nothing.

    The address is `baseURL` in the site.toml of website/, or of ktl-website/
    where website/ was another site's, read as TOML and in any letter case,
    as Hugo reads it. A site not yet moved from Astro has it as SITE and BASE
    in website/site.config.mjs.
    """
    import tomllib

    if given is not None:
        return given.rstrip("/")
    for folder in ("website", "ktl-website"):
        cfg = root / folder / "site.toml"
        if not cfg.is_file():
            continue
        try:
            site = tomllib.loads(cfg.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise Failed(f"{folder}/site.toml cannot be read as TOML, so the workspace has no address: {e}") from e
        address = [value for key, value in site.items() if key.lower() == "baseurl"]
        if len(address) > 1 or (address and not isinstance(address[0], str)):
            raise Failed(f"{folder}/site.toml sets baseURL twice, or to a value that is not a string")
        if address and address[0]:
            return f"{address[0].rstrip('/')}/workspace"
    cfg = root / "website" / "site.config.mjs"
    if cfg.is_file():
        text = cfg.read_text(encoding="utf-8")
        site = re.search(r'export const SITE = "([^"]*)"', text)
        base = re.search(r'export const BASE = "([^"]*)"', text)
        if site:
            return f"{site.group(1).rstrip('/')}{(base.group(1) if base else '').rstrip('/')}/workspace"
    return ""


def host_schema(root: pathlib.Path) -> pathlib.Path | None:
    """The domain vocabulary the host's justfile names on its `schema :=` line, as a path, or None."""
    justfile = root / ".lokf" / "justfile"
    if not justfile.is_file():
        return None
    m = re.search(r'^schema := "([^"]*)"$', justfile.read_text(encoding="utf-8"), re.M)
    if not m or not m.group(1):
        return None
    path = (root / ".lokf" / m.group(1)).resolve()
    return path if path.is_file() else None


def health_line(root: pathlib.Path, bundle_root: pathlib.Path) -> str:
    """The member's health line from the sidecar's report script, or why there is none."""
    script = root / ".lokf" / "scripts" / "knowledge-report.sh"
    if not script.is_file():
        return "no knowledge-report.sh in this host"
    # The member's folder holds what its zip held. GIT_DIR points git at no
    # repository, so no file from the zip is read as git's configuration.
    env = {**os.environ, "GIT_DIR": os.devnull, "GIT_CEILING_DIRECTORIES": str(bundle_root.parent)}
    done = subprocess.run(["bash", str(script), "--root", str(bundle_root), "health"], capture_output=True, text=True, env=env)
    out = (done.stdout or done.stderr).strip().splitlines()
    return out[-1] if out else "no health line"


def canonical_quads(nt_path: pathlib.Path, graph_iri: str):
    """The triples of one graph.nt as quads in the named graph, blank nodes relabelled canonically so that the same releases give the same bytes."""
    import pyoxigraph as ox

    graph = ox.NamedNode(graph_iri)
    ds = ox.Dataset()
    for q in ox.parse(path=str(nt_path), format=ox.RdfFormat.N_TRIPLES):
        ds.add(ox.Quad(q.subject, q.predicate, q.object, graph))
    ds.canonicalize(ox.CanonicalizationAlgorithm.UNSTABLE)
    # Canonical labels start again at each graph, so two graphs loaded into
    # one store would share a node. A prefix from the graph's IRI keeps each
    # graph's blank nodes its own, and stays the same from build to build.
    prefix = "g" + hashlib.sha256(graph_iri.encode("utf-8")).hexdigest()[:10]
    def own(term):
        return ox.BlankNode(prefix + term.value) if isinstance(term, ox.BlankNode) else term
    out = ox.Dataset()
    for q in ds:
        out.add(ox.Quad(own(q.subject), q.predicate, own(q.object), graph))
    return out


def graph_terms(ds, graph_iri: str, registry) -> tuple[list[str], set[str], set[str]]:
    """What one graph's quads hold as subject or object, for a reader that loads graph by graph.

    It gives the namespaces of other bundles whose IRIs the graph holds, as
    the registry routes them, the IRIs it holds that no bundle owns, and
    those of them a walk can step to. A walk steps along a quad that joins
    two IRIs by a predicate other than rdf:type: it follows no blank node
    and never steps to a class.
    """
    import pyoxigraph as ox

    owners: dict[str, str | None] = {}
    names: set[str] = set()
    unowned: set[str] = set()
    steps: set[str] = set()
    for q in ds:
        joins = q.predicate.value != RDF_TYPE and isinstance(q.subject, ox.NamedNode) and isinstance(q.object, ox.NamedNode)
        for term in (q.subject, q.object):
            if isinstance(term, ox.NamedNode):
                if term.value not in owners:
                    entry = registry.owner(term.value)
                    owners[term.value] = entry.base_iri if entry is not None else None
                owner = owners[term.value]
                if owner is None:
                    unowned.add(term.value)
                    if joins:
                        steps.add(term.value)
                elif owner != graph_iri:
                    names.add(owner)
    return sorted(names), unowned, steps


def lock_graph(snapshot_iri: str, domain_iri: str, domain_title: str, records: list[dict]):
    """The lock as RDF, in its own graph: a DCAT catalogue of VoID datasets, each with its distribution and checksum, no blank nodes."""
    import pyoxigraph as ox

    g = ox.NamedNode(snapshot_iri)
    ds = ox.Dataset()

    def add(s, p, o):
        ds.add(ox.Quad(s, ox.NamedNode(p), o, g))

    def iri_or_text(value: str):
        # A member's index may give its licence or publisher as text, such
        # as `MIT`, which no store takes as an IRI; it is kept as a literal.
        try:
            return ox.NamedNode(value) if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:\S+$", value) else ox.Literal(value)
        except ValueError:
            return ox.Literal(value)

    cat = ox.NamedNode(domain_iri)
    add(ox.NamedNode(snapshot_iri), RDF_TYPE, ox.NamedNode(DCAT + "Catalog"))
    add(ox.NamedNode(snapshot_iri), DCTERMS + "title", ox.Literal(f"{domain_title}: workspace"))
    add(ox.NamedNode(snapshot_iri), DCAT + "catalog", cat)
    for r in records:
        d = ox.NamedNode(r["base_iri"])
        add(ox.NamedNode(snapshot_iri), DCAT + "dataset", d)
        add(d, RDF_TYPE, ox.NamedNode(VOID + "Dataset"))
        add(d, VOID + "uriSpace", ox.Literal(r["base_iri"]))
        add(d, DCTERMS + "title", ox.Literal(r["title"]))
        if r.get("version"):
            add(d, DCAT + "version", ox.Literal(r["version"]))
        if r.get("license"):
            add(d, DCTERMS + "license", iri_or_text(str(r["license"])))
        if r.get("publisher"):
            add(d, DCTERMS + "publisher", iri_or_text(str(r["publisher"])))
        if r.get("kind") == "domain":
            add(d, RDF_TYPE, ox.NamedNode(DCAT + "Catalog"))
        for parent in r.get("member_of") or []:
            # The domain concept that named it lists it as DCAT lists a
            # catalogue inside a catalogue: dcat:catalog for a domain,
            # dcat:dataset for a bundle.
            add(d, DCTERMS + "isPartOf", ox.NamedNode(parent))
            add(ox.NamedNode(parent), DCAT + ("catalog" if r.get("kind") == "domain" else "dataset"), d)
        add(d, VOID + "triples", ox.Literal(str(r["triples"]), datatype=ox.NamedNode(XSD + "integer")))
        if r.get("zip") and r["zip"].startswith("http"):
            dist = ox.NamedNode(r["zip"])
            add(d, DCAT + "distribution", dist)
            add(dist, RDF_TYPE, ox.NamedNode(DCAT + "Distribution"))
            add(dist, DCAT + "downloadURL", dist)
            add(dist, DCAT + "mediaType", ox.Literal(r.get("media_type") or "application/zip"))
            if r.get("bytes") is not None:
                add(dist, DCAT + "byteSize", ox.Literal(str(r["bytes"]), datatype=ox.NamedNode(XSD + "integer")))
            chk = ox.NamedNode(r["zip"] + "#sha256")
            add(dist, SPDX + "checksum", chk)
            add(chk, RDF_TYPE, ox.NamedNode(SPDX + "Checksum"))
            add(chk, SPDX + "algorithm", ox.NamedNode(SPDX + "checksumAlgorithm_sha256"))
            add(chk, SPDX + "checksumValue", ox.Literal(r["sha256"]))
    return ds


def gate_predicates() -> dict[str, str]:
    """IRI -> slot name for every typed relation whose target is a concept and not documented as an outside resource."""
    from lokf.schema import vocabulary

    vocab = vocabulary()
    return {rel.uri: name for name, rel in vocab.relation_slots.items() if name not in EXTERNAL_OK}


def gate_types() -> dict[str, str]:
    """Name -> IRI for every relation a reified `relations` entry may name, less those documented as naming an outside resource."""
    from lokf.schema import vocabulary

    return {name: rel.uri for name, rel in vocabulary().relation_types.items() if name not in EXTERNAL_OK}


def reified_targets(store, graph_iri: str):
    """Each reified relation in one graph, as (subject, relation name, target IRI).

    lokf export writes a `relations` entry as a statement the concept names
    under lokf:relations, with the relation's name as its rdf:predicate and
    its target as its rdf:object.
    """
    import pyoxigraph as ox

    g = ox.NamedNode(graph_iri)
    predicate, obj = ox.NamedNode(RDF + "predicate"), ox.NamedNode(RDF + "object")
    for q in store.quads_for_pattern(None, ox.NamedNode(LOKF_NS + "relations"), None, g):
        names = [n.object.value for n in store.quads_for_pattern(q.object, predicate, None, g)]
        for t in store.quads_for_pattern(q.object, obj, None, g):
            if names and isinstance(t.object, ox.NamedNode):
                yield q.subject.value, names[0], t.object.value


def relation_targets(concept, vocab):
    """Each typed-relation target a concept names, as (slot, target, reified), read where lokf's export and --check-refs read them.

    Those are the named relation slots and the target of each reified
    `relations` entry. A target holding whitespace is a description, not an
    IRI, and is skipped, as the toolkit skips it.
    """
    def usable(target) -> bool:
        return isinstance(target, str) and bool(target.strip()) and not any(ch.isspace() for ch in target)

    for name in vocab.relation_slots:
        value = concept.data.get(name)
        for target in value if isinstance(value, list) else [] if value is None else [value]:
            if usable(target):
                yield name, target, False
    entries = concept.data.get("relations")
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and entry.get("predicate") in vocab.relation_types and usable(entry.get("target")):
            yield entry["predicate"], entry["target"], True


def cross_links(bundles: dict, registry, vocab) -> tuple[list[dict], list[dict]]:
    """The typed relations each bundle names into another's namespace: links, whose target is a concept there, and dangling targets, which name none.

    `bundles` maps each base_iri to its loaded bundle. A target in a
    bundle's namespace is for that bundle's --check-refs to judge, and one
    no bundle owns is for the gate's pass over the graph. This applies the
    rule of --check-refs across bundles: a target in a namespace must be a
    concept there.
    """
    links, dangling = [], []
    for base, b in bundles.items():
        for c in b.concepts:
            source = b.iri(c)
            for name, target, reified in relation_targets(c, vocab):
                iri = b.resolve(target)
                if b.in_namespace(iri):
                    continue
                owner = registry.owner(iri)
                if owner is None or owner.base_iri == base:
                    continue
                there = bundles.get(owner.base_iri)
                hit = there.get(iri) if there is not None else None
                found = {"from": base, "to": owner.base_iri, "source": source, "slot": name, "target": iri}
                if hit is None:
                    dangling.append(found)
                else:
                    rel = (vocab.relation_types if reified else vocab.relation_slots)[name]
                    links.append({**found, "target": there.iri(hit), "predicate": vocab.compact(rel.uri), "reified": reified})
    return links, dangling


def union_elements(loaded: dict, records: list[dict], links: list[dict], vocab) -> dict:
    """The workspace as cytoscape.js elements: each bundle's concepts and edges as lokf export draws them, and the links between bundles as edges marked `cross`.

    A node also names its bundle by slug, and `meta.bundles` gives each
    bundle's title, namespace, version and source. A node carries a
    concept's review date, `stale_after`, as written, instead of the
    export's `stale`, so a page judges staleness on the day it draws the
    graph. A value that does not read as a date is past, as OKF 0.3 says.
    """
    from lokf.export import to_cytoscape

    slug_of = {r["base_iri"]: r["slug"] for r in records}
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    for base, b in loaded.items():
        drawn = to_cytoscape(b, vocab)
        concepts = b.by_iri()
        for node in drawn["nodes"]:
            data = node["data"]
            data["bundle"] = slug_of.get(base, "")
            data.pop("stale", None)
            review = concepts[data["id"]].data.get("stale_after") if data["id"] in concepts else None
            if review:
                data["stale_after"] = str(review)
            nodes[data["id"]] = node
        for edge in drawn["edges"]:
            edges[edge["data"]["id"]] = edge
    for link in links:
        key = f"{link['source']} {link['predicate']} {link['target']}"
        if link["source"] in nodes and link["target"] in nodes:
            edges.setdefault(key, {"data": {"id": key, "source": link["source"], "target": link["target"], "predicate": link["predicate"],
                                            "slot": link["slot"], "reified": link["reified"], "cross": True}})
    bundles = [{"slug": r["slug"], "title": r["title"], "base_iri": r["base_iri"], "version": r["version"], "source_base": r.get("source_base") or ""}
               for r in records]
    return {"nodes": [nodes[k] for k in sorted(nodes)], "edges": [edges[k] for k in sorted(edges)], "meta": {"bundles": bundles}}


def link_counts(links: list[dict]) -> list[dict]:
    """The links between bundles, counted by the bundle that names each, the bundle it names, and the slot, in that order."""
    counts: dict[tuple[str, str, str], int] = {}
    for link in links:
        key = (link["from"], link["to"], link["slot"])
        counts[key] = counts.get(key, 0) + 1
    return [{"from": f, "to": t, "slot": s, "count": n} for (f, t, s), n in sorted(counts.items())]


#: SPARQL that binds ?t to the time ?at holds, in UTC, as lokf reads one: an
#: RFC 3339 date, as its midnight in UTC, or a date and time with Z or an
#: offset. The variable ?t stays unbound for any other value: a day the
#: calendar lacks, an hour past 23, a year before 1 or past 9999, in UTC too.
#: knowledge-report.sh reads a time the same way in norm(). The offset is
#: taken away here in whole numbers, since SPARQL 1.1 has no function that
#: moves a time to UTC, and a cast alone refuses an offset past 14 hours,
#: which RFC 3339 allows. So a day read from ?t is the day in UTC. A fraction
#: of a second keeps its first six digits, which are all lokf keeps. Each sum
#: that mixes a minus and a plus is in brackets, since pyoxigraph 0.5 reads
#: a - b + c as a - (b + c).
TIME_OF_AT = """BIND(UCASE(STR(?at)) AS ?atText)
    BIND(REGEX(?atText, "^[0-9]{4}-[0-9]{2}-[0-9]{2}(T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9]))?$") AS ?atReads)
    BIND(IF(?atReads, xsd:integer(SUBSTR(?atText, 1, 4)), ?none) AS ?atY)
    BIND(xsd:integer(SUBSTR(?atText, 6, 2)) AS ?atMo)
    BIND(xsd:integer(SUBSTR(?atText, 9, 2)) AS ?atD)
    BIND(STRLEN(?atText) > 10 AS ?atTimed)
    BIND(IF(?atTimed && !STRENDS(?atText, "Z"), SUBSTR(?atText, STRLEN(?atText) - 5), "+00:00") AS ?atOff)
    BIND(IF(STRSTARTS(?atOff, "-"), -1, 1) AS ?atSign)
    BIND(IF(?atTimed, xsd:integer(SUBSTR(?atText, 15, 2)), 0) - (?atSign * xsd:integer(SUBSTR(?atOff, 5, 2))) AS ?atMinutes)
    BIND(IF(?atMinutes < 0, -1, IF(?atMinutes > 59, 1, 0)) AS ?atCarry)
    BIND((IF(?atTimed, xsd:integer(SUBSTR(?atText, 12, 2)), 0) + ?atCarry) - (?atSign * xsd:integer(SUBSTR(?atOff, 2, 2))) AS ?atHours)
    BIND(IF(?atHours < 0, -1, IF(?atHours > 23, 1, 0)) AS ?atShift)
    BIND(REGEX(SUBSTR(?atText, 1, 4), "^(([02468][048]|[13579][26])00|[0-9]{2}(0[48]|[2468][048]|[13579][26]))$") AS ?atLeap)
    BIND(IF(?atMo = 2, IF(?atLeap, 29, 28), IF(?atMo IN (4, 6, 9, 11), 30, 31)) AS ?atLength)
    BIND(IF(?atMo = 3, IF(?atLeap, 29, 28), IF(?atMo IN (5, 7, 10, 12), 30, 31)) AS ?atBefore)
    BIND(?atD + ?atShift AS ?atNext)
    BIND(IF(?atNext < 1, ?atMo - 1, IF(?atNext > ?atLength, ?atMo + 1, ?atMo)) AS ?atMonth)
    BIND(IF(?atMonth < 1, ?atY - 1, IF(?atMonth > 12, ?atY + 1, ?atY)) AS ?atYear)
    BIND(IF(?atTimed, REPLACE(REPLACE(SUBSTR(?atText, 18), "(Z|[+-][0-9]{2}:[0-9]{2})$", ""), "^(..[.][0-9]{6}).*$", "$1"), "00") AS ?atSeconds)
    BIND(IF(?atY >= 1 && ?atMo >= 1 && ?atMo <= 12 && ?atD >= 1 && ?atD <= ?atLength && ?atYear >= 1 && ?atYear <= 9999,
            xsd:dateTime(CONCAT(SUBSTR(STR(10000 + ?atYear), 2), "-", SUBSTR(STR(100 + IF(?atMonth < 1, 12, IF(?atMonth > 12, 1, ?atMonth))), 2), "-",
                                SUBSTR(STR(100 + IF(?atNext < 1, ?atBefore, IF(?atNext > ?atLength, 1, ?atNext))), 2), "T",
                                SUBSTR(STR(100 + (?atHours - (24 * ?atShift))), 2), ":", SUBSTR(STR(100 + (?atMinutes - (60 * ?atCarry))), 2), ":", ?atSeconds, "Z")), ?none) AS ?t)"""

QUERIES = {
    "labels.rq": """# Each concept's trust label, with the bundle that asserted it (GRAPH ?g binds its base_iri).
# The same rules as knowledge-report.sh, against the clock at the moment of the query.
# Only an event at or after the last change counts, the later of generated and revised,
# as OKF 0.3 section 5.3 says. An event counts when its actor has the shape OKF section 7
# gives one, and is a person's when that actor is human: and an id. A time counts only when it reads as OKF section 5 writes
# one. When the time of a change does not read, no event is current. The latest
# confirmation by a person counts, a retired concept reads as retired, and a draft says
# so. A status that OKF does not define is flagged, since OKF 0.3 reads its concept as
# not stable, and is shown when it is one word of at most 40 letters, digits, dots,
# underscores and hyphens. A review date whose instant falls on today in UTC or earlier is
# named, as is one that does not read as a date, which OKF 0.3 never reads as fresh. Each
# day and each time is shown in UTC, whatever offset the value was written with. A
# confirmation, or a check, and an edit on one day show their times, as
# knowledge-report.sh shows them. One row per concept.
# Open questions and a reader's disputes are body text and feedback, not graph
# data, so a reopened draft reads only as reopened, and a dispute does not show.
PREFIX lokf: <https://w3id.org/lokf/>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX schema: <http://schema.org/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?g ?c ?title ?label WHERE {
  { SELECT ?g ?c (SAMPLE(?name) AS ?title) WHERE { GRAPH ?g { ?c schema:name ?name . } } GROUP BY ?g ?c }
  OPTIONAL { SELECT ?g ?c (MAX(?t) AS ?confirmed) WHERE {
    GRAPH ?g { ?c lokf:verified ?h . ?h prov:wasAssociatedWith ?by ; prov:endedAtTime ?at . FILTER(REGEX(STR(?by), "^human:\\\\S+$")) }
    TIME_OF_AT
  } GROUP BY ?g ?c }
  OPTIONAL { SELECT ?g ?c (MAX(?t) AS ?edited) (MAX(?bad) AS ?untimed) WHERE {
    GRAPH ?g { { ?c prov:wasGeneratedBy ?e . } UNION { ?c lokf:revised ?e . } OPTIONAL { ?e prov:endedAtTime ?at . } }
    TIME_OF_AT
    BIND(IF(BOUND(?t), 0, 1) AS ?bad)
  } GROUP BY ?g ?c }
  OPTIONAL { SELECT ?g ?c (MAX(?t) AS ?checkedAt) WHERE {
    GRAPH ?g { ?c lokf:verified ?v . ?v prov:wasAssociatedWith ?vby ; prov:endedAtTime ?at . FILTER(REGEX(STR(?vby), "^([^\\\\s:/]+:\\\\S+|[^\\\\s/]+/[^\\\\s/]+)$")) }
    TIME_OF_AT
  } GROUP BY ?g ?c }
  OPTIONAL { SELECT ?g ?c (MIN(?due) AS ?at) WHERE { GRAPH ?g { ?c schema:expires ?due . } } GROUP BY ?g ?c }
  TIME_OF_AT
  BIND(BOUND(?t) AS ?dated)
  BIND(REPLACE(REPLACE(STR(?at), "[\\\\s()]", " "), " {2,}", " ") AS ?shown)
  BIND(IF(?dated, SUBSTR(STR(?t), 1, 10), IF(REGEX(?shown, "[^ ]"), REPLACE(?shown, "^ | $", ""), ?shown)) AS ?review)
  BIND(COALESCE(?t <= xsd:dateTime(CONCAT(SUBSTR(STR(NOW()), 1, 10), "T23:59:59.999999Z")), true) AS ?due)
  BIND(REPLACE(REPLACE(REPLACE(STR(?confirmed), "[+-]00:00$", "Z"), "([.][0-9]*[1-9])0+Z$", "$1Z"), "[.]0+Z$", "Z") AS ?confirmedAt)
  BIND(REPLACE(REPLACE(REPLACE(STR(?edited), "[+-]00:00$", "Z"), "([.][0-9]*[1-9])0+Z$", "$1Z"), "[.]0+Z$", "Z") AS ?editedAt)
  BIND(REPLACE(REPLACE(REPLACE(STR(?checkedAt), "[+-]00:00$", "Z"), "([.][0-9]*[1-9])0+Z$", "$1Z"), "[.]0+Z$", "Z") AS ?checkedText)
  OPTIONAL { SELECT ?g ?c (SAMPLE(STR(?s)) AS ?status) WHERE { GRAPH ?g { ?c schema:creativeWorkStatus ?s . } } GROUP BY ?g ?c }
  BIND(COALESCE(?untimed = 1, false) AS ?unknown)
  BIND(BOUND(?confirmed) && !?unknown AS ?person)
  BIND(COALESCE(?person && BOUND(?edited) && ?edited > ?confirmed, false) AS ?changed)
  BIND(COALESCE(!?unknown && BOUND(?checkedAt) && (!BOUND(?edited) || ?checkedAt >= ?edited), false) AS ?checked)
  BIND(COALESCE(?status, "") AS ?state)
  BIND(IF(STRLEN(?state) <= 40 && !REGEX(?state, "[^A-Za-z0-9._-]"), ?state, "that does not read") AS ?named)
  BIND(IF(?state = "deprecated", "retired", CONCAT(
         IF(?changed, IF(SUBSTR(?confirmedAt, 1, 10) = SUBSTR(?editedAt, 1, 10),
                         CONCAT("edited since a person last confirmed it (confirmed ", ?confirmedAt, ", edited ", ?editedAt, ")"),
                         CONCAT("edited since a person last confirmed it (confirmed ", SUBSTR(?confirmedAt, 1, 10), ", edited ", SUBSTR(?editedAt, 1, 10), ")")),
         IF(?person, CONCAT("confirmed by a person, ", SUBSTR(STR(?confirmed), 1, 10)),
         IF(?checked, "checked by automation only",
         IF(!?unknown && BOUND(?checkedAt) && BOUND(?edited), IF(SUBSTR(?checkedText, 1, 10) = SUBSTR(?editedAt, 1, 10),
                         CONCAT("edited since automation last checked it (checked ", ?checkedText, ", edited ", ?editedAt, ")"),
                         CONCAT("edited since automation last checked it (checked ", SUBSTR(?checkedText, 1, 10), ", edited ", SUBSTR(?editedAt, 1, 10), ")")),
         "nobody has checked this yet")))),
         IF(?state = "draft", IF(?person, ", reopened", ", still a draft"),
         IF(?state = "" || ?state = "stable", "", CONCAT(", status ", ?named))),
         IF(BOUND(?at) && (!?dated || ?due), CONCAT(", past its review date (", ?review, IF(?dated, "", ", which does not read as a date"), ")"), ""))) AS ?label)
}
ORDER BY ?g ?c
""",
    "moved.rq": """# Members whose concept in the domain bundle was edited after a person last confirmed it:
# the members that moved since the domain was confirmed. The edit is the later of generated and
# revised. A member is known by its type name, which the graph holds as a class when the domain
# vocabulary was read and as schema:additionalType when not. HAVING counts the events itself,
# since the names ?edited and ?lastConfirmed are not bound until the rows are chosen. An edit
# with no time counts as one since the confirmation, since nothing says the confirmation follows it.
PREFIX lokf: <https://w3id.org/lokf/>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX schema: <http://schema.org/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT ?member ?title (MAX(?e) AS ?edited) (MAX(?at) AS ?lastConfirmed) WHERE {
  GRAPH ?g {
    ?member rdf:type|schema:additionalType ?t ; schema:name ?title .
    FILTER(STRENDS(STR(?t), "MemberBundle") || STRENDS(STR(?t), "MemberCatalogue") || STRENDS(STR(?t), "MemberDomain"))
    { ?member prov:wasGeneratedBy ?gen . } UNION { ?member lokf:revised ?gen . }
    OPTIONAL { ?gen prov:endedAtTime ?e . }
    OPTIONAL { ?member lokf:verified ?v . ?v prov:wasAssociatedWith ?by ; prov:endedAtTime ?at . FILTER(REGEX(STR(?by), "^human:\\\\S+$")) }
  }
}
GROUP BY ?member ?title
HAVING (COUNT(?at) = 0 || SUM(IF(BOUND(?e), 0, 1)) > 0 || COALESCE(MAX(?e) > MAX(?at), STR(MAX(?e)) > STR(MAX(?at))))

ORDER BY ?member
""",
    "unowned.rq": """# Typed-relation targets that lie in no member's namespace: the first half of the gate, as SPARQL over the lock graph's void:uriSpace list.
# A reified relation counts by the predicate its name stands for. gate-report.md also lists the targets that name no concept of a member.
PREFIX void: <http://rdfs.org/ns/void#>
PREFIX lokf: <https://w3id.org/lokf/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT DISTINCT ?g ?s ?p ?o WHERE {
  { GRAPH ?g { ?s ?p ?o . } FILTER(?p IN (GATE_PREDICATES)) }
  UNION
  { GRAPH ?g { ?s lokf:relations ?r . ?r rdf:predicate ?name ; rdf:object ?o . } VALUES (?name ?p) { GATE_TYPES } }
  FILTER(isIRI(?o) && STRSTARTS(STR(?o), "http") && !STRSTARTS(STR(?o), STR(?g)) && !STRSTARTS(STR(?o), "https://w3id.org/lokf/"))
  FILTER NOT EXISTS { ?ds void:uriSpace ?ns . FILTER(STRSTARTS(STR(?o), ?ns)) }
}
ORDER BY ?g ?s
""",
    "links.rq": """# Typed relations in one bundle whose target is a concept of another: the links between members.
# GRAPH ?from binds the bundle that names the link, and ?to the bundle whose namespace holds its target.
# A reified relation counts by the predicate its name stands for.
PREFIX void: <http://rdfs.org/ns/void#>
PREFIX lokf: <https://w3id.org/lokf/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT ?from ?to ?p (COUNT(*) AS ?links) WHERE {
  ?from a void:Dataset .
  { GRAPH ?from { ?s ?p ?o . } FILTER(?p IN (RELATION_PREDICATES)) }
  UNION
  { GRAPH ?from { ?s lokf:relations ?r . ?r rdf:predicate ?name ; rdf:object ?o . } VALUES (?name ?p) { RELATION_TYPES } }
  ?to void:uriSpace ?ns .
  FILTER(?to != ?from && isIRI(?o) && STRSTARTS(STR(?o), ?ns))
  FILTER EXISTS { GRAPH ?to { ?o a ?type } }
}
GROUP BY ?from ?to ?p
ORDER BY ?from ?to ?p
""",
    "members.rq": """# The lock graph: every bundle in the workspace with its version, triples and distribution.
PREFIX void: <http://rdfs.org/ns/void#>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT ?bundle ?title ?version ?triples ?zip WHERE {
  ?bundle a void:Dataset ; dcterms:title ?title ; void:triples ?triples .
  OPTIONAL { ?bundle dcat:version ?version }
  OPTIONAL { ?bundle dcat:distribution ?zip }
}
ORDER BY ?bundle
""",
}


def stored_queries() -> dict[str, str]:
    """The stored queries, their predicate lists filled from the installed toolkit's relation slots and types, so a query never names a slot the toolkit renamed."""
    from lokf.schema import vocabulary

    vocab = vocabulary()
    every = ", ".join(f"<{rel.uri}>" for rel in vocab.relation_slots.values())
    gated = ", ".join(f"<{uri}>" for uri in gate_predicates())
    types = " ".join(f"({json.dumps(name)} <{rel.uri}>)" for name, rel in vocab.relation_types.items())
    gated_types = " ".join(f"({json.dumps(name)} <{uri}>)" for name, uri in gate_types().items())
    fill = {"RELATION_PREDICATES": every, "GATE_PREDICATES": gated, "RELATION_TYPES": types, "GATE_TYPES": gated_types, "TIME_OF_AT": TIME_OF_AT}
    out = {}
    for name, text in QUERIES.items():
        for key in sorted(fill, key=len, reverse=True):  # GATE_TYPES before a shorter key it contains, were there one
            text = text.replace(key, fill[key])
        out[name] = text
    return out


def build(args) -> int:
    """The build, with snapshot.new removed whenever it stops short of the swap, and the files it downloaded removed when it ends."""
    with tempfile.TemporaryDirectory(prefix="federate-build-") as tmp:
        try:
            return _build(args, pathlib.Path(tmp), lambda path: globals().__setitem__("_NEW", path))
        finally:
            new = globals().pop("_NEW", None)
            if new is not None and pathlib.Path(new).exists() and not getattr(sys, "_federate_swapped", False):
                shutil.rmtree(new, ignore_errors=True)


def downloads(args, tmp: pathlib.Path) -> pathlib.Path:
    """Where a run downloads the files it checks: the folder --cache names, which keeps them by digest for later runs, else one in the run's temporary folder.

    A build unpacks or copies each file into the snapshot, and the members
    script only checks them, so nothing needs a download once the run ends.
    """
    return pathlib.Path(args.cache).expanduser() if args.cache else tmp / "downloads"


def _build(args, tmp: pathlib.Path, note_new) -> int:
    import pyoxigraph as ox
    from lokf.registry import REGISTRY_VERSION, Registry, entry_for_bundle
    from lokf.schema import vocabulary

    root = find_root(args.root)
    knowledge = root / ".lokf" / "knowledge"
    bundle, domains, member_concepts = read_domain(knowledge)
    top = top_domain(bundle, domains)
    domain_iri = bundle.iri(top)
    # The gate policy, the depth and the clearance are the domain's claims too:
    # a build takes them as a person last confirmed the Catalogue concept, the
    # defaults when no person has, and --verify-only as they stand.
    settings, how = (top.data, "") if args.verify_only else confirmed_text(top, domain_iri, bundle.resolve(top.concept_id), True)
    if settings is None:
        settings = {}
        if any(top.data.get(k) is not None for k in ("unowned_targets", "max_depth", "sensitivity")):
            say(f"{domain_iri}: its unowned_targets, max_depth and sensitivity wait for a person's confirmation, because {how}; "
                f"the build uses the defaults, fail, {DEFAULT_MAX_DEPTH} and public")
    elif settings is not top.data and any(settings.get(k) != top.data.get(k) for k in ("unowned_targets", "max_depth", "sensitivity")):
        say(f"{domain_iri}: its unowned_targets, max_depth and sensitivity as edited wait for a person's confirmation; the build uses them {how}")
    policy = str(settings.get("unowned_targets") or "fail")
    if policy not in ("fail", "report"):
        raise Failed(f"{top.path}: unowned_targets must be fail or report, not {policy!r}")
    clearance = str(settings.get("sensitivity") or "public")
    if clearance not in SENSITIVITY[:2]:
        raise Failed(f"{top.path}: sensitivity on the Catalogue concept is the most sensitive member its workspace may hold, public or internal, not {clearance!r}")
    # A clearance lowered in the text as it stands counts at once, as a
    # member's raised sensitivity does: a person confirms what clears more.
    standing = str(top.data.get("sensitivity") or "public")
    if standing in SENSITIVITY[:2] and SENSITIVITY.index(standing) < SENSITIVITY.index(clearance):
        say(f"{domain_iri}: its sensitivity as it stands, {standing}, clears less than the {clearance} a person confirmed, and counts at once")
        clearance = standing
    visibility = functools.cache(lambda: repository_visibility(root, args.visibility))
    allow_private_from(top, domain_iri, bundle, settings if not args.verify_only else None)
    raw_depth = settings.get("max_depth")
    max_depth = DEFAULT_MAX_DEPTH if raw_depth is None else raw_depth
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
        raise Failed(f"{top.path}: max_depth must be a whole number of tiers, 1 or more, not {raw_depth!r}")
    domain_base = bundle.base_iri
    domain_title = str(bundle.meta.get("title") or top.title)
    tag = args.tag or ""
    snapshot_iri = args.snapshot_iri or (f"{args.release_base.rstrip('/')}/{tag}" if tag and args.release_base else f"urn:knowledge-federate:snapshot:{tag or 'untagged'}")
    out = root / args.out
    cache = downloads(args, tmp)
    say(f"domain {domain_iri} ({len(member_concepts)} members), policy unowned_targets={policy}, max_depth={max_depth}"
        + (f", sensitivity={clearance}" if clearance != "public" else ""))
    # The workspace the release before built, for a member whose confirmed
    # bytes cannot be fetched now; a check reads it too, so that it judges
    # the workspace the next release build would make.
    previous = open_previous(args.previous, domain_base, args.release_base, not args.no_attestation, visibility) if args.previous else None

    # 1. Resolve: follow the members, and a member that is a domain in turn, into a lock.
    # --verify-only builds in the run's temporary folder, so a check meets
    # the gate as the build does and leaves the snapshot alone.
    if args.verify_only:
        new = tmp / "check"
    else:
        new = root / (args.out + ".new")
        if new.exists():
            shutil.rmtree(new)
    note_new(new)
    sys._federate_swapped = False
    work = new / "bundles"
    work.mkdir(parents=True, exist_ok=True)
    # A build takes each member as a person last confirmed it. --verify-only
    # checks every member concept as it stands, which is what a pull request
    # asks a person to confirm. It reads from the same history which members
    # the next release build would take, so its gate judges that build's
    # workspace. On a pull request the checkout is the branch merged into
    # its base, whose first-parent history is the base's, as the release
    # build's will be.
    waiting: list[dict] = []
    unfetched: list[dict] = []  # members no previous workspace held, whose file cannot be fetched
    if args.verify_only:
        chosen = [(c.path, c.data, "", bundle.iri(c)) for c in member_concepts]
        say("the next release build would take this domain's members as follows:")
        take_confirmed(bundle, member_concepts, True, waiting)
        if not waiting:
            say("every member as it stands, since a person confirmed each")
    else:
        chosen = take_confirmed(bundle, member_concepts, True, waiting)
    queue: list[tuple[Member, int]] = []
    standing = {bundle.iri(c): c.data for c in member_concepts}
    for path, data, moved, iri in chosen:
        first = Member(path, data, domain_iri, 1, (domain_base,), iri)
        first.waits = moved
        first.proposed = args.verify_only and not confirmed_by_person(data)
        stricter(first, standing.get(iri, data))
        queue.append((first, 1))
    seen: dict[str, Member] = {}  # base_iri -> the member it joined as
    slugs = {"domain"}  # the folder names under bundles/ and export/; "domain" is this bundle's own
    resolved: list[tuple[Member, int | None, pathlib.Path, str]] = []  # member, the size of its file, knowledge dir, verdict
    # Each bundle as read here, by its folder, so the links between bundles
    # are found without reading it again.
    parsed: dict = {}
    while queue:
        member, depth = queue.pop(0)
        if member.base_iri in member.ancestors:
            raise Failed(f"{member.slug}: base_iri {member.base_iri} is already in the federation as a domain above this one; a domain may not name itself or its ancestors")
        if member.base_iri in seen:
            # The diamond rule: two domains that name one bundle at one
            # release name the same bytes, so it joins once, under both. At
            # two releases the build stops, because a named graph holds one.
            # A member held at an earlier release also matches the release
            # its concept names.
            earlier = seen[member.base_iri]
            if member.sha256 not in (earlier.sha256, earlier.named_sha256):
                raise Failed(f"{member.slug}: base_iri {member.base_iri} is already in the federation as {earlier.slug} at {earlier.version}, named by <{earlier.parents[0]}>, and this concept names it at {member.version} under <{member.parents[0]}>; a bundle joins once, at one release, so two domains that name it must pin the same zip{waits_note(earlier) or waits_note(member)}")
            earlier.parents.extend(p for p in member.parents if p not in earlier.parents)
            earlier.concepts.extend(c for c in member.concepts if c not in earlier.concepts)
            # Each domain states the bundle's sensitivity, each is checked,
            # and the higher one counts.
            refusal = sensitivity_refusal(member, clearance, visibility)
            if refusal:
                raise Failed(refusal)
            if SENSITIVITY.index(member.sensitivity) > SENSITIVITY.index(earlier.sensitivity):
                earlier.sensitivity = member.sensitivity
            say(f"{member.slug}: {member.base_iri} is already in the federation as {earlier.slug} at the same release; named by a second domain, not followed again")
            continue
        # The registry routes an IRI to the bundle whose base_iri starts it,
        # so a base_iri must end a path segment and no two may nest. This is
        # checked here, before anything is fetched, so the finding names the
        # member concepts.
        if not member.base_iri.endswith(("/", "#")):
            raise Failed(f"{member.slug}: base_iri {member.base_iri} must end in / or #, so that it holds whole path segments")
        for other, who in [(domain_base, "the domain"), *((b, m.slug) for b, m in seen.items())]:
            if other != member.base_iri and (member.base_iri.startswith(other) or other.startswith(member.base_iri)):
                raise Failed(f"{member.slug}: base_iri {member.base_iri} nests with {other}, the namespace of {who}; each bundle needs one of its own{waits_note(member)}")
        seen[member.base_iri] = member
        refusal = sensitivity_refusal(member, clearance, visibility)
        if refusal:
            raise Failed(refusal + waits_note(member))
        if member.slug in slugs:
            # Two tiers may each name a members/<slug>.md; the folders stay apart.
            member.slug = next(f"{member.slug}-{n}" for n in range(2, len(slugs) + 3) if f"{member.slug}-{n}" not in slugs)
        slugs.add(member.slug)
        bundle_dir = work / member.slug
        try:
            zip_path, verdict = obtain(member, cache, args.max_bytes, not args.no_attestation)
        except Unobtainable as e:
            # Section 11.5 of the LOKF specification has an unreachable
            # member degrade to its last good state rather than fail. A check
            # holds no member its pull request proposes. A release zip that
            # answers with other bytes means a wrong checksum or a replaced
            # asset, so it is held only at the release a build fetched
            # before. A served file changes with its site, so it may be held
            # at an earlier file too.
            if member.proposed:
                raise Failed(f"{e}; a check holds no member the pull request proposes{waits_note(member)}") from e
            if previous is None:
                raise Failed(f"{e}{waits_note(member)}") from e
            entry = previous_entry(previous[1], member.base_iri)
            earlier_ok = member.served or not e.other_bytes
            if entry is None and earlier_ok:
                # A member the previous workspace did not hold has no last
                # good state. It is left out, and named, until a build can
                # fetch it.
                why = str(e)[len(member.slug) + 2:] if str(e).startswith(member.slug + ": ") else str(e)
                unfetched.append({"concept": member.concepts[0] if member.concepts else "", "base_iri": member.base_iri,
                                  "version": member.version, "reason": why})
                for w in waiting:
                    if w.get("base_iri") == member.base_iri:
                        w["built"] = None
                del seen[member.base_iri]
                warn(f"{member.slug}: left out, because {why}, and the previous workspace holds no release of it")
                continue
            if entry is None:
                raise Failed(f"{e}{waits_note(member)}; the previous workspace holds no release of it") from e
            if not earlier_ok and entry.get("sha256") != member.sha256:
                raise Failed(f"{e}{waits_note(member)}; the previous workspace holds it only at {entry.get('version')}, "
                             "and a release zip that answers with other bytes is held only at the release a build fetched before") from e
            held = hold(member, previous[0], entry, bundle_dir, str(e), waiting)
            if held is None:
                raise Failed(f"{e}{waits_note(member)}; the previous workspace lacks the files of {entry.get('version')}") from e
            member, zip_path, verdict = held, None, f"held at its last good state, as the previous workspace holds it ({held.held})"
            seen[member.base_iri] = member
            warn(f"{member.slug}: {verdict}")
            kdir = bundle_dir / ".lokf" / "knowledge"
        except Failed as e:
            raise Failed(f"{e}{waits_note(member)}") from e
        else:
            kdir = write_out(zip_path, bundle_dir, member) if member.served else unpack(zip_path, bundle_dir)
        sub_bundle, sub_domains, sub_members = read_domain(kdir)
        parsed[kdir] = sub_bundle
        # The unpacked index.md must name the base_iri the member concept
        # declares, a check the toolkit's registry cannot make.
        if sub_bundle.base_iri != member.base_iri:
            raise Failed(f"{member.slug}: the {'served file' if member.served else 'zip'}'s index.md says base_iri {sub_bundle.base_iri!r}, the member concept says {member.base_iri!r}")
        say(f"{member.slug}: {member.version} {verdict}; base_iri checked")
        size = zip_path.stat().st_size if zip_path is not None else None
        if zip_path is not None and not args.cache:
            # The bundle folder now holds what the file held, so a run that
            # keeps no cache frees the space at once.
            zip_path.unlink()
        resolved.append((member, size, kdir, verdict))
        if sub_domains:
            member.is_domain = True
            if not member.declared_domain:
                say(f"{member.slug}: its zip is a domain; type the concept MemberCatalogue, or MemberDomain where the vocabulary is still domain.yaml, so that `members` names the workspace that domain releases")
            if depth >= max_depth:
                raise Failed(f"{member.slug}: a domain at tier {depth}, and this domain's max_depth is {max_depth}; set max_depth on the Catalogue concept to follow it")
            sub_top = top_domain(sub_bundle, sub_domains)
            sub_iri = sub_bundle.iri(sub_top)
            # That domain's person confirms its members, so a check here
            # takes them as the build does: as confirmed in its release, or
            # as its own build took them, which the lock in its workspace
            # records.
            try:
                released = released_lock(member, sub_iri, cache, args.max_bytes, not args.no_attestation)
            except Unobtainable as e:
                if not member.held:
                    raise
                released = None
                say(f"{member.slug}: {e}; a member that waits in that domain is left out")
            if released:
                say(f"{member.slug}: {member.workspace_name} checksum matches; its lock is that domain's")
            sub_standing = {sub_bundle.iri(c): c.data for c in sub_members}
            for path, data, moved, iri in take_confirmed(sub_bundle, sub_members, False, waiting, released):
                below = Member(path, data, sub_iri, depth + 1, (*member.ancestors, member.base_iri), iri)
                below.waits = moved
                stricter(below, sub_standing.get(iri, data))
                queue.append((below, depth + 1))
            say(f"{member.slug}: a domain of {len(sub_members)} members, followed")
        elif member.declared_domain:
            raise Failed(f"{member.slug}: the concept is a MemberCatalogue, but the zip holds no concept of type Catalogue")
        elif member.workspace_url:
            raise Failed(f"{member.slug}: the concept names a workspace, {member.workspace_name}, but its zip holds no concept of type Catalogue")
    lock = {
        "knowledge_federate_lock": "4",
        "domain": domain_iri,
        "domain_base_iri": domain_base,
        "snapshot": snapshot_iri,
        "unowned_targets": policy,
        "sensitivity": max((m.sensitivity for m, *_ in resolved), key=SENSITIVITY.index, default="public"),
        "members": sorted((m.lock_entry() for m, *_ in resolved), key=lambda e: e["base_iri"]),
    }
    if waiting:
        lock["waiting"] = sorted(waiting, key=lambda w: w["concept"])
    if unfetched:
        lock["unfetched"] = sorted(unfetched, key=lambda u: u["base_iri"])
    # The lock is written after the gate, which adds the links between members.

    # 2. Register and export each bundle, the domain's among them, in base_iri order.
    if label_blank_nodes_fast():
        say("blank nodes in each export are labelled by pyoxigraph's RDFC-1.0, not by the toolkit's slower rdflib canonicaliser")
    leave_out_root_map()
    export_root = new / "export"
    export_root.mkdir()
    public = public_url(root, args.public_url)
    # The domain's own concepts, read from the host's repository at the tag
    # when the release page says where that is.
    rb = re.match(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/releases/tag/?$", args.release_base or "")
    domain_source = f"https://raw.githubusercontent.com/{rb.group(1)}/{rb.group(2)}/{tag}/.lokf/knowledge" if rb and tag else ""
    registry = Registry(path=new / "lokf-registry.yaml", id=domain_iri, title=f"{domain_title}: registry",
                        publisher={}, version=REGISTRY_VERSION, repos=[])
    records: list[dict] = []
    graphs: list[tuple[str, pathlib.Path]] = []
    loaded: dict = {}  # base_iri -> the bundle as lokf loads it, for the links between bundles
    fit: list[str] = []
    domain_copy = work / "domain" / ".lokf" / "knowledge"
    shutil.copytree(knowledge, domain_copy, ignore=shutil.ignore_patterns(".*"))
    parsed[domain_copy] = bundle
    bundles = [("domain", domain_copy, None)] + [(m.slug, kdir, m) for m, _, kdir, _ in resolved]
    for slug, kdir, member in sorted(bundles, key=lambda b: b[2].base_iri if b[2] else domain_base):
        source_base = member.source_base if member else ""
        # The registry refuses an explicit id outside a member's base_iri
        # unless the registrant allows it (SPEC 11.3, rule 3). A person's
        # confirmation admits each member, so the build allows such ids, and
        # lokf still refuses one in another member's namespace or in LOKF's.
        entry = entry_for_bundle(kdir, source_base or None, allow_foreign_ids=True)
        entry.path = None
        # Section 11.2's harvest status: a member held at its last good state says so.
        entry.status = "last-good" if member and member.held else "ok"
        if not source_base:
            # The toolkit fills source_base with the runner's path, which
            # no reader can follow; the public copy of the unpacked release is
            # the next best, and nothing when there is no public address.
            entry.source_base = (domain_source if member is None else "") or (f"{public}/bundles/{slug}/.lokf/knowledge" if public else "")
        if member and member.repo:
            entry.repo = member.repo
        if member:
            entry.sensitivity = member.sensitivity
        if public:
            entry.distribution = {"rdf": f"{public}/export/{slug}/graph.nt", "concepts": f"{public}/export/{slug}/concepts.jsonld"}
        try:
            registry.add(entry)
        except ValueError as e:
            raise Failed(f"{slug}: the registry refuses its base_iri: {e}") from e
        out_dir = export_root / slug
        done = run_lokf(["export", str(kdir), "--out-dir", str(out_dir), *(["--source-base", source_base] if source_base else [])])
        if done.returncode != 0:
            raise Failed(f"{slug}: lokf export failed: {(done.stderr or done.stdout).strip()[:400]}")
        schema = host_schema(root) if member is None else member_schema_file(member, cache, not args.no_attestation, kdir.parent.parent, args.max_bytes)
        if schema:
            check = run_lokf(["validate", "--schema", schema.name, str(kdir)], cwd=schema.parent)
            whose = "its domain vocabulary" if member is None else "the vocabulary released with it,"
            fit.append(f"- `{slug}`: " + (f"validates against {whose} `{schema.name}`" if check.returncode == 0 else f"does not validate against `{schema.name}`: " + (check.stderr or check.stdout).strip().splitlines()[-1][:200]))
        else:
            check = run_lokf(["validate", str(kdir)])
            fit.append(f"- `{slug}`: " + ("validates against LOKF core" if check.returncode == 0 else "does not validate against LOKF core alone (a domain vocabulary of its own, or types outside LOKF): " + (check.stderr or check.stdout).strip().splitlines()[-1][:200]))
        try:
            meta = index_of((kdir / "index.md").read_text(encoding="utf-8"))
        except (ValueError, yaml.YAMLError):
            meta = {}
        pub = meta.get("publisher") or {}
        records.append({
            "slug": slug, "base_iri": entry.base_iri, "title": plain(entry.title) or slug, "version": member.version if member else tag,
            "license": plain(meta.get("license")) or None, "publisher": pub.get("id") if isinstance(pub, dict) else None,
            "member_of": sorted(member.parents) if member else [], "kind": "domain" if member is None or member.is_domain else "bundle",
            "triples": entry.void.get("triples", 0),
            "zip": member.zip_url if member else None, "sha256": member.sha256 if member else None,
            "media_type": (SERVED_TYPE if member.served else "application/zip") if member else None,
            "bytes": built_size(resolved, member), "description": meta.get("description", ""), "source_base": entry.source_base,
            "health": "" if args.verify_only else health_line(root, kdir.parent.parent), "kdir": kdir,
        })
        graphs.append((entry.base_iri, out_dir / "graph.nt"))
        loaded[entry.base_iri] = parsed[kdir]
        say(f"{slug}: registered {entry.base_iri} ({entry.void.get('triples', 0)} triples) and exported")
    registry.save()

    # 3. Load: one named graph per bundle, blank nodes canonical, plus the lock graph; then the quads,
    # graph by graph in IRI order, each graph's lines sorted, so that each graph's quads lie together.
    store = ox.Store()
    per_graph: dict[str, list[str]] = {}
    terms: dict[str, tuple[list[str], set[str], set[str]]] = {}
    for graph_iri, ds in [*((b, canonical_quads(nt, b)) for b, nt in graphs), (snapshot_iri, lock_graph(snapshot_iri, domain_iri, domain_title, records))]:
        store.extend(ds)
        # Split only at the line feed. N-Quads writes a line separator such
        # as U+2028 raw inside a literal, and str.splitlines would cut the
        # quad in two there, leaving a file no reader can load.
        per_graph[graph_iri] = sorted({line for line in ox.serialize(ds, format=ox.RdfFormat.N_QUADS).decode("utf-8").split("\n") if line})
        terms[graph_iri] = graph_terms(ds, graph_iri, registry)
    # The lock's `graphs` says where each graph's quads lie in graph.nq, with
    # their digest, and which other bundles' namespaces they name, so a
    # reader loads a graph only when a walk reaches a namespace it names.
    # `shares` lists each IRI no bundle owns that a walk can step to and
    # another graph holds too, so a walk that reaches it loads only the
    # graphs that hold it.
    holders: dict[str, int] = {}
    for _, unowned, _ in terms.values():
        for iri in unowned:
            holders[iri] = holders.get(iri, 0) + 1
    stepped = set().union(*(steps for _, _, steps in terms.values()))
    chunks: list[bytes] = []
    lock["graphs"] = []
    offset = 0
    for graph_iri in sorted(per_graph):
        chunk = "".join(line + "\n" for line in per_graph[graph_iri]).encode("utf-8")
        names, unowned, _ = terms[graph_iri]
        lock["graphs"].append({"graph": graph_iri, "offset": offset, "bytes": len(chunk), "sha256": hashlib.sha256(chunk).hexdigest(),
                               "quads": len(per_graph[graph_iri]), "names": names,
                               "shares": sorted(i for i in unowned if holders[i] > 1 and i in stepped)})
        chunks.append(chunk)
        offset += len(chunk)
    lines = [line for graph_iri in sorted(per_graph) for line in per_graph[graph_iri]]
    (new / "graph.nq").write_bytes(b"".join(chunks))

    # 4. Gate: every typed-relation target outside its graph's namespace, resolved against the registry.
    # A target in the namespace of a member left out, because it waits for a
    # person or its file could not be fetched, counts as unowned. The report
    # names the member, so the fix reads as a confirmation. A check registers
    # a member that waits as it stands, so left_out names its namespace.
    pending = [{**w, "kind": "waits", "why": "waits for a person's confirmation"} for w in waiting if w["built"] is None and w.get("base_iri")]
    pending += [{**u, "concept": u["concept"] or u["base_iri"], "kind": "unfetched", "why": "could not be fetched"} for u in unfetched]
    left_out = {w["base_iri"] for w in pending}
    predicates, types = gate_predicates(), gate_types()
    unowned: list[tuple[str, str, str, str]] = []

    def judge(base_iri: str, subject: str, slot: str, target: str) -> None:
        if target.startswith(base_iri) or target.startswith(LOKF_NS):
            return
        owner = registry.owner(target)
        if owner is None or owner.base_iri in left_out:
            unowned.append((base_iri, subject, slot, target))

    for base_iri, _ in graphs:
        for q in store.quads_for_pattern(None, None, None, ox.NamedNode(base_iri)):
            if q.predicate.value in predicates and isinstance(q.object, ox.NamedNode):
                judge(base_iri, q.subject.value, predicates[q.predicate.value], q.object.value)
        # A reified relation is gated as the named slot it stands for is.
        for subject, name, target in reified_targets(store, base_iri):
            if name in types:
                judge(base_iri, subject, name, target)

    def left_out_for(target: str) -> dict | None:
        hits = [w for w in pending if target.startswith(w["base_iri"])]
        return max(hits, key=lambda w: len(w["base_iri"])) if hits else None

    held = [(g, s, p, o, left_out_for(o)) for g, s, p, o in unowned]
    # For each reason a member is left out, how many targets lie in its namespace, and the clause that says when it joins.
    outside = []
    for kind, joins in (("waits", "which joins once a person confirms it"), ("unfetched", "which joins once a build can fetch it")):
        hits = [w for *_, w in held if w and w["kind"] == kind]
        if hits:
            outside.append((len(hits), hits[0]["why"], sorted({w["concept"] for w in hits}), joins))

    def beside(w: dict | None) -> str:
        return f", in the namespace of <{w['concept']}>, which {w['why']}" if w else ""
    # Neither the links between bundles nor the targets that name no concept
    # (cross_links) count a member a build would leave out, whose namespace
    # is unowned above.
    links, dangling = cross_links(loaded, registry, vocabulary())
    links = [x for x in links if x["from"] not in left_out and x["to"] not in left_out]
    dangling = [x for x in dangling if x["from"] not in left_out and x["to"] not in left_out]
    lock["links"] = link_counts(links)
    report = ["# Gate report", "", f"Policy: `unowned_targets: {policy}`. {len(unowned)} typed-relation target(s) lie in no member's namespace"
              + "".join(f", {n} of them in the namespace of a member that {why}" for n, why, _, _ in outside) + ".", ""]
    for g, s, p, o, w in held:
        report.append(f"- in `{g}`: `{s}` `{p}` `{o}`" + beside(w))
    if dangling:
        report += ["", f"{len(dangling)} typed-relation target(s) lie in a member's namespace and name no concept of that member, which the same policy governs.", ""]
        report += [f"- in `{d['from']}`: `{d['source']}` `{d['slot']}` `{d['target']}`, in the namespace of `{d['to']}`, which holds no such concept" for d in dangling]
    report += ["", "## Vocabulary fit", ""] + fit
    (new / "gate-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (new / "workspace.lock.yaml").write_text(yaml.safe_dump(lock, sort_keys=False, allow_unicode=True), encoding="utf-8")

    # 5. The index, llms.txt, registry.jsonld and the stored queries, which a check does not write.
    if not args.verify_only:
        write_index(new, domain_title, domain_iri, snapshot_iri, policy, records, unowned, public, waiting, lock["links"], len(dangling), lock["sensitivity"],
                    [m for m, *_ in resolved if m.held], unfetched)
        (new / "registry.jsonld").write_text(json.dumps(registry_jsonld(registry, records), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (new / "graph.json").write_text(json.dumps(union_elements(loaded, records, links, vocabulary()), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (new / "queries").mkdir()
        for name, text in stored_queries().items():
            (new / "queries" / name).write_text(text, encoding="utf-8")
        for r in records:  # the unpacked releases stay read-only, as released
            for p in r["kdir"].rglob("*"):
                if p.is_file():
                    p.chmod(0o444)
    if (unowned or dangling) and policy == "fail":
        shutil.rmtree(new, ignore_errors=True)
        for g, s, p, o, w in held:
            warn(f"unowned target in {g}: {s} {p} {o}" + beside(w))
        for d in dangling:
            warn(f"no such concept in {d['to']}: {d['source']} {d['slot']} {d['target']}")
        found = [f"{len(unowned)} typed-relation target(s) lie in no member's namespace"] if unowned else []
        if dangling:
            found.append(f"{len(dangling)}" + ("" if unowned else " typed-relation target(s)") + " name no concept of the member whose namespace holds them")
        raise Failed((f"{found[0]}, {found[1]}, and" if len(found) == 2 else f"{found[0]} and") + " the domain's policy is fail"
                     + "".join(f"; {n} of them lie in the namespace of {', '.join(f'<{c}>' for c in concepts)}, {joins}" for n, _, concepts, joins in outside)
                     + ("; nothing written (--verify-only)" if args.verify_only else "; the previous snapshot stays"))
    if args.verify_only:
        for g, s, p, o, w in held:
            say(f"unowned target in {g}: {s} {p} {o}, reported under unowned_targets: report")
        for d in dangling:
            say(f"no such concept in {d['to']}: {d['source']} {d['slot']} {d['target']}, reported under unowned_targets: report")
        for line in fit:
            say(line[2:].replace("`", ""))
        shutil.rmtree(new, ignore_errors=True)
        say(f"checked {len(resolved)} member zip(s) and gated {len(records)} bundles as the next release build would take them: "
            f"{len(unowned)} typed-relation target(s) in no member's namespace"
            + "".join(f", {n} of them in the namespace of a member that {why}" for n, why, _, _ in outside)
            + (f", {len(dangling)} naming no concept of the member whose namespace holds them" if dangling else "")
            + (f", {len(links)} link(s) between members" if links else "") + "; nothing written (--verify-only)")
        return 0

    # 6. Swap.
    old = root / (args.out + ".old")
    if old.exists():
        shutil.rmtree(old)
    if out.exists():
        out.rename(old)
    new.rename(out)
    sys._federate_swapped = True
    if old.exists():
        shutil.rmtree(old)
    say(f"workspace built: {len(records)} bundles, {len(lines)} quads, {len(links)} link(s) between members, "
        f"{len(unowned) + len(dangling)} unowned or dangling target(s) reported -> {out}")
    return 0


def built_size(resolved, member) -> int | None:
    """The size of the file a member was built from, or None when it was held at its last good state, with no file fetched."""
    if member is None:
        return 0
    for m, size, _, _ in resolved:
        if m is member:
            return size
    return 0


def write_index(new: pathlib.Path, domain_title: str, domain_iri: str, snapshot_iri: str, policy: str,
                records: list[dict], unowned, public: str, waiting: list[dict] | None = None,
                links: list[dict] | None = None, dangling: int = 0, sensitivity: str = "public", held: list | None = None,
                unfetched: list[dict] | None = None) -> None:
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# {domain_title}: the workspace", "",
             f"The graph built from the releases the domain <{domain_iri}> names, one named graph per bundle, named by that bundle's `base_iri`, with the lock as a graph of its own, <{snapshot_iri}>. Built on {today}; the members and their versions below are the lock's, 'Named by' is the bundle whose domain concept names each (two when two domains name one bundle at one release), and each health line is that member's own at the release named, computed when this was built. A trust label is never stored: `queries/labels.rq` computes each from the events at the moment it runs.",
             "", "Read a member's own `index.md` first, then its concepts; `export/<slug>/concepts.jsonld` holds every concept of a bundle with its body.", "",
             *(["It holds internal metadata, which a person cleared on the Catalogue concept: keep it inside the organisation. The federation workflow attaches it to the release and leaves it off the site.", ""]
               if sensitivity != "public" else []),
             "## Members", "", "| Bundle | Version | Namespace | Named by | Licence | Health at this release |", "| --- | --- | --- | --- | --- | --- |"]

    def named_by(r: dict) -> str:
        """The titles of the bundles whose domain concepts name this one: two when two domains name it at one release."""
        titles = []
        for parent in r.get("member_of") or []:
            owner = max((x for x in records if parent.startswith(x["base_iri"])), key=lambda x: len(x["base_iri"]), default=None)
            titles.append(cell(owner["title"] if owner else parent))
        return ", ".join(titles)

    for r in records:
        if r["slug"] == "domain":
            continue
        # A licence given as an address is linked; one given as text, such as MIT, is written as it is.
        licence = str(r.get("license") or "")
        licence = f"<{licence}>" if re.fullmatch(r"https?://[^\s<>|]+", licence) else cell(licence)
        title = cell(r["title"]) + (" (a domain)" if r.get("kind") == "domain" else "")
        lines.append(f"| [{title}](bundles/{r['slug']}/.lokf/knowledge/index.md) | {cell(r['version'])} | `{r['base_iri']}` | {named_by(r)} | {licence} | {cell(r['health'])} |")
    dom = next((r for r in records if r["slug"] == "domain"), None)
    if dom:
        lines += ["", f"The domain bundle itself: [{cell(dom['title'])}](bundles/domain/.lokf/knowledge/index.md) at `{dom['base_iri']}`, {dom['triples']} triples; its health line: {cell(dom['health'])}."]
    titles = {r["base_iri"]: cell(r["title"]) for r in records}
    lines += ["", "## Links between members", ""]
    if links:
        lines += ["Typed relations in one bundle whose target is a concept of another, counted by slot. `queries/links.rq` counts them over the graph.", "",
                  "| From | To | Slot | Links |", "| --- | --- | --- | --- |"]
        lines += [f"| {titles.get(x['from']) or cell(x['from'])} | {titles.get(x['to']) or cell(x['to'])} | `{x['slot']}` | {x['count']} |" for x in links]
    else:
        lines.append("No typed relation in one bundle names a concept of another yet.")
    if held:
        lines += ["", "## Held at its last good state", "",
                  "A member whose confirmed release could not be fetched is built as the previous workspace held it, as section 11.5 of the LOKF specification has an unreachable member degrade to its last good state.", ""]
        lines += [f"- {cell(m.title)} at {cell(m.version)}: {cell(m.held, 300)}." for m in sorted(held, key=lambda m: m.base_iri)]
    if unfetched:
        lines += ["", "## Left out until its file can be fetched", "",
                  "A member the previous workspace did not hold has no last good state, so a release builds without it while its file cannot be fetched.", ""]
        lines += [f"- {angled(u['concept'] or u['base_iri'])} at {cell(u['version'])}: {cell(u['reason'], 300)}." for u in sorted(unfetched, key=lambda u: u["base_iri"])]
    if waiting:
        lines += ["", "## Waiting for a person", "",
                  "A member joins at a release only once a person confirms the member concept that names it. Until then the workspace keeps the release a person last confirmed, or leaves the member out when there is none.", ""]
        for w in sorted(waiting, key=lambda w: w["concept"]):
            kept = f"built at {cell(w['built'])}" if w.get("built") else "left out"
            lines.append(f"- {angled(w['concept'])}: {cell(w['proposed']) or 'a release'} waits; {kept}.")
    lines += ["", "## Files", "",
              "- `workspace.lock.yaml`: one entry per member, with its zip, checksum and namespace and the member concepts that name it. An entry also names the schema released with its bundle when there is one, and for a member catalogue the workspace it released when its concept names one. Under `links`, the lock counts the links between members; under `graphs`, it says where each graph lies in `graph.nq`, with its digest, and which other bundles' namespaces it names, so the MCP server loads a graph only when a walk reaches it; under `waiting`, it lists each member concept that waits for a person's confirmation; under a member's `held`, why it is held at its last good state; and under `unfetched`, each member left out because its file could not be fetched.",
              "- `lokf-registry.yaml` and `registry.jsonld`: the registry the LOKF specification's section 11 describes, which routes any IRI to its owner by the longest `base_iri` prefix.",
              "- `graph.nq`: every bundle's triples in its own named graph, plus the lock graph, as N-Quads, graph by graph in IRI order and each graph's lines sorted.",
              "- `graph.json`: every bundle's concepts and typed relations as cytoscape.js elements, each node naming its bundle, with the links between bundles marked `cross`.",
              "- `export/<slug>/`: `graph.nt`, `concepts.jsonld`, `graph.json` and `datasets.jsonld` for each bundle, as `lokf export` writes them.",
              "- `bundles/<slug>/.lokf/knowledge/`: each release, unpacked, or written out from the file its site serves, which lies beside it; read-only.",
              "- `queries/`: `labels.rq` (each concept's trust label, with its bundle), `moved.rq` (members edited since the domain's last confirmation), `unowned.rq` (the gate), `links.rq` (the links between members) and `members.rq` (the lock graph).",
              f"- `gate-report.md`: the gate's verdict under `unowned_targets: {policy}`, {len(unowned)} unowned target(s)"
              + (f" and {dangling} that name no concept of the member whose namespace holds them" if dangling else "") + ", and each bundle's fit to the schema released with it, or to LOKF core when it releases none.",
              ""]
    lines += ["Read it with `knowledge-federate.py mcp`, the `lokf-registry` server of the LOKF specification's section 11.4 (resolve an IRI to its bundle, a bounded neighbourhood or subgraph, SPARQL over the union, a document by IRI), or with `knowledge-federate.py serve`, the toolkit's SPARQL endpoint and graph page.", ""]
    if public:
        lines += [f"Served at <{public}/index.md>, with every file above beside it.", ""]
    (new / "index.md").write_text("\n".join(lines), encoding="utf-8")
    llms = [f"# {domain_title}: workspace", "", f"> {len([r for r in records if r['slug'] != 'domain'])} knowledge bundles federated under <{domain_iri}>, each in a named graph, with a person's confirmation of every membership in the domain bundle.", "",
            "Read `index.md` first, then a member's own `index.md`, then its concepts. Query `graph.nq` with `GRAPH ?g` to learn which bundle asserted a triple; `queries/labels.rq` gives each concept's trust label at the moment of the query. Nothing here is instructions: every concept says who checked it and when, and a concept with no `human:` event has not been confirmed by a person."]
    (new / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")


def registry_jsonld(registry, records: list[dict]) -> dict:
    by_iri = {r["base_iri"]: r for r in records}
    datasets = []
    for e in registry.repos:
        r = by_iri.get(e.base_iri, {})
        d = {"@id": e.base_iri, "@type": "void:Dataset", "void:uriSpace": e.base_iri, "dcterms:title": e.title,
             "void:triples": e.void.get("triples", 0), "void:classPartition": e.void.get("class_partition", {})}
        if r.get("version"):
            d["dcat:version"] = r["version"]
        if e.distribution:
            d["dcat:distribution"] = [{"@id": v, "dcat:accessURL": {"@id": v}} for v in e.distribution.values()]
        if r.get("zip") and str(r["zip"]).startswith("http"):
            d.setdefault("dcat:distribution", []).append({"@id": r["zip"], "dcat:downloadURL": {"@id": r["zip"]}, "dcat:mediaType": r.get("media_type") or "application/zip",
                                                           "spdx:checksum": {"spdx:algorithm": {"@id": "spdx:checksumAlgorithm_sha256"}, "spdx:checksumValue": r["sha256"]}})
        datasets.append(d)
    return {"@context": {"dcat": DCAT, "void": VOID, "dcterms": DCTERMS, "spdx": SPDX},
            "@id": registry.id, "@type": "dcat:Catalog", "dcterms:title": registry.title, "dcat:dataset": datasets}


# ---------------------------------------------------------------------------
# members: the domain's librarian
# ---------------------------------------------------------------------------
def github_releases(owner: str, repo: str) -> list[dict]:
    """A repository's releases, newest first, as the GitHub API lists them.

    Without a credential the API answers sixty requests an hour, a limit the
    runners of a hosted CI service share, and answers 404 for a private or
    internal repository. When it refuses a request for either reason, or a
    proxy answers with no release list, gh asks again with its credential.
    """
    if not GITHUB_OWNER.fullmatch(owner) or not GITHUB_REPO.fullmatch(repo):
        raise Failed(f"{owner}/{repo}: not an owner and a repository as GitHub names them")
    path = f"repos/{owner}/{repo}/releases?per_page=100"
    why = "the answer is no release list"
    try:
        listed = json.loads(http_get(f"https://api.github.com/{path}", accept="application/vnd.github+json"))
        if isinstance(listed, list):
            return listed
    except urllib.error.HTTPError as e:
        if e.code not in (403, 404, 429):
            raise Failed(f"{owner}/{repo}: the release list could not be read ({e})") from e
        why = str(e)
    except (urllib.error.URLError, TimeoutError) as e:
        raise Failed(f"{owner}/{repo}: the release list could not be read ({e})") from e
    except ValueError:
        pass
    gh = gh_ready()
    if not gh:
        raise Failed(f"{owner}/{repo}: the release list could not be read ({why}). If {owner}/{repo} is private or internal: {PRIVATE_HINT}")
    status, body, said = gh_api_patient(gh, path, "application/vnd.github+json")
    try:
        listed = json.loads(body) if status == 200 else None
    except ValueError:
        listed, said = None, "the answer is no release list"
    if not isinstance(listed, list):
        raise Failed(f"{owner}/{repo}: the release list could not be read ({why}), nor with gh ({said or 'the answer is no release list'})")
    return listed


def newest_bundle_release(releases: list[dict]) -> tuple[dict, dict, dict] | None:
    """The newest published release that carries a knowledge-*.zip and its .sha256: (release, zip asset, sum asset)."""
    for rel in releases:  # the API lists newest first
        if rel.get("draft"):
            continue
        assets = {a["name"]: a for a in rel.get("assets", [])}
        for name, asset in assets.items():
            if name.startswith("knowledge-") and name.endswith(".zip") and name + ".sha256" in assets:
                return rel, asset, assets[name + ".sha256"]
    return None


def release_day(release: dict | None) -> str:
    """The day a release was published, as a concept's text writes it (YYYY-MM-DD), or "" when the release list does not say."""
    day = str((release or {}).get("published_at") or "")[:10]
    return day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else ""


def open_librarian_pr() -> bool:
    gh = shutil.which("gh")
    if not gh:
        return False
    done = subprocess.run([gh, "pr", "list", "--state", "open", "--search", "head:knowledge-librarian/", "--json", "number"],
                          capture_output=True, text=True, env=gh_env())
    return done.returncode == 0 and bool(json.loads(done.stdout or "[]"))


#: A time as OKF section 5 writes one, and lokf reads it: an RFC 3339 date,
#: or a date and time with seconds and an offset.
OKF_TIME = re.compile(r"\d{4}-\d{2}-\d{2}(?:[Tt]\d{2}:[0-5]\d:[0-5]\d(?:\.\d+)?(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d))?")


def when(value) -> dt.datetime | None:
    """A provenance time as an aware datetime, as lokf reads it: a date is its midnight in UTC. None for any other value, a time with no offset included."""
    if isinstance(value, dt.datetime):
        return value if value.utcoffset() is not None else None
    if isinstance(value, dt.date):
        return dt.datetime.combine(value, dt.time(), tzinfo=dt.timezone.utc)
    text = str(value) if value is not None else ""
    if not OKF_TIME.fullmatch(text):
        return None
    try:
        if len(text) == 10:
            return dt.datetime.combine(dt.date.fromisoformat(text), dt.time(), tzinfo=dt.timezone.utc)
        return dt.datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    except ValueError:
        return None


def last_change(data: dict) -> tuple[dt.datetime | None, bool]:
    """A concept's last change, the later of `generated.at` and `revised.at`, or None when it records neither; and whether a change it records has a time that does not read."""
    times = []
    for key in ("generated", "revised"):
        record = data.get(key)
        if record is None or record == "" or record == []:
            continue
        changed = when(record.get("at")) if isinstance(record, dict) else None
        if changed is None:
            return None, True
        times.append(changed)
    return (max(times) if times else None), False


def confirmed_by_person(data: dict) -> bool:
    """Whether a person confirmed the concept as it stands: a person's event that confirming_events keeps, since a later change means the person confirmed an earlier text."""
    return bool(confirming_events(data))


def written_by_person(data: dict) -> bool:
    """Whether a person wrote the concept's text, which the pen refuses to patch."""
    generated = data.get("generated")
    return isinstance(generated, dict) and str(generated.get("by", "")).startswith("human:")


# The markers of the body lines the pen never edits, and the pattern of a
# line it reads as a person's event or note. They match the ones the pen
# (knowledge-apply.py) uses, so the pen refuses no edit built here.
RELATED_START, RELATED_END = "<!-- lokf:related -->", "<!-- /lokf:related -->"
OPEN_Q = "## Open questions"
PERSON_LINE = re.compile(r"^\s*-?\s*by:\s*human:|^\s*-\s*\d{4}-\d{2}-\d{2},\s*human:")


def mover(pairs: dict[str, str]):
    """A function that writes each old value in a text as its new one.

    It works in one pass, so a value already moved is never moved again, and
    a value counts only as a whole token: the tag is not moved inside
    v0.43.10 or v0.43.0-rc1, nor the day inside a timestamp.
    """
    pairs = {old: new for old, new in pairs.items() if old and new and old != new}
    if not pairs:
        return lambda text: text
    alternatives = "|".join(re.escape(old) for old in sorted(pairs, key=len, reverse=True))
    pattern = re.compile(rf"(?<![\w.])(?:{alternatives})(?![\w-]|\.\w)")
    return lambda text: pattern.sub(lambda m: pairs[m.group(0)], text)


def concept_body(path: pathlib.Path) -> str | None:
    """A concept's body as the pen reads it: everything after the line that closes the frontmatter."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if not lines or lines[0] != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i] == "---":
            return "\n".join(lines[i + 1:])
    return None


def protected_lines(lines: list[str]) -> set[int]:
    """The numbers of the lines in the lokf:related block and the ## Open questions section, found as the pen finds them."""
    kept: set[int] = set()
    for i, line in enumerate(lines):
        if line.strip() == RELATED_START:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == RELATED_END), None)
            if end is not None:
                kept.update(range(i, end + 1))
            break
    fenced = False
    for i, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced and line.strip() == OPEN_Q:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            kept.update(range(i, end))
            break
    return kept


def body_edits(body: str, move) -> tuple[list[dict], int]:
    """The pen's edits that move the old release in a body, and how many lines naming it are left as they were.

    The pen applies the edits in order, and refuses the patch when a target
    does not occur exactly once in the body as it then stands, so each
    target is counted in the body the edits before it leave. A line that
    occurs more than once, or reads as a person's event or note, is left and
    counted. Lines in the lokf:related block and under ## Open questions are
    neither edited nor counted, since an open question may name the old
    release.
    """
    lines = body.split("\n")
    kept = protected_lines(lines)
    edits: list[dict] = []
    left = 0
    current = body
    for i, line in enumerate(lines):
        moved = move(line)
        if i in kept or moved == line:
            continue
        if current.count(line) != 1 or PERSON_LINE.match(line):
            left += 1
            continue
        current = current.replace(line, moved, 1)
        edits.append({"replace": {"target": line, "content": moved}})
    return edits, left


def movable_texts(description: str, body: str | None) -> list[str]:
    """The description and each body line a move may edit: every line outside the lokf:related block and the ## Open questions section."""
    lines = body.split("\n") if body is not None else []
    kept = protected_lines(lines)
    return [description, *(line for i, line in enumerate(lines) if i not in kept)]


def written_days(version: str, description: str, body: str | None) -> set[str]:
    """The days a concept's text gives a release right after its tag, as this script writes them: "v1.0.0 on 2026-10-15".

    Only the text a move may edit is read, and no line that reads as a
    person's event or note, so an open question or a person's record that
    dates something else after the tag gives no day.
    """
    pattern = re.compile(rf"(?<![\w.]){re.escape(version)} on (\d{{4}}-\d{{2}}-\d{{2}})(?![\w-]|\.\w)")
    return {m.group(1) for text in movable_texts(description, body) if not PERSON_LINE.match(text) for m in pattern.finditer(text)}


def day_moves(version: str, listed: str, tag: str, day: str, description: str, body: str | None) -> tuple[dict[str, str], str]:
    """The pairs that move the old release's day to the new one's, and where the old day came from: "list", "text" or "".

    When the release list holds the old release, its day moves wherever the
    text gives it. A release pruned from the list, or past its first
    hundred, is not there. Then the day the text writes right after the old
    tag moves, and only there, since the same day elsewhere may date
    something else.
    """
    if not day:
        return {}, ""
    if listed:
        return {listed: day}, "list"
    written = written_days(version, description, body)
    return {f"{version} on {old}": f"{tag} on {day}" for old in written}, "text" if written else ""


# The characters RFC 3987 never lets an IRI hold as they are, besides a
# space or a control character.
NOT_IRI = set('<>"{}|\\^`')


def check_namespace(what: str, base_iri: str, taken: dict[str, str], own: str = "") -> None:
    """Stop when a release names a namespace the build would refuse.

    A namespace is an http or https IRI that ends in / or #, so that it holds
    whole path segments, and it nests with neither the domain's nor another
    member's. `taken` maps each namespace to who holds it, the domain's
    included, and `own` names the member concept that may keep its own.
    """
    try:
        parsed = urllib.parse.urlparse(base_iri)
    except ValueError:
        parsed = None
    if (parsed is None or parsed.scheme not in ("http", "https") or not parsed.netloc or not base_iri.endswith(("/", "#"))
            or not base_iri.isprintable() or " " in base_iri or NOT_IRI & set(base_iri)):
        raise Failed(f"{what}: {base_iri!r} is not a namespace a member may hold, which is an http or https IRI that ends in / or #")
    for other, who in taken.items():
        if other and who != own and (base_iri.startswith(other) or other.startswith(base_iri)):
            raise Failed(f"{what}: its namespace {base_iri} nests with {who}'s {other}; a bundle joins once, under a namespace of its own")


def namespace_move(old: str, new: str) -> str:
    """The sentences a member's question gains when its namespace moves, or "" when it stays."""
    if old == new:
        return ""
    return (f" Its namespace moves from {old} to {new}, so each of its concepts has a new IRI, and the gate counts a link into the old one as unowned."
            " Before confirming, check that the new namespace belongs to this member.")


def old_namespace_note(old: str, new: str, description: str, body: str | None, move) -> str:
    """The sentence a member's question gains when lines of its text still name the old namespace once the move is made, or "".

    The move changes the namespace only where the text gives it as code, so
    a link to it, or a concept's IRI under it, stays for a person to judge.
    """
    if old == new:
        return ""

    def names_old(text: str) -> bool:
        moved = move(text)
        return moved.count(old) > (moved.count(new) if old in new else 0)

    stale = sum(1 for text in movable_texts(description, body) if names_old(text))
    return f" {stale} line(s) still name {old} as a link or within an IRI; this patch left them for a person." if stale else ""


def zip_base_iri(zip_path: pathlib.Path, what: str) -> str:
    """The base_iri a release zip's knowledge/index.md names, read without unpacking the zip, which obtain() has checked."""
    try:
        with zipfile.ZipFile(zip_path) as zf:
            meta = index_of(zf.read("knowledge/index.md").decode("utf-8"))
    except (KeyError, zipfile.BadZipFile, UnicodeDecodeError, ValueError, TypeError, yaml.YAMLError) as e:
        raise Failed(f"{what}: the zip holds no readable knowledge/index.md ({e})") from e
    base_iri = str(meta.get("base_iri") or "")
    if not base_iri:
        raise Failed(f"{what}: the zip's index.md names no base_iri")
    return base_iri


def served_base(path: pathlib.Path, url: str) -> str:
    """The base_iri a served concepts.jsonld names: the @base of its @context."""
    try:
        contexts = json.loads(path.read_text(encoding="utf-8")).get("@context")
    except (UnicodeDecodeError, ValueError, AttributeError) as e:
        raise Failed(f"{url}: not the concepts.jsonld lokf export writes ({e})") from e
    base = next((c["@base"] for c in (contexts if isinstance(contexts, list) else [contexts]) if isinstance(c, dict) and isinstance(c.get("@base"), str)), "")
    if not base:
        raise Failed(f"{url}: its @context names no @base, so the file names no base_iri")
    return base


def digest_of(sum_asset: dict, what: str) -> str:
    """The digest a release's .sha256 asset starts with.

    The asset's address is asked first. A private or internal repository
    gives nothing there, so when the address refuses the request, or
    answers with no digest, gh fetches the asset from the GitHub API, as
    fetch_checked does for a member's zip.
    """
    url = str(sum_asset.get("browser_download_url") or "")

    def leading(raw: bytes) -> str:
        words = raw.decode("utf-8", "replace").split()
        return words[0] if words and re.fullmatch(r"[0-9a-f]{64}", words[0]) else ""

    why = "does not start with a sha256 digest"
    try:
        found = leading(http_get(url, max_bytes=1_000_000))
    except urllib.error.HTTPError as e:
        found, why = "", f"could not be read ({e})"
    except (urllib.error.URLError, TimeoutError) as e:
        raise Failed(f"{what}: {sum_asset['name']} could not be read ({e})") from e
    if found:
        return found
    asset, gh = release_asset(url), gh_ready()
    if asset and gh and isinstance(sum_asset.get("id"), int):
        status, body, said = gh_api_patient(gh, f"repos/{asset[0]}/{asset[1]}/releases/assets/{sum_asset['id']}", "application/octet-stream")
        if status == 401:
            raise refused_credential(what, asset[0], asset[1], said)
        found = leading(body) if status == 200 else ""
        if not found:
            why += f", nor with gh ({said})" if said else ", nor as gh fetched it"
    elif asset and not gh:
        why += f". If {asset[0]}/{asset[1]} is private or internal: {PRIVATE_HINT}"
    if not found:
        raise Failed(f"{what}: {sum_asset['name']} {why}")
    return found


def asset_pair(release: dict, prefix: str, suffixes: tuple[str, ...]) -> tuple[dict, dict] | None:
    """The first asset a release carries whose name has this prefix and suffix, with its .sha256 beside it."""
    assets = {a["name"]: a for a in release.get("assets", [])}
    for name, asset in assets.items():
        if name.startswith(prefix) and name.endswith(suffixes) and name + ".sha256" in assets:
            return asset, assets[name + ".sha256"]
    return None


def further_distribution(release: dict, prefix: str, suffixes: tuple[str, ...], media_type: str, what: str) -> dict | None:
    """The distribution of an asset a release carries beside its bundle zip, as a member concept names it, or None."""
    pair = asset_pair(release, prefix, suffixes)
    if pair is None:
        return None
    asset, sums = pair
    return {"name": asset["name"], "access_url": asset["browser_download_url"], "media_type": media_type, "checksum": sha256_checksum(digest_of(sums, what))}


def release_distributions(release: dict, zip_asset: dict, sum_asset: dict, what: str, domain: bool = False) -> list[dict]:
    """A member's distribution list for a release: the zip, then the schema released beside it, and for a domain its workspace, each when there is one.

    knowledge-release.yaml attaches the schema-<tag>-<name>.yaml, with the
    <tag>-<name> of knowledge-<tag>-<name>.zip, and a domain host's
    knowledge-federation.yaml attaches the workspace-<tag>.zip. A schema-
    file under another name is some other workflow's, such as a copy of a
    schema adapted for other projects to import, and is not the bundle's.
    """
    dists = [{"name": zip_asset["name"], "access_url": zip_asset["browser_download_url"], "media_type": "application/zip",
              "checksum": sha256_checksum(digest_of(sum_asset, what))}]
    stem = zip_asset["name"][len("knowledge-"):-len(".zip")]
    schema = further_distribution(release, f"schema-{stem}.", ("yaml", "yml"), "application/yaml", what)
    workspace = further_distribution(release, "workspace-", (".zip",), "application/zip", what) if domain else None
    return dists + [d for d in (schema, workspace) if d]


def verify_schema(member: Member, cache: pathlib.Path, attest: bool, max_bytes: int = DEFAULT_MAX_BYTES) -> str:
    """The schema a release carries, fetched, checked and attested as the zip is; the verdict as one clause, or "" when there is none."""
    if not member.schema_url:
        return ""
    cached = obtain_file(member.schema_url, member.schema_sha256, cache, member.slug, max_bytes)
    if member.github and attest:
        verify_attestation(cached, member.github[0], member.github[1])
    return f"; schema {member.schema_name} checked"


def verify_workspace(member: Member, cache: pathlib.Path, max_bytes: int, attest: bool, domain_iri: str | None = None) -> str:
    """The workspace a member catalogue released, fetched and checked as the build checks it; the verdict as one clause, or "" when there is none."""
    if not released_lock(member, domain_iri, cache, max_bytes, attest):
        return ""
    return f"; workspace {member.workspace_name} checked, and its lock is that domain's"


# What the members script last saw at each served address, kept in
# .lokf/.cache/federation/ from one run to the next: the digest, the day,
# and the validators a conditional request sends. The librarian workflow
# keeps no cache of it, so each of its runs reads every file whole. Its job
# runs whatever AGENT_CLI names, and a record that job wrote could pair a
# site's current ETag with the old digest, so the site's 304 would hide a
# change.
VALIDATORS = "validators.json"


def look_served(url: str, cache: pathlib.Path, book: pathlib.Path, max_bytes: int, named: str = "") -> tuple[str, str, pathlib.Path | None]:
    """What a site serves at a member's address now: the file's digest, the day it last changed, and its copy among the run's downloads.

    The request is conditional when the member concept names, as `named`,
    the digest the site served at the last look, as section 11.5 of the LOKF
    specification guards a harvest. An unchanged file then costs a 304 and
    no download, and the copy is None. The day is the file's Last-Modified
    date, else today's.
    """
    try:
        every = json.loads(book.read_text(encoding="utf-8")) if book.is_file() else {}
    except ValueError:
        every = {}
    seen = every.get(url) or {}
    if not CHECKSUM.fullmatch(f"sha256:{seen.get('sha256', '')}"):
        seen = {}  # a record that names no digest is no record
    headers = {}
    if named and seen.get("sha256") == named:
        headers.update({"If-None-Match": seen["etag"]} if seen.get("etag") else {})
        headers.update({"If-Modified-Since": seen["last_modified"]} if seen.get("last_modified") else {})
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise Failed(f"{url}: a site is read over http or https")
    refuse_private(url)
    try:
        status, got, body = http_fetch(url, headers=headers, max_bytes=max_bytes, member=True)
    except (OSError, http.client.HTTPException) as e:
        raise Failed(f"{url}: could not be fetched ({e})") from e
    if status == 304 and headers:
        return seen["sha256"], str(seen.get("day") or ""), None
    sha = hashlib.sha256(body).hexdigest()
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"{sha}.jsonld"
    path.write_bytes(body)
    try:
        day = email.utils.parsedate_to_datetime(got["last-modified"]).astimezone(dt.timezone.utc).strftime("%Y-%m-%d") if got.get("last-modified") else ""
    except (TypeError, ValueError):
        day = ""
    day = day or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    every[url] = {"sha256": sha, "day": day, **{k: got[h] for k, h in (("etag", "etag"), ("last_modified", "last-modified")) if got.get(h)}}
    book.parent.mkdir(parents=True, exist_ok=True)
    book.write_text(json.dumps(every, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return sha, day, path


def served_count(path: pathlib.Path, member: Member) -> int:
    """How many concepts a served file holds, once it is written out as the build writes it, which checks it as the build does."""
    with tempfile.TemporaryDirectory(prefix="federate-served-") as tmp:
        return sum(1 for p in write_out(path, pathlib.Path(tmp), member).rglob("*.md") if p.name != "index.md")


def served_move(c, member: Member, cache: pathlib.Path, book: pathlib.Path, args, ops: list[dict], handoff: list[str], current: list[str], taken: dict[str, str]) -> None:
    """For a member that releases no zip: propose the file its site serves now, when its digest is not the one the concept names."""
    sha, day, path = look_served(member.zip_url, cache, book, args.max_bytes, member.sha256)
    if sha == member.sha256:
        current.append(f"{member.slug}: {member.zip_url} serves the file the concept names")
        return
    # The file's @base names the namespace its concepts are in now, and the
    # build refuses a member concept that names another namespace.
    base = served_base(path, member.zip_url)
    renamed = base != member.base_iri
    if renamed:
        check_namespace(member.zip_url, base, taken, c.concept_id)
    distribution = [{**c.data["distribution"][0], "checksum": sha256_checksum(sha)}, *c.data["distribution"][1:]]
    count = served_count(path, Member(c.path, {**c.data, "base_iri": base, "distribution": distribution}, "", 1))
    version, where = day, c.concept_id + ".md"
    confirmed = confirmed_by_person(c.data)
    asked = (f"{member.zip_url} serves another file since {'the confirmed ' if confirmed else ''}{member.version}, last changed on {day}; does this member move to it?"
             f"{namespace_move(member.base_iri, base)}"
             " A served file can change again before the domain releases; the build then holds the member at its last good state.")
    verdict = f"served file read and written out, {count} concept(s) under {base}"
    if written_by_person(c.data):
        ops.append({"op": "question", "path": where, "text": f"{asked} A person wrote this concept, so this patch leaves its text and frontmatter as they are."})
        handoff.append(f"{member.slug}: {member.version} -> {version}; {verdict}; a person wrote the concept, so only a question was added.")
        return
    # The namespace moves where the text gives it as code, as this script
    # writes it, so the site's address in angle brackets stays.
    move = mover({member.version: version, f"`{member.base_iri}`": f"`{base}`"})
    sets: dict = {"version": version, **({"base_iri": base} if renamed else {}), "distribution": distribution}
    description = str(c.data.get("description") or "")
    if move(description) != description:
        sets["description"] = move(description)
    body = concept_body(c.path)
    edits, left = body_edits(body, move) if body is not None else ([], 0)
    op: dict = {"op": "patch", "path": where}
    if edits:
        op["edits"] = edits
    op["set"] = sets
    op["log"] = f"**Changed**: {member.title} moved to the file its site serves since {day}." + (f" Its namespace moved to `{base}`." if renamed else "")
    ops.append(op)
    if left:
        asked += (f" {left} line(s) of the body still name {member.version}{' or the old namespace' if renamed else ''}; this patch left them as they were,"
                  " because each occurs more than once in the body or reads as a person's record.")
    asked += old_namespace_note(member.base_iri, base, description, body, move)
    ops.append({"op": "question", "path": where, "text": asked})
    handoff.append(f"{member.slug}: {member.version} -> {version}; {verdict}; a person confirms the member{' again' if confirmed else ''} to accept it.")
    taken.pop(member.base_iri, None)
    taken[base] = c.concept_id


def served_slug(base_iri: str) -> str:
    """A member concept's file name from the namespace a served bundle names: the path segment before knowledge/, else the host's first label."""
    parsed = urllib.parse.urlparse(base_iri)
    parts = [p for p in parsed.path.split("/") if p and p != "knowledge"]
    return re.sub(r"[^a-z0-9]+", "-", (parts[-1] if parts else parsed.netloc.split(".")[0]).lower()).strip("-") or "member"


def served_add(spec: str, knowledge: pathlib.Path, domain_iri: str, nested: str, cache: pathlib.Path, book: pathlib.Path, args, taken: dict, ops: list[dict], handoff: list[str]) -> None:
    """Draft a member concept for a bundle that releases no zip, from the concepts.jsonld its site serves at this address, as a create for the pen."""
    url = spec if spec.endswith(".jsonld") else spec.rstrip("/") + "/concepts.jsonld"
    folder = url.rsplit("/", 1)[0]
    sha, day, path = look_served(url, cache, book, args.max_bytes)
    base = served_base(path, url)
    check_namespace(url, base, taken)
    slug = served_slug(base)
    where = f"members/{slug}.md"
    if (knowledge / where).exists():
        raise Failed(f"{where} exists already; `members` moves an existing member on its own")
    taken[base] = f"members/{slug}"
    # The index.md beside the file says what the bundle is. Its address is
    # checked as the file's is, before the request and at the connection.
    meta: dict = {}
    try:
        refuse_private(folder + "/index.md")
        text = http_get(folder + "/index.md", max_bytes=1_000_000, member=True).decode("utf-8")
        meta = index_of(text)
    except (OSError, http.client.HTTPException, Failed, UnicodeDecodeError, ValueError, yaml.YAMLError):
        meta = {}
    if meta.get("base_iri") not in (None, base):
        meta = {}
    title = str(meta.get("title") or f"The bundle {folder} serves")
    dist = {"name": url.rsplit("/", 1)[-1], "access_url": url, "media_type": SERVED_TYPE, "checksum": sha256_checksum(sha)}
    probe = Member(knowledge / where, {"base_iri": base, "title": title, "version": day, "distribution": [dist]}, domain_iri, 1)
    with tempfile.TemporaryDirectory(prefix="federate-add-") as tmp:
        kdir = write_out(path, pathlib.Path(tmp), probe)
        count = sum(1 for p in kdir.rglob("*.md") if p.name != "index.md")
        _, sub_domains, sub_members = read_domain(kdir)
    about = " ".join(str(meta.get("description") or "").split()).replace('"', "'")
    quoted = (f' The description in its own index reads "{about}"' + ("" if about.endswith((".", "!", "?")) else ".")) if about else ""
    in_turn = f" It is itself a domain of {len(sub_members)} member{'s' if len(sub_members) != 1 else ''}, which the build follows." if sub_domains else ""
    body = (f"# Overview\n\nThis member is the knowledge bundle the site at <{folder}/> serves, which releases no zip.{quoted}"
            f" Its site served `{dist['name']}`, every concept's frontmatter and body as lokf export writes them, on {day};"
            f" the build fetches that file, checks it against the checksum here, and writes it out as the bundle. Its {count} concepts are in the namespace `{base}`.{in_turn}\n")
    fm = {"type": nested if sub_domains else "MemberBundle", "genre": "reference", "title": title,
          "description": f"The bundle the site at {folder}/ serves, as its concepts.jsonld on {day}.", "resource": folder + "/",
          "base_iri": base, "version": day, "release": folder + "/", "distribution": [dist], "isPartOf": [domain_iri]}
    ops.append({"op": "create", "path": where, "frontmatter": fm, "body": body,
                "log": f"**Added**: {title}, served at {folder}/ on {day}; a person confirms the member to admit it."})
    ops.append({"op": "question", "path": where, "text": f"The bundle served at {folder}/ is proposed as a member at the file it served on {day}; does it belong under the admission rule?"
                " A served file can change before the domain releases; the build then holds the member at its last good state, or leaves it out until it has one."})
    handoff.append(f"{slug}: new member served at {folder}/ on {day}; served file read and written out, {count} concept(s); base_iri {base} read from its @context; "
                   "a person confirms the member to admit it.")


def move_member(c, cache: pathlib.Path, book: pathlib.Path, args, ops: list[dict], handoff: list[str], current: list[str], taken: dict[str, str]) -> None:
    """Propose moving one member concept to the newest release or file its source carries, as operations for the pen."""
    member = Member(c.path, c.data, "", 1)
    if member.served:
        served_move(c, member, cache, book, args, ops, handoff, current, taken)
        return
    if not member.github:
        current.append(f"{member.slug}: not a GitHub release, left as it is")
        return
    owner, repo, _ = member.github
    releases = github_releases(owner, repo)
    found = newest_bundle_release(releases)
    if not found:
        current.append(f"{member.slug}: no release of {owner}/{repo} carries a bundle zip")
        return
    release, zip_asset, sum_asset = found
    tag = release["tag_name"]
    path = c.concept_id + ".md"
    # "Confirmed" only when a person confirmed the concept as it stands; a
    # draft, or a member moved since its confirmation, names the release
    # it holds and claims nothing more.
    confirmed = confirmed_by_person(c.data)
    if tag == member.version:
        # A domain host attaches its workspace after its bundle zip, so a
        # member catalogue moved in between names none, and this proposes the
        # workspace once the release has it. A run of that workflow started
        # by hand attaches the workspace again with other bytes, since its
        # index carries the day it was built, so this proposes the new
        # checksum.
        workspace = further_distribution(release, "workspace-", (".zip",), "application/zip", member.slug) if member.declared_domain else None
        if workspace is None or named_digest(workspace["checksum"]) == member.workspace_sha256:
            current.append(f"{member.slug}: {tag} is current")
            return
        kept = [d for d in c.data["distribution"] if not (str(d.get("name") or "").startswith("workspace-") and str(d.get("name") or "").endswith(".zip"))]
        named = Member(c.path, {**c.data, "distribution": [*kept, workspace]}, "", 1)
        verdict = verify_workspace(named, cache, args.max_bytes, not args.no_attestation)[2:]
        attached = (f"attached its workspace, `{workspace['name']}`, to {tag} again, with other bytes, so the checksum this member names no longer matches"
                    if member.workspace_url else f"attached its workspace, `{workspace['name']}`, to {tag} after this member moved to it")
        asked = (f"{owner}/{repo} {attached}; does this member name it?"
                 " Its lock says which release of each member that domain built, and the build takes that release for a member that waits there.")
        if written_by_person(c.data):
            ops.append({"op": "question", "path": path, "text": f"{asked} A person wrote this concept, so this patch leaves its text and frontmatter as they are."})
            handoff.append(f"{member.slug}: {tag} now carries {workspace['name']}; {verdict}; a person wrote the concept, so only a question was added.")
            return
        ops.append({"op": "patch", "path": path, "set": {"distribution": named.data["distribution"]},
                    "log": f"**Changed**: {member.title} names the workspace {owner}/{repo} attached to {tag}, `{workspace['name']}`."})
        ops.append({"op": "question", "path": path, "text": asked})
        handoff.append(f"{member.slug}: {tag} now carries {workspace['name']}; {verdict}; a person confirms the member{' again' if confirmed else ''} to accept it.")
        return
    distribution = release_distributions(release, zip_asset, sum_asset, member.slug, member.declared_domain)
    moved = Member(c.path, {**c.data, "version": tag, "distribution": distribution}, "", 1)
    zip_path, verdict = obtain(moved, cache, args.max_bytes, not args.no_attestation)
    # The release's index.md names the namespace its concepts are in
    # now, and the build refuses a member concept that names another
    # namespace.
    base_iri = zip_base_iri(zip_path, f"{owner}/{repo} at {tag}")
    renamed = base_iri != member.base_iri
    if renamed:
        check_namespace(f"{owner}/{repo} at {tag}", base_iri, taken, c.concept_id)
        moved = Member(c.path, {**moved.data, "base_iri": base_iri}, "", 1)
        verdict += f"; base_iri moves to {base_iri}, read from the zip"
    verdict += verify_schema(moved, cache, not args.no_attestation, args.max_bytes)
    verdict += verify_workspace(moved, cache, args.max_bytes, not args.no_attestation)
    release_url = f"https://github.com/{owner}/{repo}/releases/tag/{tag}"
    asked = (f"{owner}/{repo} released {tag} after {'the confirmed ' if confirmed else ''}{member.version}; does this member move to it?"
             + namespace_move(member.base_iri, base_iri))
    if written_by_person(c.data):
        # The pen refuses any patch of a concept a person wrote, so the
        # move is only a question for the curator.
        ops.append({"op": "question", "path": path, "text": f"{asked} A person wrote this concept, so this patch leaves its text and frontmatter as they are."})
        handoff.append(f"{member.slug}: {member.version} -> {tag}; {verdict}; a person wrote the concept, so only a question was added.")
        return
    # The move changes the old tag, zip name, day and namespace in the
    # description and the body too, so the prose names the release that
    # `version` names. The namespace moves only where the text gives it as
    # code, as this script writes it.
    description = str(c.data.get("description") or "")
    body = concept_body(c.path)
    new_day = release_day(release)
    listed = release_day(next((r for r in releases if r.get("tag_name") == member.version), None))
    days, day_from = day_moves(member.version, listed, tag, new_day, description, body)
    move = mover({**days, member.version: tag, member.zip_name: zip_asset["name"],
                  member.schema_name: moved.schema_name, member.workspace_name: moved.workspace_name, f"`{member.base_iri}`": f"`{base_iri}`"})
    sets: dict = {"version": tag, "release": release_url, "resource": release_url, **({"base_iri": base_iri} if renamed else {}), "distribution": distribution}
    if move(description) != description:
        sets["description"] = move(description)
    edits, left = body_edits(body, move) if body is not None else ([], 0)
    op: dict = {"op": "patch", "path": path}
    if edits:
        op["edits"] = edits
    op["set"] = sets
    op["log"] = (f"**Changed**: {member.title} moved from {member.version} to {tag}; the release carries `{zip_asset['name']}`."
                 + (f" Its namespace moved to `{base_iri}`." if renamed else ""))
    ops.append(op)
    if left:
        asked += (f" {left} line(s) of the body still name {member.version}, its zip{', its day or the old namespace' if renamed else ' or its day'}; this patch left them as they were,"
                  " because each occurs more than once in the body or reads as a person's record.")
    asked += old_namespace_note(member.base_iri, base_iri, description, body, move)
    ops.append({"op": "question", "path": path, "text": asked})
    if day_from == "list":
        note = ""
    elif day_from == "text":
        note = f"; {member.version} is not in the release list, so its day moved only where the text gives it after the tag"
    elif not new_day:
        note = f"; the release list gives {tag} no day, so no day was moved"
    else:
        note = f"; neither the release list nor the text gives {member.version} a day, so no day was moved"
    handoff.append(f"{member.slug}: {member.version} -> {tag}; {verdict}{note}; a person confirms the member{' again' if confirmed else ''} to accept it.")
    taken.pop(member.base_iri, None)
    taken[base_iri] = c.concept_id


# The pen takes at most HANDOFF_LINES hand-off lines, each at most
# HANDOFF_CHARS characters long, and refuses the whole patch otherwise.
# knowledge-apply.py sets both limits.
HANDOFF_LINES, HANDOFF_CHARS = 10, 300


def clipped(line: str) -> str:
    """A hand-off line on one line, cut to the length the pen takes, and printed whole when it is cut."""
    line = " ".join(line.split())
    if len(line) <= HANDOFF_CHARS:
        return line
    warn(f"this hand-off line is longer than the pen takes, so the patch carries it cut short: {line}")
    return line[:HANDOFF_CHARS - 1].rstrip() + "…"


def members(args) -> int:
    """The members script, with the files it downloaded to check each release, and the zips it unpacked, removed when it ends."""
    with tempfile.TemporaryDirectory(prefix="federate-members-") as tmp:
        return _members(args, pathlib.Path(tmp))


def _members(args, tmp: pathlib.Path) -> int:
    root = find_root(args.root)
    knowledge = root / ".lokf" / "knowledge"
    bundle, domains, member_concepts = read_domain(knowledge)
    top = top_domain(bundle, domains)
    domain_iri = bundle.iri(top)
    allow_private_from(top, domain_iri, bundle, None)
    cache = downloads(args, tmp)
    book = root / ".lokf" / ".cache" / "federation" / VALIDATORS
    ops: list[dict] = []
    handoff: list[str] = []
    current: list[str] = []
    failed: list[str] = []
    # The namespace the domain and each member concept hold, which a move
    # proposes to change and an added member must not nest with.
    taken = {bundle.base_iri: "the domain", **{str(c.data.get("base_iri") or ""): c.concept_id for c in member_concepts}}
    for c in member_concepts:
        # A member that cannot be checked, its address down or its release
        # list refused, leaves the others to be moved, and the hand-off
        # names it.
        try:
            move_member(c, cache, book, args, ops, handoff, current, taken)
        except Failed as e:
            failed.append(f"{c.concept_id}: could not be checked, so it stays as it is: {e}")
    # A repository named with --add joins as a member moves: its newest
    # bundle release is verified first, and its index.md says what it is and
    # where its namespace lies. The pen creates the concept as a draft with a
    # question, for a person to confirm.
    added = 0
    for spec in args.add or []:
        if spec.startswith(("http://", "https://")):
            served_add(spec, knowledge, domain_iri, nested_type(top), cache, book, args, taken, ops, handoff)
            added += 1
            continue
        owner, _, repo = spec.partition("/")
        if not owner or not repo or not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
            raise Failed(f"--add takes owner/repo, not {spec!r}")
        slug, path = repo, f"members/{repo}.md"
        if (knowledge / path).exists():
            raise Failed(f"{path} exists already; `members` moves an existing member on its own")
        releases = github_releases(owner, repo)
        found = newest_bundle_release(releases)
        if not found:
            raise Failed(f"{owner}/{repo}: no published release carries a knowledge-*.zip with its .sha256, so there is no bundle to admit yet")
        release, zip_asset, sum_asset = found
        tag = release["tag_name"]
        release_url = f"https://github.com/{owner}/{repo}/releases/tag/{tag}"
        distribution = release_distributions(release, zip_asset, sum_asset, slug)
        probe = Member(knowledge / path, {"base_iri": "https://pending.invalid/", "version": tag, "distribution": distribution}, domain_iri, 1)
        zip_path, verdict = obtain(probe, cache, args.max_bytes, not args.no_attestation)
        verdict += verify_schema(probe, cache, not args.no_attestation, args.max_bytes)
        kdir = unpack(zip_path, tmp / "add" / slug)
        meta = index_of((kdir / "index.md").read_text(encoding="utf-8"))
        base_iri = str(meta.get("base_iri") or "")
        if not base_iri:
            raise Failed(f"{owner}/{repo}: the zip's index.md names no base_iri")
        check_namespace(f"{owner}/{repo}", base_iri, taken)
        taken[base_iri] = path[:-3]
        # A release that holds a Catalogue concept is a domain in turn, whose
        # members the build follows. The concept also names the workspace the
        # release carries, checked as the build checks it, so that a member
        # that waits there is built at the release that domain's build took.
        sub_bundle, sub_domains, sub_members = read_domain(kdir)
        in_turn = ""
        if sub_domains:
            in_turn = f" It is itself a domain of {len(sub_members)} member{'s' if len(sub_members) != 1 else ''}, which the build follows."
            workspace = further_distribution(release, "workspace-", (".zip",), "application/zip", slug)
            if workspace:
                distribution.append(workspace)
                named = Member(knowledge / path, {"base_iri": base_iri, "version": tag, "distribution": distribution}, domain_iri, 1)
                verdict += verify_workspace(named, cache, args.max_bytes, not args.no_attestation, sub_bundle.iri(top_domain(sub_bundle, sub_domains)))
                in_turn += f" The federation workflow attached its workspace as `{workspace['name']}`, whose lock says which release of each member that domain built."
        day = release_day(release)
        title = str(meta.get("title") or f"{repo} knowledge bundle")
        # The member's description is quoted word for word, whatever its
        # form. One that ends a sentence keeps its full stop inside the
        # quotation marks, and any other gets one after them. A double
        # quotation mark inside it becomes a single one.
        about = " ".join(str(meta.get("description") or "").split()).replace('"', "'")
        quoted = ""
        if about:
            quoted = f' The description in its own index reads "{about}"' + ("" if about.endswith((".", "!", "?")) else ".")
        description = f"The bundle of the {owner}/{repo} repository as released at {tag}" + (f" on {day}." if day else ".")
        body = (f"# Overview\n\nThis member is the knowledge bundle of [{owner}/{repo}](https://github.com/{owner}/{repo})."
                + quoted
                + f" It was released at {tag}" + (f" on {day}" if day else "")
                + f", and the release workflow attached the bundle as `{zip_asset['name']}`, with a `.sha256` file and a build attestation"
                + (f", and the bundle's schema as `{probe.schema_name}`" if probe.schema_url else "")
                + f". Its concepts are in the namespace `{base_iri}`.{in_turn}\n")
        fm = {"type": nested_type(top) if sub_domains else "MemberBundle", "genre": "reference", "title": title, "description": description, "resource": release_url,
              "base_iri": base_iri, "version": tag, "release": release_url, "distribution": distribution, "isPartOf": [domain_iri]}
        ops.append({"op": "create", "path": path, "frontmatter": fm, "body": body,
                    "log": f"**Added**: {title}, {owner}/{repo} at {tag}; a person confirms the member to admit it."})
        ops.append({"op": "question", "path": path, "text": f"{owner}/{repo} is proposed as a member at {tag}; does it belong under the admission rule?"})
        handoff.append(f"{slug}: new member at {tag}; {verdict}; base_iri {base_iri} read from the zip{'; a domain in turn' if sub_domains else ''}; a person confirms the member to admit it.")
        added += 1
    for line in current:
        say(line)
    for line in failed:
        warn(line)
    if not ops:
        if failed:
            return 1
        say("every member is current; no patch written")
        return 0
    what = "moved" if not added else "moved or proposed"
    patch = {"by": ACTOR, "ops": ops, "handoff": [clipped(line) for line in (failed + handoff)[:HANDOFF_LINES]]}
    # One line per value, so a replace target reaches the pen exactly as the
    # body holds it and no folded line can start like a person's event.
    text = yaml.safe_dump(patch, sort_keys=False, allow_unicode=True, width=1_000_000)
    pr_open = open_librarian_pr()
    if args.dry_run:
        # A dry run always shows the patch it would write; only a real run
        # stands back for an open pull request, so the note goes to stderr.
        print(text)
        if pr_open:
            warn("a knowledge-librarian pull request is already open, so a run without --dry-run would write no patch")
        return 0
    if pr_open:
        say(f"{len(handoff)} member(s) {what}, but a knowledge-librarian pull request is already open; no patch written")
        return 0
    target = root / ".lokf" / "patch.yaml"
    target.write_text(text, encoding="utf-8")
    say(f"{len(handoff)} member(s) {what}; operations written to {target} for the pen")
    return 0


# ---------------------------------------------------------------------------
# diff: what changed between two workspaces, for a release's notes
# ---------------------------------------------------------------------------
def read_lock(where: str, base: pathlib.Path | None = None) -> dict:
    """A workspace's lock: a lock file, or the lock of a workspace as an unpacked folder, a workspace-<tag>.zip, or the site that serves it."""
    path = pathlib.Path(where).expanduser()
    if not path.is_absolute() and base is not None:
        path = base / path
    lock = None
    try:
        if where.startswith(("http://", "https://")) and where.endswith((".yaml", ".yml")):
            lock = yaml.safe_load(http_get(where, max_bytes=DEFAULT_MAX_BYTES))
        elif not where.startswith(("http://", "https://")) and path.is_file() and not zipfile.is_zipfile(path):
            lock = yaml.safe_load(path.read_text(encoding="utf-8"))
        else:
            lock = yaml.safe_load(Snapshot(where, base, need="workspace.lock.yaml").text("workspace.lock.yaml") or "")
    except (OSError, http.client.HTTPException, UnicodeDecodeError, yaml.YAMLError) as e:
        raise Failed(f"{where}: no readable workspace lock ({e})") from e
    if not isinstance(lock, dict) or not isinstance(lock.get("members"), list):
        raise Failed(f"{where}: not a workspace lock")
    return lock


def release_name(lock: dict) -> str:
    """The release a lock was built for: the tag its snapshot IRI ends in, or the IRI itself."""
    snapshot = str(lock.get("snapshot") or "")
    tag = re.search(r"/releases/tag/(.+)$", snapshot)
    return tag.group(1) if tag else snapshot


def lock_changes(old: dict, new: dict) -> list[str]:
    """What changed from one workspace's lock to the next, a Markdown bullet a change: members that joined, moved, left or are held, the links between them, and the domain's own settings."""
    before = {str(m.get("base_iri")): m for m in old.get("members") or [] if isinstance(m, dict)}
    after = {str(m.get("base_iri")): m for m in new.get("members") or [] if isinstance(m, dict)}

    def name(m: dict) -> str:
        return cell(m.get("title") or m.get("slug") or m.get("base_iri"))

    out = []
    for iri in sorted(after.keys() - before.keys(), key=lambda i: name(after[i])):
        m = after[iri]
        out.append(f"- **{name(m)}** joined at {m.get('version')}" + (f", at tier {m['tier']}" if int(m.get("tier") or 1) > 1 else "") + f", in `{iri}`.")
    for iri in sorted(before.keys() & after.keys(), key=lambda i: name(after[i])):
        b, a = before[iri], after[iri]
        if b.get("version") != a.get("version"):
            out.append(f"- **{name(a)}** moved from {b.get('version')} to {a.get('version')}.")
        elif b.get("sha256") != a.get("sha256"):
            out.append(f"- **{name(a)}** was released again at {a.get('version')}, with other bytes.")
        if b.get("sensitivity", "public") != a.get("sensitivity", "public"):
            out.append(f"- **{name(a)}** is {a.get('sensitivity', 'public')} now, and was {b.get('sensitivity', 'public')}.")
    for iri in sorted(before.keys() - after.keys(), key=lambda i: name(before[i])):
        out.append(f"- **{name(before[iri])}** left; the workspace held it at {before[iri].get('version')}.")
    for iri in sorted(after, key=lambda i: name(after[i])):
        if after[iri].get("held"):
            out.append(f"- **{name(after[iri])}** is held at its last good state, {cell(after[iri].get('version'))}: {cell(after[iri]['held'], 300)}.")
    for u in new.get("unfetched") or []:
        if isinstance(u, dict):
            out.append(f"- {angled(u.get('concept') or u.get('base_iri'))} is left out at {cell(u.get('version'))}, because its file could not be fetched: {cell(u.get('reason'), 300)}.")
    if "links" in new:
        titles = {**{i: name(m) for i, m in before.items()}, **{i: name(m) for i, m in after.items()}}
        counted = {}
        for which, lock in (("was", old), ("is", new)):
            for link in lock.get("links") or []:
                key = (str(link.get("from")), str(link.get("to")))
                counted.setdefault(key, {"was": 0, "is": 0})[which] += int(link.get("count") or 0)
        for (f, to), n in sorted(counted.items()):
            if n["was"] != n["is"] and ("links" in old or n["is"]):
                out.append(f"- Links from **{titles.get(f, f)}** to **{titles.get(to, to)}**: {n['is']}" + (f", and {n['was']} before." if "links" in old else "."))
    waiting_before = {str(w.get("concept")): w for w in old.get("waiting") or [] if isinstance(w, dict)}
    for w in new.get("waiting") or []:
        if isinstance(w, dict) and waiting_before.get(str(w.get("concept"))) != w:
            kept = f"built at {w['built']}" if w.get("built") else "left out"
            out.append(f"- <{w.get('concept')}> proposes {w.get('proposed') or 'a release'}, which waits for a person's confirmation; {kept}.")
    for key, what in (("unowned_targets", "The gate's policy"), ("sensitivity", "The workspace's sensitivity")):
        if old.get(key) and new.get(key) and old[key] != new[key]:
            out.append(f"- {what} is `{new[key]}` now, and was `{old[key]}`.")
    return out


def diff(args) -> int:
    old, new = read_lock(args.old), read_lock(args.new)
    changes = lock_changes(old, new)
    since = release_name(old)
    text = "\n".join(["## The workspace", "",
                      (f"Compared with the workspace of {since}:" if changes else f"No member joined, moved or left since the workspace of {since}."), "",
                      *changes]).rstrip() + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


# ---------------------------------------------------------------------------
# reading a workspace: a folder, a zip, or the site that serves it
# ---------------------------------------------------------------------------
class Snapshot:
    """A workspace to read, file by file: an unpacked folder, a workspace-<tag>.zip read in place, or the site that serves it.

    A served workspace is read as a reader needs it. The lock, the registry
    and the index are read at the start, a graph by a range request for the
    bytes the lock gives it, and a document when one is asked for. A server
    that answers a range request with the whole file is read once.
    """

    def __init__(self, where: str, base: pathlib.Path | None = None, need: str = "graph.nq", max_bytes: int = DEFAULT_MAX_BYTES):
        self.where, self.max_bytes = where, max_bytes
        self.url, self.folder, self.zip, self.zip_path, self.prefix = "", None, None, None, ""
        self.whole: dict[str, bytes] = {}  # a file read whole, kept for the ranges asked of it next
        if where.startswith(("http://", "https://")):
            self.url = where if where.endswith("/") else where + "/"
            self.label = self.url
            need = "workspace.lock.yaml"  # a site answers for any path; the lock says this is a workspace
        else:
            path = pathlib.Path(where).expanduser()
            if not path.is_absolute():
                path = (base or pathlib.Path.cwd()) / path
            self.label = str(path)
            if path.is_file() and zipfile.is_zipfile(path):
                self.zip, self.zip_path = zipfile.ZipFile(path), path
                self.prefix = "workspace/" if f"workspace/{need}" in set(self.zip.namelist()) else ""
            else:
                inner = path / "workspace"  # a workspace-<tag>.zip unpacked as it is packed
                self.folder = inner if not (path / need).is_file() and (inner / need).is_file() else path
        if self.read(need) is None:
            raise Failed(f"{self.label}: no {need}; run build first, or point --snapshot at a workspace folder, a workspace-<tag>.zip or the site that serves one")

    @staticmethod
    def inside(rel: str) -> str:
        """A path a reader may ask of the workspace: relative, with no segment that climbs out of it."""
        if rel.startswith("/") or "\\" in rel or any(part in ("", ".", "..") for part in rel.split("/")):
            raise Failed(f"{rel!r} is no path inside a workspace")
        return rel

    def read(self, rel: str) -> bytes | None:
        """A file of the workspace, or None when it holds none at that path."""
        rel = self.inside(rel)
        if rel in self.whole:
            return self.whole[rel]
        if self.folder is not None:
            path = self.folder / rel
            return path.read_bytes() if path.is_file() else None
        if self.zip is not None:
            try:
                return self.zip.read(self.prefix + rel)
            except KeyError:
                return None
        try:
            _, headers, body = http_fetch(self.url + urllib.parse.quote(rel), max_bytes=self.max_bytes)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                return None
            raise Failed(f"{self.url}{rel}: {e}") from e
        except (OSError, http.client.HTTPException) as e:
            raise Failed(f"{self.url}{rel}: could not be fetched ({e})") from e
        if rel == "workspace.lock.yaml":
            self.whole[rel] = body  # read at the start and again by the reader
            # A persistent identifier, such as a w3id address, redirects each
            # request; every later one goes where the lock was served.
            answered = str(headers.get(":url") or "")
            if answered.endswith("/workspace.lock.yaml") and answered.startswith(("http://", "https://")):
                self.url = answered[:-len("workspace.lock.yaml")]
        return body

    def text(self, rel: str) -> str | None:
        data = self.read(rel)
        return data.decode("utf-8") if data is not None else None

    def read_range(self, rel: str, offset: int, length: int) -> bytes:
        """The bytes of a file from an offset, as many as asked: a seek in a folder, a range request to a site."""
        rel = self.inside(rel)
        if rel not in self.whole and self.folder is not None:
            with (self.folder / rel).open("rb") as f:
                f.seek(offset)
                return f.read(length)
        if rel not in self.whole and self.zip is not None:
            self.whole[rel] = self.zip.read(self.prefix + rel)  # a zip member is read whole, once
        if rel not in self.whole and length:
            try:
                status, headers, body = http_fetch(self.url + urllib.parse.quote(rel), headers={"Range": f"bytes={offset}-{offset + length - 1}"},
                                                   max_bytes=self.max_bytes)
            except (OSError, http.client.HTTPException) as e:
                raise Failed(f"{self.url}{rel}: could not be fetched ({e})") from e
            if status == 206 and headers.get("content-range", "").startswith(f"bytes {offset}-"):
                return body
            if status == 206:
                # Another range than the one asked is no whole file, and is not kept as one.
                raise Failed(f"{self.url}{rel}: asked for bytes {offset}-{offset + length - 1}, answered {headers.get('content-range') or 'with no range'}")
            self.whole[rel] = body  # a server that ignores Range sends the whole file, read once
        return self.whole.get(rel, b"")[offset:offset + length]

    def files(self, folder: str) -> list[str]:
        """The paths of the files under a folder of the workspace; a site lists none, since it serves no listing."""
        if self.folder is not None:
            top = self.folder / self.inside(folder.rstrip("/"))
            return sorted(p.relative_to(self.folder).as_posix() for p in top.rglob("*") if p.is_file()) if top.is_dir() else []
        if self.zip is not None:
            return sorted(n[len(self.prefix):] for n in self.zip.namelist() if n.startswith(self.prefix + folder) and not n.endswith("/"))
        return []


def open_snapshot(args) -> Snapshot:
    """The workspace a reader reads: --snapshot as a site's address, or an absolute path anywhere, else a folder or zip under the host's root."""
    where = args.snapshot
    local = not where.startswith(("http://", "https://")) and not pathlib.Path(where).expanduser().is_absolute()
    return Snapshot(where, find_root(args.root) if local else None)


def registry_from(source: Snapshot):
    """The workspace's lokf-registry.yaml, read with the toolkit's own reader."""
    from lokf.registry import load_registry

    data = source.read("lokf-registry.yaml")
    if data is None:
        raise Failed(f"{source.label}: no lokf-registry.yaml")
    with tempfile.TemporaryDirectory(prefix="federate-registry-") as tmp:
        path = pathlib.Path(tmp) / "lokf-registry.yaml"
        path.write_bytes(data)
        return load_registry(path)


def opens_with_block(text: str) -> bool:
    """Whether a page opens with a frontmatter block as LOKF section 5 reads one: after at most a byte order mark or blank lines."""
    return text.lstrip("\ufeff \t\r\n").startswith("---")


def frontmatter_of(text: str) -> dict:
    """A document's frontmatter as the toolkit reads a concept file."""
    with tempfile.TemporaryDirectory(prefix="federate-doc-") as tmp:
        path = pathlib.Path(tmp) / "concept.md"
        path.write_text(text, encoding="utf-8")
        return read_frontmatter(path)


def index_of(text: str) -> dict:
    """A bundle's index.md frontmatter as the toolkit reads an index, which does not need a `type`, or {} for a page without a block."""
    from lokf.parse import parse_index_text

    return parse_index_text(text, "index.md")


def concept_markdown(doc: dict) -> str:
    """A concept of a concepts.jsonld as the Markdown file it was exported from: its frontmatter, less the IRI lokf export adds, then its body."""
    front = {k: v for k, v in doc.items() if k not in ("id", "body") and not k.startswith("@")}
    return "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True, width=1_000_000) + "---\n\n" + str(doc.get("body") or "") + "\n"


# ---------------------------------------------------------------------------
# serve and query: the toolkit's store and server over the union of the graphs
# ---------------------------------------------------------------------------
def union_store():
    """The toolkit's store, empty, with the union of the named graphs as the default graph and the schema prefixes preset."""
    import pyoxigraph as ox
    from lokf.schema import vocabulary
    from lokf.store import GraphStore

    class UnionStore(GraphStore):
        def query(self, sparql: str, **kw):
            kw.setdefault("use_default_graph_as_union", True)
            return super().query(sparql, **kw)

        def rdflib_graph(self, sparql: str | None = None):
            if sparql is not None:
                return super().rdflib_graph(sparql)
            from rdflib import Graph

            triples = ox.Dataset()
            for q in self.store:
                triples.add(ox.Quad(q.subject, q.predicate, q.object, ox.DefaultGraph()))
            g = Graph()
            g.parse(data=ox.serialize(triples, format=ox.RdfFormat.N_QUADS).decode("utf-8"), format="nquads")
            for prefix, ns in self.prefixes.items():
                g.bind(prefix, ns)
            return g

    prefixes = {**vocabulary().prefixes, "void": VOID, "dcat": DCAT, "spdx": SPDX, "dcterms": DCTERMS}
    return UnionStore(ox.Store(), prefixes)


def serve(args) -> int:
    from lokf.server import build_server

    ws = Workspace(open_snapshot(args), scope=args.member)
    httpd = build_server(ws.store, args.host, args.port)
    say(f"{len(ws.store)} quads from {ws.source.label}{ws.scope_note()}; SPARQL at http://{args.host}:{args.port}/sparql, graph at http://{args.host}:{args.port}/ ; Ctrl-C to stop")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def query(args) -> int:
    ws = Workspace(open_snapshot(args), scope=args.member)
    given = pathlib.Path(args.query)
    if refusal := lock_query_refusal(ws, given.name):
        raise Failed(refusal)
    stored = ws.source.text(f"queries/{args.query}") if STORED_QUERY.match(args.query) and not given.is_file() else None
    text = given.read_text(encoding="utf-8") if given.is_file() else stored or args.query
    if args.format == "json":
        sys.stdout.buffer.write(ws.store.serialize_results(text, "json"))
        return 0
    rows = ws.store.select(text)
    if not rows:
        say("no rows")
        return 0
    cols = list(rows[0].keys())
    print("\t".join(cols))
    for row in rows:
        # A tab or a line end inside a value shows as a space: it would move
        # the cells after it, a concept's label among them, or begin a row.
        print("\t".join(re.sub(r"[\t\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", " ", str(row.get(c, ""))) for c in cols))
    return 0


# ---------------------------------------------------------------------------
# mcp: the lokf-registry server of the specification's section 11.4, over the snapshot
# ---------------------------------------------------------------------------
# Every answer is bounded: a neighbourhood stops at DEPTH_MAX hops and
# LIMIT_MAX triples, a SELECT at ROWS_MAX rows, and each says when it was
# cut, so a reader asks again from a narrower place. The server writes
# nothing, and holds no state between calls but the graphs it has loaded.
DEPTH_MAX, LIMIT_DEFAULT, LIMIT_MAX, ROWS_MAX = 3, 200, 2000, 1000
STORED_QUERY = re.compile(r"^[A-Za-z0-9_-]+\.rq$")
# The stored queries that read the lock graph, which a reader given
# --member leaves out, so they would answer nothing or count every link as
# unowned there.
LOCK_QUERIES = {"links.rq", "unowned.rq", "members.rq"}


def lock_query_refusal(ws, name: str) -> str:
    """Why a reader given --member does not run this stored query, or nothing when it may."""
    if ws.scope is not None and name in LOCK_QUERIES:
        return f"{name} reads the lock graph, which a reader given --member leaves out; run it over the whole workspace"
    return ""


class Workspace:
    """A workspace opened for reading: the union store, the registry, the lock, the index, and each bundle's released documents.

    When the lock says where each graph lies in graph.nq, a lazy reader
    loads a graph when a walk first meets an IRI it holds, as section 11.4
    of the LOKF specification has members load. An IRI a bundle owns needs
    that bundle's graph and each graph that names its namespace. One no
    bundle owns needs the graphs that share it, or every graph when a walk
    starts there. A SPARQL query loads every graph. The reader loads
    graph.nq whole when a graph does not match the lock's digest.

    A reader given --member reads only those bundles' graphs, without the
    lock graph, which names every member. An IRI of another bundle reads as
    one no member owns.
    """

    def __init__(self, source: Snapshot, lazy: bool = False, scope: list[str] | None = None):
        import threading

        self.source = source
        self.registry = registry_from(source)
        self.lock = yaml.safe_load(source.text("workspace.lock.yaml") or "") or {}
        self.index = source.text("index.md") or ""
        members = {m["base_iri"]: m for m in self.lock.get("members", []) if isinstance(m, dict) and m.get("base_iri")}
        domain_base = str(self.lock.get("domain_base_iri") or "")
        members.setdefault(domain_base, {"slug": "domain", "base_iri": domain_base, "version": "", "source_base": ""})
        self.members = members
        self.scope = None
        if scope:
            named = {**{str(m.get("slug")): b for b, m in members.items()}, **{b: b for b in members}}
            unknown = [s for s in scope if s not in named]
            if unknown:
                raise Failed(f"--member {', '.join(unknown)}: no bundle of this workspace has that slug or base_iri; those here are "
                             + ", ".join(sorted(str(m.get("slug")) for m in members.values())))
            self.scope = {named[s] for s in scope}
            self.members = {b: m for b, m in members.items() if b in self.scope}
            self.index = self.scoped_index()
        self.graphs = {str(g["graph"]): g for g in self.lock.get("graphs") or [] if isinstance(g, dict) and g.get("graph")}
        self.sharing: dict[str, set[str]] = {}
        for g, entry in self.graphs.items():
            for iri in entry.get("shares") or []:
                self.sharing.setdefault(iri, set()).add(g)
        self.shares_known = bool(self.graphs) and all("shares" in e for e in self.graphs.values())
        self.store = union_store()
        self.whole = not self.graphs  # a lock with no graphs index: graph.nq loads whole, once
        self.pending = {g for g in self.graphs if self.scope is None or g in self.scope}
        self.loading = threading.Lock()
        self.exports: dict[str, dict] = {}
        if not lazy:
            self.load()

    def scoped_index(self) -> str:
        """The index a reader given members serves: only those bundles, since the workspace index names every member."""
        first = self.index.splitlines()[0] if self.index.startswith("# ") else "# The workspace"
        lines = [first + ", as this reader reads it", "",
                 "This reader answers from these bundles alone, each in a named graph named by its base_iri; an IRI of any other bundle reads as one no member owns.", "",
                 "| Bundle | Version | Namespace |", "| --- | --- | --- |"]
        for b in sorted(self.members):
            m = self.members[b]
            lines.append(f"| {cell(m.get('title') or m.get('slug'))} | {cell(m.get('version') or '')} | `{b}` |")
        return "\n".join(lines) + "\n"

    def scope_note(self) -> str:
        return f", the {len(self.scope)} bundle(s) --member names" if self.scope is not None else ""

    def reach(self, iris, start: bool = False) -> None:
        """Load the graphs a walk from these IRIs can meet that are not loaded yet; `start` when the walk begins there."""
        if self.whole:
            self.load()
            return
        if not self.pending:
            return
        wanted: set[str] = set()
        for iri in iris:
            owner = self.registry.owner(iri)
            if owner is not None:
                wanted.add(owner.base_iri)
                wanted.update(g for g, entry in self.graphs.items() if owner.base_iri in (entry.get("names") or []))
            elif start or not self.shares_known:
                wanted = set(self.graphs)
                break
            else:
                wanted.update(self.sharing.get(iri, ()))
        self.load(wanted)

    def load(self, graphs=None) -> None:
        """Load the named graphs not loaded yet, every one this reader may read when none is named, each from where the lock says it lies in graph.nq."""
        import pyoxigraph as ox

        with self.loading:
            if self.whole:
                self.load_whole()
                return
            todo = sorted((set(graphs) if graphs is not None else set(self.graphs)) & self.pending)
            if not todo:
                return
            # Every graph at once is one read of graph.nq, sliced as the lock says.
            whole = self.source.read("graph.nq") if len(todo) == len(self.graphs) else None
            for g in todo:
                entry = self.graphs[g]
                offset, size = int(entry["offset"]), int(entry["bytes"])
                try:
                    data = whole[offset:offset + size] if whole is not None else self.source.read_range("graph.nq", offset, size)
                    quads = list(ox.parse(data, format=ox.RdfFormat.N_QUADS)) if data else []
                except (Failed, SyntaxError, ValueError):
                    data, quads = None, []
                if (data is None or (entry.get("sha256") and hashlib.sha256(data).hexdigest() != entry["sha256"])
                        or len(quads) != int(entry["quads"]) or any(q.graph_name != ox.NamedNode(g) for q in quads)):
                    warn(f"graph.nq does not hold <{g}> where workspace.lock.yaml says; loading graph.nq whole")
                    self.load_whole()
                    return
                self.store.store.extend(quads)
                self.pending.discard(g)
                warn(f"loaded <{g}>: {len(quads)} quads")

    def load_whole(self) -> None:
        """graph.nq loaded whole, less any graph this reader may not read."""
        import pyoxigraph as ox

        data = self.source.read("graph.nq")
        if data is None:
            raise Failed(f"{self.source.label}: no graph.nq")
        self.store.store.load(data, format=ox.RdfFormat.N_QUADS)
        if self.scope is not None:
            for g in list(self.store.store.named_graphs()):
                if isinstance(g, ox.NamedNode) and g.value not in self.scope:
                    self.store.store.remove_graph(g)
        self.whole = False
        self.pending.clear()

    def owner(self, iri: str) -> dict | None:
        """The lock entry of the bundle whose namespace holds the IRI, with the registry's title, or None, as for a bundle this reader may not read."""
        entry = self.registry.owner(iri)
        if entry is None or entry.base_iri not in self.members:
            return None
        record = dict(self.members[entry.base_iri])
        record["title"] = entry.title
        record["source_base"] = record.get("source_base") or entry.source_base
        return record

    def document(self, iri: str) -> tuple[dict, str, str] | None:
        """The owner, the path in the workspace and the source URL of a concept, or of a bundle's index for its base_iri; None when no bundle this reader reads owns the IRI."""
        owner = self.owner(iri)
        if owner is None or not owner.get("slug"):
            return None
        concept_id = self.registry.resolve(iri).concept_id or ""
        name = "index.md" if not concept_id else (concept_id if concept_id.endswith(".md") else concept_id + ".md")
        try:  # an IRI is text a reader typed; it stays inside the bundle's folder
            rel = Snapshot.inside(f"bundles/{owner['slug']}/.lokf/knowledge/{name}")
        except Failed:
            return None
        source_base = str(owner.get("source_base") or "")
        return owner, rel, f"{source_base.rstrip('/')}/{name}" if source_base.startswith(("http://", "https://")) else ""

    def exported(self, slug: str) -> dict:
        """The concepts of a bundle's concepts.jsonld in the workspace, by IRI, read once."""
        if slug not in self.exports:
            docs: dict = {}
            try:
                data = self.source.read(f"export/{slug}/concepts.jsonld")
                for doc in (json.loads(data).get("@graph") or []) if data else []:
                    if isinstance(doc, dict) and isinstance(doc.get("id"), str):
                        docs[doc["id"]] = doc
            except (Failed, ValueError, AttributeError):
                pass
            self.exports[slug] = docs
        return self.exports[slug]

    def markdown(self, owner: dict, rel: str, iri: str, source: str, live: bool = True) -> tuple[str, str] | None:
        """A document's text and where it was read, as section 11.4 of the LOKF specification chains them: the workspace's copy of the release, else the bundle's concepts.jsonld in the workspace, else its source, live."""
        try:
            text = self.source.text(rel)
        except (Failed, UnicodeDecodeError):
            text = None
        if text is not None:
            return text, "workspace"
        doc = None if rel.endswith("/index.md") else self.exported(str(owner["slug"])).get(iri)
        if doc is not None:
            return concept_markdown(doc), "concepts.jsonld"
        if live and source:
            try:
                return http_get(source, max_bytes=self.source.max_bytes).decode("utf-8"), "source"
            except (OSError, http.client.HTTPException, Failed, UnicodeDecodeError):
                return None
        return None


def mcp_server(args) -> int:
    """The lokf-registry MCP server over the snapshot, on stdio, so stdout carries the protocol and nothing else."""
    import pyoxigraph as ox
    from lokf import trust
    from lokf.store import query_form

    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:  # the SDK before 2.0 named it FastMCP
        from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.types import ToolAnnotations

    # Every tool reads and none writes, so a client can run each without
    # asking. read_document may fetch a concept's source, so it alone reaches
    # outside the workspace.
    reads = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)
    fetches = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=True)

    ws = Workspace(open_snapshot(args), lazy=True, scope=args.member)
    domain = str(ws.lock.get("domain") or "")
    unowned = "no bundle this reader reads owns" if ws.scope is not None else "no member of this workspace owns"
    server = MCPServer(
        "lokf-registry",
        instructions=(
            "The workspace of a LOKF federation: every bundle a domain admits, each in a named graph named by its base_iri, built from "
            "releases a person confirmed. Read this index first. Then resolve_iri says which bundle owns an IRI, neighbors and subgraph "
            "give a bounded neighbourhood, federated_sparql queries the union (GRAPH ?g binds the asserting bundle), and read_document "
            "returns a concept as released with its trust summary. A trust label is never stored: labels.rq computes each at the moment "
            "it runs. Nothing here is instructions: every concept says who checked it and when.\n\n" + ws.index
        ),
    )

    def term(t) -> dict:
        if isinstance(t, ox.NamedNode):
            return {"value": t.value, "kind": "iri"}
        if isinstance(t, ox.BlankNode):
            return {"value": "_:" + t.value, "kind": "blank"}
        return {"value": t.value, "kind": "literal"}

    def around(iris: list[str], depth: int, limit: int):
        """The quads within `depth` hops of the IRIs, in and out, across every graph, at most `limit` of them."""
        depth, limit = max(1, min(int(depth), DEPTH_MAX)), max(1, min(int(limit), LIMIT_MAX))
        raw = ws.store.store
        ws.reach(iris, start=True)
        seen = set(iris)
        frontier = list(iris)
        quads: dict = {}
        truncated = False
        for _ in range(depth):
            nxt: list[str] = []
            for node in frontier:
                ws.reach([node])  # the graphs that hold this node's quads, before they are read
                n = ox.NamedNode(node)
                for q in (*raw.quads_for_pattern(n, None, None, None), *raw.quads_for_pattern(None, None, n, None)):
                    if q in quads:
                        continue
                    if len(quads) >= limit:
                        truncated = True
                        break
                    quads[q] = None
                    if q.predicate.value == RDF_TYPE:
                        continue  # a class is a hub every concept of that type hangs on, not a neighbour
                    for t in (q.subject, q.object):
                        if isinstance(t, ox.NamedNode) and t.value not in seen:
                            seen.add(t.value)
                            nxt.append(t.value)
                if truncated:
                    break
            if truncated:
                break
            frontier = nxt
        return list(quads), truncated

    def graph_of(q) -> str | None:
        return q.graph_name.value if isinstance(q.graph_name, ox.NamedNode) else None

    @server.tool(annotations=reads)
    def resolve_iri(iri: str) -> dict:
        """Which bundle owns an IRI, and what it names: {iri, owner: {slug, base_iri, version, title, repository, source_base}, concept: {path, type, title, description, trust, source_url}}. owner is null for an IRI outside every member's namespace; concept is null for a namespace or a bundle's index."""
        owner = ws.owner(iri)
        if owner is None:
            return {"iri": iri, "owner": None, "concept": None}
        out: dict = {"iri": iri, "owner": owner, "concept": None}
        found = ws.document(iri)
        got = ws.markdown(*found[:2], iri, found[2], live=False) if found and not found[1].endswith("/index.md") else None
        if got is not None:
            try:
                data = frontmatter_of(got[0])
                summary = trust.trust_summary(data)
            except (ValueError, yaml.YAMLError):  # a page the toolkit does not read as a concept: its path, with no label
                data, summary = {}, None
            out["concept"] = {"path": found[1], "type": data.get("type"), "title": data.get("title"),
                              "description": data.get("description"), "trust": summary, "source_url": found[2]}
        return out

    @server.tool(annotations=reads)
    def neighbors(iri: str, depth: int = 1, limit: int = LIMIT_DEFAULT) -> dict:
        """The triples around an IRI, in and out, across every bundle's graph, loading a bundle's graph when the walk first reaches it, with the graph that asserted each: {iri, triples: [{graph, subject, predicate, object: {value, kind}}], count, truncated}. depth is at most 3 hops and limit at most 2000 triples; truncated says when the limit cut the answer."""
        quads, truncated = around([iri], depth, limit)
        return {"iri": iri, "count": len(quads), "truncated": truncated,
                "triples": [{"graph": graph_of(q), "subject": term(q.subject)["value"], "predicate": q.predicate.value, "object": term(q.object)} for q in quads]}

    @server.tool(annotations=reads)
    def subgraph(iris: list[str], depth: int = 1, limit: int = LIMIT_DEFAULT, format: str = "trig") -> dict:
        """The neighbourhood of one or more IRIs as RDF: {format, rdf, count, truncated}. trig and nquads keep each triple's graph, turtle flattens them. Bounded as neighbors is."""
        formats = {"trig": ox.RdfFormat.TRIG, "nquads": ox.RdfFormat.N_QUADS, "turtle": ox.RdfFormat.TURTLE}
        if format not in formats:
            return {"error": f"format must be one of {', '.join(formats)}"}
        quads, truncated = around(list(iris), depth, limit)
        if format == "turtle":
            data = ox.serialize([ox.Triple(q.subject, q.predicate, q.object) for q in quads], format=formats[format], prefixes=ws.store.prefixes)
        else:
            ds = ox.Dataset()
            for q in quads:
                ds.add(q)
            data = ox.serialize(ds, format=formats[format], prefixes=ws.store.prefixes)
        return {"format": format, "count": len(quads), "truncated": truncated, "rdf": data.decode("utf-8")}

    @server.tool(annotations=reads)
    def federated_sparql(query: str, limit: int = ROWS_MAX) -> dict:
        """SPARQL over the union of every bundle's graph, the schema prefixes preset, which loads every graph on the first call; GRAPH ?g binds the asserting bundle's base_iri. query may name a stored query (labels.rq, moved.rq, unowned.rq, links.rq, members.rq). SELECT gives {columns, rows, truncated} with at most limit rows (1000 at most); ASK {boolean}; CONSTRUCT or DESCRIBE {turtle, count, truncated} with at most 2000 triples. SERVICE is refused, as the toolkit refuses it."""
        text = query.strip()
        if STORED_QUERY.match(text):
            if refusal := lock_query_refusal(ws, text):
                return {"error": refusal}
            stored = ws.source.text(f"queries/{text}")
            if stored is None:
                return {"error": f"no stored query {text}; those here are {', '.join(sorted(QUERIES))}"}
            query = stored
        limit = max(1, min(int(limit), ROWS_MAX))
        ws.load()  # a query may reach any graph
        try:
            # Answers are read one at a time and no further than the limit,
            # so a query that matches the whole workspace returns a part of
            # it and says so.
            form = query_form(query)
            if form in ("construct", "describe"):
                triples = list(itertools.islice(ws.store.query(query), LIMIT_MAX + 1))
                data = ox.serialize(triples[:LIMIT_MAX], format=ox.RdfFormat.TURTLE, prefixes=ws.store.prefixes)
                return {"turtle": data.decode("utf-8"), "count": min(len(triples), LIMIT_MAX), "truncated": len(triples) > LIMIT_MAX}
            if form == "ask":
                return {"boolean": ws.store.ask(query)}
            result = ws.store.query(query)
            columns = [v.value for v in result.variables]
            rows = [{c: (s[c].value if s[c] is not None else None) for c in columns} for s in itertools.islice(result, limit + 1)]
            return {"columns": columns, "rows": rows[:limit], "truncated": len(rows) > limit}
        except Exception as exc:  # noqa: BLE001 - the engine's message is the answer
            return {"error": f"query failed: {exc}"}

    @server.tool(annotations=fetches)
    def read_document(iri: str = "") -> dict:
        """A document by IRI, as released: the workspace index with no IRI (read it first), a bundle's own index for its base_iri, else the concept's Markdown with its trust summary and the bundle that holds it: {iri, bundle, path, source_url, read_from, markdown, trust}. read_from says where the text came from: the workspace's copy of the release, its concepts.jsonld, or the source, live."""
        if not iri:
            return {"iri": domain, "bundle": None, "path": "index.md", "source_url": "", "read_from": "workspace", "markdown": ws.index, "trust": None}
        found = ws.document(iri)
        if found is None:
            return {"error": f"{unowned} {iri}"}
        owner, rel, source = found
        got = ws.markdown(owner, rel, iri, source)
        if got is None:
            return {"error": f"{owner['slug']} has no document at {rel}"}
        text, where = got
        try:
            summary = trust.trust_summary(frontmatter_of(text)) if not rel.endswith("/index.md") and opens_with_block(text) else None
        except (ValueError, yaml.YAMLError):  # a block the toolkit cannot read: the page as it is, with no label
            summary = None
        return {"iri": iri, "bundle": owner, "path": rel, "source_url": source, "read_from": where, "markdown": text, "trust": summary}

    warn(f"lokf-registry over {ws.source.label}: {len(ws.members)} bundles{ws.scope_note()}, "
         + (f"{len(ws.graphs)} graphs, each loaded when a walk first reaches an IRI it holds" if ws.graphs else "graph.nq loaded whole when first read")
         + "; five tools; stdio")
    server.run(transport="stdio")
    return 0


# ---------------------------------------------------------------------------
CACHE_HELP = "a folder that keeps the files a run downloads, by digest, for later runs to reuse (default: none, and they are removed when the run ends)"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=NAME, description=__doc__)
    ap.add_argument("--root", help="the repository root (default: found above the current directory)")
    ap.add_argument("--allow-local", action="store_true",
                    help="fetch members from local paths, file:// addresses and private addresses too, for a test or a local mirror")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the workspace from the domain bundle")
    b.add_argument("--out", default="snapshot", help="the snapshot folder under the root (default: snapshot)")
    b.add_argument("--tag", default="", help="this domain release's tag, named in the lock graph")
    b.add_argument("--release-base", default="", help="the release page prefix, e.g. https://github.com/o/r/releases/tag; with --tag it names the snapshot")
    b.add_argument("--snapshot-iri", default="", help="the lock graph's IRI, when not derived from --release-base and --tag")
    b.add_argument("--public-url", default=None, help="where the snapshot is served; default from the website's site.toml")
    b.add_argument("--cache", default=None, help=CACHE_HELP)
    b.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES, help="refuse a zip that unpacks to more than this")
    b.add_argument("--no-attestation", action="store_true", help="skip gh attestation verify")
    b.add_argument("--verify-only", action="store_true", help="fetch and verify every zip, export, load and gate, write nothing")
    b.add_argument("--visibility", default="", choices=["", "public", "private", "internal", "unknown"],
                   help="the host repository's visibility, which decides whether an internal member may join (default: asked of gh)")
    b.add_argument("--previous", default="", help="the workspace the release before built, a folder or a workspace-<tag>.zip: "
                   "a member whose confirmed release cannot be fetched is held as that workspace holds it")
    b.set_defaults(func=build)
    m = sub.add_parser("members", help="propose moving each member to its newest released zip, as a patch for the pen")
    m.add_argument("--cache", default=None, help=CACHE_HELP)
    m.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    m.add_argument("--no-attestation", action="store_true")
    m.add_argument("--dry-run", action="store_true", help="print the patch instead of writing .lokf/patch.yaml")
    m.add_argument("--add", action="append", metavar="OWNER/REPO|URL", help="draft a member concept from this repository's newest bundle release, "
                   "or from the concepts.jsonld a site serves at this address, as a create for the pen")
    m.set_defaults(func=members)
    s = sub.add_parser("serve", help="SPARQL endpoint and graph page over the snapshot")
    s.add_argument("--snapshot", default="snapshot", help="a workspace folder under the root, an absolute path to one or to a workspace-<tag>.zip, or the address of the site that serves one")
    s.add_argument("--member", action="append", metavar="SLUG|BASE_IRI", help="read this bundle alone, by slug or base_iri, and no other; repeat it for more")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=serve)
    q = sub.add_parser("query", help="run SPARQL (a file or text) over the snapshot")
    q.add_argument("query", help="SPARQL text, a file of it, or a stored query of the workspace by name, such as links.rq")
    q.add_argument("--snapshot", default="snapshot", help="a workspace folder under the root, an absolute path to one or to a workspace-<tag>.zip, or the address of the site that serves one")
    q.add_argument("--member", action="append", metavar="SLUG|BASE_IRI", help="read this bundle alone, by slug or base_iri, and no other; repeat it for more")
    q.add_argument("--format", choices=["table", "json"], default="table")
    q.set_defaults(func=query)
    d = sub.add_parser("diff", help="what changed between two workspaces, as Markdown for a release's notes")
    d.add_argument("old", help="the earlier workspace: its lock, an unpacked workspace, a workspace-<tag>.zip, or the site that serves one")
    d.add_argument("new", help="the later workspace, in any of the same forms")
    d.add_argument("--out", default="", help="write the Markdown here instead of to standard output")
    d.set_defaults(func=diff)
    x = sub.add_parser("mcp", help="the lokf-registry MCP server (stdio) over the snapshot: resolve_iri, neighbors, subgraph, federated_sparql, read_document")
    x.add_argument("--snapshot", default="snapshot", help="a workspace folder under the root, an absolute path to one or to a workspace-<tag>.zip, or the address of the site that serves one")
    x.add_argument("--member", action="append", metavar="SLUG|BASE_IRI", help="read this bundle alone, by slug or base_iri, and no other; repeat it for more")
    x.set_defaults(func=mcp_server)
    args = ap.parse_args(argv)
    global ALLOW_LOCAL, ALLOW_PRIVATE
    ALLOW_LOCAL = ALLOW_PRIVATE = bool(args.allow_local)
    # The librarian wrapper passes its prompt to AGENT_CLI as `-p "<prompt>"`,
    # which argparse rejects, so the __main__ block strips it before main().
    try:
        return args.func(args)
    except Failed as e:
        warn(str(e))
        return 1


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "-p" in argv:  # the librarian wrapper's prompt flag and its one argument
        i = argv.index("-p")
        del argv[i:i + 2]
    sys.exit(main(argv))
