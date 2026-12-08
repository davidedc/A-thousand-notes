"""picturetwice: the same picture shown twice or more in a row, which a clipper saved again for each place a page
showed it (a lazy-loaded copy, a carousel's repeated slide):

    ![](assets/Some-Post/photo.jpeg)

    ![](assets/Some-Post/photo 2.jpeg)        ← the same bytes: goes, and its file is set aside

A picture goes when it is alone on its line, more than 100 px, and the same file's bytes as the picture before
it, with nothing but blank lines between. Its file is set aside unless the note still shows it elsewhere. A small
picture repeated (stars of a rating, a bullet, a separator) stays: the page drew it that many times on purpose.
Only clips; notes listed in keep-as-is.txt are left alone.
"""
import hashlib
import re
from urllib.parse import unquote

from PIL import Image

from . import sitemenus
from .common import VAULT, Result, picture_path
from .furniture import keep_as_is

ALONE = re.compile(r"^\s*!\[[^\]]*\]\(<?([^)>\s]+)>?\)\s*$")


def digest(rel):
    try:
        with open(VAULT / rel, "rb") as fh:
            return hashlib.sha1(fh.read()).hexdigest()
    except OSError:
        return None


def big(rel):
    try:
        with Image.open(VAULT / rel) as im:
            return max(im.size) > 100
    except Exception:
        return False


def changes(note):
    lines = note.body.split("\n")
    drop, rows, prev, code = set(), [], None, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code or i == 0:
            continue
        m = ALONE.match(l)
        if not m:
            if l.strip():
                prev = None
            continue
        rel = picture_path(m.group(1))
        if not rel or not rel.startswith("assets/"):
            prev = None
            continue
        h = digest(rel)
        if prev and h and h == prev[1] and big(rel):
            drop.add(i)
            drop.update(j for j in range(prev[0] + 1, i) if not lines[j].strip())
            rows.append((l.strip(), rel))
            continue                                  # the picture kept stays the one to compare with
        prev = (i, h)
    out = [l for i, l in enumerate(lines) if i not in drop]
    kept = "\n".join(out)
    gone = sorted({rel for _, rel in rows if unquote(rel) not in unquote(kept)})
    return out, rows, gone


def is_family(note):
    if note.name in keep_as_is() or note.body.count("![") < 2 or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows, gone = changes(note)
    if not rows:
        return None, "nothing to change"
    return Result(note.name, "picturetwice", f"{len(rows)} pictures", "\n".join(lines) + note.text[len(note.body):],
                  dropped_pictures=gone, notes=[f"row: {l[:200]}\x1f" for l, _ in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: the same picture twice in a row", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
