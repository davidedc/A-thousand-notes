"""searchtitle: a clipped page of search results is headed by what was searched, the way a browser titles the
tab ("some words filetype:pdf – Google Search", "🔎 some words - Google Search", "some words - Bing",
"some words - Cerca con Google", and "some words | eBay" when the note holds an eBay search's address). The
heading becomes "Google search: some words filetype:pdf" ("Bing search: …", "eBay search: …"), or "Google image
search: …" when the page's address is an image search (tbm=isch, udm=2, Bing's /images/). A "DONE" in front
stays in front. A heading that is only "Google Search" takes the words from the address's q=.

A link card whose label repeated the heading takes the new one. Every note changed is marked for a new name.
"""
import re
from urllib.parse import parse_qs, urlsplit

from .common import Result

SEARCH = re.compile(r"^(?:🔎\s*)?(?P<done>DONE\s+)?(?P<q>.*?\S)\s+[-–—]\s+(?P<engine>google search|cerca con google|"
                    r"google suche|recherche google|bing)\s*$", re.I)
EBAY = re.compile(r"^(?P<done>DONE\s+)?(?P<q>.*?\S)\s+\|\s+eBay\s*$")
CARD = re.compile(r"^(\s*(?:\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)\s*)?\*\*\[)((?:[^\]\\]|\\.)*)(\]\(.*)$")


def image_search(url):
    try:
        u = urlsplit(url or "")
    except ValueError:
        return False
    q = parse_qs(u.query)
    return ("tbm" in q and q["tbm"][0] == "isch") or q.get("udm", [""])[0] == "2" or u.path.startswith(("/images/", "/imgres"))


def new_heading(note):
    from .sitemenus import source
    h = note.heading.strip()
    src = source(note) or ""
    m = SEARCH.match(h)
    if m:
        engine = "Bing" if m.group("engine").lower() == "bing" else "Google"
        words, done = re.sub(r"\s+", " ", m.group("q")).strip(), m.group("done") or ""
    elif EBAY.match(h) and re.search(r"ebay\.[a-z.]+/sch/", src or note.body):
        m = EBAY.match(h)
        words = re.sub(r"\s+", " ", m.group("q")).strip()
        return f"{m.group('done') or ''}eBay search: {words}"
    elif h == "Google Search" and re.search(r"google\.[a-z.]+/search\?", src):
        engine, done = "Google", ""
        words = re.sub(r"\s+", " ", parse_qs(urlsplit(src).query).get("q", [""])[0]).strip()
    else:
        return None
    if not words or (m and engine == "Bing" and "bing." not in src):
        return None
    return f"{done}{engine} {'image search' if image_search(src) else 'search'}: {words}"


def is_family(note):
    return bool(note.heading) and new_heading(note) is not None


def extract(note):
    title = new_heading(note)
    if not title:
        return None, "not a search heading"
    lines = note.body.split("\n")
    lines[0] = f"# {title}"
    relabeled = False
    for i, l in enumerate(lines[1:8], 1):
        m = CARD.match(l)
        if m and m.group(2).replace("\\[", "[").replace("\\]", "]").strip() == note.heading.strip():
            lines[i] = m.group(1) + title.replace("[", "\\[").replace("]", "\\]") + m.group(3)
            relabeled = True
            break
    return Result(note.name, "searchtitle", title.split(":")[0], "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"heading: {note.heading[:90]} → {title[:110]}" + ("; the card's label too" if relabeled else "")],
                  rename=True), None


def review_page(items, intro):
    from .review import headings_page
    return headings_page("Clean clips: search headings", intro, items)
