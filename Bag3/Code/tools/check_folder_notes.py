#!/usr/bin/env python3
"""
Check the CLAUDE.md folder notes that say what depends on each device folder.

    python3 Bag3/Code/tools/check_folder_notes.py                 notes, then the copy checks
    python3 Bag3/Code/tools/check_folder_notes.py --notes-only    notes only
    python3 Bag3/Code/tools/check_folder_notes.py --commit SHA    what the notes flag for a past commit
    python3 Bag3/Code/tools/check_folder_notes.py --changed       same, for changes not yet committed

Exit 1 when a path in a note is missing, a folder has neither a note nor a
reason below, a note is over 15 lines, or no note lists a knowledge file.
Copy checks are reported as ok / DRIFT; add --strict to fail on them too.
"""
import os
import re
import subprocess
import sys

CODE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO = os.path.abspath(os.path.join(CODE, "../.."))
KNOWLEDGE = "ChatBroadcast/knowledge"
MAX_LINES = 15
# Every folder directly in one of these needs a note, or a reason here.
PARENTS = ("", "Stations", "TeacherTools", "Experiments")

SKIP = {
    "DemoGames": "example games and the room test, not a device",
    "EmulatedTagDial": "is it replaced by the Dial? Jenn's question, Dec 24 2026",
    "Experiments": "parent folder", "Stations": "parent folder", "TeacherTools": "parent folder",
    "Stations/SplatCompanion": "replaced by SplatCompanions/",
    "TeacherTools/SplatTagWriter": "bench tool that writes retired Splat tags",
    "docs_and_design": "documents", "known_issues": "documents",
    "lib": "shared bench libraries, not a device", "tools": "developer scripts",
    "utilities": "bench scripts, never deployed", "wand_backups": "archive",
    "Experiments/Capsule PN5180": "experiment, not working",
    "Experiments/EmulatedTagDial": "experiment behind EmulatedTagDial/",
    "Experiments/EspnowModem": "experiment", "Experiments/IPS096 Display": "experiment, not working",
    "Experiments/JointPlanHardwareRun": "test records", "Experiments/Music Board Station": "experiment, not working",
    "Experiments/Opcode Wand": "experiment", "Experiments/ProgrammableTag": "experiment",
    "Experiments/Radar Station": "experiment, not working", "Experiments/S6_sim_check": "test records",
    "Experiments/SplatAuthoringRows": "experiment, replaced", "Experiments/SplatHostBench": "experiment, replaced",
    "Experiments/SplatWriteAck": "experiment", "Experiments/Waveshare19_Controller": "mockup, never run on the board",
    "Experiments/WirelessFileTransferBak": "archive",
}

# Current folders whose note is not written yet: another session is changing
# them. {folder: (waiting for, knowledge files its note must list)}. Delete
# the entry when the note is added.
WAITING = {
    "ChatBroadcast": ("Teacher App stage 1 and Hub Firmware; the note also points to Live_Page/WebApp2/", [
        "policy.md", "accessibility.md", "interview.md", "advanced.md", "ADDING_A_DEVICE.md", "devices/_TEMPLATE.md"]),
    "TeacherTools/BroadcastBox": ("Hub Firmware", []),
    "TeacherTools/BroadcastDial": ("Hub Firmware", []),
    "Experiments/CrowPanel5_Display": ("Hub Firmware", []),
}

COPY_CHECKS = (
    ("sync_icons.py", ["ChatBroadcast/tools/sync_icons.py", "--check"], "ChatBroadcast"),
    ("sync_shapes5.py", ["ChatBroadcast/tools/sync_shapes5.py", "--check"], "ChatBroadcast"),
    ("sync_splat_actions.py", ["ChatBroadcast/tools/sync_splat_actions.py", "--check"], "ChatBroadcast"),
    ("sync_sources.py", ["Simulator/tools/sync_sources.py", "--check"], "Simulator"),
    ("check_game_tags.py", ["tools/check_game_tags.py"], ""),
)

PATH_LIKE = re.compile(r"/|\.(?:py|md|js|mjs|json|sh|html)$")


def folders():
    out = []
    for parent in PARENTS:
        base = os.path.join(CODE, parent)
        for name in sorted(os.listdir(base)):
            if name.startswith((".", "__")) or not os.path.isdir(os.path.join(base, name)):
                continue
            out.append(os.path.join(parent, name) if parent else name)
    return out


def tracked(folder):
    """False for a folder git does not know (build output, caches)."""
    r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", folder],
                       cwd=CODE, capture_output=True, text=True)
    return bool(r.stdout.strip())


def paths_in(text):
    return [t for t in re.findall(r"`([^`\n]+)`", text) if PATH_LIKE.search(t) and t != "Bag3/Code/"]


def note_text(folder):
    with open(os.path.join(CODE, folder, "CLAUDE.md"), encoding="utf-8") as f:
        return f.read()


def exists(path):
    return os.path.exists(os.path.join(REPO if path == "AGENTS.md" else CODE, path))


def check_notes():
    problems, listed, noted = [], set(), []
    all_folders = [f for f in folders() if tracked(f)]
    for folder in all_folders:
        if not os.path.exists(os.path.join(CODE, folder, "CLAUDE.md")):
            if folder not in SKIP and folder not in WAITING:
                problems.append("%s: no CLAUDE.md. Add one, or a reason to SKIP in this script" % folder)
            continue
        noted.append(folder)
        if folder in WAITING:
            problems.append("%s: has a note now; delete it from WAITING in this script" % folder)
        text = note_text(folder)
        lines = len(text.strip().splitlines())
        if lines > MAX_LINES:
            problems.append("%s/CLAUDE.md: %d lines, the limit is %d" % (folder, lines, MAX_LINES))
        for path in paths_in(text):
            if not exists(path):
                problems.append("%s/CLAUDE.md: %s does not exist" % (folder, path))
            elif path.startswith(KNOWLEDGE + "/"):
                listed.add(path[len(KNOWLEDGE) + 1:])
    for entry in list(SKIP) + list(WAITING):
        if entry not in all_folders:
            problems.append("%s: in this script but not in Bag3/Code" % entry)
    waiting = {f for _, files in WAITING.values() for f in files}
    root = os.path.join(CODE, KNOWLEDGE)
    for d, _, files in os.walk(root):
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(d, name), root).replace(os.sep, "/")
            if rel.endswith(".md") and rel != "PENDING.md" and rel not in listed and rel not in waiting:
                problems.append("%s/%s: no note lists it" % (KNOWLEDGE, rel))
    return problems, noted


def flags(changed):
    """[(note folder, changed file, [files to check that were not changed])]"""
    out = []
    for folder in folders():
        if not os.path.exists(os.path.join(CODE, folder, "CLAUDE.md")):
            continue
        for line in note_text(folder).splitlines():
            if not line.startswith("- If you change ") or ": check " not in line:
                continue
            left, right = line.split(": check ", 1)
            sources = paths_in(left)
            for f in changed:
                if any(f == s or (s.endswith("/") and f.startswith(s)) for s in sources):
                    out.append((folder, f, [p for p in paths_in(right) if p not in changed]))
    return out


def changed_files(commit):
    if commit:
        cmd = ["git", "show", "--name-only", "--format=", "--relative", "-m", "--first-parent", commit]
    else:
        cmd = ["git", "status", "--porcelain", "-z", "--no-renames", "-uall", "."]
    r = subprocess.run(["git", "-c", "core.quotepath=off"] + cmd[1:], cwd=CODE, capture_output=True, text=True, check=True)
    if commit:
        return sorted(set(r.stdout.split("\n")) - {""})
    return sorted(p[3:].replace("Bag3/Code/", "", 1) for p in r.stdout.split("\0") if p)


def main(argv):
    if "--commit" in argv or "--changed" in argv:
        commit = argv[argv.index("--commit") + 1] if "--commit" in argv else None
        found = flags(changed_files(commit))
        for folder, f, todo in found:
            print("%s\n    also check: %s" % (f, ", ".join(todo) or "(all changed too)"))
        if not found:
            print("no note mentions the changed files")
        return 0

    problems, noted = check_notes()
    for p in problems:
        print("FAIL " + p)
    print("%d folder notes, %d problems" % (len(noted), len(problems)))
    for folder, (why, files) in WAITING.items():
        print("NOT DONE %s: waiting for %s%s" % (folder, why, " (will list %s)" % ", ".join(files) if files else ""))
    drift = 0
    if "--notes-only" not in argv:
        for name, cmd, cwd in COPY_CHECKS:
            r = subprocess.run([sys.executable, os.path.join(CODE, cmd[0])] + cmd[1:],
                               cwd=os.path.join(CODE, cwd), capture_output=True, text=True)
            drift += r.returncode != 0
            print("%s %s" % ("ok   " if r.returncode == 0 else "DRIFT", name))
    return 1 if problems or (drift and "--strict" in argv) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
