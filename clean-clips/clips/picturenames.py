"""picturenames: a picture that FSNotes shows as a file, because its file's name does not end the way a picture's does:
an address's query saved into the name ("page_0007.jp2&id=some-book&scale=5&rotate=0"). FSNotes tells a picture
by the end of its file's name alone. When the file's bytes are a JPEG, PNG, GIF, WebP, BMP or TIFF picture, the
file takes a name that ends as its kind does ("page_0007.jpg"): the part from the first "&" or "?" on goes, and an
ending that is not the picture's kind (".jp2" for a JPEG) is replaced. The file under its new name is copied in, the
old one is set aside, and the note shows the new one. A file the note does not show is left as it is, and so are
notes listed in keep-as-is.txt.
"""
import os
import re
import shutil
from PIL import Image

from .common import VAULT, WORK, Result, picture_path, picture_ref
from .furniture import keep_as_is

PIC = re.compile(r"!\[[^\]]*\]\(<?([^)>\s]+)>?\)")
SHOWN = {"jpg", "jpeg", "jpe", "png", "gif", "bmp", "tif", "tiff", "webp", "heic", "heif", "svg", "ico", "icns", "jp2",
         "j2k", "jpf", "jpx", "psd", "tga", "pict", "pct", "avif", "pbm", "pgm", "ppm", "eps", "pdf"}
KIND = {"JPEG": "jpg", "PNG": "png", "GIF": "gif", "WEBP": "webp", "BMP": "bmp", "TIFF": "tiff"}


def ending(rel):
    return os.path.splitext(rel)[1].lower().lstrip(".")


def kind(rel):
    try:
        with Image.open(VAULT / rel) as im:
            return KIND.get(im.format)
    except Exception:
        return None


def changes(note):
    """[(reference as written, old path, new path)] for the pictures to rename."""
    out, taken = [], set()
    for m in PIC.finditer(note.body):
        ref = m.group(1)
        rel = picture_path(ref)
        if not rel or not rel.startswith("assets/") or ending(rel) in SHOWN or any(r == ref for r, _, _ in out):
            continue
        k = kind(rel)
        if not k:
            continue
        folder, name = rel.rsplit("/", 1)
        stem = os.path.splitext(re.split(r"[&?]", name)[0])[0] or "picture"
        new, n = f"{folder}/{stem}.{k}", 2
        while (VAULT / new).exists() or new in taken:
            new, n = f"{folder}/{stem} {n}.{k}", n + 1
        taken.add(new)
        out.append((ref, rel, new))
    return out


def is_family(note):
    if note.name in keep_as_is() or "![" not in note.body:
        return False
    return any(ending(picture_path(m.group(1)) or "x.png") not in SHOWN for m in PIC.finditer(note.body)) \
        and bool(changes(note))


def extract(note):
    todo = changes(note)
    if not todo:
        return None, "nothing to rename"
    body, added = note.body, []
    for ref, rel, new in todo:
        written = picture_ref(new)
        body = body.replace(f"]({ref})", f"]({written})").replace(f"](<{ref}>)", f"](<{written}>)")
        src = WORK / "picturenames" / new
        src.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(VAULT / rel, src)
        added.append((str(src), new))
    return Result(note.name, "picturenames", f"{len(todo)} pictures", body + note.text[len(note.body):],
                  dropped_pictures=[rel for _, rel, _ in todo], added=added,
                  notes=[f"row: {rel.rsplit('/', 1)[1][:160]}\x1f{new.rsplit('/', 1)[1]}" for _, rel, new in todo]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: pictures FSNotes showed as files", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
