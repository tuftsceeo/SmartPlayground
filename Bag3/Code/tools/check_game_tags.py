#!/usr/bin/env python3
"""Check copies of the wand game-tag lists against the source of truth.

Source of truth: Bag3/Code/Wand Module/lib/game_tags.py. This script only
READS; it never rewrites a copy. Fix drift by hand (see AGENTS.md, "Game tags
are consumed in four places").

    python3 Bag3/Code/tools/check_game_tags.py   # prints OK, or drift; exit 1 on drift

Each tag is compared by name and by "value" -- the set it belongs to
(GAME_TAGS, CONTROL_TAGS, HIDDEN_TAGS, EXAMPLE_TAGS). Plain Python 3, no deps;
copies are parsed with ast, never imported.
"""

import argparse
import ast
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SOURCE = "Bag3/Code/Wand Module/lib/game_tags.py"
SET_NAMES = ("GAME_TAGS", "CONTROL_TAGS", "HIDDEN_TAGS", "EXAMPLE_TAGS")

# commands.json entries that are hub commands, not wand tags.
HUB_ONLY_COMMANDS = {"poll"}

# (path, kind). kind:
#   "full"   -- Python copy expected to match every set exactly.
#   "merged" -- Python copy that folds EXAMPLE_TAGS into GAME_TAGS and has no
#               HIDDEN_TAGS (Live_Page hub). Compared as games=GAME|EXAMPLE,
#               plus CONTROL_TAGS; HIDDEN_TAGS deliberately not checked.
#   "json"   -- commands.json: list of {"id": ...}. Ids (minus HUB_ONLY_COMMANDS)
#               compared as games=GAME|EXAMPLE; controls there are a deliberate
#               subset (only "stop" is a button), so CONTROL_TAGS ids are
#               accepted but a missing one is not drift; HIDDEN_TAGS not checked.
COPIES = [
    ("Bag3/Code/TeacherTools/M5Paper Remote/game_tags.py", "full"),
    ("Bag3/Code/TeacherTools/NFC Station/game_tags.py", "full"),
    ("Live_Page/WebApp2/hubCode2/game_tags.py", "merged"),
    ("Live_Page/WebApp2/js/utils/commands.json", "json"),
]


def load_sets(path):
    """Return {set_name: set_of_str} for literal set assignments in a .py file."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in SET_NAMES and isinstance(node.value, ast.Set):
                out[name] = {ast.literal_eval(e) for e in node.value.elts}
    return out


def tag_map(sets, names):
    """Flatten {set_name: tags} to {tag: set_name} for the given set names."""
    m = {}
    for n in names:
        for t in sets.get(n, ()):
            m[t] = n
    return m


def merged_view(sets):
    games = set(sets.get("GAME_TAGS", ())) | set(sets.get("EXAMPLE_TAGS", ()))
    return {"GAME_TAGS": games, "CONTROL_TAGS": set(sets.get("CONTROL_TAGS", ()))}


def compare(src, cp, controls_subset=False):
    """Return list of drift lines comparing {tag: set_name} maps."""
    lines = []
    for t in sorted(set(src) - set(cp)):
        if controls_subset and src[t] == "CONTROL_TAGS":
            continue
        lines.append(f"  missing: {t} ({src[t]})")
    for t in sorted(set(cp) - set(src)):
        lines.append(f"  extra: {t} ({cp[t]})")
    for t in sorted(set(src) & set(cp)):
        if src[t] != cp[t]:
            lines.append(f"  different: {t} is {cp[t]} here, {src[t]} in source")
    return lines


def check(repo, source, copies):
    src_sets = load_sets(os.path.join(repo, source))
    report = {}
    for rel, kind in copies:
        path = os.path.join(repo, rel)
        if not os.path.exists(path):
            report[rel] = ["  file not found"]
            continue
        if kind == "full":
            lines = compare(tag_map(src_sets, SET_NAMES),
                            tag_map(load_sets(path), SET_NAMES))
        elif kind == "merged":
            names = ("GAME_TAGS", "CONTROL_TAGS")
            lines = compare(tag_map(merged_view(src_sets), names),
                            tag_map(merged_view(load_sets(path)), names))
        else:
            with open(path, encoding="utf-8") as f:
                ids = {e["id"] for e in json.load(f)} - HUB_ONLY_COMMANDS
            src = tag_map(merged_view(src_sets), ("GAME_TAGS", "CONTROL_TAGS"))
            cp = {i: src.get(i) if src.get(i) == "CONTROL_TAGS" else "GAME_TAGS"
                  for i in ids}
            lines = compare(src, cp, controls_subset=True)
        if lines:
            report[rel] = lines
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="accepted for symmetry with sync_icons.py; checking is the only mode")
    ap.add_argument("--repo", default=REPO, help="repo root (default: this checkout)")
    args = ap.parse_args(argv)
    report = check(args.repo, SOURCE, COPIES)
    if not report:
        print(f"OK: {len(COPIES)} copies match {SOURCE}")
        return 0
    print(f"DRIFT against {SOURCE}:")
    for rel, lines in report.items():
        print(rel)
        print("\n".join(lines))
    return 1


if __name__ == "__main__":
    sys.exit(main())
