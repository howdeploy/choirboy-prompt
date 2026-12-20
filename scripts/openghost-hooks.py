#!/usr/bin/env python3
"""Manage only Choirboy's two rules in OpenGhost's rules.json.

OpenGhost keeps the user's rules in ~/OpenGhost/rules.json as
{"version": 1, "rules": [...]}. Choirboy owns two rules by id:
choirboy-session-start (SessionStart, one command action per chunk of the
fixed context) and choirboy-artifact-stop (Stop). Every other rule and every
other top-level key in the file is left untouched.
"""

import argparse
import json
import os
from pathlib import Path
import tempfile


START_ID = "choirboy-session-start"
STOP_ID = "choirboy-artifact-stop"
MARK = "agent-plugin:vibe-lore"
SLOTS = 24
# The installers build their rules.json commands from these, and the adapters
# read them back, so one plugin location holds every number.
SETTINGS = "rules.json"


def expected_rules(start_template, stop_command, shell, slots):
    def action(command, timeout):
        item = {"type": "command", "command": command, "timeout": timeout}
        if shell:
            item["shell"] = shell
        return item

    start = {
        "id": START_ID,
        "on": True,
        "name": "Choirboy SessionStart",
        "event": "SessionStart",
        "mark": MARK,
        "then": [
            action(start_template.replace("{index}", str(index)), 20)
            for index in range(slots)
        ],
    }
    stop = {
        "id": STOP_ID,
        "on": True,
        "name": "Choirboy Artifact Stop",
        "event": "Stop",
        "mark": MARK,
        "then": [action(stop_command, 15)],
    }
    return [start, stop]


def load(path):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("rules.json must contain an object")
    if "rules" in data and not isinstance(data["rules"], list):
        raise ValueError("rules.json rules must be a list")
    return data


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".choirboy-openghost-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def configure(path, mode, start_template, stop_command, shell=None, slots=SLOTS):
    if mode == "status":
        if not path.exists():
            return "absent"
        data = load(path)
        rules = data.get("rules", [])
        current = {
            rule.get("id"): rule for rule in rules if isinstance(rule, dict)
        }
        expected = expected_rules(start_template, stop_command, shell, slots)
        if all(current.get(rule["id"]) == rule for rule in expected):
            return "current"
        if any(rule["id"] in current for rule in expected):
            return "stale"
        return "absent"

    if mode == "uninstall" and not path.exists():
        return "unchanged"

    data = load(path)
    rules = data.get("rules", [])
    expected = expected_rules(start_template, stop_command, shell, slots)
    owned = {rule["id"]: rule for rule in expected}

    if mode == "uninstall":
        kept = [
            rule
            for rule in rules
            if not (isinstance(rule, dict) and rule.get("id") in owned)
        ]
        if kept == rules:
            return "unchanged"
        data["version"] = 1
        data["rules"] = kept
        write(path, data)
        return "changed"

    merged = []
    placed = set()
    for rule in rules:
        identifier = rule.get("id") if isinstance(rule, dict) else None
        if identifier in owned:
            if identifier not in placed:
                merged.append(owned[identifier])
                placed.add(identifier)
        else:
            merged.append(rule)
    for identifier in (START_ID, STOP_ID):
        if identifier not in placed:
            merged.append(owned[identifier])

    if merged == rules and data.get("version") == 1:
        return "unchanged"
    data["version"] = 1
    data["rules"] = merged
    write(path, data)
    return "changed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("mode", choices=("install", "uninstall", "status"))
    parser.add_argument("start_template", help="command with {index} for each chunk")
    parser.add_argument("stop_command")
    parser.add_argument("--shell", choices=("bash", "powershell"))
    parser.add_argument("--slots", type=int, default=SLOTS)
    args = parser.parse_args()
    if args.slots < 1:
        parser.error("--slots must be at least 1")
    if "{index}" not in args.start_template:
        parser.error("start_template must contain {index}")
    try:
        print(
            configure(
                args.path,
                args.mode,
                args.start_template,
                args.stop_command,
                args.shell,
                args.slots,
            )
        )
    except (OSError, ValueError) as exc:
        parser.exit(1, f"openghost-hooks: refusing to update {args.path}: {exc}\n")


if __name__ == "__main__":
    main()
