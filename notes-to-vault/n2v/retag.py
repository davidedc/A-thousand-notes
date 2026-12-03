"""Move every vault note's tags from line 1 ("tags: #a #b") to its last line ("#a #b"), where
FSNotes looks for them: FSNotes shows a note's first line as its title, and adds a tag dragged onto
a note to its last line when that line starts with '#'.

- A note whose line 1 is "tags: " with no tags just loses that line; the rest is kept byte for byte.
- Otherwise the note keeps everything after line 1, minus trailing blank space, then a blank line,
  then the tags exactly as they were (same tokens, same order), with no newline after them.
- An unclosed ``` code block is closed before the tags, or FSNotes would not see them.

Every note is checked before anything is written: the tags FSNotes finds (outside code) must be the
same before and after, and the text must be unchanged apart from the move. File dates and extended
attributes are kept (the file is rewritten in place). `--yes` backs up every changed note and writes
a manifest that `retag-undo` uses.
"""
import hashlib
import json
import os
import re
import shutil

from . import config
from .vault import compose, parse_note

# FSNotes' tag pattern (FSParser.tagsPattern), without code blocks and indented lines
FS_TAG = re.compile(r"(?:\A|\s|[^\]]\()\#([^\s\#\+,?!\"`';:\.\\(){}\[\]]+)")


def fsnotes_tags(text):
    out, in_code = set(), False
    for line in text.split("\n"):
        if re.match(r"^\s*```", line):
            in_code = not in_code
            continue
        if in_code or line.startswith(("    ", "\t")):
            continue
        line = re.sub(r"`[^`]*`", "", line)
        out.update(FS_TAG.findall(line))
    return out


def convert(raw):
    """Return the note in the new layout, or None if it has no 'tags:' line 1."""
    p = parse_note(raw)
    if p.layout != "top":
        return None
    if not p.tags:
        return "\n".join(p.lines)
    return compose(p.lines, p.tags)


def check(raw, new):
    problems = []
    if fsnotes_tags(raw) != fsnotes_tags(new):
        problems.append("FSNotes would see different tags")
    old = parse_note(raw)
    q = parse_note(new)
    if old.tags and (q.layout != "end" or q.tags != old.tags):
        problems.append("tags not found on the last line")
    before = "\n".join(old.lines).rstrip()
    after = "\n".join(q.lines).rstrip() if old.tags else new.rstrip()
    if after != before and after != before + "\n```":
        problems.append("text changed")
    return problems


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def retag(folder=None, yes=False, log=print):
    folder = folder or config.VAULT
    names = sorted(f for f in os.listdir(folder) if f.endswith(".md"))
    todo, problems, closed, empty = [], [], 0, 0
    for f in names:
        raw = (folder / f).read_bytes().decode("utf-8")
        new = convert(raw)
        if new is None:
            continue
        pr = check(raw, new)
        if pr:
            problems.append(f"{f}: {', '.join(pr)}")
            continue
        closed += new.endswith("```") or "\n```\n\n#" in new and not raw.rstrip().endswith("```")
        empty += not parse_note(raw).tags
        todo.append((f, raw, new))
    log(f"{len(names)} notes in {folder}: {len(todo)} to change "
        f"({len(todo) - empty} with tags moved to the end, {empty} with an empty 'tags:' line removed), "
        f"{len(names) - len(todo) - len(problems)} already without a 'tags:' line 1, {len(problems)} refused")
    for p in problems[:30]:
        log("  refused: " + p)
    if not yes or not todo:
        if not yes:
            log("dry check only: add --yes to change the notes")
        return len(todo), problems
    work = config.WORK
    n = 1 + max([int(m.group(1)) for m in (re.match(r"retag-(\d+)\.json$", x) for x in os.listdir(work)) if m] or [0])
    backup = work / f"retag-backup-{n}"
    backup.mkdir()
    manifest = {"folder": str(folder), "backup": str(backup), "files": {}}
    try:
        for f, raw, new in todo:
            path = folder / f
            shutil.copy2(path, backup / f)
            st = os.stat(path)
            data = new.encode("utf-8")
            with open(path, "r+b") as fh:          # in place: same file, so birth time and xattrs stay
                fh.write(data)
                fh.truncate()
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
            manifest["files"][f] = {"before": sha1(raw.encode("utf-8")), "after": sha1(data)}
    finally:
        (work / f"retag-{n}.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    log(f"changed {len(manifest['files'])} notes; backup {backup}; manifest {work / f'retag-{n}.json'}")
    return len(todo), problems


def undo(yes=False, log=print):
    work = config.WORK
    ms = sorted((x for x in os.listdir(work) if re.match(r"retag-\d+\.json$", x)),
                key=lambda x: int(x[6:-5]))
    if not ms:
        raise SystemExit("no retag to undo")
    m = json.loads((work / ms[-1]).read_text())
    folder, backup = __import__("pathlib").Path(m["folder"]), __import__("pathlib").Path(m["backup"])
    restore, kept = [], []
    for f, h in sorted(m["files"].items()):
        cur = (folder / f).read_bytes() if (folder / f).exists() else None
        (restore if cur is not None and sha1(cur) == h["after"] else kept).append(f)
    log(f"would restore {len(restore)} notes; edited since the retag, left alone: {len(kept)}")
    for f in kept[:30]:
        log("  kept: " + f)
    if not yes:
        log("dry check only: add --yes to undo")
        return
    for f in restore:
        path = folder / f
        st = os.stat(path)
        data = (backup / f).read_bytes()
        with open(path, "r+b") as fh:
            fh.write(data)
            fh.truncate()
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.rename(work / ms[-1], work / (ms[-1] + ".undone"))
    log(f"restored {len(restore)} notes")
