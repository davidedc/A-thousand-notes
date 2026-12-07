"""bookmarkcard: an old bookmark (Google Notebook's, kept by Evernote) holds the page's address as a link whose
words are the address itself, then your words about the page in a quote:

    # A tiny web server
    [http://www.example.com/tiny/](http://www.example.com/tiny/)
    > A tiny web server, in one file.

The link becomes the vault's card, labelled with the page's title; your words stay quoted under it:

    # A tiny web server
    **[Tiny: a web server in one file](http://www.example.com/tiny/)** · example.com
    > A tiny web server, in one file.

The title is the one the Wayback Machine's copy closest to the note's date shows (`fetch waybacktitles`: the
page as you saved it), else the page's own today (`fetch pagetitles`, as addresscard reads it); a search (Google,
YouTube, del.icio.us) is labelled with its words, from the address, without asking. A bookmark with no title
found keeps its link as it is (the autolinks rule then shows its address once).

A heading made by gluing the address to your words ("http://www.example.com/tiny/A tiny web…", or "Index
htmlA tiny · example.com" from an earlier rule) becomes your words: their first sentence, or the words cut at
one near 100 characters; the note is marked for a new name.
"""
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from .common import WORK, Result, card, domain
from .furniture import keep_as_is

LINK_LINE = re.compile(r"^\[(https?://\S+?)\]\(\1\)$")
_wb = None


def the_bookmark(note):
    """(address, index of its line, your quoted lines) or None."""
    lines = note.body.split("\n")
    idx = [i for i, l in enumerate(lines) if i and l.strip()]
    if len(idx) < 2:
        return None
    m = LINK_LINE.match(lines[idx[0]].strip())
    if not m or not all(lines[i].lstrip().startswith(">") for i in idx[1:]):
        return None
    return m.group(1), idx[0], [lines[i] for i in idx[1:]]


def wanted(note):
    """The address `fetch pagetitles` and `fetch waybacktitles` may ask about, or None."""
    from .addresscard import askable
    b = None if note.name in keep_as_is() else the_bookmark(note)
    return b[0] if b and not search_label(b[0]) and askable(b[0]) else None


def search_label(url):
    from .addresscard import search_label as general
    s = general(url)
    if s:
        return s
    u = urlsplit(url)
    host = (u.hostname or "").lower()
    q = parse_qs(u.query)
    if re.search(r"(?:^|\.)youtube\.com$", host) and u.path == "/results" and q.get("search_query"):
        return "YouTube search: " + q["search_query"][0].strip()
    if re.search(r"(?:^|\.)del\.icio\.us$", host) and u.path.startswith("/search") and (q.get("p") or q.get("q")):
        return "del.icio.us search: " + (q.get("p") or q.get("q"))[0].strip()
    m = re.match(r"^/(?:tag|popular)/([^/?#]+)", u.path)
    if re.search(r"(?:^|\.)del\.icio\.us$", host) and m:
        return "del.icio.us tag: " + unquote(m.group(1)).replace("+", " ")
    return None


def wayback_titles():
    global _wb
    if _wb is None:
        p = WORK / "fetch" / "waybacktitles.json"
        _wb = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _wb


def good(title, url):
    """The title cleaned of the site's name where it only repeats the address, or None for one that names
    nothing ("Not found", "Index of /", a parked domain's)."""
    from .addresscard import JUNK_TITLE, SPAM, squash
    t = re.sub(r"\s+", " ", title or "").strip()
    if re.search(r"[ÃÂ][\x80-\xbf]", t):              # UTF-8 read as Latin-1: "CafÃ©" for "Café"
        try:
            t = t.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    if re.fullmatch(r"(?i)(?:f\.?a\.?q\.?s?|projects?|home(?: ?page)?|welcome|index|blog|news|about(?: us)?|"
                    r"untitled document|main page|default)", t):
        return None                                     # a page's role, not what it is
    m = re.fullmatch(r"(.+?)\s*[|:·–—-]\s*\1", t)
    if m:
        t = m.group(1)
    if (not t or len(t) < 3 or JUNK_TITLE.search(t) or SPAM.search(t) or re.match(r"(?i)index of /|wayback machine|"
                                                                                       r"internet archive", t)):
        return None
    if squash(t) in squash(urlsplit(url).hostname or ""):
        return None                                     # the site's name only: no more than the address says
    return t[:200]


def title_for(url):
    """(title, where it comes from) or (None, why not)."""
    from .addresscard import title_for as today
    s = search_label(url)
    if s:
        return s, "from the address"
    rec = wayback_titles().get(url) or {}
    t = good(rec.get("title"), url)
    if t:
        return t, f"the Wayback Machine's copy of {rec.get('when', '?')}"
    t = today(url)
    if t:
        return t, "the page today"
    return None, "no title found"


def glued(heading, url):
    """Whether the heading was made by gluing the address (or what an earlier rule made of it) to your words."""
    h = heading.strip()
    return bool(re.match(r"(?:https?://|www\.)", h) or h.endswith(f" · {domain(url)}"))


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = the_bookmark(note)
    return bool(b) and (title_for(b[0])[0] is not None or glued(note.heading, b[0]))


def extract(note):
    from .twitter import flat
    url, i, quoted = the_bookmark(note)
    lines = note.body.split("\n")
    marks, rename = [], False
    title, where = title_for(url)
    if title:
        lines[i] = card(title, url)
        marks.append(f"{url[:90]} → {title[:110]} ({where})")
    if glued(note.heading, url):
        words = flat(" ".join(re.sub(r"^\s*>\s?", "", q) for q in quoted), 400)
        first = re.match(r"(.+?[.!?])(?=\s+[A-Z\"“])", words)
        words = first.group(1) if first and len(first.group(1).split()) >= 3 and len(first.group(1)) <= 120 else flat(words, 100)
        if re.search(r"\w{3}", words):
            marks.append(f"heading: {note.heading[:90]} → {words}")
            lines[0] = f"# {words}"
            rename = True
    if not marks:
        return None, "nothing to change"
    layout = ("a card" if title else "") + ("; " if title and rename else "") + ("new heading" if rename else "")
    return Result(note.name, "bookmarkcard", layout, "\n".join(lines) + note.text[len(note.body):],
                  notes=marks, rename=rename), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: old bookmarks made cards", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
