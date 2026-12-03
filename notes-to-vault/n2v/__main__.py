"""python3 -m n2v fetch [--retry] | build | apply [--yes] | undo [--yes] | retag [--yes] | retag-undo [--yes]"""
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore")      # PIL warns about AVIF files it can't open; they are copied as-is


def fsnotes_running():
    """FSNotes watches its folders and turns every folder created inside an assets folder into a
    sidebar folder (its watcher skips only the folder named "assets" itself), so the tool never
    writes while it runs. Matched on the executable path, so this check can't match itself."""
    out = subprocess.run(["ps", "-axo", "comm="], capture_output=True, text=True).stdout
    return any(line.strip().endswith("/FSNotes.app/Contents/MacOS/FSNotes") for line in out.splitlines())


def main(argv):
    cmd = argv[0] if argv else "build"
    yes = "--yes" in argv
    writes = cmd == "build" or (cmd in ("apply", "undo", "retag", "retag-undo") and yes)
    if writes and fsnotes_running():
        print("FSNotes is open: quit it first (it would add thousands of asset folders to its sidebar), "
              "then run this again and reopen FSNotes afterwards.")
        return 1
    if cmd == "build":
        from .build import build
        stats, problems = build()
        for k, v in sorted(stats.items()):
            print(f"{k}: {v}")
        print(f"problems: {len(problems)}")
        print("report: ~/Desktop/notes/notes-import-work/report.md   preview: ~/Desktop/notes/notes-vault-preview/")
    elif cmd == "fetch":
        from .fetch import fetch
        fetch(retry_unknown="--retry" in argv, log=lambda m: print(m, flush=True))
    elif cmd == "retag":
        from .retag import retag
        retag(yes=yes)
    elif cmd == "retag-undo":
        from .retag import undo as retag_undo
        retag_undo(yes)
    elif cmd == "apply":
        from .apply import apply
        apply(yes)
    elif cmd == "undo":
        from .apply import undo
        undo(yes)
    else:
        print(__doc__)
        return 2
    if writes and fsnotes_running():
        print("WARNING: FSNotes was opened while this ran. If its sidebar shows folders from an assets folder: "
              "quit FSNotes, move away ~/Library/Containers/co.fluder.FSNotes/Data/Library/Caches/sidebarTree, reopen it.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
