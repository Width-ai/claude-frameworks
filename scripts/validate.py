#!/usr/bin/env python3
"""Validate the claude-frameworks repo.

Checks every area, skill, and guide, the README indexes that list
them, shared files, and, for areas that are also Claude Code plugins,
their agents and plugin manifests.

Dependency-free, so it runs anywhere with Python 3.9 or later:

    python3 scripts/validate.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Top-level folders that are not areas. Hidden folders are skipped too.
NOT_AREAS = {"guides", "templates", "scripts", "node_modules"}

SKILL_LINE_BUDGET = 500
MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
RESERVED_WORDS = ("claude", "anthropic")
NONPORTABLE_KEYS = ("allowed-tools", "compatibility")
GUIDE_SECTIONS = [
    "## What it's used for",
    "## At a glance",
    "## How it works",
    "## Setup",
    "## Using it",
    "## Troubleshooting",
]
# Paths to bundled files, such as references/rules.md. The lookbehind skips URLs.
BUNDLED_PATH_RE = re.compile(
    r"(?<![\w/.-])(?:references|scripts|assets)/[A-Za-z0-9_./-]*[A-Za-z0-9_-]"
)
# A main guide ties an area's skills together. Its file name is the area's main keyword.
MAIN_GUIDE_SECTIONS = [
    ("## <a question about the keyword>?", r"^## .+\?\s*$"),
    ("## What you can do with it", r"^## What you can do with it\s*$"),
    ("## The skills", r"^## The skills\s*$"),
    ("## How it works", r"^## How it works\s*$"),
    ("## What makes it reliable", r"^## What makes it reliable\s*$"),
    ("## Getting started", r"^## Getting started\s*$"),
    ("## FAQ", r"^## FAQ\s*$"),
]
VERSION_ROW_RE = re.compile(r"(?m)^\|\s*\*\*Version\*\*\s*\|\s*([^|]*?)\s*\|\s*$")
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
SHARED_RE = re.compile(r"^# Shared module\. Canonical copy: (\S+)")
SHARED_MD_RE = re.compile(r"^(?:<!--|#)\s*Shared file\. Canonical copy: (\S+?)\s*(?:-->)?\s*$")
# Folders an area may hold besides skills, when the area is also a Claude Code plugin.
PLUGIN_DIRS = {"agents", ".claude-plugin"}
RESERVED_MARKETPLACES = {"claude-code-marketplace", "claude-code-plugins", "claude-plugins-official",
                         "anthropic-marketplace", "anthropic-plugins", "agent-skills", "life-sciences"}
EM_DASH = "\u2014"
PLACEHOLDER = "TODO:"

errors: list[str] = []


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def error(path: Path, message: str) -> None:
    errors.append(f"{rel(path)}: {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> dict:
    """Parse the small YAML subset skills use: scalars, block scalars, and one nested map."""
    match = re.match(r"\A---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise ValueError("must start with YAML frontmatter between --- lines")
    lines = match.group(1).split("\n")
    data: dict = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key_match = re.match(r"^([A-Za-z0-9_-]+):(?:\s+(.*))?$", line)
        if not key_match:
            raise ValueError(f"can't read frontmatter line {line!r}")
        key, value = key_match.group(1), (key_match.group(2) or "").strip()
        if key in data:
            raise ValueError(f"duplicate frontmatter key {key!r}")

        block: list[str] = []
        while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
            block.append(lines[i])
            i += 1
        while block and not block[-1].strip():
            block.pop()

        if value[:1] in ("|", ">"):
            stripped = [b.strip() for b in block]
            joiner = "\n" if value.startswith("|") else " "
            data[key] = joiner.join(s for s in stripped if s)
        elif not value and block:
            nested = {}
            for b in block:
                if not b.strip():
                    continue
                nested_match = re.match(r"^\s+([A-Za-z0-9_-]+):(?:\s+(.*))?$", b)
                if not nested_match:
                    raise ValueError(f"can't read nested frontmatter line {b!r} under {key!r}")
                nested[nested_match.group(1)] = unquote((nested_match.group(2) or "").strip())
            data[key] = nested
        else:
            quoted = len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'"
            if not quoted and ": " in value:
                raise ValueError(
                    f"{key!r} has ': ' in an unquoted value, which breaks YAML. "
                    "Quote it or use the '>' block form."
                )
            if block:
                value = " ".join([value] + [b.strip() for b in block if b.strip()])
            data[key] = unquote(value)
    return data


def check_text_rules(path: Path, text: str, placeholders: bool, em_dashes: bool) -> None:
    if placeholders and PLACEHOLDER in text:
        line = text[: text.index(PLACEHOLDER)].count("\n") + 1
        error(path, f"has a leftover {PLACEHOLDER} placeholder (line {line})")
    if em_dashes and EM_DASH in text:
        line = text[: text.index(EM_DASH)].count("\n") + 1
        error(path, f"has an em dash (line {line}). Use a comma, colon, parentheses, or two sentences.")


def check_skill(area: Path, skill_dir: Path, seen_names: dict[str, Path]) -> str | None:
    """Validate one skill folder. Returns its metadata.version when readable."""
    skill_md = skill_dir / "SKILL.md"
    text = read(skill_md)
    check_text_rules(skill_md, text, placeholders=True, em_dashes=False)

    line_count = len(text.splitlines())
    if line_count > SKILL_LINE_BUDGET:
        error(skill_md, f"has {line_count} lines, over the {SKILL_LINE_BUDGET}-line limit. Move detail into references/.")

    # Every bundled file must be mentioned in SKILL.md, or Claude won't know to read it.
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file() or path == skill_md or path.name in IGNORED_FILES:
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue  # Python's own cache, ignored by .gitignore
        relpath = path.relative_to(skill_dir).as_posix()
        if path.name.lower() == "readme.md":
            error(path, "skill folders hold only what Claude needs. Put docs for people in the guide.")
        elif relpath not in text:
            error(path, "isn't mentioned in SKILL.md, so Claude won't know to read it")

    # Every bundled path SKILL.md mentions must exist.
    for mentioned in sorted(set(BUNDLED_PATH_RE.findall(text))):
        if not (skill_dir / mentioned).exists():
            error(skill_md, f"mentions {mentioned}, which doesn't exist in the skill folder")

    try:
        meta = parse_frontmatter(text)
    except ValueError as exc:
        error(skill_md, f"frontmatter: {exc}")
        return None

    name = meta.get("name", "")
    if not isinstance(name, str) or not name:
        error(skill_md, "frontmatter is missing name")
    else:
        if name != skill_dir.name:
            error(skill_md, f"name {name!r} must match its folder name {skill_dir.name!r}")
        if not NAME_RE.match(name):
            error(skill_md, f"name {name!r} must be lowercase kebab-case")
        if len(name) > MAX_NAME_LENGTH:
            error(skill_md, f"name is {len(name)} characters, over the {MAX_NAME_LENGTH}-character limit")
        for word in RESERVED_WORDS:
            if word in name:
                error(skill_md, f"name can't contain the reserved word {word!r}")
        if name in seen_names:
            error(skill_md, f"name {name!r} is already used by {rel(seen_names[name])}. Names must be unique across the repo.")
        else:
            seen_names[name] = skill_dir

    description = meta.get("description", "")
    if not isinstance(description, str) or not description.strip():
        error(skill_md, "frontmatter is missing description")
    else:
        if len(description) > MAX_DESCRIPTION_LENGTH:
            error(skill_md, f"description is {len(description)} characters, over the {MAX_DESCRIPTION_LENGTH}-character limit")
        if "<" in description or ">" in description:
            error(skill_md, "description can't contain angle brackets")

    for key in NONPORTABLE_KEYS:
        if key in meta:
            error(skill_md, f"remove the {key!r} frontmatter key. Other skill hosts don't support it.")

    if "version" in meta:
        error(skill_md, "put version under metadata (metadata.version), not at the top level")
    metadata = meta.get("metadata")
    version = metadata.get("version", "") if isinstance(metadata, dict) else ""
    if not SEMVER_RE.match(version):
        error(skill_md, 'frontmatter needs metadata.version as semver, such as "1.0.0"')
        return None
    return version


def check_guide(area: Path, skill_dir: Path, version: str | None) -> None:
    name = skill_dir.name
    guide = ROOT / "guides" / area.name / f"{name}.md"
    if not guide.exists():
        error(skill_dir, f"has no guide. Create {rel(guide)} from templates/guide-template.md.")
        return
    text = read(guide)
    check_text_rules(guide, text, placeholders=True, em_dashes=True)

    if not text.lstrip().startswith("# "):
        error(guide, "must start with a # title")
    if f"](../../{area.name}/{name}/)" not in text:
        error(guide, f"is missing the **Skill folder:** link to ../../{area.name}/{name}/")

    positions = []
    for heading in GUIDE_SECTIONS:
        found = re.search(rf"(?m)^{re.escape(heading)}\s*$", text)
        if not found:
            error(guide, f"is missing the section {heading!r}")
        else:
            positions.append(found.start())
    if len(positions) == len(GUIDE_SECTIONS) and positions != sorted(positions):
        error(guide, "sections are out of order. Follow templates/guide-template.md.")

    row = VERSION_ROW_RE.search(text)
    if not row:
        error(guide, "is missing the **Version** row in At a glance")
    elif version and row.group(1) != version:
        error(guide, f"Version row says {row.group(1)!r} but SKILL.md metadata.version is {version!r}")


def check_main_guide(path: Path, area: str, skill_names: list[str], root_readme: str) -> None:
    """The main guide for an area: guides/<area>/<main-keyword>.md."""
    text = read(path)
    check_text_rules(path, text, placeholders=True, em_dashes=True)
    keyword = path.stem.replace("-", " ").lower()
    if not NAME_RE.match(path.stem):
        error(path, "main guide file names are the main keyword in lowercase kebab-case, such as claims-document-automation.md")
    title = text.lstrip().split("\n", 1)[0]
    if not title.startswith("# "):
        error(path, "must start with a # title")
    elif keyword not in title.lower():
        error(path, f"title must contain the main keyword {keyword!r} (taken from the file name)")
    first = re.search(r"(?m)^## (.+)\?\s*$", text)
    if first and keyword not in first.group(1).lower():
        error(path, f"the first section must be a question about the main keyword, such as ## What is {keyword}?")
    positions = []
    for label, pattern in MAIN_GUIDE_SECTIONS:
        found = re.search(f"(?m){pattern}", text)
        if not found:
            error(path, f"is missing the section {label!r}")
        else:
            positions.append(found.start())
    if len(positions) == len(MAIN_GUIDE_SECTIONS) and positions != sorted(positions):
        error(path, "sections are out of order. Follow templates/main-guide-template.md.")
    if f"](../../{area}/)" not in text:
        error(path, f"is missing a link to the area folder ../../{area}/")
    for name in skill_names:
        if f"]({name}.md" not in text:
            error(path, f"must link to the guide for {name} as ]({name}.md)")
    area_readme = ROOT / area / "README.md"
    if area_readme.exists() and f"../guides/{area}/{path.name}" not in read(area_readme):
        error(area_readme, f"must link to the main guide ../guides/{area}/{path.name}")
    if f"guides/{area}/{path.name}" not in root_readme:
        error(ROOT / "README.md", f"must link to the main guide guides/{area}/{path.name}")


def shared_canonical(path: Path) -> str | None:
    """The canonical file a shared .py or .md file names in its header, or None."""
    head = read(path).split("\n", 3)[:3]
    if path.suffix == ".py":
        match = SHARED_RE.match(head[0])
    else:
        match = next((m for m in (SHARED_MD_RE.match(line.strip()) for line in head) if m), None)
    return match.group(1) if match else None


def load_json(path: Path):
    try:
        return json.loads(read(path))
    except (OSError, ValueError) as exc:
        error(path, f"isn't valid JSON: {exc}")
        return None


def plugin_path_ok(path: Path, value, field: str) -> bool:
    if not isinstance(value, str) or not value.startswith("./") or ".." in value.split("/"):
        error(path, f"{field} paths must be strings that start with ./ and don't use .. ({value!r})")
        return False
    return True


def check_agents(area: Path, area_readme: str) -> list[str]:
    """Agent files: agents/<name>.md with name and description frontmatter. Returns the agent names."""
    names = []
    for path in sorted((area / "agents").iterdir()):
        if path.name in IGNORED_FILES:
            continue
        if path.suffix != ".md" or not path.is_file():
            error(path, "only agent .md files belong in agents/")
            continue
        text = read(path)
        check_text_rules(path, text, placeholders=True, em_dashes=False)
        try:
            meta = parse_frontmatter(text)
        except ValueError as exc:
            error(path, f"frontmatter: {exc}")
            continue
        name = meta.get("name", "")
        if name != path.stem:
            error(path, f"frontmatter name {name!r} must match the file name {path.stem!r}")
        if not NAME_RE.match(path.stem):
            error(path, "agent file names must be lowercase kebab-case")
        description = meta.get("description", "")
        if not isinstance(description, str) or not description.strip():
            error(path, "frontmatter is missing description")
        elif "<" in description or ">" in description:
            error(path, "description can't contain angle brackets")
        if f"agents/{path.name}" not in area_readme:
            error(area / "README.md", f"must list the agent {path.stem} with a link to agents/{path.name}")
        names.append(path.stem)
    return names


def check_plugin(area: Path, skill_dirs: list[Path], agent_names: list[str]) -> str | None:
    """<area>/.claude-plugin/plugin.json: names the plugin and lists every skill and agent. Returns the name."""
    path = area / ".claude-plugin" / "plugin.json"
    extra = [p for p in (area / ".claude-plugin").iterdir() if p.name != "plugin.json" and p.name not in IGNORED_FILES]
    for p in extra:
        error(p, "only plugin.json belongs in an area's .claude-plugin/")
    if not path.exists():
        error(area / ".claude-plugin", "has no plugin.json")
        return None
    data = load_json(path)
    if not isinstance(data, dict):
        return None
    name = data.get("name", "")
    if not isinstance(name, str) or not NAME_RE.match(name):
        error(path, "name must be lowercase kebab-case")
    elif name.startswith("claude-") or "anthropic" in name:
        error(path, f"name {name!r} can't start with claude- or contain anthropic")
    if not data.get("description"):
        error(path, "add a description")
    skills = data.get("skills", [])
    skills = [skills] if isinstance(skills, str) else skills
    listed = set()
    for value in skills if isinstance(skills, list) else []:
        if plugin_path_ok(path, value, "skills"):
            target = (area / value).resolve()
            if not (target / "SKILL.md").exists():
                error(path, f"skills entry {value} has no SKILL.md")
            listed.add(target)
    for skill_dir in skill_dirs:
        if skill_dir.resolve() not in listed:
            error(path, f"skills must list ./{skill_dir.name}")
    agents = data.get("agents", [])
    agents = [agents] if isinstance(agents, str) else agents
    listed_agents = set()
    for value in agents if isinstance(agents, list) else []:
        if plugin_path_ok(path, value, "agents"):
            if not (area / value).is_file():
                error(path, f"agents entry {value} doesn't exist")
            listed_agents.add(Path(value).stem)
    for agent in agent_names:
        if agents and agent not in listed_agents:
            error(path, f"agents must list ./agents/{agent}.md (an agents list replaces the default agents/ scan)")
    if (area / "bin").exists():
        error(area / "bin", "a bin/ folder stops the plugin installing in Claude Cowork and claude.ai")
    return name if isinstance(name, str) else None


def check_marketplace(plugins: dict[str, Path]) -> None:
    """.claude-plugin/marketplace.json at the root lists every area that is a plugin."""
    path = ROOT / ".claude-plugin" / "marketplace.json"
    if not path.exists():
        if plugins:
            error(ROOT / ".claude-plugin", "marketplace.json is missing; it must list " + ", ".join(sorted(plugins)))
        return
    data = load_json(path)
    if not isinstance(data, dict):
        return
    name = data.get("name", "")
    if not isinstance(name, str) or not re.match(r"^[A-Za-z0-9._-]+$", name or ""):
        error(path, "name must use only letters, digits, dots, underscores, and hyphens")
    elif name in RESERVED_MARKETPLACES or name.startswith(("anthropic-", "claudeai-", "claude-ai-")):
        error(path, f"name {name!r} is reserved")
    if not isinstance(data.get("owner"), dict) or not data["owner"].get("name"):
        error(path, "needs owner.name")
    entries = data.get("plugins", [])
    seen = set()
    for entry in entries if isinstance(entries, list) else []:
        pname, source = entry.get("name", ""), entry.get("source", "")
        if pname not in plugins:
            error(path, f"plugin {pname!r} doesn't match any area's plugin.json name")
        elif not isinstance(source, str) or (ROOT / source).resolve() != plugins[pname].resolve():
            error(path, f"plugin {pname!r} source must be ./{plugins[pname].name}")
        if not entry.get("description"):
            error(path, f"plugin {pname!r} needs a description")
        seen.add(pname)
    for pname in plugins:
        if pname not in seen:
            error(path, f"must list the plugin {pname!r}")


def main() -> int:
    root_readme_path = ROOT / "README.md"
    root_readme = read(root_readme_path) if root_readme_path.exists() else ""
    if not root_readme:
        errors.append("README.md: missing")
    check_text_rules(root_readme_path, root_readme, placeholders=True, em_dashes=True)

    for path in sorted((ROOT / "templates").glob("*.md")):
        check_text_rules(path, read(path), placeholders=False, em_dashes=True)
    guides_readme = ROOT / "guides" / "README.md"
    if guides_readme.exists():
        check_text_rules(guides_readme, read(guides_readme), placeholders=True, em_dashes=True)

    areas = [
        p for p in sorted(ROOT.iterdir())
        if p.is_dir() and not p.name.startswith(".") and p.name not in NOT_AREAS
    ]
    skills: list[tuple[Path, Path]] = []
    seen_names: dict[str, Path] = {}
    plugins: dict[str, Path] = {}

    for area in areas:
        if not NAME_RE.match(area.name):
            error(area, "area folder names must be lowercase kebab-case")
        if f"]({area.name}/)" not in root_readme:
            error(area, f"isn't linked from the root README's areas table as ]({area.name}/)")
        area_readme_path = area / "README.md"
        if not area_readme_path.exists():
            error(area, "has no README.md")
            area_readme = ""
        else:
            area_readme = read(area_readme_path)
            check_text_rules(area_readme_path, area_readme, placeholders=True, em_dashes=True)

        area_skill_dirs: list[Path] = []
        for child in sorted(area.iterdir()):
            if child.name in IGNORED_FILES or child == area_readme_path or (child.is_dir() and child.name in PLUGIN_DIRS):
                continue
            if child.is_file():
                error(child, "only README.md and skill folders belong in an area folder")
                continue
            if not (child / "SKILL.md").exists():
                error(child, "has no SKILL.md. Skills go directly inside an area folder: <area>/<skill-name>/SKILL.md.")
                continue
            skills.append((area, child))
            area_skill_dirs.append(child)

            version = check_skill(area, child, seen_names)
            check_guide(area, child, version)

            name = child.name
            if f"({name}/)" not in area_readme or f"../guides/{area.name}/{name}.md" not in area_readme:
                error(area_readme_path, f"must list {name} with links to ({name}/) and (../guides/{area.name}/{name}.md)")
            if f"guides/{area.name}/{name}.md" not in root_readme:
                error(root_readme_path, f"must list {name} in the Skills section with a link to guides/{area.name}/{name}.md")

        agent_names = check_agents(area, area_readme) if (area / "agents").is_dir() else []
        if (area / ".claude-plugin").is_dir():
            plugin_name = check_plugin(area, area_skill_dirs, agent_names)
            if plugin_name:
                plugins[plugin_name] = area
        elif agent_names:
            error(area / "agents", "agents only load from a plugin. Add .claude-plugin/plugin.json to the area.")

    check_marketplace(plugins)

    # A SKILL.md anywhere else won't be found by the indexes or installed the way the guides describe.
    skill_files = {child / "SKILL.md" for _, child in skills}
    for path in sorted(ROOT.rglob("SKILL.md")):
        if any(part.startswith(".") or part == "node_modules" for part in path.relative_to(ROOT).parts):
            continue
        if path not in skill_files:
            error(path, "is in the wrong place. Skills live at <area>/<skill-name>/SKILL.md.")

    # Shared files: every copy must match its canonical file. scripts/sync_shared.py copies them.
    for path in sorted(p for pattern in ("*.py", "*.md") for p in ROOT.rglob(pattern)):
        if any(part.startswith(".") or part in ("node_modules", "__pycache__") for part in path.relative_to(ROOT).parts):
            continue
        name = shared_canonical(path)
        if not name:
            continue
        canonical = ROOT / name
        if not canonical.exists():
            error(path, f"names a canonical copy that doesn't exist: {name}")
        elif path.resolve() != canonical.resolve() and path.read_bytes() != canonical.read_bytes():
            error(path, f"differs from its canonical copy {name}. Edit the canonical copy, then run python3 scripts/sync_shared.py.")

    # Every guide needs a skill, except one main guide per area.
    guides_dir = ROOT / "guides"
    skill_keys = {(a.name, s.name) for a, s in skills}
    area_skills: dict[str, list[str]] = {a.name: [] for a in areas}
    for a, s in skills:
        area_skills[a.name].append(s.name)
    main_guides: dict[str, list[Path]] = {}
    if guides_dir.exists():
        for path in sorted(guides_dir.rglob("*")):
            if path.is_dir() or path.name in IGNORED_FILES or path == guides_readme:
                continue
            parts = path.relative_to(guides_dir).parts
            if len(parts) != 2 or path.suffix != ".md":
                error(path, "guides go at guides/<area>/<skill-name>.md, or guides/<area>/<main-keyword>.md for the main guide")
            elif parts[0] not in area_skills:
                error(path, f"is in guides/{parts[0]}/, but there's no {parts[0]} area")
            elif (parts[0], path.stem) not in skill_keys:
                main_guides.setdefault(parts[0], []).append(path)
    for area, names in area_skills.items():
        found = main_guides.get(area, [])
        if len(found) > 1:
            for path in found:
                error(path, f"is not a skill guide, and {area} can have only one main guide. "
                      f"Rename it to match a skill, or keep one main guide.")
        elif found:
            check_main_guide(found[0], area, names, root_readme)
        elif len(names) >= 2:
            error(ROOT / "guides" / area, f"has {len(names)} skill guides and no main guide. "
                  "Create guides/<area>/<main-keyword>.md from templates/main-guide-template.md.")

    if errors:
        print(f"Found {len(errors)} problem(s):\n")
        for message in errors:
            print(f"  - {message}")
        return 1

    print(f"OK: {len(areas)} areas, {len(skills)} skills" + (f", {len(plugins)} plugin{'s' if len(plugins) != 1 else ''}" if plugins else "") + ", all valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
