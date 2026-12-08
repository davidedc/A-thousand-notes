"""picturetwice: the same picture shown twice or more in a row, which a clipper saved again for each place a page
showed it (a lazy-loaded copy, a carousel's repeated slide):

    ![](assets/Some-Post/photo.jpeg)

    ![](assets/Some-Post/photo 2.jpeg)        ← the same bytes: goes, and its file is set aside

A picture goes when it is alone on its line, more than 100 px, and the same file's bytes as the picture before
it, with nothing but blank lines between. Its file is set aside unless the note still shows it elsewhere. A small
picture repeated (stars of a rating, a bullet, a separator) stays: the page drew it that many times on purpose.
A gallery shown twice (round 24), where a page had its slides once in a slideshow and again in a list, goes the
second time: three or more pictures in a row, each over 100 px, the same bytes as a picture shown above it and
with the same lines under it (its caption: "* 2 / 12 _A title_", "* 1999"), with nothing but blank lines between
them. The pictures go with their captions; the first showing stays.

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


def code_lines(lines):
    out, code = set(), False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code:
            out.add(i)
    return out


def caption(lines, i):
    """The lines right under the picture at i, up to a blank line or the next picture: (their indexes, their text)."""
    idx = []
    for j in range(i + 1, min(len(lines), i + 9)):
        if not lines[j].strip() or ALONE.match(lines[j]):
            break
        idx.append(j)
    return idx, tuple(lines[j].strip() for j in idx)


def gallery_again(lines, gone, code, rows):
    """Indexes of a gallery's second showing: runs of three or more pictures, each the same bytes and caption as a
    picture above it, with only blank lines between them; with their captions and the blank lines between."""
    seen, again = {}, []
    for i, l in enumerate(lines):
        m = ALONE.match(l)
        if i == 0 or i in gone or i in code or not m:
            continue
        rel = picture_path(m.group(1))
        if not rel or not rel.startswith("assets/"):
            continue
        h, (idx, cap) = digest(rel), caption(lines, i)
        if h and (h, cap) in seen and big(rel):
            again.append((i, idx, rel))
        elif h:
            seen.setdefault((h, cap), i)
    runs, cur = [], []
    for item in again:
        if cur:
            end = (cur[-1][1] or [cur[-1][0]])[-1]
            if any(lines[k].strip() for k in range(end + 1, item[0])):
                runs.append(cur)
                cur = []
        cur.append(item)
    runs.append(cur)
    out = set()
    for run in runs:
        if len(run) < 3:
            continue
        for n, (i, idx, rel) in enumerate(run):
            out.add(i)
            out.update(idx)
            if n:
                out.update(range((run[n - 1][1] or [run[n - 1][0]])[-1] + 1, i))
            rows.append((lines[i].strip() + "".join(" │ " + lines[k].strip() for k in idx)[:160], rel))
    return out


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
    drop |= gallery_again(lines, drop, code_lines(lines), rows)
    out = []
    for i, l in enumerate(lines):
        if i in drop or (not l.strip() and out and not out[-1].strip() and (i - 1 in drop or i + 1 in drop)):
            continue                                  # no double blank line where a picture went
        out.append(l)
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
