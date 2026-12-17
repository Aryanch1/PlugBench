"""Core logic for PlugBench: discover, validate, search, install and scaffold agent plugins.

A PlugBench plugin is a plain folder. The only required file is plugin.json,
a small manifest that names the plugin and says what it can do. Optional
surfaces sit beside it: skills/ for agent playbooks, commands/ for named
prompts, and hooks.json for lifecycle hooks. A marketplace.json file at the
collection root indexes every plugin so tools can find them without walking
the tree.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

MANIFEST_NAME = "plugin.json"
MARKETPLACE_NAME = "marketplace.json"
REQUIRED_FIELDS = ("name", "version", "description", "author", "category")
KNOWN_SURFACES = ("skills", "commands", "hooks.json", "assets")
NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


@dataclass
class Plugin:
    """One plugin folder plus its parsed manifest."""

    path: Path
    manifest: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return str(self.manifest.get("name", self.path.name))

    @property
    def description(self) -> str:
        return str(self.manifest.get("description", ""))

    @property
    def category(self) -> str:
        return str(self.manifest.get("category", ""))

    @property
    def capabilities(self) -> list:
        caps = self.manifest.get("capabilities", [])
        return caps if isinstance(caps, list) else []

    def surfaces(self) -> list:
        """Names of the optional surfaces this plugin actually ships."""
        return [s for s in KNOWN_SURFACES if (self.path / s).exists()]


def plugins_dir(root: Path) -> Path:
    return Path(root) / "plugins"


def discover_plugins(root: Path) -> list:
    """Return every plugin under root/plugins, sorted by folder name."""
    base = plugins_dir(root)
    if not base.is_dir():
        return []
    found = []
    for child in sorted(base.iterdir()):
        if child.is_dir() and (child / MANIFEST_NAME).is_file():
            found.append(load_plugin(child))
    return found


def load_plugin(path: Path) -> Plugin:
    """Load one plugin folder. A broken manifest yields an empty dict so
    validation can report the problem instead of crashing discovery."""
    path = Path(path)
    try:
        manifest = json.loads((path / MANIFEST_NAME).read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            manifest = {}
    except (OSError, json.JSONDecodeError):
        manifest = {}
    return Plugin(path=path, manifest=manifest)


def validate_plugin(plugin: Plugin) -> list:
    """Return a list of human readable problems; empty means valid."""
    problems = []
    manifest = plugin.manifest
    if not manifest:
        return [f"{plugin.path.name}: {MANIFEST_NAME} is missing or not valid JSON"]
    for field_name in REQUIRED_FIELDS:
        value = manifest.get(field_name)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{plugin.path.name}: manifest field '{field_name}' is missing or empty")
    name = manifest.get("name", "")
    if isinstance(name, str) and name:
        if not NAME_PATTERN.match(name):
            problems.append(f"{plugin.path.name}: name '{name}' must be lowercase words joined by hyphens")
        if name != plugin.path.name:
            problems.append(f"{plugin.path.name}: manifest name '{name}' does not match the folder name")
    version = manifest.get("version", "")
    if isinstance(version, str) and version and not VERSION_PATTERN.match(version):
        problems.append(f"{plugin.path.name}: version '{version}' must look like 1.2.3")
    description = manifest.get("description", "")
    if isinstance(description, str) and len(description) > 200:
        problems.append(f"{plugin.path.name}: description is longer than 200 characters")
    caps = manifest.get("capabilities", [])
    if not isinstance(caps, list) or not all(isinstance(c, str) and c.strip() for c in caps):
        problems.append(f"{plugin.path.name}: capabilities must be a list of short strings")
    hooks = plugin.path / "hooks.json"
    if hooks.exists():
        try:
            parsed = json.loads(hooks.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                problems.append(f"{plugin.path.name}: hooks.json must contain a JSON object")
        except (OSError, json.JSONDecodeError):
            problems.append(f"{plugin.path.name}: hooks.json is not valid JSON")
    for surface in ("skills", "commands"):
        folder = plugin.path / surface
        if folder.exists() and not any(folder.rglob("*.md")):
            problems.append(f"{plugin.path.name}: {surface}/ exists but holds no markdown files")
    if not plugin.surfaces():
        problems.append(f"{plugin.path.name}: plugin ships no skills, commands, hooks or assets")
    return problems


def validate_all(root: Path) -> list:
    """Validate every plugin plus cross plugin rules such as duplicate names."""
    plugins = discover_plugins(root)
    problems = []
    for plugin in plugins:
        problems.extend(validate_plugin(plugin))
    seen = {}
    for plugin in plugins:
        if plugin.name in seen:
            problems.append(f"duplicate plugin name '{plugin.name}' in {seen[plugin.name]} and {plugin.path.name}")
        seen[plugin.name] = plugin.path.name
    return problems


def build_marketplace(root: Path) -> dict:
    """Build the marketplace index dict for every valid plugin under root."""
    entries = []
    for plugin in discover_plugins(root):
        entries.append(
            {
                "name": plugin.name,
                "version": plugin.manifest.get("version", ""),
                "description": plugin.description,
                "category": plugin.category,
                "capabilities": plugin.capabilities,
                "surfaces": plugin.surfaces(),
                "path": f"plugins/{plugin.path.name}",
            }
        )
    entries.sort(key=lambda e: e["name"])
    return {"name": "plugbench", "plugins": entries}


def write_marketplace(root: Path) -> Path:
    target = Path(root) / MARKETPLACE_NAME
    target.write_text(json.dumps(build_marketplace(root), indent=2) + "\n", encoding="utf-8")
    return target


def marketplace_problems(root: Path) -> list:
    """Check the stored marketplace.json still matches the plugins on disk."""
    target = Path(root) / MARKETPLACE_NAME
    if not target.is_file():
        return [f"{MARKETPLACE_NAME} is missing; run the index command to create it"]
    try:
        stored = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [f"{MARKETPLACE_NAME} is not valid JSON"]
    if stored != build_marketplace(root):
        return [f"{MARKETPLACE_NAME} is out of date; run the index command to refresh it"]
    return []


def search_plugins(root: Path, query: str) -> list:
    """Case insensitive search across name, description, category and capabilities."""
    terms = [t.lower() for t in query.split() if t.strip()]
    if not terms:
        return discover_plugins(root)
    matches = []
    for plugin in discover_plugins(root):
        haystack = " ".join(
            [plugin.name, plugin.description, plugin.category, " ".join(plugin.capabilities)]
        ).lower()
        if all(term in haystack for term in terms):
            matches.append(plugin)
    return matches


def find_plugin(root: Path, name: str):
    for plugin in discover_plugins(root):
        if plugin.name == name:
            return plugin
    return None


def install_plugin(root: Path, name: str, dest: Path) -> Path:
    """Copy one plugin folder into dest/<name>. Refuses to overwrite."""
    plugin = find_plugin(root, name)
    if plugin is None:
        raise ValueError(f"no plugin named '{name}'")
    problems = validate_plugin(plugin)
    if problems:
        raise ValueError("plugin is not valid: " + "; ".join(problems))
    target = Path(dest) / plugin.name
    if target.exists():
        raise ValueError(f"{target} already exists; remove it first if you want a fresh copy")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(plugin.path, target)
    return target


def scaffold_plugin(root: Path, name: str, description: str, category: str = "productivity") -> Path:
    """Create a new plugin folder with a manifest and a starter skill."""
    if not NAME_PATTERN.match(name):
        raise ValueError("name must be lowercase words joined by hyphens, for example release-notes")
    if not description.strip():
        raise ValueError("description must not be empty")
    folder = plugins_dir(root) / name
    if folder.exists():
        raise ValueError(f"{folder} already exists")
    (folder / "skills" / name).mkdir(parents=True)
    manifest = {
        "name": name,
        "version": "0.1.0",
        "description": description.strip(),
        "author": "Aryanmouli Cherupalli",
        "category": category,
        "capabilities": [],
    }
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    title = name.replace("-", " ").title()
    skill = (
        f"# {title}\n\n"
        "## When to use this\n\n"
        f"{description.strip()}\n\n"
        "## Steps\n\n"
        "1. Read the request and restate the goal in one line.\n"
        "2. Do the smallest useful version of the work.\n"
        "3. Show the result and name anything still open.\n\n"
        "## Done means\n\n"
        "The result is visible, checked, and ready for a human to use.\n"
    )
    (folder / "skills" / name / "SKILL.md").write_text(skill, encoding="utf-8")
    return folder
