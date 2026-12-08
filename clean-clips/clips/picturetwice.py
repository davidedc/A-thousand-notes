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

A thumbnail of a bigger picture in the same clip (round 25) goes too: a picture of at most 200 px, alone on its
line or alone inside a link, at most half as wide and half as tall as another picture of the note, of the same
shape, the same picture when both are shrunk to 12×12 grey squares, and close to it everywhere when the big one
is shrunk to its size (a slideshow's strip of small previews, a small preview before the picture itself). When
several small pictures look like one big one (the steps of one diagram, renders of one scene), none goes. Moving
pictures and nearly plain ones are left alone. Its file is set aside.

Only clips; notes listed in keep-as-is.txt are left alone.
"""
import hashlib
import re
from urllib.parse import unquote

from PIL import Image, ImageChops

from . import sitemenus
from .common import VAULT, Result, picture_path
from .furniture import keep_as_is

ALONE = re.compile(r"^\s*!\[[^\]]*\]\(<?([^)>\s]+)>?\)\s*$")
LINKED = re.compile(r"^\s*\[!\[[^\]]*\]\(<?([^)>\s]+)>?\)\]\([^)\s]*\)\s*$")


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


def looks(rel):
    """(size, 12×12 grey picture as bits) of a still picture with some contrast, else None."""
    try:
        with Image.open(VAULT / rel) as im:
            if getattr(im, "n_frames", 1) > 1:
                return None
            size, grey = im.size, list(im.convert("L").resize((12, 12)).getdata())
    except Exception:
        return None
    if max(grey) - min(grey) < 30:
        return None
    avg = sum(grey) / len(grey)
    return size, tuple(p > avg for p in grey)


def on_white(rel):
    with Image.open(VAULT / rel) as im:
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            ground = Image.new("RGBA", im.size, "white")
            ground.alpha_composite(im)
            return ground.convert("RGB")
        return im.convert("RGB")


def close(small, big):
    """True when the big picture, shrunk to the small one's size (at most 64 px), differs from it by little
    everywhere: at 95 in 100 of its points by at most 40 of 255. Two drawings that differ in one place don't pass."""
    try:
        a, b = on_white(small), on_white(big)
    except Exception:
        return False
    w, h = a.size
    k = min(1.0, 64 / max(w, h))
    size = (max(1, round(w * k)), max(1, round(h * k)))
    d = sorted(max(px) for px in ImageChops.difference(a.resize(size, Image.LANCZOS), b.resize(size, Image.LANCZOS)).getdata())
    return d[int(len(d) * .95)] <= 40


def thumbnails(lines, gone, code, rows):
    """Indexes of pictures that are a small copy (at most 200 px) of one bigger picture of the same note, which
    has no other small copy: several small pictures that all look like one big one are drawings of one kind, not
    its thumbnails."""
    pics = []
    for i, l in enumerate(lines):
        m = ALONE.match(l) or LINKED.match(l)
        if i == 0 or i in gone or i in code or not m:
            continue
        rel = picture_path(m.group(1))
        if rel and rel.startswith("assets/"):
            lk = looks(rel)
            if lk:
                pics.append((i, rel, lk, digest(rel)))
    like = {}
    for i, rel, ((w, h), bits), dg in pics:
        if max(w, h) > 200:
            continue
        like[i] = [(j, rel2, (w2, h2), dg2) for j, rel2, ((w2, h2), bits2), dg2 in pics
                   if j != i and w * 2 <= w2 and h * 2 <= h2 and abs(w / h - w2 / h2) < 0.05
                   and sum(a != b for a, b in zip(bits, bits2)) <= 6]
    small_of = {}                                        # a big picture's bytes -> the bytes of its small copies
    for i, found in like.items():
        for _, _, _, dg2 in found:
            small_of.setdefault(dg2, set()).add(next(dg for j, _, _, dg in pics if j == i))
    out = set()
    for i, found in like.items():
        bigs = {dg2 for _, _, _, dg2 in found}
        if len(bigs) != 1 or len(small_of[next(iter(bigs))]) != 1:
            continue
        j, rel2, (w2, h2), _ = found[0]
        rel = next(r for k, r, _, _ in pics if k == i)
        (w, h) = next(lk[0] for k, _, lk, _ in pics if k == i)
        if close(rel, rel2):
            out.add(i)
            rows.append((f"{lines[i].strip()[:150]} │ {w}×{h}, a small copy of {rel2.rsplit('/', 1)[-1]} ({w2}×{h2})", rel))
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
    drop |= thumbnails(lines, drop, code_lines(lines), rows)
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
