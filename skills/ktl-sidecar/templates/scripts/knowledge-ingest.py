#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml==6.0.5", "pypdf==7.4.2"]
# ///
# The ingest reads .lokf/ingest.yaml, fetches each source it names, converts
# it to Markdown and writes it under .lokf/mirror/<entry id>/, one file per
# page or document, with a header: origin, title, version, digest, retrieval
# time, converter. The lock, .lokf/ingest.lock.yaml, records for each item
# its origin, version, digests and retrieval time, and a status: ok, gone,
# unlisted, failed, refused or skipped. A mirror file is repository content
# the librarian reads as any tracked file, and not knowledge yet.
#
# Only an answer of 200 carries a page. A 304 leaves the record as it was, and
# a 404 or 410 from the item's own address is recorded as gone. Any other
# status, and an answer that a header marks as a bot challenge, is recorded as
# failed. In each of these cases the copy the mirror holds stays as it was. An `http` page fetched with under half
# the text of its last copy is written, and the summary names it, since a
# block page under 200 reads as any other page.
#
# A confidential entry's copies go to .lokf/.cache/mirror/ and their records
# to .lokf/.cache/ingest.lock.yaml, both out of git. The committed lock holds
# only the entry's status and reason, unless the entry sets lock_details:
# true. Records move between the locks on the entry's next run.
#
# Kinds:
#   - `confluence`: a label, space, page, tree or CQL selection, whose
#     version number is the change signal.
#   - `http`: addresses serving HTML, Markdown, text or PDF; ETag and
#     Last-Modified when the server gives them, else the digest.
#   - `git`: a path at a ref, over https, or over http or from a local path
#     where the manifest allows private addresses. The commit is the version,
#     and a file that is not Markdown is fenced.
#   - `command`: a tracked command's output, recorded with the command's
#     digest. Where git ignores both the manifest and the command, it runs,
#     and its record says it ran unchecked.
#
# Listing comes before fetching, so an unchanged source costs a listing and
# no body, and the mirror and the lock change only when content changes. An
# entry that leaves the manifest takes its folder with it. A file the lock
# names that is missing, edited by hand or recorded without its digest is
# fetched again and reported as restored. At its time limit the run starts
# no more work, writes what it has, and leaves the rest for the next run.
#
# Refused and recorded:
#   - a token in the manifest (auth names environment variables starting
#     KNOWLEDGE_INGEST_);
#   - an internal entry in a public repository or one whose visibility is
#     unknown, and a confidential entry where git would commit its copies or
#     their records;
#   - more than max_items;
#   - a body over max_item_bytes or a mirror over max_total_bytes;
#   - a private address unless the manifest allows it;
#   - a git host name outside ASCII, where the manifest refuses private
#     addresses, and a git address that git's configuration rewrites;
#   - a path outside the mirror root;
#   - an unexpected content type;
#   - a PDF with no text layer, and an `http` page with no text.
#
# Characters no reader sees are removed, apart from the two joiners some
# scripts spell with. One entry's failure, expected or not, never stops the
# others.
#
# Usage, through knowledge-ingest.sh beside it:
#   knowledge-ingest.py [--root DIR] [--visibility public|private|internal|unknown]
#                       [--only ID]... [--dry-run] [--prune] [--strict]
#                       [--summary FILE] [--status] [--patch [FILE]]
#                       [--time-limit MINUTES]
#   --dry-run   compare and fetch, write nothing
#   --only      one entry; the others keep their lock state
#   --prune     delete a gone or unlisted file no concept cites, once an
#               earlier run recorded it so; the lock's `since` says when
#   --strict    exit 1 when any entry failed or was refused
#   --summary   the run's summary, in Markdown, to FILE
#   --status    one line for the preflight
#   --patch     Reference concepts for entries with `reference: true`, as
#               operations for knowledge-apply.sh, to .lokf/patch.yaml or FILE
#   --time-limit  the time limit in minutes (25), so a run ends inside the
#               workflow job's 30 with its work written
# Exit 0 completed (the lock says how each entry fared); 1 stopped by the
# manifest or an argument before any write; 2 a tool is missing.
#
# The dependency block pins pypdf, which reads PDFs from outside the
# repository. Where uv applies an `exclude-newer` date and the index serves
# no upload times, the shell half lifts the date only for a pinned package.
# When a release fixes a flaw in pypdf, move the pin.
"""The ingest: knowledge outside the repository, mirrored into it."""

from __future__ import annotations

import argparse
import base64
import codecs
import contextlib
import fnmatch
import functools
import hashlib
import html
import http.client
import io
import ipaddress
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

try:
    import yaml
except ImportError:  # pragma: no cover - the shell half checks first
    print("knowledge-ingest: needs pyyaml; run through uv, or install it for python3", file=sys.stderr)
    sys.exit(2)

USER_AGENT = "knowledge-ingest/1 (+https://w3id.org/ktl/docs/ingest/)"
MANIFEST_VERSION = "1"
LOCK_VERSION = "1"
KINDS = ("confluence", "http", "git", "command")
ENV_NAME = re.compile(r"^KNOWLEDGE_INGEST_[A-Z0-9_]+$")
ENTRY_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SENSITIVITIES = ("public", "internal", "confidential")
MIRROR = ".lokf/mirror"
CACHE = ".lokf/.cache/mirror"  # a confidential entry's copies, which git ignores
CACHE_LOCK = ".lokf/.cache/ingest.lock.yaml"  # their records, beside them
TOP_KEYS = {"ingest_version", "max_total_bytes", "allow_private_addresses", "services", "defaults", "entries"}
SERVICE_KEYS = {"kind", "site", "api", "auth"}
AUTH_KEYS = {"scheme", "env", "user_env", "header"}
DEFAULT_KEYS = {"sensitivity", "max_items", "max_item_bytes", "authors", "lock_details"}
ENTRY_KEYS = {
    "id", "kind", "service", "site", "api", "auth", "select", "urls", "url", "ref", "path", "include", "exclude",
    "command", "args", "timeout", "convert", "owner", "why", "license", "sensitivity", "max_items",
    "max_item_bytes", "authors", "lock_details", "disabled", "reference",
}
SELECT_KEYS = {"label", "space", "page", "tree", "cql"}
CONVERTS = ("html-markdown", "pdf-text", "text")
DEFAULTS = {"sensitivity": "internal", "max_items": 200, "max_item_bytes": 1_000_000, "authors": True, "lock_details": False}
DEFAULT_TOTAL_BYTES = 50_000_000
TIMEOUT = 30
TIME_LIMIT = 25  # minutes; the workflow's job stops at 30, and the work after the run takes about one
GIT_BATCH = 50  # the files a git entry downloads at a time, so a run stopped at its limit keeps those it read
BODY_TIMEOUTS = 10  # the time a whole body may take, in timeouts: the timeout bounds each wait for a byte, and a body sent a byte at a time meets it
ATTEMPTS = 3
# The response headers by which a service marks an answer as a bot challenge
# and not the page asked for, each with the values it documents. AWS WAF
# sends x-amzn-waf-action, with `challenge` under status 202 and `captcha`
# under 405 (docs.aws.amazon.com/waf/latest/developerguide/waf-captcha-and-challenge-actions.html).
# Cloudflare sends cf-mitigated: challenge on every challenge page
# (developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/detect-response/).
CHALLENGES = {"x-amzn-waf-action": ("challenge", "captcha"), "cf-mitigated": ("challenge",)}
TEXT_TYPES = {"text/markdown": "text", "text/x-markdown": "text", "text/plain": "text", "text/html": "html-markdown",
              "application/xhtml+xml": "html-markdown", "application/pdf": "pdf-text"}
KEPT = "\u200c\u200d"  # the zero-width non-joiner and joiner, which Persian, Arabic and Indic scripts and emoji sequences spell with
# The default ignorable characters beyond the format and control ones, which
# a renderer draws as nothing: variation selectors, which can spell hidden
# text after a visible character, the Hangul fillers, the combining grapheme
# joiner and others. knowledge-apply.py holds the same list.
IGNORABLE = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2065\u3164\ufe00-\ufe0f\uffa0\ufff0-\ufff8\U000e0000-\U000e0fff]")
PLAIN_PATH = re.compile(r"[A-Za-z0-9._/@+-]+")  # the characters the workflow's publish job lets a path hold
PASSED_THROUGH = ("http_proxy", "https_proxy", "all_proxy", "no_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
                  "SSL_CERT_FILE", "SSL_CERT_DIR", "GIT_SSL_CAINFO", "GIT_SSL_CAPATH", "CURL_CA_BUNDLE")  # a proxy and a company's certificate reach git and a command


class Stop(Exception):
    """The manifest or an argument stopped the run before any write."""


class Refused(Exception):
    """One item or entry is refused, with the reason the lock records."""


class FetchFailed(Exception):
    """A request did not complete, with the reason the lock records."""


class Gone(Exception):
    """The source answered 404 or 410."""


class OutOfTime(Exception):
    """The run passed its time limit. The item in hand, and every one after it, keeps its record for the next run."""


def say(msg: str) -> None:
    print(msg, flush=True)


def now_utc(given: str | None) -> str:
    if given:
        return given
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc(text: str) -> str:
    """A timestamp in the one UTC shape the sidecar's scripts compare, or the text as given when it is not one."""
    if not text:
        return ""
    t = text.strip()
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime

            d = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return text.strip()
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    try:
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OverflowError:  # an offset that carries the time past year 1 or 9999
        return text.strip()


def shown(text: str) -> str:
    """The text without the characters no reader sees, line breaks, tabs and the two joiners kept.

    A lone surrogate, which a charset such as unicode_escape can decode to
    and no UTF-8 file can hold, becomes the replacement character.
    """
    out = []
    for ch in text:
        if ch in "\n\t" or ch in KEPT:
            out.append(ch)
        elif ch == "\r":
            continue
        elif unicodedata.category(ch) in ("Cc", "Cf") or IGNORABLE.match(ch):
            continue
        elif unicodedata.category(ch) == "Cs":
            out.append("\ufffd")
        elif ch in "\u2028\u2029":
            out.append("\n")
        elif ch == "\xa0":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def one_line(text: str) -> str:
    """A title or a name as the mirror header and the lock record it: one line, with no character a reader cannot see."""
    return " ".join(shown(text).split())


def bare_address(url: str) -> str:
    """An address as the lock and the header record where a redirect led: no user name, query or fragment, where a server may put a short-lived token."""
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.rpartition("@")[2], parts.path, "", ""))


def discreet(reason: str) -> str:
    """A reason as the summary and the committed lock give it for a confidential entry: each address cut to its site, and no line a command printed."""
    reason = re.sub(r"\b([a-z][a-z0-9+.-]*://[^/\s?#'\")]*)[^\s'\")]*", r"\1", reason)
    return re.sub(r"^(the command exited -?\d+):.*$", r"\1", reason, flags=re.S)


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 text with line feeds on every platform."""
    path.write_text(text, encoding="utf-8", newline="\n")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "item"


def md_name(item: str) -> str:
    """The mirror's name for an item: its own when it ends .md, else with .md added."""
    return item if item.endswith(".md") else item + ".md"


def publishable(name: str) -> str:
    """A mirror path the workflow publishes: the name as it is when it is plain, else with each part that is not plain spelled again.

    Accents are dropped, any other character outside the plain set becomes
    a hyphen, and a digest of the part is added, so two names that spell
    alike, such as "a b.md" and "a-b.md", never meet.
    """
    if PLAIN_PATH.fullmatch(name):
        return name
    parts = []
    for part in name.split("/"):
        if PLAIN_PATH.fullmatch(part):
            parts.append(part)
            continue
        stem, ext = (part[:-3], ".md") if part.endswith(".md") else (part, "")
        plain = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
        plain = re.sub(r"[^A-Za-z0-9._@+-]+", "-", plain).strip("-")[:60].rstrip("-") or "item"
        parts.append(f"{plain}-{sha256_hex(part.encode('utf-8', 'surrogatepass'))[:8]}{ext}")
    return "/".join(parts)


# ---- the manifest -----------------------------------------------------------


@dataclass
class Auth:
    scheme: str = ""
    env: str = ""
    user_env: str = ""
    header: str = ""

    def names(self) -> list[str]:
        return [n for n in (self.env, self.user_env) if n]

    def value(self, environ: dict) -> tuple[str, str]:
        """The header name and value, from the environment, or a FetchFailed naming the variable."""
        if not self.scheme:
            return "", ""
        token = secret(environ, self.env)
        if not token:
            raise FetchFailed(f"no credential in {self.env}")
        if self.scheme == "basic":
            user = secret(environ, self.user_env) if self.user_env else "x-access-token"
            if self.user_env and not user:
                raise FetchFailed(f"no user in {self.user_env}")
            return "Authorization", "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()
        if self.scheme == "bearer":
            return "Authorization", "Bearer " + token
        return self.header, token


def secret(environ: dict, name: str) -> str:
    """A value from the environment, without the spaces or line break a pasted secret can end with.

    A control character inside it is refused by the variable's name: in a
    header, a line break fails the request with an error that quotes the
    header, and would carry the credential into the lock.
    """
    value = environ.get(name, "").strip()
    if any(unicodedata.category(ch) == "Cc" for ch in value):
        raise FetchFailed(f"{name} holds a control character, such as a line break, inside its value")
    return value


@dataclass
class Entry:
    id: str
    kind: str
    site: str = ""
    api: str = ""
    auth: Auth = field(default_factory=Auth)
    select: dict = field(default_factory=dict)
    urls: list = field(default_factory=list)
    url: str = ""
    ref: str = ""
    path: str = ""
    include: list = field(default_factory=list)
    exclude: list = field(default_factory=list)
    command: str = ""
    args: list = field(default_factory=list)
    timeout: int = 120
    convert: str = ""
    owner: str = ""
    why: str = ""
    license: str = ""
    sensitivity: str = "internal"
    max_items: int = 200
    max_item_bytes: int = 1_000_000
    authors: bool = True
    lock_details: bool = False
    disabled: bool = False
    reference: bool = False

    @property
    def local_lock(self) -> bool:
        """Whether the entry's item records stay out of the committed lock: a confidential entry's do, unless it sets lock_details."""
        return self.sensitivity == "confidential" and not self.lock_details

    def describe(self) -> str:
        if self.kind == "confluence":
            k, v = next(iter(self.select.items()))
            return f"confluence, {k} {v}"
        if self.kind == "http":
            return f"http, {len(self.urls)} address{'es' if len(self.urls) != 1 else ''}"
        if self.kind == "git":
            return f"git, {self.path or '/'} at {self.ref}"
        return f"command, {self.command}"


@dataclass
class Manifest:
    mirror: str
    max_total_bytes: int
    allow_private: bool
    entries: list


def only_keys(mapping, allowed: set, where: str) -> None:
    if not isinstance(mapping, dict):
        raise Stop(f"{where} is not a mapping")
    extra = sorted(k for k in mapping if k not in allowed)
    if extra:
        raise Stop(f"{where} has a key this script does not know: {', '.join(str(k) for k in extra)}")


def read_auth(raw, where: str) -> Auth:
    if raw is None:
        return Auth()
    only_keys(raw, AUTH_KEYS, where)
    scheme = str(raw.get("scheme", ""))
    if scheme not in ("basic", "bearer", "header"):
        raise Stop(f"{where}: scheme is basic, bearer or header")
    env = str(raw.get("env", ""))
    user_env = str(raw.get("user_env", ""))
    header = str(raw.get("header", ""))
    for name in (env, user_env):
        if name and not ENV_NAME.match(name):
            raise Stop(f"{where}: {name} is not an environment variable name starting KNOWLEDGE_INGEST_")
    if not env:
        raise Stop(f"{where}: env names the variable that holds the token")
    if scheme == "header" and not re.match(r"^[A-Za-z][A-Za-z0-9-]*$", header):
        raise Stop(f"{where}: a header scheme names the header")
    if scheme != "header" and header:
        raise Stop(f"{where}: header goes with the header scheme only")
    for key in ("env", "user_env"):
        value = str(raw.get(key, ""))
        if value and (" " in value or ":" in value or len(value) > 64):
            raise Stop(f"{where}: {key} is a variable name, never a value")
    return Auth(scheme, env, user_env, header)


def positive_int(value, where: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise Stop(f"{where} is a whole number above zero")
    return value


def flag(value, where: str, default: bool) -> bool:
    """A yes or no. A string is refused, since Python counts "false" as true."""
    if value is None:
        return default
    if not isinstance(value, bool):
        raise Stop(f"{where} is true or false, without quotes")
    return value


def strings(value, where: str) -> list[str]:
    """A list of values, as text. A string is refused, since each of its characters would count as an item: a glob, an argument or an address."""
    if value is None:
        return []
    if not isinstance(value, list) or any(isinstance(v, (dict, list)) for v in value):
        raise Stop(f"{where} is a list, not a single string")
    return [str(v) for v in value]


def read_manifest(path: Path) -> Manifest:
    if not path.is_file():
        raise Stop(f"no manifest at {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise Stop(f"{path} is not YAML: {e}") from e
    only_keys(raw, TOP_KEYS, path.name)
    if str(raw.get("ingest_version", "")) != MANIFEST_VERSION:
        raise Stop(f"{path.name}: ingest_version is \"{MANIFEST_VERSION}\" for this script")
    total = positive_int(raw.get("max_total_bytes"), "max_total_bytes", DEFAULT_TOTAL_BYTES)
    allow_private = flag(raw.get("allow_private_addresses"), "allow_private_addresses", False)
    services = raw.get("services") or {}
    if not isinstance(services, dict):
        raise Stop(f"{path.name}: services is a mapping of names to services")
    parsed_services = {}
    for name, svc in services.items():
        where = f"services.{name}"
        only_keys(svc, SERVICE_KEYS, where)
        kind = str(svc.get("kind", ""))
        if kind not in KINDS:
            raise Stop(f"{where}: kind is one of {', '.join(KINDS)}")
        parsed_services[str(name)] = {
            "kind": kind, "site": str(svc.get("site", "")), "api": str(svc.get("api", "")),
            "auth": read_auth(svc.get("auth"), f"{where}.auth"),
        }
    defaults = dict(DEFAULTS)
    raw_defaults = raw.get("defaults") or {}
    only_keys(raw_defaults, DEFAULT_KEYS, "defaults")
    defaults.update(raw_defaults)
    for key in ("authors", "lock_details"):
        defaults[key] = flag(raw_defaults.get(key), f"defaults.{key}", DEFAULTS[key])
    entries_raw = raw.get("entries")
    if not isinstance(entries_raw, list) or not entries_raw:
        raise Stop(f"{path.name}: entries is a list with at least one entry")
    entries, seen = [], set()
    for i, e in enumerate(entries_raw):
        where = f"entries[{i}]"
        only_keys(e, ENTRY_KEYS, where)
        eid = str(e.get("id", ""))
        if not ENTRY_ID.match(eid):
            raise Stop(f"{where}: id is lowercase a-z, 0-9 and hyphens, since it names a folder: {eid or 'missing'}")
        if eid in seen:
            raise Stop(f"{where}: id {eid} is used twice")
        seen.add(eid)
        where = f"entries.{eid}"
        svc = parsed_services.get(str(e["service"])) if e.get("service") else None
        if e.get("service") and svc is None:
            raise Stop(f"{where}: service {e['service']} is not under services")
        kind = str(e.get("kind") or (svc["kind"] if svc else ""))
        if kind not in KINDS:
            raise Stop(f"{where}: kind is one of {', '.join(KINDS)}, on the entry or its service")
        if svc and e.get("kind") and e["kind"] != svc["kind"]:
            raise Stop(f"{where}: kind {e['kind']} differs from its service's {svc['kind']}")
        auth = read_auth(e.get("auth"), f"{where}.auth") if e.get("auth") else (svc["auth"] if svc else Auth())
        site = str(e.get("site") or (svc["site"] if svc else ""))
        api = str(e.get("api") or (svc["api"] if svc else ""))
        sens = str(e.get("sensitivity", defaults["sensitivity"]))
        if sens not in SENSITIVITIES:
            raise Stop(f"{where}: sensitivity is public, internal or confidential")
        convert = str(e.get("convert", ""))
        if convert and convert not in CONVERTS:
            raise Stop(f"{where}: convert is one of {', '.join(CONVERTS)}")
        owner = str(e.get("owner", ""))
        if owner and not re.match(r"^[^\s:/]+:\S+$|^[^\s/]+/[^\s/]+$", owner):
            raise Stop(f"{where}: owner is an actor string such as team:platform or vendor/v3")
        select = e.get("select") or {}
        if not isinstance(select, dict):
            raise Stop(f"{where}: select is a mapping, such as label: ktl")
        entry = Entry(
            id=eid, kind=kind, site=site, api=api, auth=auth,
            select=dict(select), urls=strings(e.get("urls"), f"{where}.urls"),
            url=str(e.get("url", "")), ref=str(e.get("ref", "")), path=str(e.get("path", "")).strip("/"),
            include=strings(e.get("include"), f"{where}.include"), exclude=strings(e.get("exclude"), f"{where}.exclude"),
            command=str(e.get("command", "")), args=strings(e.get("args"), f"{where}.args"),
            timeout=positive_int(e.get("timeout"), f"{where}.timeout", 120), convert=convert,
            owner=owner, why=str(e.get("why", "")),
            license=str(e.get("license", "")), sensitivity=sens,
            max_items=positive_int(e.get("max_items", defaults["max_items"]), f"{where}.max_items", 200),
            max_item_bytes=positive_int(e.get("max_item_bytes", defaults["max_item_bytes"]), f"{where}.max_item_bytes", 1_000_000),
            authors=flag(e.get("authors"), f"{where}.authors", defaults["authors"]),
            lock_details=flag(e.get("lock_details"), f"{where}.lock_details", defaults["lock_details"]),
            disabled=flag(e.get("disabled"), f"{where}.disabled", False),
            reference=flag(e.get("reference"), f"{where}.reference", False),
        )
        check_entry(entry, where)
        if entry.kind == "confluence" and entry.site.startswith("http://") and not allow_private:
            raise Stop(f"{where}: {entry.site} is over http; use https, or allow_private_addresses: true for an intranet site")
        for u in entry.urls if entry.kind == "http" and not allow_private else []:
            if urllib.parse.urlsplit(u).scheme == "http":
                raise Stop(f"{where}: {u} is over http; use https, or allow_private_addresses: true for an intranet site")
        if entry.kind == "git":
            how = git_url_kind(entry.url)
            if how == "other":
                raise Stop(f"{where}: url is an https address, or http:// or a local path with allow_private_addresses: true; "
                           "ssh and git protocols are not fetched, since the credential is a token")
            if how != "https" and not allow_private:
                raise Stop(f"{where}: {entry.url} is not https; allow_private_addresses: true permits http and local paths")
        entries.append(entry)
    return Manifest(MIRROR, total, allow_private, entries)


def check_entry(entry: Entry, where: str) -> None:
    if entry.kind == "confluence":
        if not entry.site.startswith(("https://", "http://")):
            raise Stop(f"{where}: a confluence entry or its service names the site, as https://...")
        only_keys(entry.select, SELECT_KEYS, f"{where}.select")
        if len(entry.select) == 0:
            raise Stop(f"{where}: select names a label, a space, a page, a tree or a cql")
        if "label" in entry.select and not re.match(r"^[A-Za-z0-9._-]+$", str(entry.select["label"])):
            raise Stop(f"{where}: select.label is a label name")
        if "space" in entry.select and not re.match(r"^[A-Za-z0-9~_-]+$", str(entry.select["space"])):
            raise Stop(f"{where}: select.space is a space key")
        for key in ("page", "tree"):
            if key in entry.select and not re.match(r"^[0-9]+$", str(entry.select[key])):
                raise Stop(f"{where}: select.{key} is a page id")
        if entry.api and entry.api not in ("cloud", "datacenter"):
            raise Stop(f"{where}: api is cloud or datacenter")
    elif entry.kind == "http":
        if not entry.urls:
            raise Stop(f"{where}: urls lists at least one address")
        for u in entry.urls:
            p = urllib.parse.urlsplit(u)
            if p.scheme not in ("http", "https") or not p.netloc or "@" in p.netloc:
                raise Stop(f"{where}: {u} is not a plain http(s) address")
    elif entry.kind == "git":
        if not entry.url or not entry.ref:
            raise Stop(f"{where}: a git entry names url and ref")
        if "@" in urllib.parse.urlsplit(entry.url).netloc:
            raise Stop(f"{where}: no credential in url; the auth block names it")
        if not re.match(r"^[A-Za-z0-9._/-]+$", entry.ref) or entry.ref.startswith("-"):
            raise Stop(f"{where}: ref is a branch, a tag or a commit")
        if ".." in PurePosixPath(entry.path).parts:
            raise Stop(f"{where}: path stays inside the repository")
    elif entry.kind == "command":
        if not entry.command or entry.command.startswith("/") or ".." in PurePosixPath(entry.command).parts:
            raise Stop(f"{where}: command is a tracked path under the repository root")
        for a in entry.args:
            if "\n" in a:
                raise Stop(f"{where}: an argument is one line")


# ---- the lock ----------------------------------------------------------------


def read_lock(path: Path) -> dict:
    if not path.is_file():
        return {"ingest_lock_version": LOCK_VERSION, "entries": {}}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise Stop(f"{path} is not YAML: {e}") from e
    if not isinstance(raw, dict) or str(raw.get("ingest_lock_version", "")) != LOCK_VERSION:
        raise Stop(f"{path.name}: ingest_lock_version is \"{LOCK_VERSION}\" for this script")
    # A lock edited by hand into another shape stops the run here, by name,
    # not with a traceback halfway through.
    shape = f"{path.name}: entries maps each entry id to its record, and a record's items map each item id to its record"
    raw["entries"] = raw.get("entries") or {}
    if not isinstance(raw["entries"], dict):
        raise Stop(shape)
    for record in raw["entries"].values():
        if not isinstance(record, dict):
            raise Stop(shape)
        if "items" in record:
            record["items"] = record["items"] or {}
        if not isinstance(record.get("items", {}), dict) or not all(isinstance(it, dict) for it in record.get("items", {}).values()):
            raise Stop(shape)
    return raw


def read_cache_lock(path: Path) -> dict:
    """The records of the confidential entries' copies, or none when the cache was cleared or cannot be read, since a run then fetches the copies again."""
    try:
        return read_lock(path)
    except Stop:
        return {"ingest_lock_version": LOCK_VERSION, "entries": {}}


class Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def str_presenter(dumper, data):
    if "\n" in data:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)


Dumper.add_representer(str, str_presenter)


def to_yaml(data) -> str:
    return yaml.dump(data, Dumper=Dumper, sort_keys=True, allow_unicode=True, default_flow_style=False, width=10_000)


# ---- http ---------------------------------------------------------------------


def proxy_for(url: str, git: bool = False) -> str:
    """The proxy a request to url goes through, as urllib decides it, or "" for none.

    urllib reads the environment, and on macOS and Windows the system's
    settings. For git, all_proxy counts too: git reads it when no variable
    names a proxy for the scheme.
    """
    parts = urllib.parse.urlsplit(url)
    proxies = urllib.request.getproxies()
    proxy = proxies.get(parts.scheme) or (proxies.get("all", "") if git else "")
    return "" if not proxy or urllib.request.proxy_bypass(parts.netloc) else proxy


def proxy_resolves(proxy: str) -> bool:
    """Whether a proxy resolves the names it is asked for. Every kind does except SOCKS4 and SOCKS5, for which curl resolves the names."""
    kind = proxy.lower()
    return bool(proxy) and (not kind.startswith("socks") or kind.startswith(("socks5h", "socks4a")))


def address_is_private(url: str) -> bool:
    """Whether the name in url resolves to an address that is not public.

    Behind a proxy with no outside DNS, a name may resolve only at the
    proxy. For such a name this answers False, as the federation build
    does, and the proxy must refuse a private address itself.
    """
    host = urllib.parse.urlsplit(url).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        if proxy_for(url):
            return False
        raise FetchFailed(f"{host} does not resolve ({e})") from e
    return any(ip_is_private(info[4][0]) for info in infos)


def ip_is_private(address: str) -> bool:
    """Whether an address is anything but a public one.

    is_private leaves out the shared address space, 100.64.0.0/10, which
    carrier NAT, a Tailscale network and Alibaba Cloud's metadata service
    (100.100.100.200) use. So an address that is not global is refused too.
    """
    addr = ipaddress.ip_address(address.split("%", 1)[0])
    return (addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved or addr.is_multicast
            or addr.is_unspecified or not addr.is_global)


def connect_public(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
    """Open a connection as socket.create_connection does, to an address that was checked.

    http_get checks the host before the request, and the connection resolves
    the name again, so a name whose answer changes between the two (DNS
    rebinding) would pass. Here the name is resolved once, and the socket
    connects to an address that was checked.
    """
    host, port = address
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for *_, sockaddr in infos:
        if ip_is_private(sockaddr[0]):
            raise Refused(f"{host} resolves to {sockaddr[0]}, a private or link-local address; allow_private_addresses: true permits them")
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
# source's name itself, so only the check before the request applies.
class PublicHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(http.client.HTTPConnection if req.has_proxy() else PublicHTTPConnection, req)


class PublicHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        proxied = req.has_proxy() or req._tunnel_host
        return self.do_open(http.client.HTTPSConnection if proxied else PublicHTTPSConnection, req, context=self._context)


def origin(url: str) -> tuple[str, str, int]:
    """The scheme, host and port of an address, which a credential is scoped to, as curl scopes one."""
    parts = urllib.parse.urlsplit(url)
    return parts.scheme, parts.hostname or "", parts.port or (443 if parts.scheme == "https" else 80)


class Redirects(urllib.request.HTTPRedirectHandler):
    """Follows at most five redirects, checks each target as the first address was checked, and drops the credential on a change of host, port or scheme."""

    def __init__(self, allow_private: bool):
        self.allow_private = allow_private
        self.hops = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.hops += 1
        if self.hops > 5:
            raise FetchFailed("more than five redirects")
        new = urllib.parse.urlsplit(newurl)
        if new.scheme not in ("http", "https") or "@" in new.netloc:
            raise FetchFailed(f"redirected to an address this script does not fetch: {new.scheme}://{new.netloc}")
        if not self.allow_private and address_is_private(newurl):
            raise FetchFailed(f"redirected to a private address: {new.hostname}")
        # A page asked for over https is not taken over plain http, whatever
        # the manifest allows: a manifest that means http names the http
        # address, so the step down is a choice a person made and can read.
        if urllib.parse.urlsplit(req.full_url).scheme == "https" and new.scheme == "http":
            raise FetchFailed(f"redirected from https to http://{new.netloc}{new.path} - name that address in the manifest, "
                              "with allow_private_addresses: true, if plain http is meant")
        nxt = super().redirect_request(req, fp, code, msg, headers, newurl)
        # Another origin gets only the headers any address may see. The
        # credential is a header of whatever name the manifest gives, and a
        # conditional header describes the first address's copy.
        if nxt is not None and origin(newurl) != origin(req.full_url):
            for name in list(nxt.headers):
                if name.lower() not in ("user-agent", "accept"):
                    nxt.remove_header(name)
        return nxt


@dataclass
class Response:
    status: int
    headers: dict
    data: bytes
    url: str = ""  # the address the body came from, after any redirect


def challenge_in(headers) -> str:
    """The header that marks an answer as a bot challenge, as `name: value`, or "". Only a value from CHALLENGES is given back, so no text a server chose reaches the lock."""
    for name, values in CHALLENGES.items():
        value = str(headers.get(name) or "").strip().lower()
        if value in values:
            return f"{name}: {value}"
    return ""


def capped(seconds: float, until: float) -> float:
    """A wait of up to seconds, cut to the time left before until, a time.monotonic() or 0 for no limit, and never under a second."""
    return seconds if not until else max(1.0, min(seconds, until - time.monotonic()))


def http_get(url: str, headers: dict, allow_private: bool, max_bytes: int, timeout: int = TIMEOUT, accept_304: bool = False,
             until: float = 0.0, credential: bool = False) -> Response:
    """GET with retries on 429, 5xx and a broken connection, a size cap read as it streams, and the address checks. 404 and 410 raise Gone.

    credential says the headers hold one, so that a 401 or 403 blames it
    only when the address that answered was sent it.

    Only an answer of 200 carries the page. Any other status that is not an
    error, such as the 202 of a bot challenge, fails, and so does an answer
    of any status that a header marks as a challenge: it is never read as
    the page, and never as a page that is gone.

    until is when the run's time limit passes, as a time.monotonic(), or 0
    for none. Each wait is cut to it, and once it passes OutOfTime is raised.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc or "@" in parts.netloc:
        raise Refused(f"{url} is not a plain http(s) address")
    if not allow_private and address_is_private(url):
        raise Refused(f"{parts.hostname} is a private or link-local address; allow_private_addresses: true permits them")
    redirects = Redirects(allow_private)
    opener = urllib.request.build_opener(redirects, *(() if allow_private else (PublicHTTPHandler(), PublicHTTPSHandler())))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    last = ""
    for attempt in range(ATTEMPTS):
        if until and time.monotonic() >= until:
            raise OutOfTime()
        redirects.hops = 0
        delay = 2 ** attempt
        try:
            with opener.open(req, timeout=capped(timeout, until)) as resp:  # noqa: S310 - an address the manifest names
                mark = challenge_in(resp.headers)
                if mark:
                    raise FetchFailed(f"{resp.status} from {parts.netloc}: a bot challenge, not the page ({mark})")
                if resp.status != 200:
                    raise FetchFailed(f"{resp.status} from {parts.netloc}: only an answer of 200 carries the page")
                deadline = time.monotonic() + timeout * BODY_TIMEOUTS
                data = bytearray()
                while len(data) <= max_bytes:
                    chunk = resp.read1(max_bytes + 1 - len(data))
                    if not chunk:
                        break
                    data += chunk
                    if until and time.monotonic() > until:
                        raise OutOfTime()
                    if time.monotonic() > deadline:
                        raise FetchFailed(f"the body took more than {timeout * BODY_TIMEOUTS} seconds")
                if len(data) > max_bytes:
                    raise Refused(f"over max_item_bytes ({max_bytes})")
                # read1 never says the body was cut short. `length` counts what
                # the Content-Length still promises, so a number left there is
                # a broken response: it is tried again, and never mirrored as
                # the whole page.
                if getattr(resp, "length", None):
                    raise http.client.IncompleteRead(bytes(data), resp.length)
                return Response(resp.status, {k.lower(): v for k, v in resp.headers.items()}, bytes(data), resp.geturl())
        except urllib.error.HTTPError as e:
            if e.code == 304 and accept_304:
                return Response(304, {k.lower(): v for k, v in e.headers.items()}, b"")
            mark = challenge_in(e.headers)
            if mark:
                raise FetchFailed(f"{e.code} from {parts.netloc}: a bot challenge, not the page ({mark})") from e
            if e.code in (404, 410):
                raise Gone(f"{e.code}") from e
            if e.code in (401, 403):
                # A redirect to another origin drops the credential, so the
                # address that answered may have been sent none.
                answered = e.url or url
                if credential and origin(answered) == origin(url):
                    raise FetchFailed(f"{e.code} from {parts.netloc}: the credential was refused or lacks a scope") from e
                raise FetchFailed(f"{e.code} from {urllib.parse.urlsplit(answered).netloc or parts.netloc}: the request was refused, "
                                  "and it did not carry a credential") from e
            if e.code != 429 and e.code < 500:
                raise FetchFailed(f"{e.code} from {parts.netloc}") from e
            last = f"{e.code} from {parts.netloc}"
            wait = e.headers.get("Retry-After", "")
            if wait.isdigit():
                delay = min(int(wait), 60)
        except ValueError as e:  # http.client.InvalidURL and its kin
            # An error about a header quotes the header's value, which may be the credential.
            why = "a header holds a character HTTP does not allow" if "header" in str(e).lower() else str(e)
            raise FetchFailed(f"{url} is not an address this script can fetch ({why})") from e
        except (OSError, http.client.HTTPException) as e:  # a timeout, TLS, a reset, a broken or truncated response
            last = f"{parts.netloc}: {getattr(e, 'reason', e)}"
        # A wait the time limit cuts short is the limit's, not the source's.
        if until and time.monotonic() + (delay if attempt < ATTEMPTS - 1 else 0) >= until:
            raise OutOfTime()
        if attempt < ATTEMPTS - 1:
            time.sleep(delay)
    raise FetchFailed(f"gave up after {ATTEMPTS} attempts: {last}")


def content_type_of(headers: dict) -> str:
    return (headers.get("content-type", "") or "").split(";")[0].strip().lower()


def charset_of(headers: dict) -> str:
    m = re.search(r"charset\s*=\s*\"?([A-Za-z0-9._:-]+)", headers.get("content-type", "") or "", re.I)
    return m.group(1) if m else ""


# ---- converters --------------------------------------------------------------

HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
PARAGRAPHS = {"p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "figure", "figcaption",
              "details", "summary", "caption", "center", "address", "dl", "dt", "dd", "ac:layout", "ac:layout-section",
              "ac:layout-cell", "ac:adf-content", "ac:adf-extension", "ac:adf-node", "ac:adf-node-group", "body", "html"}
# Not <head>: HTML lets a page leave out </head>, and the skip would then
# cover the body. A head holds no text a reader sees anyway: its title is
# read apart, and its scripts and styles are skipped here.
SKIPPED = {"script", "style", "ac:parameter", "ac:emoticon", "ac:placeholder", "template", "noscript", "ac:adf-attribute"}
INLINE = {"strong": "**", "b": "**", "em": "*", "i": "*", "s": "~~", "del": "~~", "strike": "~~", "code": "`", "kbd": "`"}
PANELS = {"info": "Info", "note": "Note", "warning": "Warning", "tip": "Tip", "panel": "Panel", "expand": "Expand", "excerpt": "Excerpt"}
CDATA_OPEN, CDATA_CLOSE = "<![CDATA[", "]]>"
# How deep lists and quotes nest in the Markdown. Each level indents every
# line below it again, so the Markdown of a page nested thousands deep would
# grow with the square of the page. A deeper list or quote stays at this depth.
DEPTH = 8
# The most columns one cell spans, and the most rows. HTML allows 1,000 and
# 65,534; a cell asking for more is held to these.
COLSPAN = 50
ROWSPAN = 1000


class Markdowner(HTMLParser):
    """HTML, XHTML and Confluence storage format to Markdown, as blocks. Links are resolved against the page's address; a Confluence page link becomes the site's display address."""

    def __init__(self, base: str = ""):
        super().__init__(convert_charrefs=True)
        self.base = base
        m = re.match(r"^(.*?)/(?:spaces|display)/([^/?#]+)/", base)
        self.site, self.space = (m.group(1), m.group(2)) if m else ("", "")
        self.blocks: list[str] = []
        self.buf: list[str] = []
        self.inline: list[tuple[str, int]] = []
        self.links: list[tuple[str, int]] = []
        self.lists: list[list] = []
        self.flat = 0  # lists opened past DEPTH, whose items join the deepest list
        self.heading = 0
        self.pre = 0
        self.pre_buf: list[str] = []
        self.skip = 0
        self.quote = 0
        # The open tables, innermost last. A table inside a cell opens a frame
        # of its own and closes into that cell.
        self.tables: list[dict] = []
        self.flat_tables = 0  # tables opened past DEPTH, whose cells join the deepest cell
        self.title_buf = None
        self.title = ""
        self.macros: list[dict] = []
        self.link = None
        self.image = None
        self.task = None
        self.plain_target = None

    # -- blocks
    def prefix(self) -> str:
        return "> " * min(self.quote, DEPTH)

    def text(self) -> str:
        raw = "".join(self.buf)
        self.buf = []
        lines = [" ".join(line.split()) for line in raw.split("\n")]
        return "\n".join(line for line in lines if line)

    def cell(self) -> list | None:
        """The open cell of the innermost table, or None."""
        return self.tables[-1]["cell"] if self.tables else None

    def floor(self) -> int:
        """How many lists were open when the innermost table opened. A list above this one is inside the table."""
        return self.tables[-1]["lists"] if self.tables else 0

    def in_cell(self) -> bool:
        """Whether a block goes into a table cell: a cell is open and no list inside it is."""
        return self.cell() is not None and len(self.lists) <= self.floor()

    def emit(self, block: str) -> None:
        """Add a block where the page has it: in the open list item, in the open table cell, or on the page."""
        if not block:
            return
        if self.lists and self.lists[-1][2] is not None and not self.in_cell():
            self.lists[-1][2].append(block)
            return
        # A cell holds what a list inside it holds outside an item, too.
        if self.cell() is not None:
            self.cell().append(block)
            return
        self.blocks.append("\n".join(self.prefix() + line for line in block.split("\n")))

    def flush(self) -> None:
        if self.title_buf is not None:
            return
        t = self.text()
        if not t:
            return
        if self.heading and self.cell() is None:  # a cell, or a list in one, holds no heading
            self.emit("#" * self.heading + " " + " ".join(t.split()))
        else:
            self.emit(t)

    def href(self, url) -> str:
        """The address a link or an image keeps: made absolute against the page's, or "" for a scheme other than http, https and mailto, such as javascript: or data:.

        The scheme is read as a browser reads it: in any case, after the
        spaces and the characters no reader sees, which shown() removes from
        the mirror afterwards.
        """
        url = shown(url or "").strip()
        if not url or url.startswith("#"):
            return url
        try:
            full = urllib.parse.urljoin(self.base, url) if self.base else url
            scheme = urllib.parse.urlsplit(full).scheme.lower()
        except ValueError:  # a malformed address, such as an IPv6 bracket left open
            return ""
        return full if scheme in ("http", "https", "mailto", "") else ""

    # -- the parser's calls
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            if self.title_buf is None and not self.title:
                self.title_buf = []
            return
        if tag in SKIPPED:
            # Only a skipped tag's own end tag closes it, so a void tag inside
            # one, such as a page link in a macro parameter, never leaves the
            # rest of the page skipped.
            if tag == "ac:parameter" and self.macros:
                self.plain_target = ("param", a.get("ac:name", ""))
                self.macros[-1]["params"][a.get("ac:name", "")] = ""
            self.skip += 1
            return
        if self.pre and tag == "br":
            self.pre_buf.append("\n")
            return
        if self.skip or self.pre:
            return
        if tag in HEADINGS:
            self.flush()
            self.heading = HEADINGS[tag]
        elif tag in PARAGRAPHS:
            self.flush()
        elif tag == "br":
            self.buf.append("\n")
        elif tag == "hr":
            self.flush()
            self.emit("---")
        elif tag in ("ul", "ol"):
            self.flush()
            if len(self.lists) < DEPTH:
                self.lists.append([tag, 0, None])
            else:
                self.flat += 1
        elif tag == "li":
            self.flush()
            if len(self.lists) <= self.floor():
                self.lists.append(["ul", 0, None])
            if self.lists[-1][2] is not None:
                self.end_item()
            self.lists[-1][1] += 1
            self.lists[-1][2] = []
        elif tag == "pre":
            self.flush()
            self.pre = 1
            self.pre_buf = []
        elif tag == "blockquote":
            self.flush()
            self.quote += 1
        elif tag == "table":
            self.flush()
            if len(self.tables) < DEPTH:
                self.tables.append({"rows": [], "cell": None, "lists": len(self.lists), "spans": {}, "colspan": 1, "room": 0})
            else:
                self.flat_tables += 1
        elif tag == "tr" and self.tables and not self.flat_tables:
            self.close_cell()
            self.fill_spans()
            self.tables[-1]["rows"].append([])
        elif tag in ("td", "th") and self.tables:
            if self.flat_tables:
                self.buf.append(" ")
                return
            self.close_cell()
            self.flush()  # text between cells is written before the table
            frame = self.tables[-1]
            if not frame["rows"]:
                frame["rows"].append([])
            self.fill_spans()
            frame["colspan"] = span(a.get("colspan"), COLSPAN)
            rows = span(a.get("rowspan"), ROWSPAN)
            if rows > 1:
                start = len(frame["rows"][-1])
                for column in range(start, start + frame["colspan"]):
                    frame["spans"][column] = rows - 1
            frame["cell"] = []
        elif tag == "a":
            self.links.append((self.href(a.get("href", "")), len(self.buf)))
        elif tag == "img":
            alt = a.get("alt", "") or a.get("title", "") or "image"
            src = self.href(a.get("src"))
            self.buf.append(f"![{alt}]({src})" if src else f"[image: {alt}]")
        elif tag in INLINE:
            self.inline.append((INLINE[tag], len(self.buf)))
        elif tag == "time" and a.get("datetime"):
            self.buf.append(a["datetime"])
        elif tag == "ac:structured-macro" or tag == "ac:macro":
            self.macros.append({"name": a.get("ac:name", "macro"), "params": {}, "plain": [], "body": False})
        elif tag == "ac:plain-text-body":
            self.plain_target = ("plain", None)
        elif tag == "ac:rich-text-body":
            self.flush()
            if self.macros:
                m = self.macros[-1]
                m["body"] = True
                if m["name"] in PANELS:
                    self.quote += 1
                    label = m["params"].get("title") or PANELS[m["name"]]
                    self.emit(f"**{label}**")
        elif tag == "ac:link":
            self.link = {"title": "", "url": "", "text": None, "start": len(self.buf), "page": "", "space": ""}
        elif tag == "ac:link-body":
            pass
        elif tag == "ac:plain-text-link-body":
            self.plain_target = ("linktext", None)
        elif tag == "ri:page" and self.link is not None:
            self.link["title"] = self.link["page"] = a.get("ri:content-title", "")
            self.link["space"] = a.get("ri:space-key", "")
        elif tag == "ri:attachment":
            if self.image is not None:
                self.image["name"] = a.get("ri:filename", "")
            elif self.link is not None:
                self.link["title"] = a.get("ri:filename", "")
        elif tag == "ri:url":
            if self.image is not None:
                self.image["url"] = self.href(a.get("ri:value"))
            elif self.link is not None:
                self.link["url"] = self.href(a.get("ri:value"))
        elif tag == "ri:user" and self.link is not None:
            self.link["title"] = "a user"
        elif tag == "ac:image":
            self.image = {"name": "", "url": ""}
        elif tag == "ac:task-list":
            self.flush()
        elif tag == "ac:task":
            self.flush()
            self.task = {"status": "", "text": None}
        elif tag == "ac:task-status":
            self.plain_target = ("status", None)
        elif tag == "ac:task-body":
            self.buf = []

    def handle_endtag(self, tag):
        if tag == "title":
            if self.title_buf is not None:
                self.title = " ".join("".join(self.title_buf).split())
                self.title_buf = None
            return
        if tag in SKIPPED:
            self.skip = max(0, self.skip - 1)
            if tag == "ac:parameter":
                self.plain_target = None
            return
        if self.skip:
            return
        if self.pre:
            if tag == "pre":
                self.close_pre()
            return
        if tag in HEADINGS:
            self.flush()
            self.heading = 0
        elif tag in PARAGRAPHS:
            self.flush()
        elif tag in ("ul", "ol"):
            self.flush()
            if self.flat:
                self.flat -= 1
            elif len(self.lists) > self.floor():
                self.close_list()
        elif tag == "li":
            self.flush()
            if len(self.lists) > self.floor():  # an end tag with no list open is the page's error
                self.end_item()
        elif tag == "blockquote":
            self.flush()
            self.quote = max(0, self.quote - 1)
        elif tag in ("td", "th"):
            if not self.flat_tables:
                self.close_cell()
        elif tag == "table":
            if self.flat_tables:
                self.flat_tables -= 1
            elif self.tables:
                self.close_table()
        elif tag == "a" and self.links:
            href, start = self.links.pop()
            text = "".join(self.buf[start:]).strip()
            del self.buf[start:]
            if href:
                self.buf.append(f"[{text or href}]({href})")
            else:
                self.buf.append(text)
        elif tag in INLINE and self.inline:
            marker, start = self.inline.pop()
            segment = "".join(self.buf[start:])
            del self.buf[start:]
            core = segment.strip()
            if core:
                lead = segment[: len(segment) - len(segment.lstrip())]
                trail = segment[len(segment.rstrip()):]
                self.buf.append(f"{lead}{marker}{core}{marker}{trail}")
        elif tag in ("ac:structured-macro", "ac:macro") and self.macros:
            m = self.macros.pop()
            name = m["name"]
            if name in ("code", "noformat") or (m["plain"] and not m["body"]):
                self.flush()
                self.emit(fence("".join(m["plain"]), m["params"].get("language", "") if name == "code" else ""))
            elif m["body"]:
                self.flush()
            else:
                self.buf.append(f"[Confluence macro: {name}]")
        elif tag == "ac:plain-text-body":
            self.plain_target = None
        elif tag == "ac:rich-text-body":
            self.flush()
            if self.macros and self.macros[-1]["name"] in PANELS:
                self.quote = max(0, self.quote - 1)
        elif tag == "ac:plain-text-link-body":
            self.plain_target = None
        elif tag == "ac:link" and self.link is not None:
            link = self.link
            self.link = None
            body = "".join(self.buf[link["start"]:]).strip()
            del self.buf[link["start"]:]
            text = " ".join((link["text"] or body or link["title"] or link["url"]).split())
            url = link["url"]
            if not url and link["page"] and self.site:
                space = link["space"] or self.space
                url = f"{self.site}/display/{urllib.parse.quote(space)}/{urllib.parse.quote(link['page'])}" if space else ""
            if url:
                self.buf.append(f"[{text}]({url})")
            else:
                self.buf.append(text)
        elif tag == "ac:image" and self.image is not None:
            img = self.image
            self.image = None
            self.buf.append(f"![image]({img['url']})" if img["url"] else f"[image: {img['name'] or 'attachment'}]")
        elif tag == "ac:task-status":
            self.plain_target = None
        elif tag == "ac:task" and self.task is not None:
            text = self.text()
            box = "x" if self.task["status"].strip() == "complete" else " "
            self.task = None
            self.emit(f"- [{box}] {text}")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ("br", "hr", "img", "time"):
            self.handle_endtag(tag)

    def handle_data(self, data):
        if self.plain_target is not None:
            kind, name = self.plain_target
            if kind == "param" and self.macros:
                self.macros[-1]["params"][name] = self.macros[-1]["params"].get(name, "") + data
            elif kind == "plain" and self.macros:
                self.macros[-1]["plain"].append(data)
            elif kind == "linktext" and self.link is not None:
                self.link["text"] = (self.link["text"] or "") + data
            elif kind == "status" and self.task is not None:
                self.task["status"] += data
            return
        if self.title_buf is not None:
            self.title_buf.append(data)
            return
        if self.skip:
            return
        if self.pre:
            self.pre_buf.append(data)
            return
        # A line break in HTML text is a space. Kept, it would start a line of
        # Markdown, and a line the source began with # or ``` would become a
        # heading or a fence. Only <br> breaks a line.
        self.buf.append(data.replace("\xa0", " ").replace("\n", " "))

    # -- lists
    def end_item(self):
        lst = self.lists[-1]
        if lst[2] is None:
            return
        parts = lst[2]
        lst[2] = None
        marker = "-" if lst[0] == "ul" else f"{lst[1]}."
        first = parts[0] if parts else ""
        lines = [f"{marker} {first}".rstrip()]
        for part in parts[1:]:
            lines += ["  " + line for line in part.split("\n")]
        lst.append("\n".join(lines))

    def close_list(self) -> None:
        self.end_item()
        lst = self.lists.pop()
        self.emit("\n".join(lst[3:]) if len(lst) > 3 else "")

    # -- tables
    def fill_spans(self) -> None:
        """Put an empty cell where a cell of an earlier row spans down into this one."""
        frame = self.tables[-1]
        if not frame["rows"]:
            return
        row = frame["rows"][-1]
        while frame["spans"].get(len(row), 0) > 0 and frame["room"] > 0:
            frame["spans"][len(row)] -= 1
            frame["room"] -= 1
            row.append("")

    def close_cell(self) -> None:
        """Close the open cell of the innermost table, with any list left open inside it."""
        frame = self.tables[-1] if self.tables else None
        if frame is None or frame["cell"] is None:
            return
        self.flush()
        while len(self.lists) > frame["lists"]:
            self.close_list()
        self.flush()
        row = frame["rows"][-1]
        row.append(cell_text(frame["cell"]))
        frame["cell"] = None
        # Each cell lets the table hold so many empty cells more, so that the
        # spans of a page cannot make a table grow with the square of its size.
        frame["room"] += COLSPAN
        extra = min(frame["colspan"] - 1, frame["room"])
        row.extend([""] * extra)
        frame["room"] -= extra

    def close_table(self) -> None:
        self.close_cell()
        self.fill_spans()
        frame = self.tables.pop()
        rows = [r for r in frame["rows"] if r]
        if not rows:
            return
        if self.cell() is not None:
            # A table inside a cell, or in a list in one, is written into it, a row to a line.
            self.emit("\n".join("; ".join(c for c in r if c) for r in rows))
            return
        # Only the header row is padded to the widest row: a renderer
        # fills a shorter row itself, and padding every row would let a
        # table grow with the square of its size.
        rows = [[c.replace("|", "\\|") for c in r] for r in rows]
        width = max(len(r) for r in rows)
        header = rows[0] + [""] * (width - len(rows[0]))
        lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in range(width)) + " |"]
        lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
        self.emit("\n".join(lines))

    def close_pre(self) -> None:
        self.pre = 0
        self.emit(fence("".join(self.pre_buf), ""))

    def result(self) -> str:
        # A block the page leaves open closes at its end, innermost first.
        if self.pre:
            self.close_pre()
        self.flush()
        while self.tables or self.lists:
            if self.tables and len(self.lists) <= self.floor():
                self.close_table()
            else:
                self.close_list()
        return "\n\n".join(b for b in self.blocks if b.strip()).strip() + "\n"


def span(value, most: int) -> int:
    """A colspan or rowspan as a count from 1 to most."""
    try:
        return min(max(int(str(value).strip()), 1), most)
    except ValueError:
        return 1


def inline_code(text: str) -> str:
    ticks = "`" * (max((len(run) for run in re.findall(r"`+", text)), default=0) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{ticks}{pad}{text}{pad}{ticks}"


def cell_text(blocks: list) -> str:
    """The blocks of a table cell on one line, as a Markdown table needs them.

    A line break becomes <br>, which GitHub's Markdown shows as a break in a
    cell. A line of a code block becomes inline code, and the fence lines go.
    A line of text that starts with backticks no later line closes is text.
    """
    out = []
    ticks = ""
    lines = [line.strip() for line in "\n".join(blocks).split("\n")]
    last = {bare: i for i, bare in enumerate(lines)}
    for i, bare in enumerate(lines):
        if ticks:
            if bare == ticks:
                ticks = ""
            elif bare:
                out.append(inline_code(bare))
            continue
        run = re.match(r"`{3,}", bare)
        if run and last.get(run.group(0), -1) > i:
            ticks = run.group(0)
            continue
        words = " ".join(bare.split())
        if words:
            out.append(words)
    return "<br>".join(out)


def fence(text: str, language: str) -> str:
    text = text.strip("\n")
    # One backtick more than the longest run in the text, found in one pass:
    # a search for each longer fence would take time in the square of the run.
    ticks = "`" * max(3, max((len(run) for run in re.findall(r"`+", text)), default=0) + 1)
    lang = re.sub(r"[^A-Za-z0-9+#.-]", "", language)[:20]
    return f"{ticks}{lang}\n{text}\n{ticks}"


def cdata_as_text(text: str) -> str:
    """The page with each CDATA section as the text it holds, escaped, so the parser reads it as text.

    Reads the page once: an opener with no closer ends the search, and the
    rest stays as it is. A regular expression would rescan the page from
    each such opener.
    """
    out, at = [], 0
    while True:
        start = text.find(CDATA_OPEN, at)
        end = text.find(CDATA_CLOSE, start + len(CDATA_OPEN)) if start >= 0 else -1
        if end < 0:
            break
        out.append(text[at:start])
        out.append(html.escape(text[start + len(CDATA_OPEN):end], quote=False))
        at = end + len(CDATA_CLOSE)
    out.append(text[at:])
    return "".join(out)


def html_to_markdown(text: str, base: str = "") -> tuple[str, str]:
    """The Markdown and the title, from HTML, XHTML or Confluence storage format, with links resolved against base."""
    text = cdata_as_text(text)
    p = Markdowner(base)
    p.feed(text)
    p.close()
    return p.result(), p.title


def pdf_to_text(data: bytes) -> tuple[str, str]:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise Refused("pypdf is not installed; run through uv, which installs it, or run uv add pypdf in .lokf/") from e
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:  # noqa: BLE001 - any failure to open means no text
                raise Refused("the PDF is encrypted") from None
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        title = ""
        if reader.metadata and reader.metadata.title:
            title = str(reader.metadata.title)
    except Refused:
        raise
    except Exception as e:  # noqa: BLE001 - a broken PDF is a refusal, not a crash
        raise Refused(f"the PDF could not be read ({type(e).__name__})") from e
    # A page marker before each page's text, so a concept can cite the page.
    marked = [f"<!-- page {n} -->\n{t}" if len(pages) > 1 else t for n, t in enumerate(pages, start=1) if t]
    text = "\n\n".join(marked)
    if not text.strip():
        raise Refused("no text layer in the PDF")
    return text + "\n", title


def decode(data: bytes, charset: str = "", html_page: bool = False) -> str:
    """The text: by its byte order mark, else as UTF-8 when it is, else by the charset the server declared, then one the page declares, then Latin-1."""
    if data.startswith(codecs.BOM_UTF8):
        return data[len(codecs.BOM_UTF8):].decode("utf-8", "replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    names = [charset] if charset else []
    if html_page:
        m = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([A-Za-z0-9._:-]+)", data[:4096], re.I)
        if m:
            names.append(m.group(1).decode("ascii", "replace"))
    for name in names:
        try:
            codecs.lookup(name)
            return data.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("latin-1")


# The version of each converter, which a mirror file's header names. Raise a
# number when that converter writes different Markdown from the same source:
# the settings digest holds these, so the next run converts every item again
# and writes each file whose Markdown differs. A file whose Markdown is the
# same keeps the number it was written under.
CONVERTERS = {"confluence-storage-markdown": 2, "git": 1, "html-markdown": 2, "pdf-text": 1, "text": 1}


def converter(name: str) -> str:
    """A converter's name and version, as a header's converted_by names them."""
    return f"{name}/{CONVERTERS[name]}"


def convert(data: bytes, content_type: str, how: str, charset: str = "", base: str = "") -> tuple[str, str, str]:
    """The Markdown, the title it carried and the converter's name, or a Refused."""
    how = how or TEXT_TYPES.get(content_type, "")
    if not how:
        raise Refused(f"content type {content_type or 'unknown'} is not text; convert: text takes it as text, convert: html-markdown or pdf-text converts it")
    if how == "pdf-text":
        text, title = pdf_to_text(data)
        return shown(text), one_line(title), converter("pdf-text")
    if how == "html-markdown":
        try:
            text, title = html_to_markdown(decode(data, charset, html_page=True), base)
        except Exception as e:  # noqa: BLE001 - a page the converter cannot read is refused alone, as a broken PDF is, not its whole entry
            raise Refused(f"the page could not be converted ({type(e).__name__})") from e
        return shown(text), one_line(title), converter("html-markdown")
    text = decode(data, charset).replace("\r\n", "\n")
    if "\x00" in text:
        raise Refused("the content is binary, not text")
    return shown(text).rstrip("\n") + "\n", "", converter("text")


# ---- the kinds -----------------------------------------------------------------


@dataclass
class Item:
    """One mirrored item, as the lock and the mirror header record it, or the reason it was refused, failed or skipped."""

    item: str
    origin: str
    title: str = ""
    version: str = ""
    last_modified: str = ""
    author: str = ""
    etag: str = ""
    last_modified_header: str = ""  # as served, for If-Modified-Since
    redirected_to: str = ""  # the address a redirect led to, when not the origin
    blob: str = ""
    text: str = ""
    converted_by: str = ""
    sha256: str = ""
    command_sha256: str = ""
    command_unchecked: str = ""  # why git could not say the command was committed, empty when it did
    refused: str = ""
    failed: str = ""
    skipped: str = ""


class Context:
    def __init__(self, manifest: Manifest, environ: dict, timeout: int, root: Path | None = None, until: float = 0.0):
        self.manifest = manifest
        self.environ = environ
        self.timeout = timeout
        self.root = root
        self.until = until  # when the run's time limit passes, as a time.monotonic(), or 0 for none
        self.fresher: dict = {}  # (entry id, item id): the validators a server now gives for content that did not change
        self.left: dict = {}  # entry id: {item id: its record, or None}, for the items the time limit left for the next run

    def out_of_time(self) -> bool:
        return bool(self.until) and time.monotonic() >= self.until

    def leave(self, entry: Entry, item_id: str, was: dict | None) -> None:
        """An item the time limit left for the next run, with the record it keeps, if it has one."""
        self.left.setdefault(entry.id, {})[item_id] = was

    def headers(self, entry: Entry) -> dict:
        name, value = entry.auth.value(self.environ)
        return {name: value} if name else {}

    def get(self, url: str, entry: Entry, extra: dict | None = None, accept_304: bool = False) -> Response:
        headers = self.headers(entry)
        credential = bool(headers)
        headers.update(extra or {})
        return http_get(url, headers, self.manifest.allow_private, entry.max_item_bytes, self.timeout, accept_304, self.until, credential)


class Confluence:
    """Listing by CQL on the v1 search path, which Cloud and Data Center both serve, and the body by v2 on Cloud and v1 on Data Center."""

    def __init__(self, ctx: Context, entry: Entry):
        self.ctx, self.entry = ctx, entry
        site = entry.site.rstrip("/")
        self.site = site
        host = urllib.parse.urlsplit(site).hostname or ""
        self.cloud = entry.api == "cloud" or (not entry.api and (host.endswith(".atlassian.net") or host == "api.atlassian.com"))
        self.prefix = site + ("/wiki" if self.cloud and not host == "api.atlassian.com" and "/wiki" not in site else "")
        if host == "api.atlassian.com":
            self.prefix = site + "/wiki"
        self.web = self.prefix
        self.gateway_tried = False

    def api(self, path: str, query: dict | None = None, accept_304: bool = False) -> dict:
        url = self.prefix + path + ("?" + urllib.parse.urlencode(query) if query else "")
        try:
            resp = self.ctx.get(url, self.entry, {"Accept": "application/json"}, accept_304)
        except FetchFailed as e:
            if self.cloud and not self.gateway_tried and str(e).startswith(("401", "403")):
                self.gateway()
                return self.api(path, query, accept_304)
            raise
        try:
            return json.loads(resp.data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise FetchFailed(f"{url} did not return JSON") from e

    def gateway(self) -> None:
        """A scoped token calls Atlassian's gateway, under the site's cloud id, which the site itself tells."""
        self.gateway_tried = True
        resp = http_get(self.site + "/_edge/tenant_info", {}, self.ctx.manifest.allow_private, 10_000, self.ctx.timeout, until=self.ctx.until)
        try:
            cloud_id = json.loads(resp.data.decode("utf-8"))["cloudId"]
        except (UnicodeDecodeError, ValueError, KeyError) as e:
            raise FetchFailed("the site did not tell its cloud id, which a scoped token needs") from e
        if not re.match(r"^[A-Za-z0-9-]+$", cloud_id):
            raise FetchFailed("the cloud id the site gave is not one")
        self.prefix = f"https://api.atlassian.com/ex/confluence/{cloud_id}/wiki"

    def cql(self) -> str:
        s = self.entry.select
        if "cql" in s:
            return str(s["cql"])
        space = f' AND space = "{s["space"]}"' if s.get("space") else ""
        if "label" in s:
            return f'type = page AND label = "{s["label"]}"{space}'
        if "page" in s:
            return f'id = {s["page"]}'
        if "tree" in s:
            return f'(id = {s["tree"]} OR ancestor = {s["tree"]}) AND type = page'
        return f"type = page{space}"

    def listing(self) -> list[dict]:
        """The selector's pages, with the title, version and author the site gives, each title and name as one line a reader sees whole.

        A page of results may hold none and still name a next one. So the
        listing is cut off after a page for each result max_items allows, and
        an answer that always names a next page cannot hold up the run.
        """
        items, start, limit = [], 0, 50
        query = {"cql": self.cql(), "expand": "version", "limit": limit, "start": start}
        for _ in range(self.entry.max_items + 2):
            page = self.api("/rest/api/content/search", query)
            results = page.get("results") or []
            for r in results:
                v = r.get("version") or {}
                by = v.get("by") or {}
                items.append({
                    "id": str(r.get("id", "")), "title": one_line(str(r.get("title", ""))),
                    "version": one_line(str(v.get("number", ""))), "when": utc(str(v.get("when", "") or v.get("createdAt", ""))),
                    "author": one_line(str(by.get("accountId") or by.get("username") or by.get("userKey") or v.get("authorId") or "")),
                    "webui": one_line(str((r.get("_links") or {}).get("webui", ""))),
                })
                if len(items) > self.entry.max_items:
                    return items
            nxt = (page.get("_links") or {}).get("next")
            if nxt:
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(nxt).query)
                query = {k: v[0] for k, v in q.items()}
                query.setdefault("expand", "version")
                continue
            if len(results) < limit:
                return items
            start += limit
            query = {"cql": self.cql(), "expand": "version", "limit": limit, "start": start}
        raise FetchFailed(f"the listing did not end within {self.entry.max_items + 2} pages")

    def body(self, page_id: str) -> tuple[str, dict]:
        if self.cloud:
            page = self.api(f"/api/v2/pages/{page_id}", {"body-format": "storage"})
            return str(((page.get("body") or {}).get("storage") or {}).get("value", "")), page
        page = self.api(f"/rest/api/content/{page_id}", {"expand": "body.storage,version"})
        return str(((page.get("body") or {}).get("storage") or {}).get("value", "")), page

    def origin(self, webui: str, page_id: str) -> str:
        if webui:
            return self.web + webui
        return f"{self.web}/pages/{page_id}"


def run_confluence(ctx: Context, entry: Entry, prior: dict) -> tuple[list[Item], dict]:
    """The items to keep or write, by id, and the records of the items left untouched because unchanged. One page's failure is that page's."""
    c = Confluence(ctx, entry)
    listed = c.listing()
    if len(listed) > entry.max_items:
        raise Refused(f"the selector returns more than max_items ({entry.max_items}); narrow it or raise the cap")
    items, unchanged = [], {}
    for r in listed:
        pid = r["id"]
        if not (pid.isascii() and pid.isdigit()):
            continue
        was = prior.get(pid)
        if was and was.get("status") == "ok" and was.get("version") == r["version"] and r["version"]:
            unchanged[pid] = was
            continue
        if ctx.out_of_time():
            ctx.leave(entry, pid, was)
            continue
        origin = c.origin(r["webui"], pid)
        raw = b""
        try:
            storage, _page = c.body(pid)
            # A body cut inside an emoji holds half a character pair, which
            # UTF-8 cannot write. It becomes a question mark, so one such page
            # does not fail every page of the entry.
            raw = storage.encode("utf-8", "replace")
            text, title, _how = convert(raw, "text/html", "html-markdown", base=origin)
        except OutOfTime:
            ctx.leave(entry, pid, was)
            continue
        except Gone:
            items.append(Item(item=pid, origin=origin, title=r["title"], version="gone"))
            continue
        except Refused as e:
            items.append(Item(item=pid, origin=origin, title=r["title"], refused=str(e)))
            continue
        except FetchFailed as e:
            items.append(Item(item=pid, origin=origin, title=r["title"], failed=str(e)))
            continue
        items.append(Item(
            item=pid, origin=origin, title=r["title"] or title, version=r["version"], last_modified=r["when"],
            author=r["author"] if entry.authors else "", text=text, converted_by=converter("confluence-storage-markdown"),
            sha256=sha256_hex(raw),
        ))
    return items, unchanged


def run_http(ctx: Context, entry: Entry, prior: dict) -> tuple[list[Item], dict]:
    items, unchanged = [], {}
    for url in entry.urls:
        name = slug(PurePosixPath(urllib.parse.urlsplit(url).path).stem or urllib.parse.urlsplit(url).hostname or "page")
        item_id = f"{name}-{sha256_hex(url.encode())[:8]}"
        was = prior.get(item_id) or {}
        if ctx.out_of_time():
            ctx.leave(entry, item_id, was or None)
            continue
        extra = {}
        if was.get("status") == "ok" and was.get("etag"):
            extra["If-None-Match"] = was["etag"]
        if was.get("status") == "ok" and was.get("last_modified_header"):
            extra["If-Modified-Since"] = was["last_modified_header"]
        try:
            resp = ctx.get(url, entry, extra, accept_304=bool(extra))
            if resp.status == 304:
                unchanged[item_id] = was
                continue
            digest = sha256_hex(resp.data)
            if was.get("status") == "ok" and was.get("sha256") == "sha256:" + digest:
                # A server may give new validators for the same bytes, after
                # a deploy or on every answer. Run.commit records them only in
                # a lock that changes anyway.
                fresh = {"etag": resp.headers.get("etag", ""), "last_modified_header": resp.headers.get("last-modified", "")}
                if any(fresh[k] != was.get(k, "") for k in fresh):
                    ctx.fresher[(entry.id, item_id)] = fresh
                unchanged[item_id] = was
                continue
            # A redirect moves the page, so its relative links are read from
            # where it was served, as a browser reads them.
            served = resp.url or url
            text, title, how = convert(resp.data, content_type_of(resp.headers), entry.convert, charset_of(resp.headers), base=served)
            # An empty answer under 200 is what some services send a robot.
            # Written, it would replace the copy with an empty file.
            if not text.strip():
                raise Refused("no text in the page once converted")
        except OutOfTime:
            ctx.leave(entry, item_id, was or None)
            continue
        except Gone:
            items.append(Item(item=item_id, origin=url, title=was.get("title", ""), version="gone"))
            continue
        except Refused as e:
            items.append(Item(item=item_id, origin=url, title=was.get("title", ""), refused=str(e)))
            continue
        except FetchFailed as e:
            items.append(Item(item=item_id, origin=url, title=was.get("title", ""), failed=str(e)))
            continue
        etag = resp.headers.get("etag", "")
        lm = resp.headers.get("last-modified", "")
        # The version is for reading, so it drops a weak ETag's W/ prefix and
        # the quotes. The lock keeps the ETag as served, for If-None-Match.
        version = one_line(re.sub(r"^W/", "", etag).strip('"')) if etag else (utc(lm) if lm else digest[:12])
        items.append(Item(item=item_id, origin=url, title=title or name, version=version, last_modified=utc(lm) if lm else "",
                          etag=etag, last_modified_header=lm, text=text, converted_by=how, sha256=digest,
                          redirected_to=bare_address(served) if bare_address(served) != bare_address(url) else ""))
    return items, unchanged


def git_url_kind(url: str) -> str:
    """https, http, local or other."""
    if url.startswith("https://"):
        return "https"
    if url.startswith("http://"):
        return "http"
    if url.startswith(("file://", "/", "./", "../")):
        return "local"
    return "other"


def passed_through(env: dict) -> dict:
    """The proxy and certificate variables of this process, for a program that fetches."""
    return {name: os.environ[name] for name in PASSED_THROUGH if os.environ.get(name)} | env


@functools.lru_cache(maxsize=None)
def git_version() -> tuple[int, int]:
    """The major and minor version of the git on PATH, read once a run, or (0, 0) when it cannot be read."""
    try:
        out = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return (0, 0)
    found = re.search(r"(\d+)\.(\d+)", out)
    return (int(found[1]), int(found[2])) if found else (0, 0)


def shown_version(version: tuple[int, int]) -> str:
    return f"{version[0]}.{version[1]}" if version != (0, 0) else "of a version this script cannot read"


def ip_literal(host: str) -> bool:
    """Whether a URL's host is an address, which git connects to without resolving it."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def pin_needed(url: str, allow_private: bool) -> bool:
    """Whether git must be held to the addresses checked here: an http(s) address where the manifest refuses private ones."""
    return git_url_kind(url) in ("https", "http") and not allow_private


def git_pin(url: str) -> list[tuple[str, str]]:
    """The configuration that holds git to the addresses checked here: no redirect, the proxy, and the name resolved once.

    Git resolves the name again when it connects, so a name that answers a
    public address to the check and a private one to git (DNS rebinding)
    would pass. http.curloptResolve gives git the checked addresses; git
    reads it from 2.37, and an older git ignores it. A redirect would send
    git to a name it resolves itself, so none is followed.

    Git uses the proxy proxy_for chose, or none, whatever its configuration
    says, and git_env removes no_proxy, so the check and the fetch take the
    same route. Through a proxy that resolves names, curl does not resolve
    the name, so git gets no pin. A name that resolves only at such a proxy
    is sent to it unchecked.
    """
    parts = urllib.parse.urlsplit(url)
    host, port = parts.hostname or "", parts.port or (443 if parts.scheme == "https" else 80)
    if not host.isascii():
        raise Refused(f"{host}: write the host name in ASCII, its xn-- form, so git can be held to the address that was checked")
    proxy = proxy_for(url, git=True)
    config = [(f"http.{url}.followRedirects", "false"), (f"http.{url}.proxy", proxy)]
    try:
        infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    except socket.gaierror as e:
        if proxy_resolves(proxy):
            return config
        raise FetchFailed(f"{host} does not resolve ({e})") from e
    addresses = list(dict.fromkeys(info[4][0] for info in infos))
    for address in addresses:
        if ip_is_private(address):
            raise Refused(f"{host} resolves to {address}, a private or link-local address; allow_private_addresses: true permits it")
    if ip_literal(host) or proxy_resolves(proxy):
        return config  # git does not resolve an address, nor a name the proxy resolves
    found = git_version()
    if found < (2, 37):
        raise FetchFailed(f"git 2.37 or later is needed to hold the fetch to the address that was checked, and this git is {shown_version(found)}")
    pinned = ",".join(f"[{address}]" if ":" in address else address for address in addresses)
    return config + [(f"http.{url}.curloptResolve", f"{host}:{port}:{pinned}")]


def git_env(entry: Entry, ctx: Context, home: Path, pinned: list | tuple = ()) -> dict:
    """A clean environment for git: the protocols the manifest allows, the route git_pin checked, and the credential as configuration scoped to the entry's address, so it is never on the command line and never sent to another host."""
    # The identity is for the reflog of the fetched ref: without one, git
    # looks the user up, which waits seconds on a slow name service.
    #
    # HOME is a folder of the run's own: curl sends the credential of a
    # ~/.netrc default entry to any host, and git 2.31, which predates
    # GIT_CONFIG_GLOBAL and GIT_CONFIG_SYSTEM, reads ~/.gitconfig.
    # GIT_CONFIG_NOSYSTEM keeps every git from reading /etc/gitconfig.
    env = passed_through({"PATH": os.environ.get("PATH", ""), "HOME": str(home), "GIT_TERMINAL_PROMPT": "0",
                          "GIT_CONFIG_GLOBAL": os.environ.get("GIT_CONFIG_GLOBAL", "/dev/null"), "GIT_CONFIG_NOSYSTEM": "1",
                          "GIT_AUTHOR_NAME": "knowledge-ingest", "GIT_AUTHOR_EMAIL": "knowledge-ingest@localhost",
                          "GIT_COMMITTER_NAME": "knowledge-ingest", "GIT_COMMITTER_EMAIL": "knowledge-ingest@localhost",
                          "LC_ALL": "C.UTF-8", "TMPDIR": os.environ.get("TMPDIR", tempfile.gettempdir())})
    if pinned:
        # git_pin named the proxy, or none, and no_proxy would let curl choose again.
        env.pop("no_proxy", None)
        env.pop("NO_PROXY", None)
    config = [("credential.helper", ""), ("protocol.allow", "never"), ("protocol.https.allow", "always")]
    if ctx.manifest.allow_private:
        config += [("protocol.http.allow", "always"), ("protocol.file.allow", "always")]
    config += pinned
    if entry.auth.scheme and git_url_kind(entry.url) in ("https", "http"):
        name, value = entry.auth.value(ctx.environ)
        # On a redirect to another host, curl drops an Authorization header
        # and keeps a header of any other name, so with a credential git
        # follows no redirect, as where git_pin holds it.
        config += [(f"http.{entry.url}.followRedirects", "false"), (f"http.{entry.url}.extraHeader", f"{name}: {value}")]
    env["GIT_CONFIG_COUNT"] = str(len(config))
    for i, (key, value) in enumerate(config):
        env[f"GIT_CONFIG_KEY_{i}"] = key
        env[f"GIT_CONFIG_VALUE_{i}"] = value
    return env


def git_origin(entry: Entry, sha: str, file: str) -> str:
    url = entry.url[:-4] if entry.url.endswith(".git") else entry.url
    parts = urllib.parse.urlsplit(url)
    if parts.hostname == "github.com":
        if url.endswith(".wiki"):
            return f"{url[:-5]}/wiki/{PurePosixPath(file).stem}"
        return f"{url}/blob/{sha}/{file}"
    return f"{entry.url}@{sha}:{file}"


def run_git(ctx: Context, entry: Entry, prior: dict) -> tuple[list[Item], dict]:
    """The ref's commit and its trees, then each chosen file that changed, by its blob id, which the lock records so an unchanged file is never downloaded."""
    if not shutil.which("git"):
        raise FetchFailed("git is not installed")
    # git_env sets git's protocol limits and the credential through
    # GIT_CONFIG_COUNT, which a git older than 2.31 ignores silently.
    found = git_version()
    if found < (2, 31):
        raise FetchFailed(f"git 2.31 or later is needed to read the protocol limits and the credential the ingest sets, "
                          f"and this git is {shown_version(found)}")
    pinned = git_pin(entry.url) if pin_needed(entry.url, ctx.manifest.allow_private) else []
    tmp = Path(tempfile.mkdtemp(prefix="ingest-git-"))
    try:
        env = git_env(entry, ctx, tmp, pinned)  # the fetch's folder is HOME too: it holds no .netrc or .gitconfig
        # Git reads a relative path against the folder it runs in, the fetch's
        # own, so a path the manifest writes that way is read against the root.
        url = str((ctx.root / entry.url).resolve()) if ctx.root and entry.url.startswith(("./", "../")) else entry.url
        try:
            return mirror_git(ctx, entry, prior, env, tmp / "partial", url, partial=True)
        except FilesRefused:
            # The server took the filter and then refused the files by their
            # ids, as one that speaks only git's first protocol does. The
            # ref is fetched again whole, into a folder of its own, since
            # git fetches nothing for a commit it already holds.
            return mirror_git(ctx, entry, prior, env, tmp / "whole", url, partial=False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class FilesRefused(Exception):
    """The server sent a commit's trees and refused its files by their ids."""


def named(rel: str, pattern: str) -> bool:
    """Whether an include or exclude pattern names a file. The pattern is matched against the whole path, where `*` crosses a folder. A pattern with no slash is also matched against the file's name, as a line of .gitignore is, so `draft-*` leaves a draft out of every folder. Letter case counts on every platform."""
    return fnmatch.fnmatchcase(rel, pattern) or ("/" not in pattern and fnmatch.fnmatchcase(rel.rsplit("/", 1)[-1], pattern))


def mirror_git(ctx: Context, entry: Entry, prior: dict, env: dict, repo: Path, url: str, partial: bool) -> tuple[list[Item], dict]:
    """The items of a git entry, fetched into repo: with partial, the commit's trees alone at first, and then only the files that changed."""
    repo.mkdir()

    def git(*args, data=False, stdin=None):
        try:
            done = subprocess.run(["git", "-C", str(repo), *args], env=env, input=stdin, capture_output=True, timeout=capped(600, ctx.until))
        except subprocess.TimeoutExpired as e:
            if ctx.out_of_time():
                raise OutOfTime() from e
            raise FetchFailed(f"git {args[0]} ran past 600 seconds") from e
        if done.returncode != 0:
            err = done.stderr.decode("utf-8", "replace").strip().splitlines()
            raise FetchFailed("git " + args[0] + " failed: " + (err[-1] if err else "no message"))
        return done.stdout if data else done.stdout.decode("utf-8", "replace")

    def start_of(oid: str) -> bytes:
        """The first 8000 bytes of a blob, which say whether it is binary, read without the rest of it."""
        with subprocess.Popen(["git", "-C", str(repo), "cat-file", "blob", oid], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            start = p.stdout.read(8000)
            p.kill()
        return start

    git("init", "-q")
    # A fetch of files by their ids must name no commit the repository
    # holds. A commit it named would tell the server that the commit's files
    # are here too, and the server would send none.
    git("config", "fetch.negotiationAlgorithm", "noop")
    git("remote", "add", "origin", url)
    # Git rewrites an address by any url.<base>.insteadOf it reads, the
    # global configuration's included, and fetches the rewritten one. The
    # pin and the credential are scoped to the address as the manifest
    # writes it, so git would fetch a rewritten address with neither, and
    # resolve its name itself. ls-remote --get-url applies the rewrite
    # without connecting.
    fetched = git("ls-remote", "--get-url", "origin").strip()
    if fetched != url:
        raise Refused(f"git's configuration rewrites {url} to {fetched} (url.<base>.insteadOf), which the address check and the "
                      "credential do not cover; name the address git fetches in the manifest, or remove the rewrite")
    # With the filter the server sends the commit and its trees, and no file
    # until one is asked for. A server that knows no filter sends them all.
    git("fetch", "-q", "--depth", "1", *(["--filter=blob:none"] if partial else []), "origin", entry.ref)
    sha = git("rev-parse", "FETCH_HEAD").strip()
    when = utc(git("log", "-1", "--format=%cI", "FETCH_HEAD").strip())
    spec = ["FETCH_HEAD"] + (["--", entry.path] if entry.path else [])
    blobs = {}
    # ls-tree runs without -l, which would download every file to give its size.
    for line in git("ls-tree", "-r", "-z", *spec, data=True).decode("utf-8", "replace").split("\0"):
        meta, _, name = line.partition("\t")
        fields = meta.split()
        if len(fields) == 3 and fields[1] == "blob" and fields[0] != "120000" and name:  # a symbolic link is not content
            blobs[name] = fields[2]
    include = entry.include or ["*.md"]
    chosen = []
    for f, oid in blobs.items():
        rel = f[len(entry.path) + 1:] if entry.path and f.startswith(entry.path + "/") else f
        if any(named(rel, g) for g in include) and not any(named(rel, g) for g in entry.exclude):
            chosen.append((f, rel, oid))
    if len(chosen) > entry.max_items:
        raise Refused(f"the path holds more than max_items ({entry.max_items}) matching files; narrow include or raise the cap")
    # A file that is not Markdown is mirrored as its name with .md added,
    # which a Markdown file or a folder beside it may already have. That
    # one keeps the name: two files would take turns in it from run to
    # run, and a file and a folder cannot share it.
    markdown = {rel for _, rel, _ in chosen if rel.endswith(".md")}
    folders = {str(p) for _, rel, _ in chosen for p in PurePosixPath(rel).parents}
    too_big = f"over max_item_bytes ({entry.max_item_bytes})"
    items, unchanged, wanted = [], {}, []
    for f, rel, oid in chosen:
        if ".." in PurePosixPath(rel).parts or rel.startswith("/"):
            continue
        item_id = md_name(rel)
        if item_id != rel and (item_id in markdown or item_id in folders):
            beside = "Markdown file" if item_id in markdown else "folder"
            items.append(Item(item=rel, origin=git_origin(entry, sha, f), title=rel, skipped=f"the mirror would give it the name of the {beside} beside it"))
            continue
        was = prior.get(item_id)
        # A binary file, and one refused for its size, is not downloaded again
        # while it, and the cap, stay the same.
        if was and was.get("blob") == oid and (was.get("status") in ("ok", "skipped") or (was.get("status") == "refused" and was.get("reason") == too_big)):
            unchanged[item_id] = was
            continue
        wanted.append((f, rel, oid, item_id, was))
    # The files that changed, GIT_BATCH at a time.
    for start in range(0, len(wanted), GIT_BATCH):
        batch = wanted[start:start + GIT_BATCH]
        try:
            if ctx.out_of_time():
                raise OutOfTime()
            if partial:
                try:
                    git("fetch", "-q", "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin", "origin",
                        stdin="".join(oid + "\n" for _, _, oid, _, _ in batch).encode())
                except FetchFailed as e:
                    raise FilesRefused() from e
        except OutOfTime:
            for _, _, _, item_id, was in wanted[start:]:
                ctx.leave(entry, item_id, was)
            break
        sizes = {}
        for line in git("cat-file", "--batch-check=%(objectname) %(objectsize)", stdin="".join(oid + "\n" for _, _, oid, _, _ in batch).encode()).splitlines():
            oid, _, size = line.partition(" ")
            if size.isdigit():
                sizes[oid] = int(size)
        for f, rel, oid, item_id, was in batch:
            size = sizes.get(oid, 0)
            # Of a file over the cap only the start is read: enough to tell a
            # binary file, which is skipped, from text, which is refused.
            data = git("cat-file", "blob", oid, data=True) if size <= entry.max_item_bytes else start_of(oid)
            if b"\x00" in data[:8000]:
                items.append(Item(item=item_id, origin=git_origin(entry, sha, f), title=rel, blob=oid, skipped="a binary file"))
                continue
            if size > entry.max_item_bytes:
                items.append(Item(item=item_id, origin=git_origin(entry, sha, f), version=sha, title=rel, blob=oid, refused=too_big))
                continue
            digest = sha256_hex(data)
            if was and was.get("status") == "ok" and was.get("sha256") == "sha256:" + digest:
                unchanged[item_id] = dict(was, blob=oid)
                continue
            text = shown(decode(data).replace("\r\n", "\n")).rstrip("\n") + "\n"
            if not rel.endswith(".md"):
                text = fence(text, PurePosixPath(rel).suffix.lstrip(".")) + "\n"
            items.append(Item(item=item_id, origin=git_origin(entry, sha, f), title=rel, version=sha, last_modified=when,
                              blob=oid, text=text, converted_by=converter("git"), sha256=digest))
    return items, unchanged


def kept_out_of_git(root: Path, path: str) -> bool:
    """Whether git ignores a path and tracks nothing there."""
    ignored = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--no-index", "--", path], capture_output=True)
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--", path], capture_output=True, text=True)
    return ignored.returncode == 0 and not tracked.stdout.strip()


def run_command(ctx: Context, entry: Entry, prior: dict, root: Path) -> tuple[list[Item], dict]:
    path = root / entry.command
    if not path.is_file():
        raise Refused(f"{entry.command} is not a file under the repository root")
    # Without a work tree nothing can say the command was committed. It still
    # runs, as portability.md says, and its record says so, so a lock copied
    # back into a repository cannot pass for one written by a checked run.
    unchecked = ""
    if not shutil.which("git"):
        unchecked = "no git was found to say whether the command is committed"
    elif subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode != 0:
        # git also fails inside a repository it will not read, one another
        # user owns for instance. That is no reason to skip the check.
        if any((d / ".git").exists() for d in (root, *root.parents)):
            raise Refused("git cannot read the repository the root is in, so nothing says the command is committed; a command runs only once git can")
        unchecked = "the root is not a git work tree, so nothing says whether the command is committed"
    else:
        tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", entry.command], capture_output=True)
        if tracked.returncode == 0:
            edited = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", entry.command], capture_output=True, text=True)
            if edited.stdout.strip():
                raise Refused(f"{entry.command} has changes git has not committed; a command runs only as committed")
        elif kept_out_of_git(root, ".lokf/ingest.yaml") and kept_out_of_git(root, entry.command):
            # A sidecar kept out of git has no commit to wait for, and the
            # manifest that names the command is as unreviewed as the command.
            # A tracked manifest still needs a tracked command.
            unchecked = "git ignores both the manifest and the command, so nothing says whether the command is committed"
        else:
            raise Refused(f"{entry.command} is not tracked by git; a command runs only once it is committed")
    command_digest = sha256_hex(path.read_bytes())
    env = passed_through({"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "/"), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                          "TMPDIR": os.environ.get("TMPDIR", tempfile.gettempdir()), "KNOWLEDGE_INGEST_ENTRY": entry.id})
    for name in entry.auth.names():
        if name in ctx.environ:
            env[name] = ctx.environ[name]
    if ctx.out_of_time():
        raise OutOfTime()
    # The command leads a process group of its own, so its timeout stops
    # every process it started. Stopped alone, it would leave one it started
    # in the background running, and holding its output open.
    group = hasattr(os, "killpg")
    try:
        with subprocess.Popen([str(path), *entry.args], cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              start_new_session=group) as proc:
            try:
                out, err = proc.communicate(timeout=capped(entry.timeout, ctx.until))
            except subprocess.TimeoutExpired as e:
                if group:
                    with contextlib.suppress(OSError):
                        os.killpg(proc.pid, signal.SIGKILL)
                proc.kill()
                if ctx.out_of_time():
                    raise OutOfTime() from e
                raise FetchFailed(f"the command ran past its timeout ({entry.timeout}s)") from e
    except OSError as e:
        raise FetchFailed(f"the command could not be run ({e.strerror})") from e
    if proc.returncode != 0:
        lines = err.decode("utf-8", "replace").strip().splitlines()
        raise FetchFailed(f"the command exited {proc.returncode}: {lines[-1][:200] if lines else 'no message'}")
    data = out
    if len(data) > entry.max_item_bytes:
        raise Refused(f"the output is over max_item_bytes ({entry.max_item_bytes})")
    digest = sha256_hex(data)
    was = prior.get(entry.id)
    if (was and was.get("status") == "ok" and was.get("sha256") == "sha256:" + digest and was.get("command_sha256") == command_digest
            and was.get("command_unchecked", "") == unchecked):
        return [], {entry.id: was}
    text, title, how = convert(data, "text/plain", entry.convert or "text")
    return [Item(item=entry.id, origin=f"command:{entry.command}", title=title or entry.command, version=digest[:12],
                 text=text, converted_by=how, sha256=digest, command_sha256=command_digest, command_unchecked=unchecked)], {}


# ---- the run -------------------------------------------------------------------


def repository_visibility(root: Path, given: str) -> str:
    if given:
        return given
    env = os.environ.get("KNOWLEDGE_INGEST_VISIBILITY", "")
    if env:
        return env
    if shutil.which("gh"):
        try:
            done = subprocess.run(["gh", "repo", "view", "--json", "visibility", "--jq", ".visibility"], cwd=str(root), capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:  # gh waits on the network behind a proxy it cannot pass
            return "unknown"
        if done.returncode == 0 and done.stdout.strip().lower() in ("public", "private", "internal"):
            return done.stdout.strip().lower()
    return "unknown"


def allowed_here(sensitivity: str, visibility: str) -> str:
    """Empty when the entry may be written where it goes, else the reason it may not."""
    if sensitivity == "public" or sensitivity == "confidential":
        return ""
    if visibility in ("private", "internal"):
        return ""
    if visibility == "public":
        return "internal content is not committed to a public repository; set sensitivity: public on the entry if it may be"
    return "the repository's visibility is unknown, so internal content is not committed; pass --visibility private or public"


def cache_exposed(root: Path) -> str:
    """Empty when git would commit nothing a confidential entry writes, its copies and their records, else the reason the entry is refused. A root outside git commits nothing."""
    if not shutil.which("git") or subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode != 0:
        return ""
    # check-ignore reads the ignore rules for a path that need not exist. It
    # exits 1 when no rule ignores the path, and 128 when it cannot tell, and
    # either refuses the entry.
    for path, what in ((CACHE + "/probe", f"{CACHE}/, where a confidential copy goes"), (CACHE_LOCK, f"{CACHE_LOCK}, where a confidential copy's record goes")):
        if subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--no-index", path], capture_output=True).returncode != 0:
            return f"git does not ignore {what}; add .cache/ to .lokf/.gitignore, as the sidecar's template does"
    if subprocess.run(["git", "-C", str(root), "ls-files", "--", CACHE + "/", CACHE_LOCK], capture_output=True, text=True).stdout.strip():
        return f"git tracks files under {CACHE}/ or {CACHE_LOCK}; remove them with git rm --cached before a confidential entry runs"
    return ""


def settings_digest(entry: Entry) -> str:
    """A digest of what shapes a mirror file besides its source: the entry's settings for its header and its conversion, and the converters' versions."""
    shaping = {"authors": entry.authors, "license": entry.license, "convert": entry.convert, "converters": CONVERTERS}
    return "sha256:" + sha256_hex(json.dumps(shaping, sort_keys=True).encode("utf-8"))[:16]


def mirror_file_digest(path: Path) -> str:
    """The digest of a mirror file's bytes, or "" when it cannot be read."""
    try:
        return "sha256:" + sha256_hex(path.read_bytes())
    except OSError:
        return ""


def mirrored_as_written(root: Path, record: dict) -> bool:
    """Whether the file an item's record names is there, as the ingest wrote it. A record from before the digest was kept cannot say, so its file is written again, with the digest."""
    path = root / str(record.get("path", ""))
    if not path.is_file() or not record.get("mirror_sha256"):
        return False
    return mirror_file_digest(path) == record["mirror_sha256"]


# The header mirror_header writes, up to the text: its frontmatter, then the comment and a blank line.
MIRROR_HEADER = re.compile(r"\A---\n(.*?)\n---\n<!-- A mirror of [^\n]* -->\n\n", re.S)


def mirror_header(entry: Entry, record: dict, converted_by: str) -> str:
    """The header a mirror file opens with, from the item's lock record."""
    fm = {"origin": record.get("origin", ""), "title": record.get("title", ""), "ingest": entry.id, "kind": entry.kind,
          "version": str(record.get("version", "")), "sha256": record["sha256"], "retrieved_at": record["retrieved_at"], "converted_by": converted_by}
    for key in ("redirected_to", "last_modified", "author", "command_unchecked"):
        if record.get(key):
            fm[key] = record[key]
    if entry.license:
        fm["license"] = entry.license
    order = ["origin", "redirected_to", "title", "ingest", "kind", "version", "last_modified", "author", "sha256", "retrieved_at", "converted_by", "command_unchecked", "license"]
    lines = ["---"]
    for key in order:
        if key in fm:
            lines.append(yaml.dump({key: fm[key]}, Dumper=Dumper, allow_unicode=True, width=10_000, default_flow_style=False).rstrip("\n"))
    lines.append("---")
    lines.append(f"<!-- A mirror of {fm['origin']}, kept by the ingest. Edit the source, not this file: the next run writes it again. -->")
    return "\n".join(lines) + "\n\n"


def frontmatter_of(path: Path) -> dict:
    """The frontmatter of a bundle file as a mapping, or an empty one."""
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    try:
        fm = yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        return {}
    return fm if isinstance(fm, dict) else {}


def cited_paths(root: Path) -> set:
    """Every path a concept names in resource or sources, relative to the root, with a fragment cut off.

    An exclusion cites nothing: a concept that excludes a mirror file does
    not keep it once its item is gone or unlisted.
    """
    out = set()
    knowledge = root / ".lokf" / "knowledge"
    if not knowledge.is_dir():
        return out
    for md in knowledge.rglob("*.md"):
        if any(part.startswith(".") for part in md.relative_to(knowledge).parts):
            continue
        fm = frontmatter_of(md)
        values = [fm.get("resource")]
        for s in fm.get("sources") or []:
            if isinstance(s, dict):
                values.append(s.get("resource"))
        for v in values:
            if isinstance(v, str) and "://" not in v and not v.startswith("/"):
                v = v.split("#", 1)[0]
                out.add((v[2:] if v.startswith("./") else v).rstrip("/"))
    return out


COUNTS = ("fetched", "restored", "unchanged", "gone", "unlisted", "failed", "refused", "skipped", "not reached")
# What each kind compares, beside the digest, to keep an item's record as it is.
KEPT_BY = {"confluence": ("version",), "http": (), "git": (), "command": ("command_sha256", "command_unchecked")}


def refresh(record: dict, fresh: dict) -> None:
    """Put a server's new validators in an item's record, and drop one the server no longer gives."""
    for key, value in fresh.items():
        if value:
            record[key] = value
        else:
            record.pop(key, None)


class Run:
    def __init__(self, args, root: Path, manifest: Manifest, lock: dict, visibility: str, environ: dict, cache_lock: dict | None = None):
        self.args, self.root, self.manifest, self.lock, self.visibility = args, root, manifest, lock, visibility
        self.cache_lock = cache_lock if cache_lock is not None else {"ingest_lock_version": LOCK_VERSION, "entries": {}}
        self.now = now_utc(args.now)
        self.ctx = Context(manifest, environ, args.timeout, root, time.monotonic() + args.time_limit * 60 if args.time_limit else 0.0)
        self.summary: list[str] = []
        self.failed = 0
        self.writes: list[tuple[Path, str]] = []
        self.removals: list[Path] = []
        self.exposed: str | None = None
        self.settled: set = set()  # the confidential entries that ran to an end, whose committed line this run writes

    def mirror_root(self, entry: Entry) -> Path:
        if entry.sensitivity == "confidential":
            return self.root / CACHE
        return self.root / self.manifest.mirror

    def book(self, entry: Entry) -> dict:
        """The lock that holds an entry's item records: the cache's for a confidential entry, unless it sets lock_details, else the committed one."""
        return self.cache_lock if entry.local_lock else self.lock

    def records(self, entry: Entry) -> dict:
        """An entry's item records, from both locks, with those of the lock that holds them first. An entry that has not run since its
        sensitivity or lock_details changed keeps some in the other lock, and its files where they were."""
        other = self.cache_lock if self.book(entry) is self.lock else self.lock
        merged = dict((other["entries"].get(entry.id) or {}).get("items") or {})
        merged.update((self.book(entry)["entries"].get(entry.id) or {}).get("items") or {})
        return merged

    def cache_exposed(self) -> str:
        """cache_exposed's answer for this root, asked once a run."""
        if self.exposed is None:
            self.exposed = cache_exposed(self.root)
        return self.exposed

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def within(self, path: str, folder: Path) -> bool:
        """Whether a path the lock records lies in the folder, with each symbolic link on the way followed."""
        try:
            (self.root / path).resolve().relative_to(folder)
        except ValueError:
            return False
        return True

    def removable(self, path: str) -> bool:
        """Whether the run may remove a file the lock names: only one inside either mirror, whatever else the lock says."""
        return any(self.within(path, mirror) for mirror in (self.root / self.manifest.mirror, self.root / CACHE))

    def entry_mirror_size(self, prior: dict) -> int:
        return sum(int(v.get("bytes", 0) or 0) for v in prior.values() if v.get("status") == "ok")

    def total_mirror_size(self) -> int:
        """The mirror's bytes, the cache's included, over the entries the manifest names: one that left it is removed by this run, so it frees its bytes now."""
        return sum(self.entry_mirror_size(self.records(e)) for e in self.manifest.entries)

    def run_entry(self, entry: Entry) -> None:
        book = self.book(entry)
        other = self.cache_lock if book is self.lock else self.lock
        shown = discreet if entry.local_lock else str
        counts = dict.fromkeys(COUNTS, 0)
        why = allowed_here(entry.sensitivity, self.visibility)
        if not why and entry.sensitivity == "confidential":
            why = self.cache_exposed()
        if why:
            # An entry refused before any fetch keeps its records where they
            # are, and the committed lock says why.
            book["entries"].setdefault(entry.id, {"status": "ok", "items": {}}).update({"status": "refused", "reason": why})
            if book is self.cache_lock:
                self.lock["entries"].setdefault(entry.id, {}).update({"status": "refused", "reason": discreet(why)})
            self.failed += 1
            self.summary.append(f"- {entry.id} ({entry.describe()}): refused, {shown(why)}")
            return
        # Records the other lock holds join this lock's once the entry has run.
        # Nothing changes before then, so an entry the time limit stops keeps
        # both locks and its files as they were.
        prior = self.records(entry)
        folder = self.mirror_root(entry) / entry.id
        # The sensitivity picks the folder, so after a change the entry's files
        # are in the other mirror. Each is removed there, its record dropped,
        # and a current one fetched again into this folder: an entry made
        # confidential leaves the committed mirror.
        moved = [i for i, was in prior.items() if was.get("path") and not self.within(str(was["path"]), folder)]
        elsewhere = [self.root / str(prior[i]["path"]) for i in moved if self.removable(str(prior[i]["path"]))]
        for i in moved:
            del prior[i]
        # A file the lock calls current that fails mirrored_as_written is
        # passed to the kind as if new, so it is fetched and written again.
        lost = {i for i, was in prior.items() if was.get("status") == "ok" and was.get("path") and not mirrored_as_written(self.root, was)}
        present = {i: was for i, was in prior.items() if i not in lost}
        # A file's header and Markdown follow the entry's settings and the
        # converters too. When they changed, every item is fetched and
        # converted again, so that authors: false or a new converter reaches a
        # page that has not changed, and each file whose text then differs is
        # written. rewrite_headers serves a gone or unlisted source. An entry
        # recorded before this digest was kept has none stored, and its items
        # have no file digest either, so they are written again anyway.
        settings = settings_digest(entry)
        stored = [(lock["entries"].get(entry.id) or {}).get("settings") for lock in (book, other)]
        stored = next((d for d in stored if d), "")
        if stored and stored != settings:
            present = {}
        failure = None
        try:
            if entry.kind == "confluence":
                items, unchanged = run_confluence(self.ctx, entry, present)
            elif entry.kind == "http":
                items, unchanged = run_http(self.ctx, entry, present)
            elif entry.kind == "git":
                items, unchanged = run_git(self.ctx, entry, present)
            else:
                items, unchanged = run_command(self.ctx, entry, present, self.root)
        except OutOfTime:
            self.summary.append(f"- {entry.id} ({entry.describe()}): stopped, the run's time limit passed while it ran, so its records wait "
                                "for the next run as they were")
            return
        except Refused as e:
            failure = ("refused", str(e))
        except (FetchFailed, Gone) as e:
            failure = ("failed", str(e))
        except Exception as e:  # noqa: BLE001 - a surprise in one entry is recorded there, and the run goes on
            failure = ("failed", f"an error this script did not expect, {type(e).__name__}: {' '.join(str(e).split())[:200]}")
        record = book["entries"].setdefault(entry.id, {"status": "ok", "items": {}})
        other["entries"].pop(entry.id, None)
        # The digest moves with the records, so that a failure, or a stop at
        # the time limit, still leaves the next run to write every item again.
        if stored:
            record.setdefault("settings", stored)
        self.removals += elsewhere
        if book is self.cache_lock:
            self.settled.add(entry.id)
        if moved:
            n = len(moved)
            self.summary.append(f"- {entry.id}: its sensitivity puts its files in {self.rel(folder)}/, so {n} file{'s' if n != 1 else ''} "
                                f"elsewhere {'are' if n != 1 else 'is'} removed")
        if failure:
            status, reason = failure
            record.update({"status": status, "reason": reason, "items": prior})
            self.failed += 1
            self.summary.append(f"- {entry.id} ({entry.describe()}): {status}, {shown(reason)}")
            return
        record["status"] = "ok"
        record.pop("reason", None)
        # Items the time limit left were written under the old settings, so
        # the old digest stays until a run reaches every item.
        if not self.ctx.left.get(entry.id):
            record["settings"] = settings
        new_items: dict = {}
        skipped: list[tuple[str, str]] = []
        shrunk: list[tuple[str, int, int]] = []
        total = self.total_mirror_size() - self.entry_mirror_size(self.records(entry))
        for item_id, was in unchanged.items():
            fresh = self.ctx.fresher.get((entry.id, item_id))
            if fresh and book is self.cache_lock:
                refresh(was, fresh)  # a lock git never sees takes them at once
            new_items[item_id] = was
            status = str(was.get("status", "ok"))
            counts[status if status in ("refused", "skipped") else "unchanged"] += 1
            total += int(was.get("bytes", 0) or 0) if status == "ok" else 0
        # An item the time limit left keeps the record it had, one whose file
        # was lost included, and one it never had waits for the next run.
        for item_id, was in self.ctx.left.get(entry.id, {}).items():
            was = was or prior.get(item_id)
            if was:
                new_items[item_id] = was
                total += int(was.get("bytes", 0) or 0) if was.get("status") == "ok" else 0
            counts["not reached"] += 1
        for it in items:
            was = prior.get(it.item) or {}
            # A binary file, and one refused for its size, keeps the blob id it
            # was skipped or refused at, so mirror_git does not download it
            # again while it stays so. A file skipped for its name needs no
            # record. A mirrored file that is binary now is unlisted, so its
            # copy waits for --prune, as any unlisted copy does.
            blob = {"blob": it.blob} if it.blob else {}
            if it.skipped and it.blob and was.get("path"):
                new_items[it.item] = dict(was, status="unlisted", since=self.away_since(was), reason=f"{it.skipped} now")
                counts["unlisted"] += 1
                continue
            if it.skipped:
                counts["skipped"] += 1
                if it.blob:
                    new_items[it.item] = {"status": "skipped", "reason": it.skipped, "origin": it.origin, "title": it.title, **blob}
                else:
                    skipped.append((it.item, it.skipped))
                continue
            if it.refused:
                new_items[it.item] = dict(was, status="refused", reason=it.refused, origin=it.origin, title=it.title, **blob)
                counts["refused"] += 1
                continue
            if it.failed:
                new_items[it.item] = dict(was, status="failed", reason=it.failed, origin=it.origin, title=it.title)
                counts["failed"] += 1
                continue
            if it.version == "gone":
                new_items[it.item] = dict(was, status="gone", origin=it.origin, since=self.away_since(was))
                new_items[it.item].pop("reason", None)  # the reason of a failed or refused run before, which this status does not carry
                counts["gone"] += 1
                continue
            # The folder is the resolved root and the names below it, so a path
            # that leaves it, by `..` or by a symbolic link the repository
            # holds, such as the entry's folder linked elsewhere, is refused.
            # A name the workflow would not publish is spelled plain.
            target = (folder / publishable(md_name(it.item))).resolve()
            try:
                target.relative_to(folder)
            except ValueError:
                new_items[it.item] = dict(was, status="refused", reason="a path outside the entry's folder", origin=it.origin)
                counts["refused"] += 1
                continue
            if target.suffix != ".md" or "\n" in it.item or any(unicodedata.category(c) in ("Cc", "Cf") or IGNORABLE.match(c) for c in it.item):
                new_items[it.item] = dict(was, status="refused", reason="a name this script does not write", origin=it.origin)
                counts["refused"] += 1
                continue
            # The caps count the Markdown the mirror holds, which can outgrow the
            # body fetched: links made absolute, or a PDF's compressed text.
            written = len(it.text.encode("utf-8"))
            if written > entry.max_item_bytes:
                reason = f"the Markdown is over max_item_bytes ({entry.max_item_bytes})"
                new_items[it.item] = dict(was, status="refused", reason=reason, origin=it.origin)
                counts["refused"] += 1
                continue
            if total + written > self.manifest.max_total_bytes:
                reason = f"the mirror would pass max_total_bytes ({self.manifest.max_total_bytes})"
                new_items[it.item] = dict(was, status="refused", reason=reason, origin=it.origin)
                counts["refused"] += 1
                continue
            total += written
            # A service may answer a robot with a block page under 200, which
            # no rule tells from the page. Such a page is short, so one that
            # lost over half its text is named in the summary for the person
            # who reviews the run, and is written as any other.
            held = int(was.get("bytes", 0) or 0) if was.get("path") else 0
            if entry.kind == "http" and written * 2 < held:
                shrunk.append((it.item, written, held))
            # An item fetched with the bytes its record names keeps the record,
            # as an unchanged one does: its retrieval time says when those
            # bytes were first fetched. So a checkout without the confidential
            # cache, or a file deleted by hand, changes no line of the lock and
            # no byte of the file, even after a commit or a validator moved.
            # The same holds for a page that answers again after a failed run,
            # and for one fetched again because the entry's settings changed.
            same = bool(was.get("sha256") == "sha256:" + it.sha256 and was.get("retrieved_at")
                        and all(str(was.get(key, "")) == str(getattr(it, key)) for key in KEPT_BY[entry.kind]))
            by = it.converted_by
            holds = None
            if same:
                lock_item = dict(was, status="ok", path=self.rel(target), bytes=written, title=it.title)
                for key in ("reason", "since"):
                    lock_item.pop(key, None)
                # Only what the entry's settings decide follows them.
                if it.author:
                    lock_item["author"] = it.author
                else:
                    lock_item.pop("author", None)
                # A lock that changes anyway takes the server's new validators.
                if entry.kind == "http" and it.item not in lost:
                    refresh(lock_item, {"etag": it.etag, "last_modified_header": it.last_modified_header})
                # A converter under a new number that writes the text the file
                # holds leaves the file as it is, with the converter it names.
                # A file that moves is a source that moved, for every concept
                # a person confirmed against it.
                if was.get("path") == self.rel(target) and mirrored_as_written(self.root, was):
                    holds = target.read_text(encoding="utf-8")
                    m = MIRROR_HEADER.match(holds)
                    named = re.search(r"^converted_by: (\S+)$", m.group(1), re.M) if m else None
                    if named and holds[m.end():] == it.text and named.group(1).split("/")[0] == by.split("/")[0]:
                        by = named.group(1)
            else:
                lock_item = {"path": self.rel(target), "origin": it.origin, "title": it.title, "version": str(it.version),
                             "sha256": "sha256:" + it.sha256, "bytes": written, "retrieved_at": self.now, "status": "ok"}
                for key in ("last_modified", "author", "etag", "blob", "last_modified_header", "redirected_to", "command_sha256", "command_unchecked"):
                    if getattr(it, key):
                        lock_item[key] = getattr(it, key)
            text = mirror_header(entry, lock_item, by) + it.text
            # The digest of the file as written, so that a hand edit is noticed.
            lock_item["mirror_sha256"] = "sha256:" + sha256_hex(text.encode("utf-8"))
            new_items[it.item] = lock_item
            if text == holds:
                counts["unchanged"] += 1
                continue
            counts["restored" if it.item in lost else "fetched"] += 1
            self.writes.append((target, text))
        for item_id, was in prior.items():
            # A file no longer listed is unlisted, and one that was skipped needs its record no more.
            if item_id not in new_items and was.get("status") != "skipped":
                new_items[item_id] = dict(was, status="unlisted", since=self.away_since(was))
                new_items[item_id].pop("reason", None)
                counts["unlisted"] += 1
        rewritten = self.rewrite_headers(entry, new_items, folder) if stored and stored != settings else 0
        record["items"] = new_items
        parts = [f"{v} {k}" for k, v in counts.items() if v]
        self.summary.append(f"- {entry.id} ({entry.describe()}): " + (", ".join(parts) if parts else "nothing listed"))
        if counts["not reached"]:
            n = counts["not reached"]
            self.summary.append(f"  - {n} item{'s' if n != 1 else ''}: not reached, the run's time limit passed first, so "
                                f"{'they wait' if n != 1 else 'it waits'} for the next run")
        if rewritten:
            self.summary.append(f"  - {rewritten} item{'s' if rewritten != 1 else ''}: not fetched, so only "
                                f"{'their headers were' if rewritten != 1 else 'its header was'} written again for the entry's new settings")
        for item_id, it in sorted(new_items.items()):
            if it.get("status") == "ok" and it.get("command_unchecked"):
                self.summary.append(f"  - {item_id}: ran unchecked, {it['command_unchecked']}")
        if shrunk and entry.local_lock:
            n = len(shrunk)
            self.summary.append(f"  - {n} item{'s' if n != 1 else ''}: fetched with under half the text of {'their' if n != 1 else 'its'} last copy")
        elif shrunk:
            self.summary.extend(f"  - {item_id}: fetched with under half the text of its last copy ({now} bytes, after {before})"
                                for item_id, now, before in sorted(shrunk))
        problems = [(item_id, it) for item_id, it in sorted(new_items.items()) if it.get("status") in ("refused", "failed", "gone", "unlisted", "skipped")]
        if entry.local_lock:
            # The summary is the pull request's body, so a confidential
            # entry's lines count its items, name none, and cut each address
            # in a reason to its site.
            tally = Counter((str(it["status"]), discreet(str(it.get("reason") or ""))) for _, it in problems)
            tally.update(("skipped", reason) for _, reason in skipped)
            for (status, reason), n in sorted(tally.items()):
                self.summary.append(f"  - {n} item{'s' if n != 1 else ''}: {status}" + (f", {reason}" if reason else ""))
        else:
            for item_id, it in problems:
                reason = f", {it['reason']}" if it.get("reason") else ""
                since = f" since {it['since'][:10]}" if it.get("since") and it["status"] in ("gone", "unlisted") else ""
                self.summary.append(f"  - {item_id}: {it['status']}{since}{reason}")
            self.summary.extend(f"  - {item_id}: skipped, {reason}" for item_id, reason in skipped)
        if counts["failed"] or counts["refused"]:
            self.failed += 1

    def rewrite_headers(self, entry: Entry, items: dict, folder: Path) -> int:
        """Write the header again, from its record and the entry's settings, of each file whose item this run did not fetch; how many.

        A gone or unlisted source cannot be fetched, and a refused or failed
        one may stay so. After a change of settings only the header of such a
        file follows: authors: false takes the author out of the record and
        the file, and a new license goes in. The body, and the converter the
        header names, stay as they were.
        """
        n = 0
        for was in items.values():
            if was.get("status") == "ok":
                continue
            if not entry.authors:
                was.pop("author", None)
            path = str(was.get("path") or "")
            if not path or not was.get("sha256") or not was.get("retrieved_at") or not self.within(path, folder):
                continue
            target = self.root / path
            try:
                old = target.read_text(encoding="utf-8")
                m = MIRROR_HEADER.match(old)
                head = yaml.safe_load(m.group(1)) if m else None
            except (OSError, UnicodeDecodeError, yaml.YAMLError):
                continue
            if not isinstance(head, dict):
                continue
            text = mirror_header(entry, was, str(head.get("converted_by") or "")) + old[m.end():]
            if text != old:
                was["mirror_sha256"] = "sha256:" + sha256_hex(text.encode("utf-8"))
                self.writes.append((target, text))
                n += 1
        return n

    def away_since(self, was: dict) -> str:
        """When the item first went gone or unlisted: kept from the lock while it stays away, else this run."""
        return str(was.get("since") or self.now) if was.get("status") in ("gone", "unlisted") else self.now

    def prune(self) -> None:
        """Remove a gone or unlisted file no concept cites, once an earlier run recorded it so: the pull request shows the status one week and the removal the next."""
        cited = cited_paths(self.root)
        for book in (self.lock, self.cache_lock):
            for eid, record in book["entries"].items():
                for item_id in list(record.get("items", {})):
                    it = record["items"][item_id]
                    if it.get("status") not in ("gone", "unlisted"):
                        continue
                    path = it.get("path", "")
                    # A line about a confidential copy names no path, since the summary is the pull request's body.
                    shown_path = "a confidential copy" if book is self.cache_lock else path
                    if path and not self.removable(str(path)):
                        self.summary.append(f"- {eid}: the lock names {shown_path}, outside the mirror, so it stays")
                        continue
                    if path in cited:
                        self.summary.append(f"- {eid}: {shown_path} is {it['status']} and a concept still cites it, so it stays")
                        continue
                    if str(it.get("since", "")) >= self.now:
                        self.summary.append(f"- {eid}: {shown_path} went {it['status']} on this run, so it stays until the next")
                        continue
                    if path:
                        self.removals.append(self.root / path)
                    del record["items"][item_id]
                    self.summary.append(f"- {eid}: {shown_path} was {it['status']} since {str(it.get('since', ''))[:10] or 'an earlier run'} "
                                        "and no concept cites it; removed")

    def commit(self, lock_path: Path, cache_path: Path) -> bool:
        """Write the mirror files and both locks, or say what would be written. True when anything changed, or would have under --dry-run."""
        changed = False
        for path, text in self.writes:
            if path.is_file() and path.read_text(encoding="utf-8") == text:
                continue
            changed = True
            if not self.args.dry_run:
                path.parent.mkdir(parents=True, exist_ok=True)
                write_text(path, text)
        named = {e.id for e in self.manifest.entries}
        for book in (self.lock, self.cache_lock):
            left = [eid for eid in book["entries"] if eid not in named]
            cited = cited_paths(self.root) if left and book is self.lock else set()
            for eid in left:
                record = book["entries"].pop(eid)
                paths = [str(it.get("path", "")) for _, it in sorted(record.get("items", {}).items()) if it.get("path")]
                if book is self.cache_lock:
                    # The summary names no confidential copy.
                    gone = [p for p in paths if self.removable(p)]
                    self.removals += [self.root / p for p in gone]
                    if gone:
                        self.summary.append(f"- {eid}: no longer in the manifest, so its {len(gone)} confidential "
                                            f"cop{'ies are' if len(gone) != 1 else 'y is'} removed")
                    continue
                for path in paths:
                    if not self.removable(path):
                        self.summary.append(f"- {eid}: no longer in the manifest, and the lock names {path}, outside the mirror, so it stays")
                        continue
                    self.removals.append(self.root / path)
                    note = ", and a concept still cites it, so the work list will name its source as gone" if path in cited else ""
                    self.summary.append(f"- {eid}: no longer in the manifest, so {path} is removed{note}")
                if not record.get("items"):
                    self.summary.append(f"- {eid}: no longer in the manifest, so its record is dropped")
        # The committed lock's line for a confidential entry that ran holds its
        # status and reason only. An entry that did not run keeps its line as
        # it was, records from before included, until it does.
        for eid in sorted(self.settled):
            record = self.cache_lock["entries"].get(eid) or {}
            self.lock["entries"][eid] = {key: discreet(str(record[key])) if key == "reason" else record[key] for key in ("status", "reason") if key in record}
        for path in self.removals:
            if path.is_file():
                changed = True
                if not self.args.dry_run:
                    path.unlink()
                    parent = path.parent
                    while parent != self.root and parent.is_dir() and not any(parent.iterdir()):
                        parent.rmdir()
                        parent = parent.parent
        before = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
        text = to_yaml(self.lock)
        if self.ctx.fresher and text != before:
            # The lock changes anyway, so it takes the new validators too.
            for (eid, item_id), fresh in self.ctx.fresher.items():
                it = ((self.lock["entries"].get(eid) or {}).get("items") or {}).get(item_id)
                if it and it.get("status") == "ok":
                    refresh(it, fresh)
            text = to_yaml(self.lock)
        if text != before:
            changed = True
            if not self.args.dry_run:
                lock_path.parent.mkdir(parents=True, exist_ok=True)
                write_text(lock_path, text)
        # The cache's lock is written only where git ignores it, and only once
        # it holds a record.
        if self.cache_lock["entries"] or cache_path.is_file():
            text = to_yaml(self.cache_lock)
            if (not cache_path.is_file() or cache_path.read_text(encoding="utf-8") != text) and not self.cache_exposed():
                changed = True
                if not self.args.dry_run:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    write_text(cache_path, text)
        return changed


def status_line(root: Path, manifest_path: Path, lock_path: Path, environ: dict) -> str:
    if not manifest_path.is_file():
        return "ingest: no .lokf/ingest.yaml, so no source outside the repository is mirrored"
    try:
        manifest = read_manifest(manifest_path)
    except Stop as e:
        return f"ingest: .lokf/ingest.yaml cannot be read ({e})"
    names = sorted({n for e in manifest.entries for n in e.auth.names()})
    present = [n for n in names if environ.get(n)]
    absent = [n for n in names if not environ.get(n)]
    files, newest, missing, older, edited, away, named = 0, "", 0, 0, 0, 0, set()
    try:
        books = [read_lock(lock_path), read_cache_lock(root / CACHE_LOCK)]
    except Stop:
        books = []
    for lock in books:
        for record in lock["entries"].values():
            for it in record.get("items", {}).values():
                path = str(it.get("path", ""))
                named.add(path)
                if it.get("status") == "ok":
                    files += 1
                    newest = max(newest, str(it.get("retrieved_at", "")))
                    if path and not (root / path).is_file():
                        missing += 1
                    elif path and not it.get("mirror_sha256"):
                        older += 1
                    elif path and not mirrored_as_written(root, it):
                        edited += 1
                elif it.get("status") in ("gone", "unlisted"):
                    away += 1
    mirror = root / MIRROR
    stray = sum(1 for f in mirror.rglob("*") if f.is_file() and f.relative_to(root).as_posix() not in named) if mirror.is_dir() else 0
    parts = [f"{len(manifest.entries)} entries in .lokf/ingest.yaml", f"{files} mirrored files" + (f", newest {newest[:10]}" if newest else ", no lock yet")]
    if missing:
        parts.append(f"{missing} missing from the mirror, which a run restores")
    if older:
        parts.append(f"{older} written before the lock kept their digest, which a run writes again")
    if edited:
        parts.append(f"{edited} edited since the ingest wrote them, which a run writes again")
    if stray:
        parts.append(f"{stray} files in the mirror the lock does not name")
    if away:
        parts.append(f"{away} gone or unlisted, which --prune removes once no concept cites them")
    if present:
        parts.append("tokens present: " + ", ".join(present))
    if absent:
        parts.append("tokens absent: " + ", ".join(absent))
    # The run refuses an older git (run_git, git_pin), so the preflight warns
    # first: every git entry needs 2.31, and one that git_pin holds to a
    # checked address, a host name that no proxy resolves, needs 2.37.
    gits = [e.id for e in manifest.entries if e.kind == "git" and not e.disabled]
    pinned = [e.id for e in manifest.entries if e.kind == "git" and not e.disabled and pin_needed(e.url, manifest.allow_private)
              and not ip_literal(urllib.parse.urlsplit(e.url).hostname or "") and not proxy_resolves(proxy_for(e.url, git=True))]
    if gits and shutil.which("git"):
        found = git_version()
        if found < (2, 31):
            parts.append(f"this git is {shown_version(found)}, and every git entry needs 2.31 or later: {', '.join(gits)}")
        elif pinned and found < (2, 37):
            parts.append(f"this git is {shown_version(found)}, and a git entry that names a host needs 2.37 or later: {', '.join(pinned)}")
    return "ingest: " + "; ".join(parts)


COMMIT_IN_ORIGIN = re.compile(r"(/blob/|@)[0-9a-f]{40}(?:[0-9a-f]{24})?(?=[/:])")


def origin_key(origin) -> str:
    """An origin without the commit git_origin puts in it, which moves with every commit to the ref."""
    return COMMIT_IN_ORIGIN.sub(r"\1", str(origin), count=1)


def reference_owners(folder: Path) -> dict:
    """The Reference concepts a patch wrote before, by the mirror path of the ingest's source entry and by the origin each names as its resource.

    A confidential entry's concept names no mirror path, so it is found only
    by its origin, and a git origin is compared without its commit.
    """
    owners: dict = {}
    if not folder.is_dir():
        return owners
    for path in sorted(folder.glob("*.md")):
        fm = frontmatter_of(path)
        if fm.get("type") != "Reference":
            continue
        name = f"references/{path.name}"
        for source in fm.get("sources") or []:
            if isinstance(source, dict) and str(source.get("title", "")).endswith(", mirrored by the ingest") and source.get("resource"):
                owners.setdefault(str(source["resource"]), name)
        if fm.get("resource"):
            owners.setdefault(origin_key(fm["resource"]), name)
    return owners


def write_patch(root: Path, manifest: Manifest, lock: dict, patch_path: Path, cache_lock: dict | None = None) -> int:
    """Reference concepts for the entries that ask for them, as operations for the pen; how many."""
    if patch_path.exists():
        raise Stop(f"{patch_path} exists; apply or remove it first")
    index = root / ".lokf" / "knowledge" / "index.md"
    base_iri = str(frontmatter_of(index).get("base_iri") or "") if index.is_file() else ""
    ops, used = [], set()
    owners = reference_owners(root / ".lokf" / "knowledge" / "references")
    claimed = set(owners.values())
    for entry in manifest.entries:
        if not entry.reference:
            continue
        # A confidential entry's records are in the cache's lock, unless it sets lock_details.
        book = cache_lock if entry.local_lock and cache_lock is not None else lock
        record = book["entries"].get(entry.id) or {}
        committed = entry.sensitivity != "confidential"
        for item_id, it in sorted(record.get("items", {}).items()):
            if it.get("status") != "ok":
                continue
            # An item keeps the concept that already names its copy or its
            # origin. A new item takes the concept its name slugs to, unless
            # another item has that concept or takes it in this patch.
            concept = owners.get(str(it.get("path", ""))) or owners.get(origin_key(it.get("origin", "")))
            if not concept or concept in used:
                stem = item_id[:-3] if item_id.endswith(".md") else item_id
                concept = f"references/{entry.id}-{slug(stem)}.md"
                if concept in used or concept in claimed:  # two items whose names slug alike
                    concept = f"references/{entry.id}-{slug(stem)[:50]}-{sha256_hex(item_id.encode())[:8]}.md"
            used.add(concept)
            # The pen refuses a square bracket in a title and then applies
            # nothing, so the concept, its description and its log line take
            # round brackets. The mirror keeps the source's title.
            title = str(it.get("title") or item_id).replace("[", "(").replace("]", ")")
            version = str(it.get("version", ""))
            when = str(it.get("last_modified") or it.get("retrieved_at", ""))[:10]
            source = {"resource": it["path"], "title": f"{title}, mirrored by the ingest"}
            if it.get("last_modified"):
                source["last_modified"] = it["last_modified"]
            if entry.owner:
                source["author"] = entry.owner
            where = f"kept at {it['path']} by the ingest" if committed else "kept outside the repository by the ingest"
            description = f"A copy of {title}, {where} from {entry.kind}; version {version} as of {when}."
            path = root / ".lokf" / "knowledge" / concept
            if path.is_file():
                fm = frontmatter_of(path)
                if f"version {version} " in str(fm.get("description", "")):
                    continue
                # The ingest's own source entry is replaced; every other one a person or the librarian added stays.
                sources = [s for s in (fm.get("sources") or []) if not (isinstance(s, dict) and s.get("resource") == it["path"])]
                sets = {"description": description}
                if committed:
                    sets["sources"] = sources + [source]
                op = {"op": "patch", "path": concept, "set": sets,
                      "log": f"**Changed**: the ingest mirrored a newer version of {title} ({version})."}
                # A git origin names a commit. The concept and its body follow
                # the newer one, unless a person gave it a resource of their own.
                was = str(fm.get("resource") or "")
                if was != it["origin"] and origin_key(was) == origin_key(it["origin"]):
                    sets["resource"] = it["origin"]
                    try:
                        text = path.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        text = ""
                    if text.count(f"<{was}>") == 1:
                        op["edits"] = [{"replace": {"target": f"<{was}>", "content": f"<{it['origin']}>"}}]
                ops.append(op)
                continue
            fm = {"type": "Reference", "title": title, "description": description, "resource": it["origin"], "tags": ["ingest", entry.id]}
            if committed:
                fm["sources"] = [source]
            if base_iri:
                fm["id"] = base_iri + concept[:-3]
            copy = (f"A copy of <{it['origin']}> is kept at `{it['path']}` by the ingest. The copy is what the bundle's concepts cite, "
                    "and the source is where it is edited." if committed else
                    f"A copy of <{it['origin']}> is kept outside the repository by the ingest, under `.lokf/.cache/mirror/`, "
                    "which is never committed; the source is where it is edited.")
            body = f"# {title}\n\n{copy}" + (f" {entry.why[0].upper() + entry.why[1:]}." if entry.why else "") + "\n"
            ops.append({"op": "create", "path": concept, "frontmatter": fm, "body": body,
                        "log": f"**Added**: {title}, a reference to a source the ingest mirrors."})
    if not ops:
        return 0
    write_text(patch_path, to_yaml({"by": "process:knowledge-ingest", "ops": ops}))
    return len(ops)


def minutes(text: str) -> int:
    """--time-limit's value: whole minutes, 0 for none."""
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("whole minutes, 0 for no limit") from None
    if value < 0:
        raise argparse.ArgumentTypeError("whole minutes, 0 for no limit")
    return value


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="knowledge-ingest.py", description="Mirror knowledge from outside the repository into .lokf/mirror/.")
    ap.add_argument("--root", default="")
    ap.add_argument("--manifest", default="")
    ap.add_argument("--lock", default="")
    ap.add_argument("--visibility", default="", choices=["", "public", "private", "internal", "unknown"])
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prune", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--summary", default="")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--patch", nargs="?", const=".lokf/patch.yaml", default="")
    ap.add_argument("--now", default="")
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--time-limit", type=minutes, default=TIME_LIMIT)
    args = ap.parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    manifest_path = Path(args.manifest) if args.manifest else root / ".lokf" / "ingest.yaml"
    lock_path = Path(args.lock) if args.lock else root / ".lokf" / "ingest.lock.yaml"
    cache_path = root / CACHE_LOCK
    environ = dict(os.environ)
    if args.status:
        say(status_line(root, manifest_path, lock_path, environ))
        return 0
    try:
        manifest = read_manifest(manifest_path)
        lock = read_lock(lock_path)
        cache_lock = read_cache_lock(cache_path)
        for eid in args.only:
            if not any(e.id == eid for e in manifest.entries):
                raise Stop(f"--only {eid} names no entry in the manifest")
        if args.patch:
            n = write_patch(root, manifest, lock, root / args.patch if not Path(args.patch).is_absolute() else Path(args.patch), cache_lock)
            say(f"wrote {n} operation{'s' if n != 1 else ''} for the pen" if n else "no entry asks for Reference concepts, or every one has its concept")
            return 0
        visibility = repository_visibility(root, args.visibility)
        run = Run(args, root, manifest, lock, visibility, environ, cache_lock)
        for entry in manifest.entries:
            if args.only and entry.id not in args.only:
                continue
            if entry.disabled:
                run.summary.append(f"- {entry.id}: disabled, its mirror kept as it is")
                continue
            if run.ctx.out_of_time():
                run.summary.append(f"- {entry.id} ({entry.describe()}): not reached, the run's time limit of {args.time_limit} minutes "
                                   "passed first, so its records wait for the next run as they were")
                continue
            run.run_entry(entry)
        if args.prune:
            run.prune()
        changed = run.commit(lock_path, cache_path)
    except Stop as e:
        print(f"knowledge-ingest: {e}", file=sys.stderr)
        return 1
    heading = f"## Ingest on {run.now[:10]}" + (" (dry run)" if args.dry_run else "")
    files = sum(1 for e in manifest.entries for it in run.records(e).values() if it.get("status") == "ok")
    size = run.total_mirror_size()
    tail = (f"Mirror: {files} file{'s' if files != 1 else ''}, {size / 1_000_000:.1f} MB, repository {visibility}. "
            "Nothing fetched is knowledge yet: the librarian derives concepts from the mirror on its next run.")
    if not changed:
        tail = "Nothing changed since the last run. " + tail
    # Each line of the summary stays one line, its indent kept. A file name or
    # a reason a source gave may hold a line break, which would start a line
    # of the pull request's body, or a workflow command in the job's log.
    summary = [line[: len(line) - len(line.lstrip(" "))] + one_line(line) for line in run.summary]
    lines = [heading, "", *summary, "", tail, ""]
    text = "\n".join(lines)
    say(text.rstrip("\n"))
    if args.summary:
        write_text(Path(args.summary), text)
    if args.strict and run.failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
