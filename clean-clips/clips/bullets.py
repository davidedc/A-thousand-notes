"""bullets: small pictures (24 pixels or less each way) that a page used as list bullets and the clip kept as
pictures on lines of their own: the same picture (by its bytes, whatever its file is called) three or more
times in the note, apart from any sentence, before a line that starts with a link. Each such picture goes, and
the line after it becomes a list item ("* [A paper](…)"), unless it already is a list item or a heading. Its
files are set aside.

A small picture that is part of a sentence stays: one after a line that ends mid-sentence (in a letter, a digit
or a comma), or before a line that carries the sentence on (lowercase, or punctuation first), as a formula's
letters cut out of its text are. So do small pictures used fewer than three times, and those before a line of
plain text, not a link: an icon the text describes, a smiley, a forum's post icons. A picture counts as a
bullet only when at least two in three of its uses are such, so a set of icons the text explains is left whole.

Code, and notes listed in keep-as-is.txt, are left alone.
"""
import hashlib
import re
from collections import defaultdict

from .common import VAULT, Result, picture_path, picture_size
from .furniture import keep_as_is

PIC_ALONE = re.compile(r"^\s*(?:[*-] )?!\[[^\]]*\]\(([^)\s]+)\)\s*$")
LINK_FIRST = re.compile(r"^(?:[*-] |\d{1,3}[.)] )?(?:\*{1,2}|_)?\[(?!\s*\])")
ITEM = re.compile(r"^(?:[*-] |\d{1,3}[.)] |#{1,6} )")
MID_SENTENCE = re.compile(r"[\w,]$")
CARRIES_ON = re.compile(r"^(?:[a-z]|[,.;:)\]!?])")
SMALL = 24


def _key(rel):
    try:
        return hashlib.sha1((VAULT / rel).read_bytes()).hexdigest()
    except OSError:
        return None


def uses(note):
    """{picture's bytes: [(line index, file, apart from text, link next)]} for the small pictures alone on a line."""
    lines = note.body.split("\n")
    found, code = defaultdict(list), False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        m = PIC_ALONE.match(l)
        if code or i == 0 or not m:
            continue
        rel = picture_path(m.group(1))
        size = rel and picture_size(rel)
        if not size or max(size) > SMALL:
            continue
        key = _key(rel)
        if not key:
            continue
        prev = lines[i - 1].strip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        apart = not (prev and MID_SENTENCE.search(prev) and not prev.startswith(("#", "!["))) \
            and not CARRIES_ON.match(nxt)
        found[key].append((i, rel, apart, apart and bool(LINK_FIRST.match(nxt))))
    return lines, found


def changes(note):
    """[(picture line, file, whether the line after becomes a list item)]"""
    lines, found = uses(note)
    out = []
    for key, us in found.items():
        bullets = [u for u in us if u[3]]
        if len(bullets) < 3 or 3 * len(bullets) < 2 * len(us):
            continue
        for i, rel, _, _ in bullets:
            out.append((i, rel, not ITEM.match(lines[i + 1].strip())))
    return lines, sorted(out)


def is_family(note):
    if note.name in keep_as_is() or "](assets/" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, going = changes(note)
    if not going:
        return None, "nothing to change"
    gone = {i: listed for i, _, listed in going}
    out = []
    for k, l in enumerate(lines):
        if k in gone:
            continue
        if k - 1 in gone and gone[k - 1]:
            l = "* " + l.strip()
        out.append(l)
    files = [rel for _, rel, _ in going]
    made = sum(1 for _, _, listed in going if listed)
    return Result(note.name, "bullets", f"{len(going)} bullet pictures, {made} lines made list items",
                  "\n".join(out) + note.text[len(note.body):], dropped_pictures=files,
                  notes=[f"{lines[i].strip()[:60]} → {'* ' if listed else ''}{lines[i + 1].strip()[:70]}"
                         for i, _, listed in going][:40]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: small pictures used as list bullets", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
