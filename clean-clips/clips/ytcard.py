"""ytcard: a YouTube video's bare address on a line of its own ("https://www.youtube.com/watch?v=…", "<…>",
or a link whose words are the address) becomes the vault's card for the video: its picture, its title and its
channel, asked of YouTube with the video's number (`fetch youtube`). The rest of the note stays as it is. A
video YouTube no longer has keeps its line. Clips the youtube and ytheading families read are left to them.
"""
import re

from .common import FOOTER_SEP, PICTURE, WORK, Result, card, picture_path
from .youtube import fetched

VID = re.compile(r"(?:youtube\.com/watch\?(?:\S*?&(?:amp;)?)?v=|youtu\.be/|youtube\.com/shorts/)([\w-]{11})")
BARE = re.compile(r"^<?(https?://\S+?)>?$|^\[(https?://[^\]]+)\]\((https?://[^)\s]+)\)$")


def bare_videos(note):
    """(line index, video number) for each line that is only a YouTube video's address."""
    out = []
    for i, l in enumerate(note.body.split("\n")):
        s = l.strip()
        m = i and BARE.match(s)
        if m:
            v = VID.search(m.group(1) or m.group(3) or "")
            if v:
                out.append((i, v.group(1)))
    return out


def is_family(note):
    from . import youtube, ytheading
    if youtube.is_family(note) or ytheading.is_family(note):
        return False
    vids = bare_videos(note)
    carded = set(re.findall(r"^\*\*\[[^\n]*?(?:watch\?v=|youtu\.be/)([\w-]{11})", note.body, re.M))
    return any(v not in carded for _, v in vids)


def wanted(note):
    return {v for _, v in bare_videos(note)}


def extract(note):
    lines = note.body.split("\n")
    added, done, missing = [], 0, 0
    for i, vid in reversed(bare_videos(note)):
        rec = fetched(vid)
        if not rec or rec.get("status") != 200 or not rec.get("title"):
            missing += 1
            continue
        thumb = None
        if rec.get("thumb") and (WORK / rec["thumb"]).is_file():
            thumb = f"assets/{note.name}/youtube-{vid}.jpg"
            added.append((str(WORK / rec["thumb"]), thumb))
        new = card(rec["title"].strip(), f"https://www.youtube.com/watch?v={vid}", [rec.get("author_name")], thumb)
        if i + 1 < len(lines) and lines[i + 1].strip():
            new += "\n"                                  # a card stands apart from the lines around it
        if lines[i - 1].strip():
            new = "\n" + new
        lines[i] = new
        done += 1
    if not done:
        return None, "YouTube has no title for its videos, or they are not asked yet (fetch youtube)"
    body = "\n".join(lines)
    kept = [r for r in (picture_path(p) for p in PICTURE.findall(note.body)) if r]
    notes_ = [f"videos made cards: {done}"] + ([f"videos YouTube no longer has, left as they were: {missing}"] if missing else [])
    return Result(note.name, "ytcard", "card" + (" with the video's picture" if added else ""),
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  kept_pictures=kept, notes=notes_, added=added), None
