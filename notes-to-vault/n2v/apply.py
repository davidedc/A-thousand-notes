"""Apply a reviewed dry run to the real vault, or undo an apply. Both need --yes.

apply: copies the preview's new notes and new asset files into the vault, and replaces the vault
notes that pieces were merged into (after backing them up). It refuses to start if anything it
would create already exists in the vault, or if a vault note to be changed was edited since the
dry run. It writes a manifest (WORK/applied-N.json) listing every file it created or changed.

undo: reads the newest manifest; deletes the files it created and restores the backed-up notes,
but leaves alone (and lists) any file edited since the apply.
"""
import json
import os
import shutil

from . import config
from .build import MARKER, clone, sha1


def _manifests():
    return sorted(config.WORK.glob("applied-*.json"), key=lambda p: int(p.stem.split("-")[1]))


def apply(yes=False):
    plan = json.loads((config.WORK / "plan.json").read_text())
    prev, vault = config.PREVIEW, config.VAULT
    done = _manifests()
    if done:
        raise SystemExit(f"already applied ({done[-1].name}): a second apply would add every note again "
                         "under new names. Run `undo --yes` first if you mean to redo it.")
    if not (prev / MARKER).exists():
        raise SystemExit("no preview to apply: run the build first")
    problems = []
    fp = plan.get("fingerprints", {})
    for rel, want in sorted(fp.items()):
        f = prev / rel
        if not f.is_file():
            problems.append(f"missing from the preview (renamed or deleted since the build?): {rel}")
        elif (sha1(f) if rel.endswith(".md") else os.path.getsize(f)) != want:
            problems.append(f"changed in the preview since the build: {rel}")
    planned = {rel for rel in fp if rel.endswith(".md")}
    for f in sorted(os.listdir(prev)):
        if f.endswith(".md") and f not in planned:
            problems.append(f"in the preview but not made by the build: {f}")
    if not fp:
        problems.append("plan.json has no fingerprints: rebuild with the current tool")
    for name in plan["new_notes"]:
        if (vault / f"{name}.md").exists():
            problems.append(f"already in the vault: {name}.md")
    for rel in plan["assets"]:
        if (vault / rel).exists():
            problems.append(f"already in the vault: {rel}")
    for ch in plan["changed_vault_notes"]:
        if sha1(vault / f"{ch['name']}.md") != ch["sha1_before"]:
            problems.append(f"edited since the dry run: {ch['name']}.md")
    if problems:
        raise SystemExit("not applying. Re-run the build first (edits made in the preview are lost then):\n  "
                         + "\n  ".join(problems[:50]) + (f"\n  … and {len(problems) - 50} more" if len(problems) > 50 else ""))
    print(f"would create {len(plan['new_notes'])} notes and {len(plan['assets'])} asset files, "
          f"and change {len(plan['changed_vault_notes'])} vault notes (backed up first)")
    if not yes:
        print("dry check only: add --yes to apply")
        return
    n = len(_manifests()) + 1
    backup = config.WORK / f"backup-{n}"
    backup.mkdir()
    manifest = {"created": [], "changed": []}
    out = config.WORK / f"applied-{n}.json"
    try:
        _copy(plan, prev, vault, backup, manifest)
    finally:
        out.write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"applied; manifest {out}. Open FSNotes again to see the new notes.")


def _copy(plan, prev, vault, backup, manifest):
    for ch in plan["changed_vault_notes"]:
        src = vault / f"{ch['name']}.md"
        shutil.copy2(src, backup / src.name)
    for rel in plan["assets"]:
        dst = vault / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        clone(prev / rel, dst)
        st = os.stat(prev / rel)
        os.utime(dst, (st.st_mtime, st.st_mtime))
        manifest["created"].append({"path": rel, "sha1": sha1(dst)})
    for name in plan["new_notes"]:
        rel = f"{name}.md"
        clone(prev / rel, vault / rel)
        st = os.stat(prev / rel)
        os.utime(vault / rel, (st.st_mtime, st.st_mtime))
        manifest["created"].append({"path": rel, "sha1": sha1(vault / rel)})
    for ch in plan["changed_vault_notes"]:
        rel = f"{ch['name']}.md"
        shutil.copyfile(prev / rel, vault / rel)
        manifest["changed"].append({"path": rel, "backup": str(backup / rel), "sha1_after": sha1(vault / rel)})


def undo(yes=False):
    ms = _manifests()
    if not ms:
        raise SystemExit("nothing to undo")
    m = json.loads(ms[-1].read_text())
    vault = config.VAULT
    kept = []
    for c in m["created"]:
        p = vault / c["path"]
        if p.exists() and sha1(p) != c["sha1"]:
            kept.append(c["path"])
    for c in m["changed"]:
        p = vault / c["path"]
        if sha1(p) != c["sha1_after"]:
            kept.append(c["path"])
    print(f"would delete {len(m['created']) - sum(1 for c in m['created'] if c['path'] in kept)} files and "
          f"restore {len(m['changed'])} notes; edited since the apply, left alone: {len(kept)}")
    for k in kept[:50]:
        print("  kept:", k)
    if not yes:
        print("dry check only: add --yes to undo")
        return
    for c in m["created"]:
        p = vault / c["path"]
        if c["path"] not in kept and p.exists():
            p.unlink()
            d = p.parent
            if d != vault and d.parent.name == "assets" and not any(d.iterdir()):
                d.rmdir()
    for c in m["changed"]:
        if c["path"] not in kept:
            shutil.copy2(c["backup"], vault / c["path"])
    ms[-1].rename(ms[-1].with_suffix(".undone"))
    print("undone. Open FSNotes again.")
