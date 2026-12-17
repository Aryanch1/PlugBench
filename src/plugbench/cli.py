"""Command line interface for PlugBench."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core


def _root(args) -> Path:
    if args.root:
        return Path(args.root)
    # Default: the repository root, two levels above this package's src folder
    # when running from a checkout, otherwise the current directory.
    here = Path(__file__).resolve()
    candidate = here.parents[2]
    if (candidate / "plugins").is_dir():
        return candidate
    return Path.cwd()


def _print_plugin(plugin) -> None:
    surfaces = ", ".join(plugin.surfaces()) or "none"
    print(f"{plugin.name}  [{plugin.category}]  surfaces: {surfaces}")
    print(f"  {plugin.description}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="plugbench", description="Browse, validate, install and scaffold agent plugins.")
    parser.add_argument("--root", help="collection root that holds the plugins folder")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list every plugin in the collection")

    p_search = sub.add_parser("search", help="search plugins by keyword")
    p_search.add_argument("query", nargs="+")

    p_show = sub.add_parser("show", help="show one plugin in detail")
    p_show.add_argument("name")

    sub.add_parser("validate", help="validate every plugin and the marketplace index")
    sub.add_parser("index", help="rebuild marketplace.json from the plugins on disk")

    p_install = sub.add_parser("install", help="copy plugins into a destination folder")
    p_install.add_argument("names", nargs="*")
    p_install.add_argument("--all", action="store_true", help="install every plugin")
    p_install.add_argument("--dest", default=".agents/plugins", help="destination folder")

    p_new = sub.add_parser("new", help="scaffold a new plugin")
    p_new.add_argument("name")
    p_new.add_argument("--description", required=True)
    p_new.add_argument("--category", default="productivity")

    args = parser.parse_args(argv)
    root = _root(args)

    if args.command == "list":
        plugins = core.discover_plugins(root)
        if not plugins:
            print("No plugins found.")
            return 1
        for plugin in plugins:
            _print_plugin(plugin)
        return 0

    if args.command == "search":
        matches = core.search_plugins(root, " ".join(args.query))
        if not matches:
            print("No plugins match that search.")
            return 1
        for plugin in matches:
            _print_plugin(plugin)
        return 0

    if args.command == "show":
        plugin = core.find_plugin(root, args.name)
        if plugin is None:
            print(f"No plugin named '{args.name}'.")
            return 1
        _print_plugin(plugin)
        print(f"  version: {plugin.manifest.get('version', '')}")
        print(f"  author: {plugin.manifest.get('author', '')}")
        caps = ", ".join(plugin.capabilities) or "none listed"
        print(f"  capabilities: {caps}")
        print(f"  path: {plugin.path}")
        return 0

    if args.command == "validate":
        problems = core.validate_all(root) + core.marketplace_problems(root)
        if problems:
            for problem in problems:
                print(f"PROBLEM {problem}")
            return 1
        count = len(core.discover_plugins(root))
        print(f"All {count} plugins are valid and the marketplace index is current.")
        return 0

    if args.command == "index":
        target = core.write_marketplace(root)
        count = len(core.discover_plugins(root))
        print(f"Wrote {target} with {count} plugins.")
        return 0

    if args.command == "install":
        names = [p.name for p in core.discover_plugins(root)] if args.all else args.names
        if not names:
            print("Name at least one plugin, or pass --all.")
            return 1
        failed = False
        for name in names:
            try:
                target = core.install_plugin(root, name, Path(args.dest))
                print(f"Installed {name} to {target}")
            except ValueError as exc:
                print(f"Could not install {name}: {exc}")
                failed = True
        return 1 if failed else 0

    if args.command == "new":
        try:
            folder = core.scaffold_plugin(root, args.name, args.description, args.category)
        except ValueError as exc:
            print(f"Could not create plugin: {exc}")
            return 1
        print(f"Created {folder}")
        print("Fill in the starter skill, then run validate and index.")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
