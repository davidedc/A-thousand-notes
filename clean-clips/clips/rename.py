"""Rename notes whose name says nothing after their heading: Untitled-N notes with a heading now (tweet
cards, described pictures), note-tweet-N and Shared-content-N notes that are now tweet cards,
Google-Image-Result-for-… notes now headed after their page, youtube-com-watch… notes headed with the
video's title, and Before-you-continue-to-… notes headed with their link's title. Also each note the last
build marked for a new name (its plan entry has "rename": a family gave it a heading that says what it is,
such as a Google Reader item without its number, a described picture, a bookmark headed with its address),
once that build is applied and the note not changed since.

The new name is made from the heading the way notes-to-vault named the vault's notes (its build.slug:
the heading's ASCII words joined by "-", cut at a word boundary within 80 characters), with the
author's @handle in place of a name that has no ASCII letters, and -2, -3… when the name is taken by
a note or a folder in assets/. The note's folder assets/<old>/ becomes assets/<new>/ and the note's links to it
are rewritten; the note keeps its created and modified dates. Links to it from other notes (the Apple
Notes folder lists, "Split from" lines) point at the new name, and a link whose text was the old empty
title ("Untitled", "Before you continue to YouTube") shows the new heading; those notes keep their
dates too. A note whose picture folder another note links is left as it is.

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
    (re.compile(r"^Untitled(?:-\d+)?$"), lambda h: h != "Untitled"),
    (re.compile(r"^(?:note-tweet|Shared-content)-\d+$"), lambda h: " on Twitter" in h),
    (re.compile(r"^Before-you-continue-to-"), lambda h: not h.startswith("Before you continue to")),
    (re.compile(r"^Google-Image-Result-for-"), lambda h: not h.startswith("Google Image Result")),
    (re.compile(r"^youtube-com-watch"), lambda h: not re.match(r"(?:https?://|www\.|youtube\.com)", h)),
]
NOTE_LINK = re.compile(r"\[((?:\\.|\[[^\[\]\n]*\]|[^\[\]\\])*)\]\(([^()\s]+)\.md\)")   # "[[P] A title…](…)" too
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


def relink(text, moves):
    """`text` with its links to renamed notes pointed at their new names; a link whose text was the note's
    old, empty title gets its new heading."""
    def sub(m):
        label, target = m.group(1), m.group(2)
        if target not in moves:
            return m.group(0)
        new, heading = moves[target]
        if slug(label.replace("\\[", "[").replace("\\]", "]")) == re.sub(r"-\d+$", "", target):
            label = heading.replace("[", "\\[").replace("]", "\\]")
        return f"[{label}]({new}.md)"
    return NOTE_LINK.sub(sub, text)


def marked():
    """The notes the last build gave a heading worth a name, as that build left them; and those an earlier build
    marked whose plan was kept in WORK/plans/ (a round applied before its renames were), if still as it left them."""
    out = set()
    for p in [WORK / "plan.json"] + sorted((WORK / "plans").glob("*.json")):
        if not p.exists():
            continue
        plan = json.loads(p.read_text(encoding="utf-8"))
        out |= {n for n, e in plan.get("notes", {}).items() if e.get("rename") and not e.get("remove")
                and (VAULT / f"{n}.md").is_file() and sha1(VAULT / f"{n}.md") == e["sha1_after"]}
    return out


def pending():
    """The notes a rename plan not yet applied renames or relinks: a build leaves them as they are, so that the
    plan still applies (it checks every note is as it found it)."""
    if not PLAN.exists():
        return set()
    whole = json.loads(PLAN.read_text(encoding="utf-8"))
    return {e[k] for k, es in (("old", whole["renames"]), ("name", whole.get("linkers", []))) for e in es
            if (VAULT / f"{e[k]}.md").is_file() and sha1(VAULT / f"{e[k]}.md") == e["sha1_before"]}


def build(log=print):
    names = sorted(f[:-3] for f in os.listdir(VAULT) if f.endswith(".md"))
    flagged = marked()
    taken = {n.lower() for n in names} | {d.lower() for d in os.listdir(VAULT / "assets")}
    texts = {n: (VAULT / f"{n}.md").read_text(encoding="utf-8") for n in names}
    todo, skipped = [], []
    for old in names:
        first = texts[old].split("\n", 1)[0]
        heading = first[2:].strip() if first.startswith("# ") else ""
        if not heading or not (old in flagged or any(rx.match(old) and ok(heading) for rx, ok in RULES)):
            continue
        sharers = [n for n in names if n != old and f"assets/{old}/" in texts[n]]
        if sharers:
            skipped.append((old, f"its picture folder is linked from {sharers[0]}"))
            continue
        base = name_for(heading, texts[old])
        if not base:
            skipped.append((old, "no name from the heading"))
            continue
        same = base.lower() == old.lower() or re.sub(r"-\d+$", "", old).lower() == base.lower()
        if same and (re.search(r"[a-z]", old) or not re.search(r"[a-z]", base)):
            continue                                 # its name already says what its heading says
        new, k = base, 2                             # (a name in capitals takes its heading's case, and keeps its number)
        if same and old.lower().startswith(base.lower()):
            new = base + old[len(base):]
        while new.lower() in taken and new.lower() != old.lower():
            new, k = f"{base}-{k}", k + 1
        taken.add(new.lower())
        todo.append({"old": old, "new": new, "heading": heading, "sha1_before": sha1(VAULT / f"{old}.md"),
                     "has_folder": (VAULT / "assets" / old).is_dir()})
    moves = {r["old"]: (r["new"], r["heading"]) for r in todo}
    for r in todo:
        r["text_after"] = rewrite(relink(texts[r["old"]], moves), r["old"], r["new"])
    linkers = []
    renamed = set(moves)
    for n in names:
        if n in renamed or ".md)" not in texts[n]:
            continue
        after = relink(texts[n], moves)
        if after != texts[n]:
            linkers.append({"name": n, "sha1_before": sha1(VAULT / f"{n}.md"), "text_after": after})
    PLAN.write_text(json.dumps({"vault": str(VAULT), "renames": todo, "linkers": linkers}, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(r['old'])}</td><td>{html.escape(r['heading'])}</td>"
                   f"<td><b>{html.escape(r['new'])}</b></td></tr>" for r in todo)
    skip = "".join(f"<li>{html.escape(o)}: {html.escape(w)}</li>" for o, w in skipped)
    (WORK / "review-rename.html").write_text(
        f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: renames</title>"
        f"<style>body{{font:14px -apple-system,sans-serif;margin:20px}}td{{padding:3px 8px;border-bottom:1px solid #ddd;"
        f"vertical-align:top}}th{{text-align:left}}</style><h2>Clean clips: renames</h2>"
        f"<p>{len(todo)} notes get a name from their heading; each note's picture folder is renamed with it. "
        f"{len(linkers)} other notes link them; their links are pointed at the new names. "
        f"Nothing in the vault has changed yet.</p>"
        + (f"<p>Left as they are:</p><ul>{skip}</ul>" if skip else "")
        + f"<table><tr><th>Now</th><th>Heading</th><th>New name</th></tr>{rows}</table>", encoding="utf-8")
    log(f"{len(todo)} renames planned, {len(linkers)} linking notes relinked, {len(skipped)} notes left as they are; "
        f"review: {WORK / 'review-rename.html'}")
    return todo, skipped


def _times(p):
    st = os.stat(p)
    return st.st_birthtime, st.st_mtime


def _set_times(p, created, modified):
    os.utime(p, (created, created))
    os.utime(p, (modified, modified))


def other(p, q):
    """Whether p is taken by a file that is not q: on a disk that ignores case, "NOTE.md" is "Note.md"."""
    return p.exists() and not (q.exists() and os.path.samefile(p, q))


def apply(yes=False):
    whole = json.loads(PLAN.read_text(encoding="utf-8"))
    plan, linkers = whole["renames"], whole.get("linkers", [])
    problems = []
    for l in linkers:
        if not (VAULT / f"{l['name']}.md").is_file() or sha1(VAULT / f"{l['name']}.md") != l["sha1_before"]:
            problems.append(f"changed since the build: {l['name']}.md")
    for r in plan:
        if not (VAULT / f"{r['old']}.md").is_file() or sha1(VAULT / f"{r['old']}.md") != r["sha1_before"]:
            problems.append(f"changed since the build: {r['old']}.md")
        if (other(VAULT / f"{r['new']}.md", VAULT / f"{r['old']}.md")
                or other(VAULT / "assets" / r["new"], VAULT / "assets" / r["old"])):
            problems.append(f"name taken since the build: {r['new']}")
        if r["has_folder"] != (VAULT / "assets" / r["old"]).is_dir():
            problems.append(f"folder changed since the build: assets/{r['old']}")
    if problems:
        raise SystemExit("not renaming; build again:\n  " + "\n  ".join(problems[:40]))
    print(f"would rename {len(plan)} notes and their folders, and relink {len(linkers)} notes that link them")
    if not yes:
        print("check only: add --yes to rename")
        return
    n = len(list(WORK.glob("renamed-*.json"))) + 1
    backup = WORK / f"rename-backup-{n}"
    backup.mkdir()
    done, relinked = [], []
    out = WORK / f"renamed-{n}.json"
    try:
        for l in linkers:
            p = VAULT / f"{l['name']}.md"
            created, modified = _times(p)
            (backup / "linkers").mkdir(exist_ok=True)
            shutil.copy2(p, backup / "linkers" / p.name)
            p.write_text(l["text_after"], encoding="utf-8")
            _set_times(p, created, modified)
            relinked.append({"name": l["name"], "times": [created, modified],
                             "backup": str(backup / "linkers" / p.name), "sha1_after": sha1(p)})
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
        out.write_text(json.dumps({"renames": done, "linkers": relinked}, indent=1) + "\n")
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-rename-{n}")
    print(f"renamed: {out}. FSNotes' cache of the vault moved away ({len(moved)}). Open FSNotes again.")


def undo(yes=False):
    ms = sorted(WORK.glob("renamed-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if not ms:
        raise SystemExit("nothing to undo")
    m = json.loads(ms[-1].read_text())
    done, relinked = (m, []) if isinstance(m, list) else (m["renames"], m["linkers"])
    edited = [r for r in done if not (VAULT / f"{r['new']}.md").is_file()
              or sha1(VAULT / f"{r['new']}.md") != r["sha1_after"]]
    edited_l = [l for l in relinked if not (VAULT / f"{l['name']}.md").is_file()
                or sha1(VAULT / f"{l['name']}.md") != l["sha1_after"]]
    print(f"would put back {len(done) - len(edited)} names and {len(relinked) - len(edited_l)} notes' links; "
          f"edited or moved since, left alone: {len(edited) + len(edited_l)}")
    if not yes:
        print("check only: add --yes to undo")
        return
    for r in done:
        if r in edited or other(VAULT / f"{r['old']}.md", VAULT / f"{r['new']}.md"):
            continue
        new, old = VAULT / f"{r['new']}.md", VAULT / f"{r['old']}.md"
        os.rename(new, old)
        if r["has_folder"]:
            os.rename(VAULT / "assets" / r["new"], VAULT / "assets" / r["old"])
        shutil.copyfile(r["backup"], old)
        _set_times(old, *r["times"])
    for l in relinked:
        if l in edited_l:
            continue
        p = VAULT / f"{l['name']}.md"
        shutil.copyfile(l["backup"], p)
        _set_times(p, *l["times"])
    ms[-1].rename(ms[-1].with_suffix(".undone"))
    moved = move_fsnotes_cache(WORK / f"fsnotes-cache-rename-undo-{ms[-1].stem.split('-')[1]}")
    print(f"undone; FSNotes' cache of the vault moved away ({len(moved)}). Open FSNotes again.")
