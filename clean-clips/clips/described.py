"""described: notes that are nothing but a picture (or a few) under "# Untitled". A model (Claude Sonnet)
looked at each note's pictures, scaled to 800 px (a note's first four as a 2×2 grid), and wrote a title
and a short description. The title becomes the heading (and, through `rename`, the note's name); the
description goes under it, marked as the model's, so a search finds the picture by what is in it:

    # Bar chart of smartphone market share 2013

    *Described by Claude:* A bar chart titled 'Smartphone market share 2013', with Android ahead of
    iOS, Windows Phone and BlackBerry.

    ![](assets/Untitled-123/IMG_0042.png)

The model's answers are in WORK/describe/descriptions.json, keyed by note name: {title, description,
sure}. Where it was unsure ("sure": false), the note still gets them, and the review lists it first.
"""
import html
import json
import re
from urllib.parse import quote

from .common import FOOTER_SEP, PICTURE, WORK, Result, picture_path, picture_ref

FILE = WORK / "describe" / "descriptions.json"
LABEL = "*Described by Claude:*"
_all = None


def descriptions():
    global _all
    if _all is None:
        _all = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    return _all


def only_pictures(note):
    lines = [l.strip() for l in note.body_lines() if l.strip()]
    return bool(lines) and all(PICTURE.fullmatch(l) for l in lines)


def is_family(note):
    return note.heading == "Untitled" and note.name in descriptions() and only_pictures(note)


def extract(note):
    d = descriptions()[note.name]
    title = re.sub(r"\s+", " ", d["title"]).strip().rstrip(".")
    desc = re.sub(r"\s+", " ", d["description"]).strip()
    if not title or title.lower() == "untitled" or not re.search(r"[A-Za-z0-9]", title):
        return None, "no usable title"
    rest = note.body.split("\n", 1)[1].lstrip("\n") if "\n" in note.body else ""
    text = f"# {title}\n\n{LABEL} {desc}\n\n{rest.rstrip()}\n" + FOOTER_SEP + note.footer
    notes_ = [] if d.get("sure", True) else [f"the model was unsure: {desc}"]
    pics = [picture_path(r) for r in PICTURE.findall(note.text) if picture_path(r)]
    return Result(note.name, "described", "sure" if d.get("sure", True) else "unsure", text, kept_pictures=pics,
                  notes=notes_), None


def review_page(items, intro):
    """Each note as its picture(s), the new title and the description; the unsure ones first."""
    from .common import VAULT
    from .review import _src
    cards = []
    for it in items:
        refs = PICTURE.findall(it["after"])
        thumb = WORK / "describe" / "thumbs" / f"{it['name']}.jpg"           # what the model saw, small
        imgs = (f'<img src="{html.escape("file://" + quote(str(thumb)))}">' if thumb.is_file() else "".join(f'<img src="{html.escape(_src(r, VAULT))}">' for r in refs[:4]))
        more = f"<i>{len(refs)} pictures</i>" if len(refs) > 4 else ""
        first, _, rest = it["after"].partition("\n\n")
        desc = rest.split("\n\n", 1)[0].replace(LABEL, "").strip()
        cls = " unsure" if it["notes"] else ""
        cards.append(f'<div class="c{cls}"><div class="p">{imgs}{more}</div><b>{html.escape(first[2:])}</b>'
                     f'<p>{html.escape(desc)}</p><small>{html.escape(it["name"])}</small></div>')
    n_unsure = sum(1 for it in items if it["notes"])
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: pictures described</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}.c{{display:inline-block;vertical-align:top;"
            f"width:300px;margin:6px;padding:8px;border:1px solid #ddd;border-radius:6px}}.unsure{{background:#fff7cc}}"
            f".p img{{max-width:280px;max-height:220px;object-fit:contain}}.c p{{margin:4px 0;font-size:13px}}"
            f"small{{color:#888}}</style><h2>Clean clips: pictures described</h2>{intro}"
            f"<p>{n_unsure} notes where the model was unsure come first, on yellow.</p>{''.join(cards)}")
