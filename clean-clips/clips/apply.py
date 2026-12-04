"""Apply a reviewed dry run to the vault, or undo the last apply. Both only check unless given --yes.

apply: for every note in WORK/plan.json, checks that the vault note is still what the build read
and the preview is still what the build wrote, then backs the note up (WORK/backup-N/), writes the
cleaned note with the note's own created and modified dates, and moves the files it no longer links
to WORK/set-aside-N/ (same paths as in the vault), removing an assets folder left empty. Writes
WORK/applied-N.json, listing everything it did.

A note that the plan merges into another ("remove") is moved to WORK/set-aside-N/ with its files.

undo: puts back the notes and files of the newest applied-N.json, except notes edited since.
"""
import json
import os
import shutil

from .common import VAULT, WORK, move_fsnotes_cache, sha1


def _manifests(suffix=".json"):
    return sorted(WORK.glob(f"applied-*{suffix}"), key=lambda p: int(p.stem.split("-")[1]))


def _times(path):
    st = os.stat(path)
    return st.st_birthtime, st.st_mtime


def _set_times(path, created, modified):
    # an mtime earlier than the birth time moves the birth time back on APFS
    os.utime(path, (created, created))
    os.utime(path, (modified, modified))


def apply(yes=False):
    plan = json.loads((WORK / "plan.json").read_text(encoding="utf-8"))
    prev = WORK / "preview"
    problems = []
    for name, p in sorted(plan["notes"].items()):
        v, w = VAULT / f"{name}.md", prev / f"{name}.md"
        if not v.is_file() or sha1(v) != p["sha1_before"]:
            problems.append(f"changed in the vault since the build: {name}.md")
        if not p.get("remove") and (not w.is_file() or sha1(w) != p["sha1_after"]):
            problems.append(f"changed in the preview since the build: {name}.md")
        for rel in p["set_aside"]:
            if not (VAULT / rel).is_file():
                problems.append(f"no longer in the vault: {rel}")
        for a in p.get("add", []):
            if (VAULT / a["rel"]).exists():
                problems.append(f"already in the vault: {a['rel']}")
            if not os.path.isfile(a["src"]) or sha1(a["src"]) != a["sha1"]:
                problems.append(f"fetched file missing or changed: {a['src']}")
    if problems:
        raise SystemExit("not applying; run the build again:\n  " + "\n  ".join(problems[:40])
                         + (f"\n  … and {len(problems) - 40} more" if len(problems) > 40 else ""))
    n_files = sum(len(p["set_aside"]) for p in plan["notes"].values())
    n_add = sum(len(p.get("add", [])) for p in plan["notes"].values())
    print(f"would change {len(plan['notes'])} notes, set aside {n_files} files and add {n_add}")
    if not yes:
        print("check only: add --yes to apply")
        return
    n = len(_manifests()) + len(_manifests(".undone")) + 1
    backup, aside = WORK / f"backup-{n}", WORK / f"set-aside-{n}"
    backup.mkdir()
    manifest = {"notes": {}, "removed_dirs": []}
    out = WORK / f"applied-{n}.json"
    try:
        # notes merged into another are set aside last: the kept note copies pictures from them first
        for name, p in sorted(plan["notes"].items(), key=lambda kv: (bool(kv[1].get("remove")), kv[0])):
            v = VAULT / f"{name}.md"
            created, modified = _times(v)
            shutil.copy2(v, backup / v.name)
            if p.get("remove"):
                aside.mkdir(parents=True, exist_ok=True)
                shutil.move(v, aside / v.name)
            else:
                shutil.copyfile(prev / v.name, v)
                _set_times(v, created, modified)
            moved, added = [], []
            for a in p.get("add", []):
                dst = VAULT / a["rel"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(a["src"], dst)
                _set_times(dst, created, modified)
                added.append(a["rel"])
            for rel in p["set_aside"]:
                dst = aside / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(VAULT / rel, dst)
                moved.append(rel)
            d = VAULT / "assets" / name
            if not added and d.is_dir() and not any(x for x in d.iterdir() if x.name != ".DS_Store"):
                shutil.rmtree(d)
                manifest["removed_dirs"].append(f"assets/{name}")
            manifest["notes"][name] = {"backup": str(backup / v.name), "times": [created, modified],
                                       "sha1_after": None if p.get("remove") else sha1(v), "removed": bool(p.get("remove")),
                                       "set_aside": moved, "added": added}
    finally:
        out.write_text(json.dumps({"set_aside_dir": str(aside), **manifest}, indent=1) + "\n")
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-{n}")
    print(f"applied: {out}. FSNotes' cache of the vault moved to {WORK}/fsnotes-cache-{n} ({len(moved)}): "
          "its next launch reads every note again. Open FSNotes again.")


def undo(yes=False):
    ms = _manifests()
    if not ms:
        raise SystemExit("nothing to undo")
    m = json.loads(ms[-1].read_text())
    aside = WORK / m["set_aside_dir"].rsplit("/", 1)[-1]
    edited = [n for n, x in m["notes"].items()
              if ((VAULT / f"{n}.md").exists() if x.get("removed") else sha1(VAULT / f"{n}.md") != x["sha1_after"])]
    print(f"would restore {len(m['notes']) - len(edited)} notes and their files; "
          f"edited since the apply, left alone: {len(edited)}")
    for n in edited[:40]:
        print("  kept:", n)
    if not yes:
        print("check only: add --yes to undo")
        return
    for name, x in m["notes"].items():
        if name in edited:
            continue
        for rel in x.get("added", []):
            if (VAULT / rel).is_file():
                (VAULT / rel).unlink()
        for rel in x["set_aside"]:
            (VAULT / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(aside / rel, VAULT / rel)
        d = VAULT / "assets" / name
        if d.is_dir() and not any(x2 for x2 in d.iterdir() if x2.name != ".DS_Store"):
            shutil.rmtree(d)
        v = VAULT / f"{name}.md"
        shutil.copyfile(x["backup"], v)
        _set_times(v, *x["times"])
        if x.get("removed") and (aside / v.name).is_file():
            (aside / v.name).unlink()                    # its copy in the set-aside folder: the note is back
    ms[-1].rename(ms[-1].with_suffix(".undone"))
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-undo-{ms[-1].stem.split('-')[1]}")
    print(f"undone; FSNotes' cache of the vault moved away ({len(moved)}). Open FSNotes again.")
