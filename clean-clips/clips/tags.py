"""tags: tags that are one tag spelled two ways become one, as listed in tag-merges.txt in the work folder
(one "old -> new" a line, such as "recipes -> recipe"). Only the footer's tag line changes; a note
that had both keeps one.
"""
import re

from .common import FOOTER_SEP, WORK, Result, TAG_LINE

_merges = None


def merges():
    global _merges
    if _merges is None:
        f = WORK / "tag-merges.txt"
        _merges = {}
        for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
            m = re.match(r"^\s*#?(\S+)\s*->\s*#?(\S+)\s*$", line)
            if m:
                _merges["#" + m.group(1)] = "#" + m.group(2)
    return _merges


def is_family(note):
    return any(t in merges() for t in note.tags())


def extract(note):
    stripped = note.footer.rstrip("\n")
    trail = note.footer[len(stripped):]
    lines = stripped.split("\n")
    if not TAG_LINE.match(lines[-1]):
        return None, "nothing to change"
    new = []
    for t in lines[-1].split():
        t = merges().get(t, t)
        if t not in new:
            new.append(t)
    changed = {t: merges()[t] for t in lines[-1].split() if t in merges()}
    lines[-1] = " ".join(new)
    return Result(note.name, "tags", "a tag merged", note.body + FOOTER_SEP + "\n".join(lines) + trail,
                  notes=[f"tag {a} → {b}" for a, b in changed.items()], retagged=changed), None
