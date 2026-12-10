"""The `ktl` command: list, locate, install, update and check the Knowledge
Trust Ladder skills that this package carries, and, with `ktl gh`, set the
GitHub settings the workflows those skills install need (src/ktl/gh.py).

The package holds the six skills under `ktl/skills/` and the Claude Code
plugin manifest under `ktl/.claude-plugin/`, each byte for byte as the
release tag holds them. `ktl skills install` copies skill folders into the
folder an agent reads, and leaves a `.ktl-release` file in each that names
the release. `ktl skills update` replaces the KTL skills in each folder an
agent reads that already holds them, so an upgrade does not need `--agent`,
and leaves a copy whose file names a later release.
Neither calls another tool, so both work the same on every operating system
and forge, and with no network once the package is installed. `gh skill
install --from-local` and `npx skills add` take the folder `ktl skills path`
prints, where either is at hand. `ktl skills status` says, for each folder
an agent reads, whether the KTL skills there are this package's.

The command uses the standard library alone and runs on Python 3.9 or
later, the python3 that RHEL 9 includes. The verbs are those of the lokf
toolkit's `lokf skills` command, so a person who uses both meets one shape.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

# Where each agent reads skills, at project scope (relative to the
# repository's top folder) and at user scope (relative to the home folder).
# Each placement was checked against `gh skill install` 2.101. An agent not
# listed here takes --dest. No one folder serves them all: Claude Code reads
# only its own, and Copilot and Codex differ at user scope. So GitHub Copilot
# is the agent when none is named, as it is for `gh skill install` where gh
# cannot ask. `install` says which agent it served, since a person who pastes
# a command that names none may use another, and `update` serves them all.
AGENTS = {
    "claude-code": (".claude/skills", ".claude/skills"),
    "codex": (".agents/skills", ".agents/skills"),
    "github-copilot": (".agents/skills", ".copilot/skills"),
}
DEFAULT_AGENT = "github-copilot"

# The folder in the home folder where each agent keeps its own settings.
# When no agent is named and the default agent's folder is missing beside
# another agent's, `install` says so: the person may use the other agent.
AGENT_HOMES = {"claude-code": ".claude", "codex": ".codex", "github-copilot": ".copilot"}

# A project folder Copilot-style agents also read, which `install` writes
# only by --dest. `status` checks it, as the sidecar's preflight does, and
# `update` replaces the KTL skills it holds.
OTHER_PROJECT_FOLDERS = {".github/skills": "github-copilot"}

# Files a copy never needs: bytecode a Python run may have left beside a
# script.
IGNORED = shutil.ignore_patterns("__pycache__", "*.pyc")

# The file `install` leaves at the top of each skill folder it writes, with
# the package's version on one line. `update` reads it to tell a later
# release's copy from an earlier one's. The package carries none, and a
# comparison of two copies passes over it.
MARKER = ".ktl-release"


def package_root() -> Path:
    """Return the folder that holds `skills/` and `.claude-plugin/`.

    In an installed package that is the `ktl` package folder. In a checkout
    of the repository, where the build has not copied the skills in, it is
    the repository root, two folders above `src/ktl/`.
    """
    here = Path(__file__).resolve().parent
    if (here / "skills").is_dir():
        return here
    checkout = here.parent.parent
    if (checkout / "skills" / "ktl-docent" / "SKILL.md").is_file():
        return checkout
    raise SystemExit(f"ktl: no skills folder in {here} or in a checkout above it; reinstall the package")


def skills_dir() -> Path:
    return package_root() / "skills"


def skill_names() -> list[str]:
    return sorted(p.parent.name for p in skills_dir().glob("*/SKILL.md"))


def release() -> str:
    """This package's version, or '' in a checkout, which has none."""
    try:
        from importlib.metadata import PackageNotFoundError, version as dist_version
    except ImportError:  # pragma: no cover - every supported Python has it
        return ""
    try:
        return dist_version("ktl")
    except PackageNotFoundError:
        return ""


def version() -> str:
    return release() or "0.0.0 (a checkout, not an installed package)"


def release_of(skill: Path) -> str:
    """The release the marker in an installed skill names, or '' where no marker names one."""
    try:
        with (skill / MARKER).open(encoding="utf-8") as marker:
            text = marker.read(64).strip()
    except (OSError, ValueError):
        return ""
    return text if re.fullmatch(r"\d+(\.\d+)*[0-9A-Za-z.+-]*", text) else ""


def numbers(text: str) -> tuple[int, ...]:
    """The leading numbers of a version, which order two releases: 0.75.2 before 0.76.0."""
    found = re.match(r"\d+(\.\d+)*", text)
    return tuple(int(number) for number in found.group().split(".")) if found else ()


def later(skill: Path) -> str:
    """The release an installed skill's marker names, when it is later than this package's, or ''."""
    theirs, mine = release_of(skill), release()
    return theirs if theirs and mine and numbers(theirs) > numbers(mine) else ""


def scalar(text: str) -> str:
    """One YAML scalar written on one line: plain, single-quoted or double-quoted."""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return text[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return text


def read_skill_md(path: Path) -> tuple[dict[str, str], dict[str, str], str]:
    """Split a SKILL.md into its frontmatter values, its metadata block and its body.

    The skills write each value on one line, plain or quoted, so a line
    reader serves and the package needs no YAML parser. `gh skill install`
    rewrites the file as it installs it: the keys come out sorted, a quoted
    value can come out plain, a metadata block names the source, and the
    blank line after the frontmatter goes. Reading each value, and the body
    without its leading blank lines, undoes all four, so two copies of one
    release read the same however each was installed.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    values: dict[str, str] = {}
    metadata: dict[str, str] = {}
    if not lines or lines[0].strip() != "---":
        return values, metadata, "\n".join(lines).lstrip("\n")
    key = ""
    for number, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return values, metadata, "\n".join(lines[number + 1 :]).lstrip("\n")
        if line[:1] in (" ", "\t"):
            if key == "metadata" and ":" in line:
                name, value = line.split(":", 1)
                metadata[name.strip()] = scalar(value)
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            if key != "metadata":
                values[key] = scalar(value)
    return values, metadata, ""


def first_sentence(text: str) -> str:
    end = text.find(". ")
    return text if end < 0 else text[: end + 1]


def project_root(start: Path) -> Path:
    """Return the top folder of the repository that holds start: the nearest
    folder at or above it with a `.git` entry, which is a folder in a clone
    and a file in a worktree or a submodule. With none, start itself."""
    for folder in (start, *start.parents):
        if (folder / ".git").exists():
            return folder
    return start


def target_folder(agent: str, scope: str) -> Path:
    project, user = AGENTS[agent]
    return (Path.home() / user) if scope == "user" else (project_root(Path.cwd()) / project)


def install(names: list[str], dest: Path) -> None:
    """Copy each named skill folder into dest, replacing a folder of the
    same name.

    Every skill is copied into one hidden staging folder in dest first, and
    the old folders are swapped for the new ones only once all are copied.
    So a copy that fails, for want of space, say, leaves the earlier release
    whole rather than half replaced. The staging folder holds each skill a
    level down, where no agent looks for one. Each copy gets the marker that
    names this release.
    """
    dest.mkdir(parents=True, exist_ok=True)
    source = skills_dir()
    staging = Path(tempfile.mkdtemp(prefix=".ktl-", dir=dest))
    try:
        for name in names:
            shutil.copytree(source / name, staging / name, ignore=IGNORED)
            if release():
                (staging / name / MARKER).write_text(release() + "\n", encoding="utf-8")
        for name in names:
            target = dest / name
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.exists():
                shutil.rmtree(target)
            (staging / name).rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def files_of(folder: Path) -> dict[str, Path]:
    """Every file in a skill folder by its path inside it, bytecode and the marker aside."""
    return {
        p.relative_to(folder).as_posix(): p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and p != folder / MARKER
    }


def executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def same_skill_md(a: Path, b: Path) -> bool:
    """Whether two SKILL.md files read the same, gh's metadata block aside."""
    values_a, _, body_a = read_skill_md(a)
    values_b, _, body_b = read_skill_md(b)
    return values_a == values_b and body_a == body_b


def compare(installed: Path, carried: Path) -> tuple[list[str], list[str]]:
    """Compare an installed skill with this package's copy of it.

    Return the files whose content differs, or that only one copy holds,
    and the files this package marks executable that the installed copy
    does not. A SKILL.md counts as the same when it reads the same through
    read_skill_md. The skills run their scripts through bash, so a lost
    executable bit is reported apart from a change of content.
    """
    mine, theirs = files_of(carried), files_of(installed)
    changed = sorted(set(mine) ^ set(theirs))
    not_executable = []
    for rel in sorted(set(mine) & set(theirs)):
        a, b = mine[rel], theirs[rel]
        if a.read_bytes() != b.read_bytes() and not (rel == "SKILL.md" and same_skill_md(a, b)):
            changed.append(rel)
        if os.name != "nt" and executable(a) and not executable(b):
            not_executable.append(rel)
    return sorted(changed), not_executable


def restore_executable(skill: Path, files: list[str]) -> None:
    """Mark each named file of an installed skill executable again, for whoever may read it."""
    for rel in files:
        mode = (skill / rel).stat().st_mode
        (skill / rel).chmod(mode | ((mode & 0o444) >> 2))


def where(folder: Path) -> str:
    try:
        return "~/" + folder.relative_to(Path.home()).as_posix()
    except ValueError:
        return str(folder)


def one_of(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


def report(error: OSError) -> None:
    """Say plainly, without a traceback, what could not be read or written."""
    reason = error.strerror or str(error)
    print(f"ktl: {reason}: {error.filename}" if error.filename else f"ktl: {reason}", file=sys.stderr)


def agent_folders(scope: str) -> dict[Path, list[str]]:
    """Each folder `install` writes at one scope, with the agents it serves there."""
    root = Path.home() if scope == "user" else project_root(Path.cwd())
    agents: dict[Path, list[str]] = {}
    for agent, (project, user) in sorted(AGENTS.items()):
        agents.setdefault(root / (user if scope == "user" else project), []).append(agent)
    return agents


def folders_to_check(dest: Path | None, scope: str | None = None) -> dict[Path, list[str]]:
    """Each folder an agent reads skills from, with who reads it: the
    project's folders first, then the user's, or those of one scope."""
    if dest is not None:
        return {dest: []}
    readers: dict[Path, list[str]] = {}
    if scope != "user":
        for folder, agents in agent_folders("project").items():
            readers.setdefault(folder, []).extend(f"{agent}, project" for agent in agents)
        for folder, agent in OTHER_PROJECT_FOLDERS.items():
            readers.setdefault(project_root(Path.cwd()) / folder, []).append(f"{agent}, project")
    if scope != "project":
        for folder, agents in agent_folders("user").items():
            readers.setdefault(folder, []).extend(f"{agent}, user" for agent in agents)
    return readers


def installed(folder: Path) -> list[str]:
    """The KTL skills a folder holds."""
    return sorted(p.parent.name for p in folder.glob("ktl-*/SKILL.md")) if folder.is_dir() else []


def installed_by_gh(skill: Path) -> str:
    """The ref `gh skill install` named in the metadata block it wrote, or ''."""
    ref = read_skill_md(skill / "SKILL.md")[1].get("github-ref", "")
    return ref.rsplit("/", 1)[-1]


def state(folder: Path, name: str, carried: list[str]) -> tuple[str, bool]:
    """One installed skill's line in `status`, and whether it matches this package."""
    skill = folder / name
    if name not in carried:
        return "not in this package: an older release's, or another's", False
    changed, not_executable = compare(skill, skills_dir() / name)
    ref = installed_by_gh(skill)
    theirs = release_of(skill)
    source = f"; installed by gh skill from {ref}" if ref else ""
    if not ref and theirs and theirs != release():
        source = f"; installed from ktl {theirs}"
    if changed:
        shown = ", ".join(changed[:3]) + (", ..." if len(changed) > 3 else "")
        count = f"{len(changed)} file{'s' if len(changed) != 1 else ''}"
        return f"differs from this package in {count} ({shown}){source}", False
    lost = f", though {len(not_executable)} script{'s' if len(not_executable) != 1 else ''} lost the executable bit" if not_executable else ""
    return f"same as this package{lost}{source}", True


def left_elsewhere(scope: str, dest: Path) -> list[Path]:
    """The other folders at this scope whose KTL skills are not this package's.

    A person who updates one agent's copy and uses another agent keeps the
    earlier release there, and nothing else tells them. A folder that cannot
    be read is passed over: the install itself is done by now.
    """
    carried = skill_names()
    left = []
    for folder in folders_to_check(None, scope):
        if folder == dest:
            continue
        try:
            differs = any(not state(folder, name, carried)[1] for name in installed(folder))
        except OSError:
            continue
        if differs:
            left.append(folder)
    return left


def agents_here() -> list[str]:
    """The agents whose settings folder the home folder holds."""
    return sorted(agent for agent, folder in AGENT_HOMES.items() if (Path.home() / folder).is_dir())


def cmd_list(args: argparse.Namespace) -> int:
    for name in skill_names():
        description = read_skill_md(skills_dir() / name / "SKILL.md")[0].get("description", "")
        print(f"{name}\t{first_sentence(description)}")
    return 0


def cmd_path(args: argparse.Namespace) -> int:
    print(package_root() if args.marketplace else skills_dir())
    return 0


def cmd_install(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.dest is not None and (args.agent or args.scope):
        parser.error("give --dest, or --scope with an optional --agent, not both")
    if args.dest is None and not args.scope:
        parser.error("name the scope (--scope user|project), or a folder with --dest")
    available = skill_names()
    names = sorted(set(args.skill)) if args.skill else available
    unknown = [n for n in names if n not in available]
    if unknown:
        parser.error(f"no skill named {', '.join(unknown)}; this package carries {', '.join(available)}")
    if args.agent and args.agent not in AGENTS:
        parser.error(
            f"no agent named {args.agent}; --agent takes {one_of(sorted(AGENTS))}. "
            "For any other agent, give the folder it reads with --dest in place of --scope and --agent"
        )
    agent = args.agent or DEFAULT_AGENT
    dest = args.dest if args.dest is not None else target_folder(agent, args.scope)
    here = agents_here()
    replaced: dict[str, list[str]] = {}
    for name in names:
        if later(dest / name):
            replaced.setdefault(later(dest / name), []).append(name)
    install(names, dest)
    served = "" if args.dest is not None else f" for {agent}"
    print(f"Installed {len(names)} skill{'s' if len(names) != 1 else ''} from ktl {version()}{served} into {dest}: {', '.join(names)}")
    for theirs, held in replaced.items():
        print(f"ktl {theirs}, a later release, had installed {', '.join(held)} there.")
    if args.dest is None:
        if not args.agent:
            others = " or ".join(f"--agent {name}" for name in sorted(AGENTS) if name != DEFAULT_AGENT)
            print(f"No --agent was named, so {DEFAULT_AGENT} is the agent. For another agent, add {others}.")
            if here and DEFAULT_AGENT not in here:
                found = " and ".join(f"~/{AGENT_HOMES[name]}" for name in here)
                print(f"The home folder held {found} and no ~/{AGENT_HOMES[DEFAULT_AGENT]}, so your agent may be {one_of(here)}.")
        left = left_elsewhere(args.scope, dest)
        if left:
            hold = "also holds" if len(left) == 1 else "also hold"
            print(
                f"{' and '.join(where(folder) for folder in left)} {hold} KTL skills, and they differ from this "
                f"package's. To replace them, run ktl skills update --scope {args.scope}."
            )
    return 0


def them(names: list[str]) -> str:
    return "it" if len(names) == 1 else "them"


def cmd_update(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Replace the KTL skills in each folder an agent reads that holds them.

    A folder that holds no KTL skill is passed over, and a skill a folder
    lacks is not added: `install` does both. A copy that differs only in a
    script that lost its executable bit gets the bit back, whoever installed
    it, since the skills run their scripts. Four kinds of copy are left,
    each with a line that says why. `gh skill update` keeps the source and
    any pin that `gh skill install` wrote into a copy, so it updates that
    copy. A link may lead into a checkout or another tool's store, so update
    writes neither through it nor over it. A copy whose marker names a later
    release would go back to an earlier one, which a person asks for with
    `install`. A skill this package does not carry is an older release's or
    another's. A link is reported last, since the copy it leads to may be
    one this run replaced.
    """
    if args.dest is not None and args.scope:
        parser.error("give --dest, or --scope, not both")
    carried = skill_names()
    folders = folders_to_check(args.dest, args.scope)
    found = failed = False
    links: list[Path] = []
    for folder, readers in folders.items():
        stale: list[str] = []
        by_gh: list[str] = []
        foreign: list[str] = []
        mended: list[str] = []
        newer: dict[str, list[str]] = {}
        linked = len(links)
        try:
            present = installed(folder)
            found = found or bool(present)
            for name in present:
                skill = folder / name
                if name not in carried:
                    foreign.append(name)
                    continue
                changed, not_executable = compare(skill, skills_dir() / name)
                if skill.is_symlink():
                    if changed:
                        links.append(skill)
                elif not changed:
                    if not_executable:
                        restore_executable(skill, not_executable)
                        mended.append(name)
                elif installed_by_gh(skill):
                    by_gh.append(name)
                elif later(skill):
                    newer.setdefault(later(skill), []).append(name)
                else:
                    stale.append(name)
            if stale:
                install(stale, folder)
        except OSError as error:
            failed = True
            report(error)
            continue
        agents = sorted({reader.split(",")[0] for reader in readers})
        served = f" for {', '.join(agents)}" if agents else ""
        if stale:
            count = f"{len(stale)} skill{'s' if len(stale) != 1 else ''}"
            print(f"Updated {count} from ktl {version()}{served} in {where(folder)}: {', '.join(stale)}")
        if mended:
            print(f"Marked the scripts executable again{served} in {where(folder)}: {', '.join(mended)}")
        if present and not (stale or mended or by_gh or newer) and len(links) == linked:
            print(f"Nothing to update from ktl {version()}{served} in {where(folder)}.")
        if by_gh:
            scan = f"--dir {folder} " if args.dest is not None else ""
            print(
                f"Left {', '.join(by_gh)} in {where(folder)}: gh skill installed {them(by_gh)}. "
                f"To update {them(by_gh)}, run gh skill update {scan}{' '.join(by_gh)}."
            )
        for theirs, held in newer.items():
            print(
                f"Left {', '.join(held)} in {where(folder)}: ktl {theirs} installed {them(held)}, and this is the "
                f"earlier ktl {release()}. Only ktl skills install replaces a later release's copy."
            )
        if foreign:
            print(f"Left {', '.join(foreign)} in {where(folder)}: this package does not carry {them(foreign)}.")
    groups: dict[tuple[Path, Path, bool], list[str]] = {}
    for link in links:
        try:
            same = state(link.parent, link.name, carried)[1]
        except OSError as error:
            failed = True
            report(error)
            continue
        target = Path(os.path.normpath(link.parent / os.readlink(link))).parent
        groups.setdefault((link.parent, target, same), []).append(link.name)
    for (folder, target, same), names in groups.items():
        if same:
            agents = sorted({reader.split(",")[0] for reader in folders[folder]})
            reader = ", ".join(agents) if agents else "it"
            reads = "reads" if len(agents) < 2 else "read"
            copies = "the copy" if len(names) == 1 else "the copies"
            print(f"{where(folder)} links {', '.join(names)} to {where(target)}, so {reader} {reads} {copies} updated there.")
        else:
            kind = "it is a link" if len(names) == 1 else "they are links"
            print(f"Left {', '.join(names)} in {where(folder)}: {kind} to {where(target)}, and update replaces no link.")
    if not found and not failed:
        if args.dest is not None:
            how = f"ktl skills install --dest {args.dest}"
        else:
            how = (
                f"ktl skills install --scope {args.scope or 'user'} --agent NAME, where NAME is "
                f"{one_of(sorted(AGENTS))}. For a folder another agent reads, give --dest to install and to update"
            )
        print(f"No KTL skill in {', '.join(where(folder) for folder in folders)}. To install them, run {how}.")
        return 1
    return 1 if failed else 0


def cmd_status(args: argparse.Namespace) -> int:
    carried = skill_names()
    print(f"ktl {version()} carries {', '.join(carried)}.")
    in_step, empty = True, []
    for folder, readers in folders_to_check(args.dest).items():
        present = installed(folder)
        if not present:
            empty.append(where(folder))
            continue
        print(where(folder) + (f" (read by {'; '.join(readers)})" if readers else ""))
        for name in present:
            line, same = state(folder, name, carried)
            in_step = in_step and same
            print(f"  {name:<14} {line}")
        absent = [name for name in carried if name not in present]
        if absent:
            print(f"  {'not here':<14} {', '.join(absent)}")
    if empty:
        print(f"No KTL skill in {', '.join(empty)}.")
    if not in_step:
        only = f" --dest {args.dest}" if args.dest is not None else ""
        print(f"To replace the copies that differ, run ktl skills update{only}.")
    return 0 if in_step else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ktl",
        description="List, locate, install, update and check the Knowledge Trust Ladder (KTL) skills this package carries, "
        "and set the GitHub settings the workflows they install need.",
    )
    parser.add_argument("--version", action="version", version=f"ktl {version()}")
    groups = parser.add_subparsers(dest="group", metavar="{skills,gh}")
    skills = groups.add_parser("skills", help="the six skills: list (the default), path, install, update, status")
    actions = skills.add_subparsers(dest="action", metavar="{list,path,install,update,status}")

    actions.add_parser("list", help="name each skill, with the first sentence of its description")

    path = actions.add_parser("path", help="print the folder that holds the skills")
    path.add_argument(
        "--marketplace",
        action="store_true",
        help="print the folder that holds .claude-plugin/ instead, for `claude plugin marketplace add`",
    )

    table = "\n".join(
        f"  {agent:<15} project: {project}/   user: ~/{user}/" for agent, (project, user) in sorted(AGENTS.items())
    )
    install_parser = actions.add_parser(
        "install",
        help="copy the skills into the folder an agent reads",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Copy the skills into the folder an agent reads, replacing any earlier copy of each, and "
        f"leave a {MARKER} file in each that names this release.",
        epilog=f"Where each agent reads skills (project scope is relative to the repository's top folder):\n{table}\n\n"
        f"With no --agent, the agent is {DEFAULT_AGENT}. Give --dest for any other agent or folder. "
        "To update every agent's copy later, run ktl skills update.",
    )
    install_parser.add_argument(
        "--agent",
        metavar="{" + ",".join(sorted(AGENTS)) + "}",
        help=f"the agent whose folder to use (default: {DEFAULT_AGENT})",
    )
    install_parser.add_argument("--scope", choices=["user", "project"], help="the user's folder, or this project's")
    install_parser.add_argument("--dest", type=Path, help="install into this folder instead")
    install_parser.add_argument(
        "--skill",
        action="append",
        metavar="NAME",
        help="install only this skill; repeat for more (default: all six)",
    )

    update = actions.add_parser(
        "update",
        help="replace the KTL skills in every folder an agent reads that holds them",
        description="Replace each KTL skill in the folders an agent reads, at project and user scope, with this "
        "package's copy, whichever agent reads the folder. A skill a folder lacks is not added. A script that "
        "lost its executable bit gets it back. A copy gh skill installed, a link, a copy a later release of ktl "
        "installed, and a skill this package does not carry are left as they are, each with a line that says so, "
        "and the exit is still 0. ktl skills status shows what update would replace. Exits 1 when it finds no KTL "
        "skill, or cannot write a folder.",
    )
    update.add_argument("--scope", choices=["user", "project"], help="only the user's folders, or only this project's")
    update.add_argument("--dest", type=Path, help="update this folder only")

    status = actions.add_parser(
        "status",
        help="say whether the KTL skills in each folder an agent reads are this package's",
        description="For each folder an agent reads skills from, at project and user scope, say whether each KTL "
        "skill there is the same as this package's copy. A copy gh skill installed counts as the same when only "
        "gh's own rewrite of its SKILL.md differs. Exits 1 when an installed copy differs, so a script can act on it.",
    )
    status.add_argument("--dest", type=Path, help="check this folder only")

    from ktl import gh

    gh.add_parser(groups)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.group == "gh":
        from ktl import gh

        return gh.main(args)
    if args.group != "skills":
        parser.print_help()
        return 2
    try:
        if args.action in (None, "list"):
            return cmd_list(args)
        if args.action == "path":
            return cmd_path(args)
        if args.action == "status":
            return cmd_status(args)
        if args.action == "update":
            return cmd_update(args, parser)
        return cmd_install(args, parser)
    except OSError as error:
        report(error)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
