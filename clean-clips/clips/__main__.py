"""python3 -m clips fetch [youtube|twitter|vimeo|consent|tco|shortlinks|wayback] [--retry] | build [family…] | apply [--yes] | undo [--yes]
                  | rename build | rename apply [--yes] | rename undo [--yes]

build: dry run; writes WORK/preview/, WORK/plan.json and WORK/review-<family>.html (WORK is
~/Desktop/notes/clean-clips-work). The vault is only read.
apply / undo: see apply.py. Both only check unless given --yes, and refuse while FSNotes runs.
rename: see rename.py; the same rules."""
import sys
import warnings

warnings.filterwarnings("ignore")      # PIL warns about some pictures it can't open


def main(argv):
    from .common import WORK, fsnotes_running
    cmd = argv[0] if argv else "build"
    yes = "--yes" in argv
    if cmd == "build":
        from .build import build
        stats = build([a for a in argv[1:] if not a.startswith("-")] or None)
        for k, v in sorted(stats.items()):
            print(f"{k}: {v}")
        print(f"review: {WORK}/review-<family>.html   preview: {WORK}/preview/")
        return 0
    if cmd == "fetch":
        from . import fetch
        which = [a for a in argv[1:] if not a.startswith("-")] or ["youtube", "twitter"]
        for fam in which:
            getattr(fetch, f"fetch_{fam}")(retry="--retry" in argv, log=lambda m: print(m, flush=True))
        return 0
    if cmd == "rename":
        from . import rename
        sub = argv[1] if len(argv) > 1 else "build"
        if sub == "build":
            rename.build()
            return 0
        if sub in ("apply", "undo"):
            if yes and fsnotes_running():
                print("FSNotes is open: quit it first, then run this again.")
                return 1
            getattr(rename, sub)(yes)
            return 0
    if cmd in ("apply", "undo"):
        if yes and fsnotes_running():
            print("FSNotes is open: quit it first, then run this again.")
            return 1
        from . import apply
        (apply.apply if cmd == "apply" else apply.undo)(yes)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
