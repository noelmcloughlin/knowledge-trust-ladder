#!/usr/bin/env bash
# What this host can and cannot do for the ktl-website skill: one read-only
# screen before the site is installed, built or deployed. The skill runs it
# first and repeats its summary line in the hand-off, so a missing tool
# disables a named step instead of failing a build.
#
# Each line is `ok`, `warn`, `missing` or `info`, then one summary line:
#   Preflight: <n> missing, <m> warning(s). Missing disables: <steps>.
# Exit 0 whatever it finds: the skill reads the lines, and nothing here
# is a gate.
#
# Bash 3.2 and POSIX tools only, as the sidecar's preflight, so it runs on
# macOS's stock bash and on Git for Windows.
#
# Usage: website-preflight.sh [repo-root]   (default: the nearest ancestor of
# the current directory holding `.lokf/`, else the current directory)
[ -n "${BASH_VERSION:-}" ] || { echo "run this with bash: bash ${0##*/} [repo-root]" >&2; exit 2; }
set -u

missing=0; warns=0; disables=""
line() { printf '%-8s%-13s%s\n' "$1" "$2" "$3"; }
ok()   { line ok "$1" "$2"; }
info() { line info "$1" "$2"; }
warn() { line warn "$1" "$2"; warns=$((warns + 1)); }
miss() {
  line missing "$1" "$2"; missing=$((missing + 1))
  case "; $disables; " in *"; ${3:-}; "*) ;; *) [ -n "${3:-}" ] && disables="${disables}${disables:+; }$3" ;; esac
}
have() { command -v "$1" >/dev/null 2>&1; }
skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

# ---- root ------------------------------------------------------------------
root="${1:-}"
if [ -z "$root" ]; then
  d="$(pwd -P)"; root="$d"
  while [ "$d" != "/" ]; do
    if [ -d "$d/.lokf" ]; then root="$d"; break; fi
    d="$(dirname "$d")"
  done
fi
root="$(cd "$root" 2>/dev/null && pwd -P)" || { echo "no such directory: ${1:-.}" >&2; exit 2; }

# ---- host ------------------------------------------------------------------
os="$(uname -s 2>/dev/null || echo unknown)"
case "$os" in
  Linux) host=Linux ;;
  Darwin) host=macOS ;;
  MINGW*|MSYS*|CYGWIN*) host="Windows (Git for Windows bash)" ;;
  *) host="$os" ;;
esac
if have python3; then py=python3; elif have python; then py=python; else py=""; fi
printf 'Website preflight for %s\n' "$root"
ok host "$host, bash ${BASH_VERSION%%(*}; python: ${py:-none (use uv run python for the placeholders)}"

# ---- the bundle and its sidecar ----------------------------------------------
bundle="$root/.lokf/knowledge"
if [ -f "$bundle/index.md" ]; then
  n="$(find "$bundle/" -name '*.md' -not -path '*/.obsidian/*' -not -name index.md -not -name log.md | wc -l | tr -d ' ')"
  ok bundle ".lokf/knowledge, $n concepts"
else
  miss bundle "no .lokf/knowledge/index.md under $root - run ktl-sidecar first" "every step"
fi
if [ -f "$root/.lokf/scripts/knowledge-preflight.sh" ]; then
  verdict="$(bash "$root/.lokf/scripts/knowledge-preflight.sh" "$root" 2>/dev/null | tail -n 1)"
  case "$verdict" in
    "Preflight: 0 missing"*) ok sidecar "the sidecar's preflight: $verdict" ;;
    Preflight:*) warn sidecar "the sidecar's preflight says: $verdict - settle that first; the site builds from what the sidecar's scripts report" ;;
    *) warn sidecar "the sidecar's preflight printed no summary line - run it by hand: bash .lokf/scripts/knowledge-preflight.sh" ;;
  esac
else
  info sidecar "no .lokf/scripts/knowledge-preflight.sh: a sidecar older than 0.30.0, or none - the ktl-sidecar repair lays it down"
fi
# The concept pages need knowledge-report.sh: they show the labels it prints,
# so the site never works a label out a second way.
if [ -f "$root/.lokf/scripts/knowledge-report.sh" ]; then
  health="$(cd "$root" && bash .lokf/scripts/knowledge-report.sh --root "$root" health 2>/dev/null | tail -n 1)"
  if [ -n "$health" ]; then ok report "knowledge-report.sh: $health"; else warn report "knowledge-report.sh printed no health line - run it by hand: bash .lokf/scripts/knowledge-report.sh health"; fi
else
  miss report "no .lokf/scripts/knowledge-report.sh - the concept pages take their trust labels from it; run the ktl-sidecar repair (sidecar 0.30.0 or later)" "Step 4's build and Step 5's workflow"
fi

# ---- the toolkit -------------------------------------------------------------
# The build runs `lokf export`, and LinkML's gen-doc for a schema, with
# `uv run --frozen` from the sidecar's environment, so it needs the lock file,
# and the workflow needs it committed. Hugo and Pagefind come through uv too,
# from the site's own lock.
ingit=0
if have git && git -C "$root" rev-parse --is-inside-work-tree >/dev/null 2>&1; then ingit=1; fi
if have uv; then
  if [ ! -f "$root/.lokf/pyproject.toml" ]; then
    miss toolkit "no .lokf/pyproject.toml - run ktl-sidecar first" "Step 4's build"
  elif [ ! -f "$root/.lokf/uv.lock" ]; then
    miss toolkit "no .lokf/uv.lock - the build runs lokf export with uv run --frozen; run uv lock in .lokf/ and commit the file" "Step 4's build and Step 5's workflow"
  elif [ "$ingit" = 1 ] && [ -z "$(git -C "$root" ls-files .lokf/uv.lock 2>/dev/null | head -n 1)" ]; then
    warn toolkit "uv $(uv --version 2>/dev/null | awk '{print $2}'); .lokf/uv.lock is not in git - the workflow runs the toolkit with uv run --frozen and fails without it; commit the file"
  else
    ok toolkit "uv $(uv --version 2>/dev/null | awk '{print $2}'); .lokf/uv.lock present"
  fi
else
  miss toolkit "uv not found (docs.astral.sh/uv) - the build runs Hugo, Pagefind and lokf export through it" "Step 4's build"
fi

# ---- npm ----------------------------------------------------------------------
# The site's scripts/vendor.sh fetches the libraries the pages run with npm,
# from the registry npm reads with the repository's root as its project,
# which --prefix says: without it npm takes the nearest folder above that
# holds a package.json or a node_modules, and that folder's .npmrc.
if have npm; then
  ok npm "npm $(npm --version 2>/dev/null); the libraries the pages run come from $(npm --prefix "$root" config get registry 2>/dev/null | sed -E 's#(://)[^/@]*@#\1#')"
else
  # A site may commit its copies, for a runner with no npm.
  copies=""
  for d in website ktl-website; do
    if [ -n "$(ls "$root/$d/assets/vendor" 2>/dev/null)" ]; then copies="$d/assets/vendor"; fi
  done
  if [ -n "$copies" ]; then
    warn npm "npm not found (nodejs.org) - the build takes the copies in $copies while each is at the hash hugo.toml names, and needs npm for any other"
  else
    miss npm "npm not found (nodejs.org) - the build fetches Cytoscape, Mermaid and SQLite's WebAssembly build with it" "Step 4's build"
  fi
fi

# ---- git and the forge --------------------------------------------------------
slug=""; branch=""
if [ "$ingit" = 1 ]; then
  remote="$(git -C "$root" remote get-url origin 2>/dev/null || true)"
  # The default branch: what origin says, else main or master if origin has one, else the branch checked out.
  branch="$(git -C "$root" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')"
  if [ -z "$branch" ]; then
    for b in main master; do
      if git -C "$root" rev-parse -q --verify "refs/remotes/origin/$b" >/dev/null 2>&1; then branch="$b"; break; fi
    done
  fi
  [ -z "$branch" ] && branch="$(git -C "$root" rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  case "$remote" in
    *github.com[:/]*)
      slug="$(printf '%s' "$remote" | sed -E 's#^(https?://[^/]+/|git@[^:]+:|ssh://git@[^/]+/)##; s#\.git$##; s#/$##')"
      ok git "github.com, $slug, default branch ${branch:-unknown}: the site's address and its repository follow from it" ;;
    "") info git "no origin remote - the site builds; the workflow and the links to files need one" ;;
    # The address may carry a token, as https://user:token@host/ does, and
    # this line goes to the agent and to any job log.
    *) info git "origin is not github.com ($(printf '%s' "$remote" | sed -E 's#(://)[^/@]*@#\1#')) - the site builds; Step 5's workflow is GitHub Actions, and links to files name github.com" ;;
  esac
  if git -C "$root" check-ignore -q .lokf 2>/dev/null; then
    warn git ".lokf/ is gitignored - the workflow builds from the checkout, which lacks the bundle; build the site locally and skip Step 5"
  fi
else
  info git "no git: the site builds from the files; the workflow does not apply, and a link to a file cannot name a commit"
fi

# ---- the rules of this repository for a commit ---------------------------------
# The sidecar's preflight prints the same line, and a sidecar one release
# behind does not, so this screen says it too.
rules=""; trailers=""
for f in AI_COVENANT.md CONTRIBUTING.md .github/CONTRIBUTING.md docs/CONTRIBUTING.md AGENTS.md CLAUDE.md GEMINI.md .github/copilot-instructions.md; do
  [ -f "$root/$f" ] || continue
  rules="${rules}${rules:+, }$f"
  if grep -qiE 'co-authored-by|generated with' "$root/$f" 2>/dev/null; then trailers="${trailers}${trailers:+, }$f"; fi
done
if [ -n "$rules" ]; then
  info rules "$rules: the rules of this repository for a commit - read them before the first commit${trailers:+; a co-author trailer or a line a tool adds is spoken of in $trailers}. Where they and what your session adds to a commit disagree, make no commit: stop, and ask the person to commit"
fi

# ---- pages: another publisher? ---------------------------------------------
# Two publishers overwrite each other's site, so the deploy job stays off
# where one exists; the site still builds.
publishers=""
own_wf="$skill_dir/templates/github/knowledge-website.yaml"; own_found=""
for wf in "$root"/.github/workflows/*.yml "$root"/.github/workflows/*.yaml; do
  [ -f "$wf" ] || continue
  # This skill's own workflow, under its name or another, publishes nothing new.
  if [ "${wf##*/}" = knowledge-website.yaml ] || { [ -f "$own_wf" ] && cmp -s "$wf" "$own_wf"; }; then
    own_found=".github/workflows/${wf##*/}"; continue
  fi
  if grep -qE 'deploy-pages|upload-pages-artifact|gh-pages|gh-deploy|github-pages-deploy-action' "$wf"; then
    publishers="${publishers}${publishers:+, }.github/workflows/${wf##*/}"
  fi
done
[ -f "$root/CNAME" ] && publishers="${publishers}${publishers:+, }a CNAME file at the root"
[ -f "$root/docs/CNAME" ] && publishers="${publishers}${publishers:+, }docs/CNAME"
if [ -f "$root/mkdocs.yml" ] && grep -q '^site_url:' "$root/mkdocs.yml"; then
  publishers="${publishers}${publishers:+, }mkdocs.yml with a site_url"
fi
pages_api=""; pages_url=""; pages_asked=""; pages_branch=""; pages_build=""
if have gh && [ -n "$slug" ] && gh auth status >/dev/null 2>&1; then
  pages_asked=1
  # A 404 means Pages is not on yet, and gh prints the error body. Only a
  # success counts. The first line is html_url, the address Pages serves the
  # site at, which names a custom domain or a private site's own domain.
  # The API keeps a branch in source.branch after Pages is switched to
  # Actions, so the line names the branch only where Pages builds from one.
  pages_answer="$(gh api "repos/$slug/pages" --jq '(.html_url // ""), ("Pages is on: built from \(.build_type)" + (if .build_type != "workflow" and .source.branch then ", branch " + .source.branch else "" end) + (if .cname then ", custom domain " + .cname else "" end) + (if .public == false then ", private" else "" end)), (.source.branch // ""), (.build_type // "")' 2>/dev/null)" || pages_answer=""
  pages_url="$(printf '%s\n' "$pages_answer" | sed -n 1p)"
  pages_api="$(printf '%s\n' "$pages_answer" | sed -n 2p)"
  pages_branch="$(printf '%s\n' "$pages_answer" | sed -n 3p)"
  pages_build="$(printf '%s\n' "$pages_answer" | sed -n 4p)"
  # Only a branch name of the expected shape reaches git and this screen.
  printf '%s' "$pages_branch" | grep -qE '^[A-Za-z0-9][A-Za-z0-9._/-]*$' || pages_branch=""
  # Only an address of the expected shape reaches this screen and site.toml.
  printf '%s' "$pages_url" | grep -qE '^https?://[^[:space:]"\\<>]+$' || pages_url=""
  case "$pages_url" in ""|*/) ;; *) pages_url="$pages_url/" ;; esac
fi
if [ -n "$publishers" ]; then
  warn pages "another publisher: $publishers - the site builds, but leave KNOWLEDGE_WEBSITE_ENABLED unset here until that publisher is retired (references/deploy.md)"
elif [ -n "$pages_api" ]; then
  info pages "$pages_api"
else
  ok pages "no other Pages publisher found${slug:+; gh api repos/$slug/pages says whether Pages is on}"
fi
# The knowledge site replaces an mkdocs site: Step 0 reads mkdocs.yml once,
# and Step 5b gives the maintainer the retirement list.
if [ -f "$root/mkdocs.yml" ]; then
  info mkdocs "mkdocs.yml at the root - the site replaces it: Step 0 reads its nav and exclude_docs into site.toml's redirects and docsExclude, and Step 5b retires it (references/deploy.md)"
fi

# An older publisher's branch, which the maintainer deletes last when that
# publisher is retired, where origin has it. Origin's own refs say whether it
# does: the Pages API names a branch that Pages no longer builds from, and a
# workflow that names gh-pages may never have pushed it.
if [ -n "${remote:-}" ] && { [ -n "$publishers" ] || [ -f "$root/mkdocs.yml" ] || [ -n "$pages_branch" ]; }; then
  old="${pages_branch:-gh-pages}"
  # git asks nothing of the person: no prompt for a password or a host key.
  ssh_command="${GIT_SSH_COMMAND:-$(git -C "$root" config core.sshCommand 2>/dev/null || echo ssh)} -o BatchMode=yes"
  asked=0
  if have timeout; then
    GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="$ssh_command" timeout 20 git -C "$root" ls-remote --exit-code --heads origin "refs/heads/$old" >/dev/null 2>&1 </dev/null || asked=$?
  else
    GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="$ssh_command" git -C "$root" ls-remote --exit-code --heads origin "refs/heads/$old" >/dev/null 2>&1 </dev/null || asked=$?
  fi
  case "$asked" in
    0)
      if [ "$pages_build" != workflow ] && [ "$pages_branch" = "$old" ]; then
        info branch "origin has the branch $old, which Pages builds the site from now - delete it last, once Pages builds from Actions and the new site answers (references/deploy.md)"
      else
        info branch "origin has the branch $old, an older publisher's - delete it once the Actions deployment answers and nothing publishes to it (references/deploy.md)"
      fi ;;
    2) info branch "origin has no branch $old${pages_branch:+, though the Pages API still names it, as it does after a switch to Actions} - there is none to delete" ;;
    *) info branch "origin did not say whether it has the branch $old - ask it with \`git ls-remote --exit-code --heads origin $old\` before deleting one" ;;
  esac
fi

# ---- the site's folder: not yet, this skill's, or someone else's ---------------
# The site lives in website/, or in ktl-website/ where website/ is another
# site's, and a rerun looks in both. A folder is this skill's when it holds
# site.toml and hugo.toml. The three files the host owns are never compared:
# site.toml, README.md and assets/css/custom.css. Every other file is a copy
# of a template, so a difference is a deliberate edit or a bump not yet copied.
site=""
# What makes a folder not this skill's, for the messages below.
lacks() {
  local gone=""
  [ -f "$root/$1/site.toml" ] || gone="site.toml"
  [ -f "$root/$1/hugo.toml" ] || gone="${gone}${gone:+ or }hugo.toml"
  printf 'no %s' "$gone"
}
for d in website ktl-website; do
  if [ -f "$root/$d/site.toml" ] && [ -f "$root/$d/hugo.toml" ]; then site="$d"; break; fi
done
if [ -n "$site" ]; then
  drift=""; tdir="$skill_dir/templates/website"
  if [ ! -d "$tdir" ]; then
    warn website "$site/ installed, but this skill's templates/website folder is missing beside its SKILL.md, so the copies cannot be compared - reinstall the skill"
  else
    while IFS= read -r f; do
      rel="${f#"$tdir"/}"
      case "$rel" in site.toml|README.md|assets/css/custom.css) continue ;; esac
      dst="$root/$site/$rel"; [ "$rel" = gitignore ] && dst="$root/$site/.gitignore"
      if [ ! -f "$dst" ]; then drift="${drift}${drift:+, }$rel (missing)"
      elif ! cmp -s "$f" "$dst"; then drift="${drift}${drift:+, }$rel"; fi
    done < <(find "$tdir" -type f | sort)
    if [ -z "$drift" ]; then
      ok website "$site/ installed, and its files match this skill's templates"
    else
      warn website "$site/ installed; differs from the templates: $drift - a deliberate edit, or a template bump not yet copied (repair mode)"
    fi
  fi
  if grep -qE '<(REPO|PROJ|SITE)_[A-Z]+>' "$root/$site/site.toml"; then
    warn website "$site/site.toml still holds a <PLACEHOLDER> - Step 1 fills it, and the build refuses it until then"
  fi
  if [ -f "$root/$site/site.config.mjs" ]; then
    warn website "$site/ still holds files of the earlier Astro site (site.config.mjs, package.json, src/) - Step 1's move removes them"
  fi
elif [ -f "$root/website/site.config.mjs" ]; then
  site="website"
  warn website "website/ is this skill's earlier Astro site (site.config.mjs) - Step 1 moves it to Hugo in place: its values go into site.toml and its other files are removed"
elif [ -d "$root/ktl-website" ]; then
  miss website "ktl-website/ exists and is not this skill's ($(lacks ktl-website)), and so is website/ or it would be used - this skill writes nothing into either; ask where the site should go" "Step 1 and every step after it"
elif [ -e "$root/website" ]; then
  site="ktl-website"
  info website "website/ exists and is not this skill's ($(lacks website)), so it is left alone - Step 1 installs the site in ktl-website/ instead"
else
  site="website"
  ok website "no website/ yet - Step 1 installs the site there"
fi
if [ -n "$own_found" ]; then
  info workflow "$own_found present; the deploy runs once KNOWLEDGE_WEBSITE_ENABLED is true"
elif [ -n "$site" ] && [ -f "$root/$site/site.toml" ]; then
  info workflow "no .github/workflows/knowledge-website.yaml - Step 5 lays it down"
fi

# ---- address: the site's baseURL ----------------------------------------------
# The Pages API's html_url is where Pages serves the site. Before Pages is
# on, or where gh cannot ask, a project site's address follows from the
# remote, and a user site's has no path.
lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
same_address() {
  # site.toml's address, then the Pages API's. Hosts match without case and
  # paths as written, with or without a final slash; https in site.toml
  # matches the http Pages gives a domain without enforced https.
  local a="${1%/}" b="${2%/}"
  case "$a" in http://*) case "$b" in https://*) return 1 ;; esac ;; esac
  a="${a#*://}"; b="${b#*://}"
  [ "$(lower "${a%%/*}")${a#"${a%%/*}"}" = "$(lower "${b%%/*}")${b#"${b%%/*}"}" ]
}
guess=""
if [ -n "$slug" ]; then
  owner="$(lower "${slug%%/*}")"; repo="${slug#*/}"
  if [ "$(lower "$repo")" = "$owner.github.io" ]; then guess="https://$owner.github.io/"; else guess="https://$owner.github.io/$repo/"; fi
fi
site_base=""
if [ -n "$site" ] && [ -f "$root/$site/site.toml" ]; then
  # The top-level baseURL, in either quote, before the first table.
  site_base="$(awk '/^[[:space:]]*\[/ { exit } { line = $0; sub(/^[[:space:]]+/, "", line) } tolower(line) ~ /^baseurl[[:space:]]*=/ { sub(/^[^=]*=[[:space:]]*/, "", line); q = substr(line, 1, 1); if (q == "\"" || q == "\047") { line = substr(line, 2); sub(q ".*$", "", line); print line; exit } }' "$root/$site/site.toml")"
  case "$site_base" in *"<"*) site_base="" ;; esac
fi
if [ -n "$pages_url" ]; then
  if [ -n "$site_base" ] && ! same_address "$site_base" "$pages_url"; then
    warn address "Pages serves the site at $pages_url, but $site/site.toml's baseURL is $site_base - set baseURL to $pages_url, or the site's links, search and social cards point elsewhere"
  elif [ -n "$site_base" ]; then
    ok address "$pages_url, from the Pages API, is $site/site.toml's baseURL"
  else
    ok address "$pages_url, from the Pages API: Step 1's <SITE_URL>"
  fi
elif [ -n "$site_base" ]; then
  if [ -n "$pages_asked" ]; then why="Pages is not on yet, so the Pages API cannot confirm it"
  elif [ -n "$slug" ]; then why="gh cannot read repos/$slug/pages here to confirm it"
  else why="no GitHub remote, so the Pages API cannot confirm it"; fi
  info address "$site/site.toml's baseURL is $site_base; $why"
elif [ -n "$guess" ] && [ -n "$pages_asked" ]; then
  info address "$guess, from the remote: Step 1's <SITE_URL>. Pages is not on yet; once it is, run this again, since a private site or a custom domain has another address"
elif [ -n "$guess" ]; then
  info address "$guess, from the remote: Step 1's <SITE_URL>, unless Settings > Pages shows another. gh cannot read repos/$slug/pages here, and a private site or a custom domain has another address"
else
  info address "no GitHub remote - give Step 1's <SITE_URL> the address the site will be served at"
fi

# ---- what the site can show beside the bundle ---------------------------------
# A text value of site.toml's [params], in either quote: <key>. A key of
# another table, such as the source of a Hugo mount, is not a setting.
setting() {
  awk -v key="$1" '
    /^[[:space:]]*\[/ { other = ($0 !~ /^[[:space:]]*\[[[:space:]]*params[[:space:]]*\]/); next }
    !other && $0 ~ ("^[[:space:]]*" key "[[:space:]]*=") {
      sub(/^[^=]*=[[:space:]]*/, ""); q = substr($0, 1, 1)
      if (q == "\"" || q == "\047") { $0 = substr($0, 2); sub(q ".*$", ""); print; exit }
    }' "$root/$site/site.toml" 2>/dev/null
}
# The README, docs/, the changelog and .assets/ come from the folder
# site.toml's source names, or else from the root.
source="$(setting source)"; source="${source%/}"
from="$root${source:+/$source}"; at="${source:+$source/}"
if [ ! -d "$from" ]; then
  warn readme "site.toml's source names $source, which is not a folder of the repository - the build stops on it"
elif [ -f "$from/README.md" ]; then
  title="$(awk '/^[[:space:]]*(```|~~~)/ { fence = !fence; next } !fence && /^# / { sub(/^# /, ""); print; exit }' "$from/README.md")"
  if [ -n "$title" ]; then
    ok readme "${at}README.md, titled \"$title\": the home page"
  else
    warn readme "${at}README.md has no '# ' title - the home page shows it under no heading; give it one"
  fi
else
  info readme "no ${at}README.md - the home page opens with the bundle's own introduction"
fi
if [ -d "$from/docs" ]; then
  if [ "$ingit" = 1 ]; then
    n="$(git -C "$root" ls-files --cached --others --exclude-standard -- "${at}docs" 2>/dev/null | grep -c '\.md$' || true)"
  else
    n="$(find "$from/docs/" -name '*.md' | wc -l | tr -d ' ')"
  fi
  arch="no architecture.md, so the home page has no Architecture button"
  [ -f "$from/docs/architecture.md" ] && arch="architecture.md, the home page's Architecture button"
  simple="$(find "$from/docs/" -name '*.*-simple.md' | wc -l | tr -d ' ')"
  ok docs "${at}docs/, $n Markdown page(s) as git sees them: the Guide part; $arch; $simple retelling(s) named <page>.<language>-simple.md"
else
  info docs "no ${at}docs/ - the Guide part lists the home page alone, and the home page has no Architecture button"
fi
if [ -f "$from/CHANGELOG.md" ]; then
  n="$(grep -cE '^## \[[^]]+\] - [0-9]{4}-[0-9]{2}-[0-9]{2}' "$from/CHANGELOG.md" || true)"
  if [ "${n:-0}" -gt 0 ]; then
    ok changelog "${at}CHANGELOG.md, $n released version(s): a page per release"
  else
    warn changelog "${at}CHANGELOG.md has no '## [version] - date' heading, so no release page can be made from it (Keep a Changelog form)"
  fi
else
  info changelog "no ${at}CHANGELOG.md - no release pages"
fi
if [ -d "$from/.assets" ]; then
  n="$(find "$from/.assets/" -type f | wc -l | tr -d ' ')"
  # Each candidate as site.toml's logo takes it: from the folder source names.
  logos="$(find "$from/.assets/" -maxdepth 1 -type f -iname '*logo*' | sed "s#^$from/##" | sort | tr '\n' ' ')"
  ok assets "${at}.assets/, $n file(s)${logos:+; logo candidates: ${logos% }}"
else
  info assets "no ${at}.assets/ folder - the site serves no figures, and shows the Knowledge Trust Ladder logo"
fi

# The schema, as the site's scripts/prepare.sh finds it: the file site.toml's
# schema names, or else a LinkML project's src/<name>/schema/<name>.yaml, in
# the folder site.toml's linkml names first, then at the root, then in the
# .linkml/ sidecar.
schema="$(setting schema)"; named_schema="$schema"
linkml="$(setting linkml)"; linkml="${linkml%/}"
for f in ${linkml:+"$root/$linkml"/src/*/schema/*.yaml} "$root"/src/*/schema/*.yaml "$root"/.linkml/src/*/schema/*.yaml; do
  [ -z "$schema" ] && [ -f "$f" ] || continue
  name="$(basename "$f" .yaml)"
  [ "$(basename "${f%/schema/*}")" = "$name" ] || continue
  schema="${f#"$root"/}"; break
done
# The exhibit, as the site's scripts/exhibit.py finds it: the card site.toml's
# exhibit names, or else each exhibit.json that git lists, or that the folder
# holds outside git, but in the site's folder, node_modules and a folder whose
# name starts with a dot. With one card the home page leads with the exhibit.
named="$(setting exhibit)"
# Where Python runs it, the build's own search answers: the copy of
# exhibit.py this skill ships prints the card, and the build command of a
# card whose pages are not there, or stops with the build's message. Its
# last line then starts with "prepare.sh: ". A Python too old for the script
# ends on another line, and the search below stands in for it.
asked=0; said=""; stopped=""
finder="$skill_dir/templates/website/scripts/exhibit.py"
if [ -n "$py" ] && [ -f "$finder" ] && [ "$named" != none ]; then
  if said="$("$py" -I "$finder" find "$root" "${site:-website}" "$named" 2>&1)"; then
    asked=1
  else
    stopped="$(printf '%s\n' "$said" | tail -n 1)"
    case "$stopped" in "prepare.sh: "*) asked=1; stopped="${stopped#prepare.sh: }" ;; *) stopped="" ;; esac
  fi
fi
cards=""
if [ -z "$named" ] && [ "$asked" = 0 ]; then
  if [ "$ingit" = 1 ]; then
    cards="$(git -C "$root" ls-files --cached --others --exclude-standard 2>/dev/null | grep -E '(^|/)exhibit\.json$' | grep -vE "^${site:-website}/|(^|/)\.|(^|/)node_modules/" || true)"
  else
    cards="$( (cd "$root" && find . -name exhibit.json -not -path '*/.*' -not -path '*/node_modules/*' -not -path "./${site:-website}/*" 2>/dev/null) | sed 's#^\./##' | sort)"
  fi
  # As the build's search: a file of that name that is no JSON object giving
  # a title, a lead, pages or a build, such as a test's data, is no card.
  if [ -n "$py" ] && [ -n "$cards" ]; then
    cards="$(printf '%s\n' "$cards" | "$py" -I -c '
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
for name in sys.stdin.read().splitlines():
    try:
        card = json.loads((root / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        continue
    if isinstance(card, dict) and {"title", "lead", "pages", "build"} & card.keys():
        print(name)
' "$root" 2>/dev/null)"
  fi
fi
count="$(printf '%s' "$cards" | grep -c . || true)"
leads=0
if [ "$named" = none ]; then
  info exhibit "site.toml's exhibit is none - the home page leads with no exhibit"
elif [ "$asked" = 1 ]; then
  card="$(printf '%s\n' "$said" | sed -n 's/^card=//p' | head -n 1)"
  each="$(printf '%s\n' "$said" | sed -n 's/^prepare\.sh: \(.*\) are each the card of an exhibit, so .*/\1/p' | head -n 1)"
  needs="$(printf '%s\n' "$stopped" | sed -n "s/^the exhibit's card \(.*\) gives a build command, which the site runs for the card site\.toml names alone.*/\1/p")"
  if [ -n "$needs" ]; then
    # The site builds the card site.toml names alone, since a card in a vendored folder could run any command.
    warn exhibit "$needs gives a build command and its pages are not built - the build stops on it until site.toml's exhibit names it, since the site builds the card it names alone"
  elif [ -n "$stopped" ] && [ -n "$named" ] && [ "$stopped" = "site.toml's exhibit names $named, which is no file of the repository" ]; then
    warn exhibit "site.toml's exhibit names $named, which is no file of the repository - the build stops on it"
  elif [ -n "$stopped" ]; then
    warn exhibit "$stopped - the build stops on it"
  elif [ -n "$card" ] && printf '%s\n' "$said" | grep -qx 'build='; then
    warn exhibit "$card names pages that hold no index.html and gives no build command - the build stops on it"
  elif [ -n "$card" ] && [ -n "$named" ]; then
    leads=1; ok exhibit "$named, which site.toml's exhibit names: the page /exhibit/, a line of the navigation and a button in the header, and the home page leads with it"
  elif [ -n "$card" ]; then
    leads=1; ok exhibit "$card: the page /exhibit/, a line of the navigation and a button in the header, and the home page leads with it"
  elif [ -n "$each" ]; then
    warn exhibit "$(printf '%s\n' "$each" | sed 's/ and /, /g') are each the card of an exhibit - the home page leads with none until site.toml's exhibit names one"
  else
    info exhibit "no exhibit.json - the home page leads with no tool of the repository's own (references/inputs.md)"
  fi
elif [ -n "$named" ] && [ -f "$root/$named" ]; then
  leads=1; ok exhibit "$named, which site.toml's exhibit names: the page /exhibit/, a line of the navigation and a button in the header, and the home page leads with it"
elif [ -n "$named" ]; then
  warn exhibit "site.toml's exhibit names $named, which is no file of the repository - the build stops on it"
elif [ "$count" = 1 ] && [ -n "$py" ] && "$py" -I - "$root" "$cards" 2>/dev/null <<'PY'
import json, pathlib, sys
root, name = pathlib.Path(sys.argv[1]), sys.argv[2]
card = json.load(open(root / name, encoding="utf-8"))
pages = ((root / name).parent / (card.get("pages") or ".")).resolve()
sys.exit(0 if isinstance(card.get("build"), str) and card["build"].strip() and not (pages / "index.html").is_file() else 1)
PY
then
  # The site builds the card site.toml names alone, since a card in a vendored folder could run any command.
  warn exhibit "$cards gives a build command and its pages are not built - the build stops on it until site.toml's exhibit names it, since the site builds the card it names alone"
elif [ "$count" = 1 ]; then
  leads=1; ok exhibit "$cards: the page /exhibit/, a line of the navigation and a button in the header, and the home page leads with it"
elif [ "$count" -gt 1 ]; then
  warn exhibit "$(printf '%s\n' "$cards" | sed '$!s/$/,/' | paste -sd ' ' -) are each the card of an exhibit - the home page leads with none until site.toml's exhibit names one"
else
  info exhibit "no exhibit.json - the home page leads with no tool of the repository's own (references/inputs.md)"
fi
nowhere="no src/<name>/schema/<name>.yaml ${linkml:+in $linkml/, }at the root or under .linkml/"
if [ -n "$named_schema" ] && [ "${schema#pkg:}" = "$schema" ] && [ ! -f "$root/$schema" ]; then
  warn schema "site.toml's schema names $schema, which is not a file of the repository - the build stops on it"
elif [ -n "$schema" ]; then
  if [ "$leads" = 1 ]; then lead="the exhibit leads the home page in its place"; else lead="the home page leads with it"; fi
  ok schema "$schema: the Schema part, a page per class, slot, enumeration and type, and $lead"
elif [ -f "$root/.lokf/schema/catalogue.yaml" ] || [ -f "$root/.lokf/schema/domain.yaml" ]; then
  # domain.yaml is the name catalogue.yaml had before, which the site still reads.
  vocabulary=catalogue.yaml; [ -f "$root/.lokf/schema/$vocabulary" ] || vocabulary=domain.yaml
  info schema "$nowhere - the bundle's part has a Bundle schema line for .lokf/schema/$vocabulary, the domain vocabulary the bundle is written in, and the home page does not lead with it"
else
  info schema "$nowhere - the bundle's part has a Bundle schema line for LOKF core, the schema the bundle is written in, and the home page does not lead with it"
fi
# The data, as the site's scripts/prepare.sh finds it: the databases of the
# folder site.toml's browse names, or else those in data/ and one made of
# the files of each of its folders, and one made of the examples and one of
# the counter-examples in the tests/data of the schema's LinkML project.
browse="$(setting browse)"
if [ "$browse" = none ]; then
  info data "site.toml's browse is none - the site serves no data"
else
  # How many files a find from the root lists.
  files() { (cd "$root" 2>/dev/null && find "$@" 2>/dev/null) | wc -l | tr -d ' '; }
  found=""
  add() { found="${found:+$found; }$1"; }
  tests=""
  case "$schema" in
    pkg:*) ;;
    src/*/schema/*.yaml) tests=tests/data ;;
    */src/*/schema/*.yaml) tests="${schema%/src/*/schema/*.yaml}/tests/data" ;;
  esac
  if [ -n "$browse" ]; then
    add "the SQLite databases of ${browse%/}, which site.toml's browse names"
  else
    n="$(files data -maxdepth 1 -type f \( -name '*.sqlite' -o -name '*.sqlite3' -o -name '*.db' \))"
    [ "$n" = 0 ] || add "$n SQLite database(s) in data/"
    n="$(files data -type f \( -name '*.yaml' -o -name '*.yml' -o -name '*.json' \) -not -path '*/.*')"
    case "$n:$schema" in
      0:*) ;;
      *:|*:pkg:*) info data-files "data/ holds $n YAML and JSON file(s), and the repository has no LinkML schema of its own to read them by - the site makes no database of them" ;;
      *) add "a database of the files of each folder of data/, $n file(s) in all, each checked against the schema" ;;
    esac
  fi
  if [ -n "$tests" ]; then
    n="$(files "$tests/valid" -maxdepth 1 -type f \( -name '*.yaml' -o -name '*.json' \))"
    [ "$n" = 0 ] || add "a database of the schema's $n example(s) in $tests/valid"
    n="$(files "$tests/invalid" -maxdepth 1 -type f \( -name '*.yaml' -o -name '*.json' \))"
    [ "$n" = 0 ] || add "a database of its $n counter-example(s) in $tests/invalid"
  fi
  if [ -n "$found" ]; then
    ok data "$found: a Browse the data page, and a page for each database that shows its tables; browse = \"none\" in site.toml serves none"
  else
    info data "no database or data file in data/, no example of a schema in tests/data and no browse in site.toml - the site has no Browse the data page"
  fi
fi
if [ -f "$root/.github/workflows/knowledge-federation.yaml" ]; then
  ok workspace ".github/workflows/knowledge-federation.yaml: a domain host, so the graph page offers the workspace"
else
  info workspace "no .github/workflows/knowledge-federation.yaml - the graph page greys the workspace"
fi

lint=""
for f in "$root"/.markdownlint* "$root/lychee.toml" "$root/.codespellrc"; do
  [ -e "$f" ] && lint="${lint}${lint:+ }${f#"$root"/}"
done
if [ -n "$lint" ]; then
  info lint "lint configs to exclude ${site:-website}/'s generated folders from (Step 2): $lint"
else
  info lint "no Markdown lint config at the root, so Step 2 has nothing to exclude"
fi

# ---- session ---------------------------------------------------------------
unattended=""
for v in CI GITHUB_ACTIONS GITLAB_CI TF_BUILD; do
  val="${!v:-}"; [ -n "$val" ] && unattended="${unattended}${unattended:+, }$v"
done
if [ -n "$unattended" ]; then
  info session "unattended ($unattended set): the placeholders need a person's values, so stop after this screen"
else
  info session "attended: a person can answer item by item"
fi

printf 'Preflight: %d missing, %d warning(s).%s\n' "$missing" "$warns" "${disables:+ Missing disables: $disables.}"
exit 0
