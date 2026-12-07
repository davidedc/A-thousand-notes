"""described: notes that are nothing but a picture (or a few) under a heading that says nothing: "# Untitled",
a file name ("IMG_0249", "Screen Shot 2013-01-15 at 10.30.00", "Photo 2021-01-15 10:30") or "Feedbin". A model (Claude Sonnet)
looked at each note's pictures, scaled to 800 px (a note's first four as a 2×2 grid), and wrote a title
and a short description. The title becomes the heading (and, through `rename`, the note's name); the
description goes under it, marked as the model's, so a search finds the picture by what is in it:

    # Bar chart of smartphone market share 2013

    *Described by Claude:* A bar chart titled 'Smartphone market share 2013', with Android ahead of
    iOS, Windows Phone and BlackBerry.

    ![](assets/Untitled-123/IMG_0042.png)

The model's answers are in WORK/describe/descriptions.json, keyed by note name: {title, description,
sure}. Where it was unsure ("sure": false), the note still gets them, and the review lists it first.

A picture shared from Feedbin is named after the address it came from, written in hex: under it the note
says "Saved from <that address>".

A Google Reader item that is only a picture is often titled by the picture's file name, as the browser showed
it ("123jpg", "tumblr_…_500gif (GIF Image 500300 pixels)") or by a word that says nothing ("Photo", "Tumblr").
It gets a title and description the same way (the model also saw the old title and the page's address, which
often name the maker or the project), and its card line takes the new title as its label.

Later answers also cover pictures headed by a site's address ("janedoe-illustration.com", often the
artist's own site), by "Note", by a number, or by the picture's own file name ("12.animation.gif"), and notes whose only text
besides the pictures says no more than the heading (a file name, an address): the model saw that text too.
The note's text stays, under the description. A site's address that only the heading held is kept as a
"Saved from …" line.

Later still: pictures under "Untitled Note", "Screen clip", "Untitled Quick Note", "Mailed in note",
"Snapshot", "Camera roll", an Apple Notes photo's date (with the text the phone read from it), a dwitter
address ("Dweet <number>: …"), or the name of the blog they came from. And notes that are only pictures under a
heading their owner wrote get a description with no title ("keep_title"): the heading stays, and the
description under it lets a search find what is in the picture.

Round 15 covers pictures whose card links a blog's or a site's front page and whose heading is only that blog's
name (titled from the picture; the card keeps the blog's name, since it links the blog, not the picture), and
those under the page's own title (keep_title).

Round 8 covers more file-name headings ("DSC_0042", "8f3a…e1", "(640x480)"), more owner's headings
(keep_title), and every picture of a series the series family merges into a gallery (keep_title, so its
description goes with its pictures). Any note whose first card repeats the old heading as its label gets the
new title as the label, as a Reader item's does.

An answer that records the note's pictures ("pics") applies only while the note shows those pictures, so
it can't reach another note that later took the same name.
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


FILEWORDS = {"img", "dsc", "dscn", "dscf", "pxl", "mvimg", "screen", "shot", "screenshot", "photo", "image", "images",
             "capture", "cleanshot", "scan", "jpg", "jpeg", "png", "gif", "heic", "webp", "pixels", "pixel", "x", "at",
             "n", "o", "scaled", "copy", "untitled", "pm", "am", "jpe", "file", "large", "orig", "original", "full", "s",
             "b", "q", "edited", "picture", "pic", "feedbin"}


def says_nothing(heading):
    """A heading made only of a file name's words: camera prefixes, numbers, dates, hashes, extensions."""
    words = re.findall(r"[A-Za-z]+", heading)
    return bool(heading.strip()) and all(w.lower() in FILEWORDS or re.fullmatch(r"[a-f0-9]{6,}", w.lower()) or len(w) <= 1
                                         for w in words)


def saved_from(rel):
    """The address a Feedbin picture came from, decoded from its hex file name, or None."""
    import binascii
    stem = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    try:
        u = binascii.unhexlify(stem).decode()
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    return u if re.match(r"https?://\S+$", u) else None


READER_TAG = "#starredItemsFromGoogleReader"
_EXT = r"(?:jpe?g|png|gif|JPE?G|PNG|GIF)"
FILE_TITLE = re.compile(rf"[A-Za-z0-9_)]{_EXT}\b|\((?:JPEG|GIF|PNG)[ -]\w+|\bImage (?:JPEG|PNG|GIF)\b|\(\d{{5,}}\)$"
                        r"|\d{5,}\s*(?:pixels|pikseli|punkter|pxeis|Pixel)$|^Shot_\d+$")
GENERIC = {"tumblr", "photo", "untitled", "image", "picture", "photos", "img"}
CARD_LINE = re.compile(r"^\*\*\[(?:[^\]\\]|\\.)*\]\((\S+)\)\*\*(.*)$")


def pictures(note):
    return [picture_path(r) for r in PICTURE.findall(note.text) if picture_path(r)]


def reader_picture(note):
    """A Google Reader item with a picture, titled by a file name or by a word that says nothing."""
    return (READER_TAG in note.footer and bool(PICTURE.search(note.body))
            and bool(FILE_TITLE.search(note.heading) or note.heading.strip().lower() in GENERIC
                     or re.fullmatch(r"\d{1,6}", note.heading.strip())))


SITE_HEADING = re.compile(r"(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,6}", re.I)
FILE_ENDS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".bmp", ".tif", ".tiff", ".svg", ".mov", ".mp4")


def is_family(note):
    d = descriptions().get(note.name)
    if d is None or LABEL in note.body:                  # none for it, or it has its description already
        return False
    if "pics" in d:                                      # chosen when it was described: its pictures must match
        return d["pics"] == pictures(note)
    return only_pictures(note) and says_nothing(note.heading)


def extract(note):
    d = descriptions()[note.name]
    title = re.sub(r"\s+", " ", d.get("title", "")).strip().rstrip(".")
    desc = re.sub(r"\s+", " ", d["description"]).strip()
    rest = note.body.split("\n", 1)[1].lstrip("\n") if "\n" in note.body else ""
    pics = pictures(note)
    if d.get("keep_title"):                                 # the owner's heading stays; the description goes under it
        if not desc:
            return None, "no description"
        text = f"{note.body.split(chr(10), 1)[0]}\n\n{LABEL} {desc}\n\n{rest.rstrip()}\n" + FOOTER_SEP + note.footer
        notes_ = [] if d.get("sure", True) else [f"the model was unsure: {desc}"]
        return Result(note.name, "described", "description added, " + ("sure" if d.get("sure", True) else "unsure"),
                      text, kept_pictures=pics, notes=notes_), None
    if not title or title.lower() == "untitled" or not re.search(r"[A-Za-z0-9]", title):
        return None, "no usable title"
    reader = READER_TAG in note.footer
    lines = rest.split("\n")
    first = next((k for k, l in enumerate(lines) if l.strip()), None)
    m = CARD_LINE.match(lines[first].strip()) if first is not None else None
    if m:
        old_label = re.match(r"^\*\*\[((?:[^\]\\]|\\.)*)\]", lines[first].strip()).group(1).replace("\\[", "[").replace("\\]", "]")
        front_page = re.fullmatch(r"https?://[^/\s]+/?(?:page/\d+/?|index\.html?)?", m.group(1))
        if ((reader or old_label.strip() == note.heading.strip()) and not re.search(r" on (?:Twitter|X)$", old_label)
                and not front_page):                         # a card for a blog's front page keeps the blog's name
            # the card line takes the new title as its label (a tweet card keeps "<author> on Twitter")
            label = title.replace("[", "\\[").replace("]", "\\]")
            lines[first] = f"**[{label}]({m.group(1)})**{m.group(2)}"
            rest = "\n".join(lines)
    sources = [u for u in dict.fromkeys(saved_from(p) for p in pics) if u] if note.heading == "Feedbin" else []
    tail = "".join(f"\n\nSaved from <{u}>" for u in sources)
    site = note.heading.strip()
    if (SITE_HEADING.fullmatch(site) and not site.lower().endswith(FILE_ENDS)
            and site.lower().removeprefix("www.") not in (title + desc + rest).lower()):
        tail += f"\n\nSaved from {site}"                 # the heading was the only place naming the site
    text = f"# {title}\n\n{LABEL} {desc}\n\n{rest.rstrip()}{tail}\n" + FOOTER_SEP + note.footer
    notes_ = [] if d.get("sure", True) else [f"the model was unsure: {desc}"]
    layout = ("Reader item, " if reader else "") + ("sure" if d.get("sure", True) else "unsure")
    return Result(note.name, "described", layout, text, kept_pictures=pics,
                  notes=notes_, rename=True), None


def review_page(items, intro):
    """Each note as its picture(s), the new title and the description; the unsure ones first."""
    from .common import VAULT
    from .review import _src
    cards = []
    for it in items:
        refs = PICTURE.findall(it["after"])
        thumb = WORK / "describe" / "thumbs" / f"{it['name']}.jpg"           # what the model saw, small
        imgs = (f'<img loading="lazy" src="{html.escape("file://" + quote(str(thumb)))}">' if thumb.is_file()
                else "".join(f'<img loading="lazy" src="{html.escape(_src(r, VAULT))}">' for r in refs[:4]))
        more = f"<i>{len(refs)} pictures</i>" if len(refs) > 4 else ""
        first, _, rest = it["after"].partition("\n\n")
        desc = rest.split("\n\n", 1)[0].replace(LABEL, "").strip()
        cls = " unsure" if it["notes"] else ""
        cards.append(f'<div class="c{cls}"><div class="p">{imgs}{more}</div><b>{html.escape(first[2:])}</b>'
                     f'{"<i> (heading kept)</i>" if it["layout"].startswith("description added") else ""}<p>{html.escape(desc)}</p><small>{html.escape(it["name"])}</small></div>')
    n_unsure = sum(1 for it in items if it["notes"])
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: pictures described</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}.c{{display:inline-block;vertical-align:top;"
            f"width:300px;margin:6px;padding:8px;border:1px solid #ddd;border-radius:6px}}.unsure{{background:#fff7cc}}"
            f".p img{{max-width:280px;max-height:220px;object-fit:contain}}.c p{{margin:4px 0;font-size:13px}}"
            f"small{{color:#888}}</style><h2>Clean clips: pictures described</h2>{intro}"
            f"<p>{n_unsure} notes where the model was unsure come first, on yellow.</p>{''.join(cards)}")
