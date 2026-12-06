"""ytheading: notes headed with a YouTube video's address. The heading becomes the video's title, asked of
YouTube with the video's number (`fetch youtube`, as the youtube family does). A note with nothing else, or
only the link, becomes the vault's card for the video (its picture, title, channel); in a note with more,
a first line that is just the link becomes the card's title line. A video YouTube no longer has keeps its
note as it is.
"""
import re

from .common import FOOTER_SEP, LINK, WORK, Result, card
from .youtube import fetched

VID = re.compile(r"(?:youtube\.com/watch\?(?:\S*?&)?v=|youtu\.be/)([\w-]{11})")


def video(note):
    m = VID.search(note.heading)
    return m and m.group(1)


def is_family(note):
    return bool(re.match(r"^(?:https?://|www\.)", note.heading)) and bool(video(note))


def extract(note):
    vid = video(note)
    rec = fetched(vid)
    if not rec:
        return None, "not asked of YouTube yet (run fetch youtube)"
    if rec.get("status") != 200 or not rec.get("title"):
        return None, f"YouTube has no title for it ({rec.get('status')})"
    title, url = rec["title"].strip(), f"https://www.youtube.com/watch?v={vid}"
    lines = note.body.split("\n")
    rest = [(i, l.strip()) for i, l in enumerate(lines) if i and l.strip()]
    only_link = all((LINK.fullmatch(s) and VID.search(s)) or (VID.search(s) and re.fullmatch(r"<?\S+>?", s)) for _, s in rest)
    added, notes_ = [], []
    if only_link:
        thumb = None
        if rec.get("thumb") and (WORK / rec["thumb"]).is_file():
            thumb = f"assets/{note.name}/youtube-{vid}.jpg"
            added.append((str(WORK / rec["thumb"]), thumb))
        body = f"# {title}\n\n" + card(title, url, [rec.get("author_name")], thumb)
        notes_.append("a card for the video" + (" with its picture" if thumb else ""))
    else:
        i, s = rest[0]
        if (LINK.fullmatch(s) and VID.search(s)) or (VID.search(s) and re.fullmatch(r"<?\S+>?", s)):
            lines[i] = card(title, url, [rec.get("author_name")])
            if i == 1:
                lines.insert(1, "")
        body = f"# {title}\n" + "\n".join(lines[1:])
        notes_.append("heading from the video's title")
    return Result(note.name, "ytheading", "card" if only_link else "heading", body.rstrip("\n") + "\n" + FOOTER_SEP + note.footer,
                  kept_pictures=[], notes=notes_, added=added, rename=True), None
