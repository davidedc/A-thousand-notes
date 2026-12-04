"""vimeo: Evernote clips of a Vimeo video (the note ends with the video's bare URL).

The card is made from what Vimeo's oEmbed service says about the video (`python3 -m clips fetch vimeo`:
title, author, date, length, description, thumbnail); a video Vimeo no longer has gets a card from
the note's heading, marked #deadLink. Of the clip, Vimeo's lines go (the title, "from <author> 4 days
ago", the description, the player's and the page's text); the owner's screenshots and any text the
rules don't recognise as Vimeo's stay, under the card.
"""
import json
import re
from difflib import SequenceMatcher
from datetime import datetime

from .common import PICTURE, WORK, Result, card, picture_path, picture_ref, picture_size
from .dupes import look, same_look
from .twitter import flat, norm

SOURCE = re.compile(r"^<?https?://(?:www\.|player\.)?vimeo\.com/(?:video/|channels/[^/\s]+/|groups/[^/\s]+/videos/)?(\d+)\S*$")
FETCHED_FILE = WORK / "fetch" / "vimeo.json"
SCREENSHOT = re.compile(r"^(?:Screen ?[Ss]hot|Screenshot|Capture|IMG_|Photo|CleanShot)", re.I)
PAGE = re.compile(r"""^(?:from\ .{1,80}?(?:ago|\d{4}).*|.*Not\ Yet\ Rated.*|(?:Plays|Likes|Comments)\b.*|\d[\d,.]*\ ?[KM]?
                       |Join|Log\ ?in|Sign\ ?up|Upload|Watch|Like|Later|Share|Collect|Download|Follow|More|Vimeo|Staff\ Picks
                       |Advertisement|Comments?|Related\ videos.*|More\ from\ .*|Credits|Tags?:?.*|Categories|Music|License
                       |\d{1,2}:\d\d(?::\d\d)?|HD|CC|Autoplay.*|Up\ next.*|Previous|Next|Report|Embed|Show\ more.*|Close
                       |Cookie.*|.*(?:cookies|Privacy\ Policy|Terms\ of\ Service).*|©.*|LIVE|Add\ to\ Watch\ Later
                       |Upload,\ livestream.*|.*\bMy\ Profile\b.*|Flag|\^\ Flag)$""", re.X | re.I)
NOWHERE = re.compile(r"\[[^\]]*\]\((?:#[^)]*|)\)")       # buttons: links to "#" or to nothing
_fetched = None


def fetched(vid):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(vid)


def source(note):
    for l in reversed(note.body_lines()):
        if l.strip():
            m = SOURCE.match(l.strip())
            return m and m.group(1)
    return None


def is_family(note):
    return "#fromEvernote" in note.tags() and bool(source(note))


def length(seconds):
    if not seconds:
        return None
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def extract(note):
    vid = source(note)
    url = f"https://vimeo.com/{vid}"
    rec = fetched(vid)
    if rec is None:
        return None, "not asked of Vimeo yet (run fetch vimeo)"
    notes_ = []
    heading = re.sub(r"\s+(?:on|-|\|)\s+Vimeo\s*$", "", note.heading).strip()
    ok = rec.get("status") == 200
    if ok:
        title, author = rec.get("title") or heading or f"Vimeo video {vid}", rec.get("author_name")
        date = rec.get("upload_date") and datetime.strptime(rec["upload_date"][:10], "%Y-%m-%d")
        extra = [author, date and f"{date.day} {date.strftime('%b %Y')}", length(rec.get("duration"))]
        desc = (rec.get("description") or "").strip()
        quote_lines = [flat(desc, 300)] if desc else []
        thumb = rec.get("thumb")
        dead = None
    else:
        title, author, extra, desc, quote_lines, thumb = heading or f"Vimeo video {vid}", None, [], "", [], None
        if rec.get("status") == 403:                     # the video is there, but its owner keeps it from embeds
            dead = None
            notes_.append("Vimeo won't describe this video (its owner limits embeds): card from the note's heading")
        else:
            dead = f"Vimeo: video not found, checked {rec['checked']}"
            notes_.append("Vimeo no longer has this video: card from the note's heading, marked #deadLink")
    known = norm(" ".join([title, author or "", desc, heading]))
    lines = note.body_lines()
    nonblank = [(i, l.strip()) for i, l in enumerate(lines) if l.strip()]
    whole = len(nonblank) > 12
    added, kept_pics, dropped, owner = [], [], [], []
    thumb_look = None
    if thumb:
        rel = f"assets/{note.name}/vimeo-{vid}.jpg"
        added.append((str(WORK / thumb), rel))
        thumb_rel = rel
        from PIL import Image
        with Image.open(WORK / thumb) as im:
            thumb_look = (list(im.convert("L").resize((16, 16)).getdata()), False)
    for i, l in nonblank:
        if SOURCE.match(l):
            continue
        refs = [picture_path(r) for r in PICTURE.findall(l) if picture_path(r)]
        rest = PICTURE.sub("", l).strip()
        for rel in refs:
            name = rel.rsplit("/", 1)[-1]
            size = picture_size(rel) or (0, 0)
            if SCREENSHOT.match(name) or (not whole and min(size) >= 200):
                if thumb_look and same_look(look(rel), thumb_look):
                    dropped.append(rel)                  # the clip's copy of the video's picture
                else:
                    kept_pics.append(rel)
            else:
                dropped.append(rel)
        if not rest:
            continue
        if NOWHERE.search(rest) and not NOWHERE.sub("", rest).strip():
            continue
        if re.fullmatch(r"\[(https?://[^\]]+)\]\((https?://[^)]+)\)", rest) and SOURCE.match(rest[1:rest.index("]")]):
            continue                                     # the bookmark's link to the video
        r = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", rest).strip(" #*")
        if r.lower().startswith("from ") and author and norm(r[5:]).startswith(norm(author)):
            continue                                     # "from <author> …"
        if desc and len(norm(r)) > 60 and SequenceMatcher(None, norm(r)[:300], norm(desc)[:300]).ratio() > 0.5:
            continue                                     # the description, as it read when the clip was made
        if (PAGE.match(r) or not norm(r) or norm(r) in known or (len(norm(r)) > 30 and norm(r)[:30] in known)
                or norm(r) == norm(note.heading)):
            continue
        owner.append(lines[i])
    if whole and owner:
        return None, "a whole Vimeo page: its text isn't told apart from the owner's"
    for l in owner:
        notes_.append(f"kept text: {l.strip()[:100]}")
    for rel in kept_pics:
        notes_.append(f"picture kept as the owner's: {rel.rsplit('/', 1)[-1]}")
    out = [f"# {heading or title}", "", card(title, url, extra, thumb and thumb_rel, quote_lines, dead)]
    if owner:
        out += ["", "\n".join(owner)]
    for rel in kept_pics:
        out += ["", f"![]({picture_ref(rel)})"]
    text = "\n".join(out) + "\n\n___\n" + note.footer_with_tag("#vimeo", "#deadLink" if dead else None)
    if not note.text.endswith("\n"):
        text = text.rstrip("\n")
    return Result(note.name, "vimeo", "Vimeo" if ok else "dead link", text, kept_pics, dropped, owner, notes_, added), None
