"""consent: link cards titled after the page Google and YouTube show before their cookie choice ("Before
you continue to YouTube", "… to Google Search", "… to Google Maps"). Safari saved that page's title in
place of the link's. The card's title, and the heading when it is that title too, become the link's own:

- a YouTube video: the title the card already has (it is the video's, in all of them so far);
- a YouTube search: "<words> - YouTube", as YouTube titles the page;
- a YouTube channel or playlist: its name, asked of YouTube (`python3 -m clips fetch consent`):
  "<name> - YouTube";
- a Google search: "<words> - Google Search", as Google titles the page;
- a Google Maps link: the place, search or route its address holds: "<place> - Google Maps". A short
  link (maps.app.goo.gl, goo.gl/maps) is first looked up, and the card then links the full address it
  leads to, without its tracking fields.

A heading the owner wrote stays. Only the link's address goes out: the channel's or playlist's ID, or the
short link's code.
"""
import json
import re
from urllib.parse import parse_qs, unquote_plus, urlencode, urlsplit

from .common import WORK, Result, domain, md_url

CONSENT = re.compile(r"^Before you continue to (?:YouTube|Google\b.*)$")
CARD = re.compile(r"^\*\*\[((?:\\.|[^\]\\])*)\]\(([^)\s]+)\)\*\*(.*)$", re.M)
SHORT = re.compile(r"^https?://(?:maps\.app\.goo\.gl/|goo\.gl/maps/)\S+$")
YT_NAMED = re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/(?:(c|user)/([^/?#]+)|(@[^/?#]+)|channel/(UC[\w-]+)|playlist)")
FETCHED_FILE = WORK / "fetch" / "consent.json"
_fetched = None


def fetched(url):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(url)


def card_of(note):
    m = CARD.search(note.body)
    return m and (m.group(1).replace("\\[", "[").replace("\\]", "]"), m.group(2), m)


def is_family(note):
    c = card_of(note)
    return bool(c and (CONSENT.match(c[0]) or CONSENT.match(note.heading)))


def wants(url):
    """The lookup a link needs before it can be titled, or None."""
    if SHORT.match(url) or YT_NAMED.match(url):
        return url
    return None


def maps_title(url):
    u = urlsplit(url)
    parts = [unquote_plus(p) for p in u.path.split("/") if p]
    q = parse_qs(u.query)
    if "maps" in parts:
        rest = parts[parts.index("maps") + 1:]
        if rest[:1] == ["dir"]:
            stops = [p for p in rest[1:] if not p.startswith(("@", "data=", "am="))]
            if stops:
                return " to ".join(stops)
        if rest[:1] in (["place"], ["search"]) and len(rest) > 1 and not rest[1].startswith("@"):
            return rest[1]
    for k in ("q", "query", "daddr"):
        if q.get(k):
            return q[k][0]
    return None


def tidy_maps_url(url):
    """A looked-up short link's address, with only the fields that say where."""
    u = urlsplit(url)
    q = {k: v[0] for k, v in parse_qs(u.query).items() if k in ("q", "query", "ftid", "cid", "ll", "z", "daddr", "saddr")}
    path = u.path if u.path not in ("", "/") else "/maps"
    return f"https://{u.hostname}{path}" + (f"?{urlencode(q)}" if q else "")


def title_for(url, card_title):
    """(new title, new url, how) for a card's link, or (None, url, why not)."""
    host = domain(url)
    q = parse_qs(urlsplit(url).query)
    if host in ("youtube.com", "youtu.be"):
        if "search_query" in q:
            return f"{q['search_query'][0].strip()} - YouTube", url, "YouTube search: its words"
        if YT_NAMED.match(url):
            rec = fetched(url)
            if not rec:
                return None, url, "not asked of YouTube yet (run fetch consent)"
            if not rec.get("title"):
                return None, url, f"YouTube did not give a name ({rec.get('status')})"
            return f"{rec['title']} - YouTube", url, "YouTube channel or playlist: its name, from YouTube"
        if not CONSENT.match(card_title):
            return card_title, url, "YouTube video: the card's title"
        return None, url, "a YouTube video card without the video's title"
    if host.startswith("google.") and "/search" in urlsplit(url).path and q.get("q"):
        return f"{q['q'][0].strip()} - Google Search", url, "Google search: its words"
    if SHORT.match(url):
        rec = fetched(url)
        if not rec:
            return None, url, "not looked up yet (run fetch consent)"
        if not rec.get("url"):
            return None, url, f"the short link leads nowhere ({rec.get('status')})"
        full = tidy_maps_url(rec["url"])
        t = maps_title(rec["url"])
        return (t and f"{t} - Google Maps"), full, "Google Maps short link: looked up, the place from its address"
    if "maps" in url:
        t = maps_title(url)
        return (t and f"{t} - Google Maps"), url, "Google Maps: the place or route from its address"
    return None, url, "a page the rules don't title"


def extract(note):
    title, url, m = card_of(note)
    new_title, new_url, how = title_for(url, title)
    if not new_title:
        return None, how
    notes_ = [how]
    if CONSENT.match(title) or title != new_title:
        line = m.group(0)
        label = new_title.replace("[", "\\[").replace("]", "\\]")
        new_line = f"**[{label}]({md_url(new_url)})**{m.group(3)}"
        if new_url != url:
            new_line = new_line.replace(f" · {domain(url)}", f" · {domain(new_url)}", 1)
            notes_.append(f"the short link {url} replaced by the address it leads to")
        body = note.body.replace(line, new_line, 1)
        body = body.replace(f"]({url})", f"]({md_url(new_url)})")           # the card picture's link too
    else:
        body = note.body
    if CONSENT.match(note.heading):
        heading = re.sub(r"\s+", " ", new_title).strip()
        body = f"# {heading}" + body[len(note.body.split("\n", 1)[0]):]
        notes_.append("heading: the link's title")
    else:
        notes_.append("heading kept: the owner's")
    text = body + "\n___\n" + note.footer
    if text == note.text:
        return None, "nothing to change"
    return Result(note.name, "consent", how.split(":")[0], text, notes=notes_), None
