"""deadlinks: links to services that have shut down, and the share buttons of old blogs and feeds.

- A link to a page of a service that is gone (ffffound, Zootool, Delicious, wonderfl, jsdo.it, sketchPatch,
  FriendFeed, Google+, Google Video, Picasa Web Albums, Freebase, Yahoo! Pipes and Groups, GeoCities,
  Posterous, Vine, blip.tv, Twitpic, TinyPic, ImageShack, soup.io, Ustream, MobileMe)
  points at the Wayback Machine's copy of that page taken closest to the note's created date; its text stays
  (a link whose text was the address keeps it, so the note still says where it pointed). A page the Wayback
  Machine has no copy of keeps its link. A link to such a service's front page stays as it is.
- A link through a feed's redirector (feedproxy.google.com/~r/…, feeds.<site>/~r/…) points at the article it
  led to, as the Wayback Machine's copy of the redirect says.
- Share buttons go: links that post the page to Digg, del.icio.us/Delicious, StumbleUpon, Reddit,
  Technorati, Facebook, Twitter, Google+ or LinkedIn, with the "|" between them; a line left with nothing
  else goes with them. So does the line Delicious's feeds ended each item with ("Bookmark this on
  Delicious - Saved by <someone> to <their tags>").

What each address leads to is asked of the Wayback Machine (`python3 -m clips fetch wayback`): only the dead
address and the note's date are sent. code.google.com still answers (it redirects to its own archive), and
MySpace still exists: both stay. Nothing with one of your user names in it (listed in WORK/private-words.txt) is sent, nor Google Reader's
addresses (they hold your Reader account's number); those links stay as they are.
"""
import json
import re
from urllib.parse import urlsplit

from .common import FOOTER_SEP, PICTURE, WORK, Result, picture_path

DEAD_HOSTS = re.compile(r"^(?:[\w-]+\.)*(?:ffffound\.com|wonderfl\.net|jsdo\.it|friendfeed\.com|posterous\.com|vine\.co"
                        r"|blip\.tv|twitpic\.com|geocities\.com|geocities\.jp|zootool\.com|delicious\.com|del\.icio\.us"
                        r"|sketchpatch\.net|freebase\.com|tinypic\.com|imageshack\.us|soup\.io|ustream\.tv)$"
                        r"|^(?:plus|video|picasaweb)\.google\.com$|^(?:pipes|groups)\.yahoo\.com$"
                        r"|^(?:web|gallery|homepage|public)\.me\.com$|^homepage\.mac\.com$")
SHARE = re.compile(r"^https?://(?:www\.)?(?:digg\.com/(?:submit|tools/diggthis)|del\.icio\.us/post|delicious\.com/(?:save|post)"
                   r"|(?:www\.)?stumbleupon\.com/submit|reddit\.com/submit|technorati\.com/faves|facebook\.com/shar(?:er|e)"
                   r"|twitter\.com/(?:home/?\?status|share|intent/tweet)|plus\.google\.com/share|linkedin\.com/shareArticle)")
ADDR = r"(?:[^()\s]|\([^()\s]*\))+"
TOKEN = re.compile(
    r"(?P<imglink>\[(?P<pic>!\[[^\]]*\]\(" + ADDR + r"\))\]\((?P<it>" + ADDR + r")\))"
    r"|(?P<picture>!\[[^\]]*\]\(" + ADDR + r"\))"
    r"|(?P<link>\[(?P<label>(?:\\.|[^\]\\])*)\]\((?P<lt>" + ADDR + r")\))"
    r"|<(?P<angle>https?://[^>\s]+)>"
    r"|(?P<bare>https?://[^\s)\]>\"”]*[^\s)\]>\"”.,;:!?'])")
SHARE_WORDS = re.compile(r"^(?:share|bookmark|save|post|add|tweet|spread|send)\b[\w\s/&.]{0,40}:?$", re.I)   # a share line's own words
FETCHED_FILE = WORK / "fetch" / "wayback.json"
_fetched = None


def fetched(url):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(url)


def plain(url):
    return url.replace("&amp;", "&")


def host_path(url):
    try:
        u = urlsplit(plain(url))
        return (u.hostname or "").lower(), u.path
    except ValueError:
        return "", ""


def redirector(url):
    h, p = host_path(url)
    return (h == "feedproxy.google.com" or h.startswith("feeds.")) and re.match(r"^/(?:~|%7[Ee])r/", p) is not None


def _private():
    """Words an address must not hold to be sent: the user names in WORK/private-words.txt (one a line, kept
    out of this public code), and Google Reader's addresses."""
    p = WORK / "private-words.txt"
    words = [w.strip() for w in p.read_text().splitlines() if w.strip()] if p.exists() else []
    return re.compile("|".join([re.escape(w) for w in words] + [r"google\.com/reader"]), re.I)


PRIVATE = _private()
DELICIOUS_LINE = re.compile(r"^\[Bookmark this on Delicious\]\(https?://(?:www\.)?delicious\.com/")


def dead(url):
    """True for a link this family points elsewhere: a dead service's page (not its front page), or a feed redirect."""
    if PRIVATE.search(url):
        return False
    if redirector(url):
        return True
    h, p = host_path(url)
    return bool(DEAD_HOSTS.match(h)) and p.strip("/") != "" and not SHARE.match(plain(url))


def created(note):
    m = re.search(r"created: (\d{4})-(\d\d)-(\d\d)", note.footer)
    return "".join(m.groups()) if m else ""


def lines_outside_code(note):
    in_code = False
    for i, line in enumerate(note.body.split("\n")):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if i and not in_code:
            yield i, line


def wanted(note):
    """The dead addresses in a note's body: what the fetch asks the Wayback Machine about."""
    out = []
    for _, line in lines_outside_code(note):
        if DELICIOUS_LINE.match(line.strip()):
            continue                                 # the line goes
        for m in TOKEN.finditer(line):
            u = m.group("it") or m.group("lt") or m.group("angle") or m.group("bare")
            if u and dead(u):
                out.append(plain(u))
    return out


def is_family(note):
    b = note.body
    return any(s in b for s in ("ffffound", "wonderfl", "jsdo.it", "friendfeed", "plus.google", "video.google", "picasaweb",
                                "yahoo.com", "geocities", "posterous", "vine.co", "blip.tv", "twitpic", "me.com", "mac.com",
                                "/~r/", "%7Er/", "%7er/", "digg.com", "del.icio.us", "delicious.com", "stumbleupon", "reddit.com/submit",
                                "technorati", "sharer", "twitter.com/home?status", "twitter.com/share", "intent/tweet",
                                "shareArticle", "zootool", "sketchpatch", "freebase", "tinypic", "imageshack", "soup.io", "ustream"))


def target(url):
    """(new address, how) for a dead link, or (None, why it stays)."""
    rec = fetched(plain(url))
    if rec is None:
        return None, "not asked of the Wayback Machine yet"
    if redirector(url):
        if rec.get("article"):
            from .tidy import fix_url
            return fix_url(rec["article"]), "the article the feed's redirect led to"
        if rec.get("snapshot"):
            return rec["snapshot"], "the Wayback Machine's copy of the redirect"
        return None, "the Wayback Machine has no copy of the redirect"
    if rec.get("snapshot"):
        year = re.search(r"/web/(\d{4})", rec["snapshot"])
        return rec["snapshot"], "the Wayback Machine's copy" + (f" of {year.group(1)}" if year else "")
    return None, "the Wayback Machine has no copy"


def extract(note):
    lines = note.body.split("\n")
    changes, kept, dropped_pics, shares = [], [], [], 0
    for i, line in lines_outside_code(note):
        removed = False
        if DELICIOUS_LINE.match(line.strip()):
            lines[i], shares = "\x01", shares + 1
            continue

        def sub(m):
            nonlocal removed, shares
            if m.group("picture"):
                return m.group(0)
            u = m.group("it") or m.group("lt") or m.group("angle") or m.group("bare")
            if (m.group("it") or m.group("lt")) and SHARE.match(plain(u)):
                removed, shares = True, shares + 1
                if m.group("pic"):
                    p = picture_path(PICTURE.match(m.group("pic")).group(1))
                    if p:
                        dropped_pics.append(p)
                return "\x00"
            if not dead(u):
                return m.group(0)
            new, how = target(u)
            if not new:
                kept.append(f"{plain(u)[:90]}: {how}")
                return m.group(0)
            changes.append(f"{plain(u)[:80]} → {how}")
            if m.group("imglink"):
                return f"[{m.group('pic')}]({new})"
            if m.group("link"):
                return f"[{m.group('label')}]({new})"
            return f"[{plain(u)}]({new})"

        new = TOKEN.sub(sub, line)
        if removed:
            segs = [re.sub(r"^[\s|·•,;–—-]+|[\s|·•,;–—-]+$", "", g) for g in new.split("\x00")]
            segs = [g for g in segs if g]
            new = ""
            for g in segs:
                new += (g if not new else (" " if new.endswith(":") else " | ") + g)
            if not new or SHARE_WORDS.match(re.sub(r"[|·•,\s]+", " ", new).strip()):
                new = "\x01"
            else:
                new = re.match(r"^\s*", line).group(0) + new
        lines[i] = new
    if not changes and not shares:
        return None, "nothing to point elsewhere" if not kept else "the Wayback Machine has no copy of its links"
    out = []
    for l in lines:
        if l == "\x01":
            if out and not out[-1].strip():
                out.pop() if len(out) > 1 else None
            continue
        out.append(l)
    body = "\n".join(out)
    notes_ = changes[:6] + ([f"… {len(changes) - 6} more links"] if len(changes) > 6 else [])
    notes_ += [f"{shares} share buttons dropped"] if shares else []
    notes_ += [f"left as it is: {k}" for k in kept[:4]]
    text = body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body
    return Result(note.name, "deadlinks", f"{len(changes)} links" + (", share buttons" if shares else ""), text,
                  dropped_pictures=dropped_pics, notes=notes_), None
