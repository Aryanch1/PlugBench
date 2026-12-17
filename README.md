# PlugBench

A small workbench of agent plugin examples, plus a command line tool to list, search, validate, install, index and scaffold them. Built and maintained by Aryanmouli Cherupalli.

Agents get better when their tools arrive as tidy bundles. PlugBench shows the bundle shape in the open: every plugin is one plain folder with a small manifest, and everything else is optional. Copy a folder, edit the words, and the plugin is yours.

## How a plugin is shaped

Each plugin lives in its own folder under the plugins directory. The one required file is the manifest, plugin.json, which names the plugin and says what it can do. Beside the manifest a plugin may carry skills for agent playbooks, commands for named prompts, a hooks file for lifecycle moments, and assets for supporting files.

The marketplace file at the root indexes every plugin with its version, category, capabilities and surfaces, so other tools can browse the collection without walking the tree. The index command rebuilds it, and the validate command fails when it drifts from the folders on disk.

## Quick start

Clone the repo and run the tool straight from source. No dependencies beyond Python 3.10 or newer.

```
git clone https://github.com/Aryanch1/PlugBench.git
cd PlugBench
PYTHONPATH=src python3 -m plugbench list
```

## Commands

```
PYTHONPATH=src python3 -m plugbench list
PYTHONPATH=src python3 -m plugbench search changelog
PYTHONPATH=src python3 -m plugbench show release-notes
PYTHONPATH=src python3 -m plugbench validate
PYTHONPATH=src python3 -m plugbench index
PYTHONPATH=src python3 -m plugbench install release-notes repo-scout
PYTHONPATH=src python3 -m plugbench install --all --dest .agents/plugins
PYTHONPATH=src python3 -m plugbench new my-plugin --description "Use when a repeatable job needs a bundle."
```

Installing copies plain plugin folders into your project, so you own the files and can edit them freely. Point the destination at wherever your agent reads plugins from. Installing never overwrites a folder that already exists.

## The plugins

Engineering: Release Notes, API Sentinel and Repo Scout.

Productivity: Standup Brief, Doc Polish and Meeting Brief.

Every bundled skill follows the same shape: when to use it, the steps, and what done means. Short enough to read in a minute, strict enough to change behavior. Repo Scout also carries a hooks example and a named command, so the optional surfaces are visible in real files rather than only in this document.

## Writing your own

Run the new command to scaffold a plugin, fill in the starter skill, then run validate and index. The validator checks the manifest fields, the name against the folder, the version shape, the description length, the hooks file and duplicate names, so agents can load your plugins reliably.

## Tests

```
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

MIT. Copyright (c) Aryanmouli Cherupalli. See the LICENSE file for the full text.
