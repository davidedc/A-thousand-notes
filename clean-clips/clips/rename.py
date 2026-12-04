"""Rename notes whose name says nothing after their heading: Untitled-N, note-tweet-N and Shared-content-N
notes that are now tweet cards, Google-Image-Result-for-… notes now headed after their page, and
youtube-com-watch… notes headed with the video's title.

The new name is made from the heading the way notes-to-vault named the vault's notes (its build.slug:
the heading's ASCII words joined by "-", cut at a word boundary within 80 characters), with the
author's @handle in place of a name that has no ASCII letters, and -2, -3… when the name is taken by
a note or a folder in assets/. The note's folder assets/<old>/ becomes assets/<new>/ and the note's links to it
are rewritten; the note keeps its created and modified dates. A note that another note links is left
as it is.

    python3 -m clips rename build          # WORK/rename-plan.json and WORK/review-rename.html
    python3 -m clips rename apply [--yes]  # FSNotes must be quit
    python3 -m clips rename undo [--yes]
"""
import html
import json
import os
import re
import shutil
import unicodedata

from .common import VAULT, WORK, move_fsnotes_cache, picture_ref, sha1

# names that say nothing, and when the note's heading is worth a name instead
RULES = [
    (re.compile(r"^(?:Untitled|note-tweet|Shared-content)-\d+$"), lambda h: " on Twitter" in h),
    (re.compile(r"^Google-Image-Result-for-"), lambda h: not h.startswith("Google Image Result")),
    (re.compile(r"^youtube-com-watch"), lambda h: not re.match(r"(?:https?://|www\.|youtube\.com)", h)),
]
HANDLE = re.compile(r"^\*\*\[.*?\]\(.*?\)\*\* · \S+ · @(\w+)", re.M)
PLAN = WORK / "rename-plan.json"


def slug(title, limit=80):
    """notes-to-vault's build.slug."""
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    out = ""
    for w in re.findall(r"[A-Za-z0-9]+", s):
        nxt = (out + "-" + w) if out else w
        if len(nxt) > limit:
            break
        out = nxt
    return out


def name_for(heading, text):
    who, sep, rest = heading.partition(" on Twitter")
    if not slug(who):
        m = HANDLE.search(text)
        who = m.group(1) if m else who
    return slug(who + sep + rest)


def rewrite(text, old, new):
    """The note's links into assets/<old>/ pointed at assets/<new>/, in each form a link can take."""
    for a, b in {(f"assets/{old}/", f"assets/{new}/"),
                 (f"assets/{picture_ref(old)}/", f"assets/{picture_ref(new)}/")}:
        text = text.replace(a, b)
    return text


def build(log=print):
    names = sorted(f[:-3] for f in os.listdir(VAULT) if f.endswith(".md"))
    taken = {n.lower() for n in names} | {d.lower() for d in os.listdir(VAULT / "assets")}
    texts = {n: (VAULT / f"{n}.md").read_text(encoding="utf-8") for n in names}
    todo, skipped = [], []
    for old in names:
        first = texts[old].split("\n", 1)[0]
        heading = first[2:].strip() if first.startswith("# ") else ""
        if not heading or not any(rx.match(old) and ok(heading) for rx, ok in RULES):
            continue
        linkers = [n for n in names if n != old and (f"{old}.md" in texts[n] or f"assets/{old}/" in texts[n])]
        if linkers:
            skipped.append((old, f"linked from {linkers[0]}"))
            continue
        base = name_for(heading, texts[old])
        if not base:
            skipped.append((old, "no name from the heading"))
            continue
        new, k = base, 2
        while new.lower() in taken:
            new, k = f"{base}-{k}", k + 1
        taken.add(new.lower())
        after = rewrite(texts[old], old, new)
        todo.append({"old": old, "new": new, "heading": heading, "sha1_before": sha1(VAULT / f"{old}.md"),
                     "text_after": after, "has_folder": (VAULT / "assets" / old).is_dir()})
    PLAN.write_text(json.dumps({"vault": str(VAULT), "renames": todo}, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(r['old'])}</td><td>{html.escape(r['heading'])}</td>"
                   f"<td><b>{html.escape(r['new'])}</b></td></tr>" for r in todo)
    skip = "".join(f"<li>{html.escape(o)}: {html.escape(w)}</li>" for o, w in skipped)
    (WORK / "review-rename.html").write_text(
        f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: renames</title>"
        f"<style>body{{font:14px -apple-system,sans-serif;margin:20px}}td{{padding:3px 8px;border-bottom:1px solid #ddd;"
        f"vertical-align:top}}th{{text-align:left}}</style><h2>Clean clips: renames</h2>"
        f"<p>{len(todo)} notes get a name from their heading; each note's picture folder is renamed with it. "
        f"Nothing in the vault has changed yet.</p>"
        + (f"<p>Left as they are:</p><ul>{skip}</ul>" if skip else "")
        + f"<table><tr><th>Now</th><th>Heading</th><th>New name</th></tr>{rows}</table>", encoding="utf-8")
    log(f"{len(todo)} renames planned, {len(skipped)} notes left as they are; review: {WORK / 'review-rename.html'}")
    return todo, skipped


def _times(p):
    st = os.stat(p)
    return st.st_birthtime, st.st_mtime


def _set_times(p, created, modified):
    os.utime(p, (created, created))
    os.utime(p, (modified, modified))


def apply(yes=False):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))["renames"]
    problems = []
    for r in plan:
        if not (VAULT / f"{r['old']}.md").is_file() or sha1(VAULT / f"{r['old']}.md") != r["sha1_before"]:
            problems.append(f"changed since the build: {r['old']}.md")
        if (VAULT / f"{r['new']}.md").exists() or (VAULT / "assets" / r["new"]).exists():
            problems.append(f"name taken since the build: {r['new']}")
        if r["has_folder"] != (VAULT / "assets" / r["old"]).is_dir():
            problems.append(f"folder changed since the build: assets/{r['old']}")
    if problems:
        raise SystemExit("not renaming; build again:\n  " + "\n  ".join(problems[:40]))
    print(f"would rename {len(plan)} notes and their folders")
    if not yes:
        print("check only: add --yes to rename")
        return
    n = len(list(WORK.glob("renamed-*.json"))) + 1
    backup = WORK / f"rename-backup-{n}"
    backup.mkdir()
    done = []
    out = WORK / f"renamed-{n}.json"
    try:
        for r in plan:
            old, new = VAULT / f"{r['old']}.md", VAULT / f"{r['new']}.md"
            created, modified = _times(old)
            shutil.copy2(old, backup / old.name)
            os.rename(old, new)
            if r["has_folder"]:
                os.rename(VAULT / "assets" / r["old"], VAULT / "assets" / r["new"])
            new.write_text(r["text_after"], encoding="utf-8")
            _set_times(new, created, modified)
            done.append({"old": r["old"], "new": r["new"], "has_folder": r["has_folder"], "times": [created, modified],
                         "backup": str(backup / old.name), "sha1_after": sha1(new)})
    finally:
        out.write_text(json.dumps(done, indent=1) + "\n")
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-rename-{n}")
    print(f"renamed: {out}. FSNotes' cache of the vault moved away ({len(moved)}). Open FSNotes again.")


def undo(yes=False):
    ms = sorted(WORK.glob("renamed-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if not ms:
        raise SystemExit("nothing to undo")
    done = json.loads(ms[-1].read_text())
    edited = [r for r in done if not (VAULT / f"{r['new']}.md").is_file()
              or sha1(VAULT / f"{r['new']}.md") != r["sha1_after"]]
    print(f"would put back {len(done) - len(edited)} names; edited or moved since, left alone: {len(edited)}")
    if not yes:
        print("check only: add --yes to undo")
        return
    for r in done:
        if r in edited or (VAULT / f"{r['old']}.md").exists():
            continue
        new, old = VAULT / f"{r['new']}.md", VAULT / f"{r['old']}.md"
        os.rename(new, old)
        if r["has_folder"]:
            os.rename(VAULT / "assets" / r["new"], VAULT / "assets" / r["old"])
        shutil.copyfile(r["backup"], old)
        _set_times(old, *r["times"])
    ms[-1].rename(ms[-1].with_suffix(".undone"))
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-rename-undo-{ms[-1].stem.split('-')[1]}")
    print(f"undone; FSNotes' cache of the vault moved away ({len(moved)}). Open FSNotes again.")
