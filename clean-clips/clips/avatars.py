"""avatars: the small pictures of commenters and authors that a page shows beside each comment or byline, saved
with the clip:

    ![](assets/Some-Post/image_4.png)              (60 × 60)
    Jane Doe says:

A picture goes, with a link that held only it, when it is at most 128 px and named as an avatar ("avatar",
"gravatar", "profile_image", "userpic"), or when it is a square of at most 64 px and the next line names who
wrote: "… says:", "… commented", a time ("9:18 pm") or a date, or a link to a profile (GitHub, Gist, Flickr, Facebook,
Lobsters, a forum's profile page). Its file is set aside. A line left empty goes.

Blank squares that a page drew to indent its replies go the same way. An emoji or a smiley (a file named
"2764.png" or "smile.png") stays: someone wrote it. So does a file list's folder icon. Only clips; larger
pictures named "avatar" (a game's character, a channel's picture) stay, and so do notes listed in
keep-as-is.txt.
"""
import re
from urllib.parse import unquote

from PIL import Image

from . import sitemenus
from .common import VAULT, Result, picture_path
from .furniture import keep_as_is

PIC = re.compile(r"(\[)?!\[[^\]]*\]\(<?([^)>\s]+)>?\)(?(1)\]\([^)]*\))")
NAMED = re.compile(r"(?i)avatar|gravatar|profile_?(?:image|pic)|userpic|author[-_]?(?:photo|image|pic)|mugshot")
WHO = re.compile(r"(?i)\bsays:?\s*$|\bcommented\b|\bwrote:|\b\d{1,2}:\d{2}\s*[ap]m\b|\b\d+\s+(?:minutes?|hours?|days?|weeks?|months?|years?)\s+ago\b|"
                 r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{4}|"
                 r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}|"
                 r"\]\(https?://(?:www\.)?(?:github\.com/[\w-]+/?\)|gist\.github\.com/[\w-]+/?\)|flickr\.com/photos/[^/)]+/?|facebook\.com/[^/)]+/?|"
                 r"lobste\.rs/u/|[^)]*/users?/[^/)]+/?\)|[^)]*action=profile|hackaday\.io/hacker/)")
SAID = re.compile(r"(?i)^(?:[0-9a-f]{4,5}(?:[-_][0-9a-f]{4,5})*|.*(?:smil|sad|wink|grin|tongue|laugh|lol|cry|happy|emoji|emoticon).*)\.\w+$")
FILES = re.compile(r"^\s*\[[^\]]+\]\(https?://(?:www\.)?github\.com/[^)]*/(?:tree|blob)/")
_sizes = {}


def size(rel):
    if rel not in _sizes:
        try:
            with Image.open(VAULT / rel) as im:
                _sizes[rel] = im.size
        except Exception:
            _sizes[rel] = None
    return _sizes[rel]


def is_avatar(rel, next_line):
    sz = size(rel)
    name = unquote(rel).rsplit("/", 1)[-1]
    if not sz or SAID.match(name) or FILES.match(next_line):
        return False                                  # an emoji or a smiley someone wrote, or a file list's icon
    if NAMED.search(name) and max(sz) <= 128:
        return True
    return sz[0] == sz[1] and sz[0] <= 64 and bool(WHO.search(next_line))


def changes(note):
    lines = note.body.split("\n")
    out, rows, gone, code = [], [], [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i and not code and "![" in l:
            nxt = next((x for x in lines[i + 1:i + 4] if x.strip()), "")
            hits = []
            for m in PIC.finditer(l):
                rel = picture_path(m.group(2))
                if rel and rel.startswith("assets/") and is_avatar(rel, nxt):
                    hits.append((m.group(0), rel))
            if hits:
                new = l
                for whole, rel in hits:
                    new = new.replace(whole, "", 1)
                    gone.append(rel)
                new = re.sub(r"(?<=\S) {2,}", " ", new).rstrip()
                if re.fullmatch(r"\s*(?:[*+-]|\d+\.|>)?\s*(?:/\s*)?", new):
                    rows.append((l, ""))
                    continue
                rows.append((l, new))
                l = new
        if not l.strip() and out and not out[-1].strip() and rows and rows[-1][1] == "":
            continue                                  # no double blank line where a line went
        out.append(l)
    return out, rows, gone


def is_family(note):
    if note.name in keep_as_is() or "![" not in note.body or not sitemenus.source(note):
        return False
    return bool(changes(note)[2])


def extract(note):
    lines, rows, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    return Result(note.name, "avatars", f"{len(gone)} pictures", "\n".join(lines) + note.text[len(note.body):],
                  dropped_pictures=gone, notes=[f"row: {b[:200]}\x1f{a[:200]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: avatar pictures", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
