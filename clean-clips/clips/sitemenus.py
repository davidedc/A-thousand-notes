"""sitemenus: a clipped page's own menus: runs of four or more list items in a row, each one short link (four
words at most) to the site the note was clipped from: "Home", "About", "Music", "Film", "July 2012",
"Contact"; and a sidebar of three or more short headings, each over such links (up to eight words), four or
more links in all ("Latest", "Most read", "From the archive"). The site is the one in the note's source line (Evernote's last line) or, without one, in its first
card. Blank lines between the items don't break a run. A link into the page itself (a table of contents) is not
a menu item, and on sites whose pages link each other as their content (GitHub, Wikipedia and other wikis: a
"See also" list, a list of repositories) nothing is. A heading right before a run that has nothing else under it ("## Categories") goes with it. A
note that would keep fewer than a hundred words of prose (a saved index of a site's pages, whose links are its
text) is left as it is, and so is a note listed in keep-as-is.txt.
"""
import re
from urllib.parse import urlsplit

from .common import Result
from .furniture import keep_as_is

ITEM = re.compile(r"^\s*[*-] \[([^\[\]]{1,40})\]\((https?://[^)\s]+)\)\s*[•|·,]?\s*$")
LONG_ITEM = re.compile(r"^\s*[*-] \[([^\[\]]{1,80})\]\((https?://[^)\s]+)\)\s*$")
SOURCE = re.compile(r"^<?(https?://\S+?)>?$")
CARD = re.compile(r"^\*\*\[.*?\]\((https?://[^)\s]+)\)\*\*")
CONTENT_SITE = re.compile(r"(?:^|\.)(?:github\.com|gitlab\.com|wikipedia\.org|wikimedia\.org|wiktionary\.org|"
                          r"wikibooks\.org|wikiquote\.org|fandom\.com)$|wiki")
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}


def base(url):
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in SECOND_LEVEL and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def source(note):
    lines = [l.strip() for l in note.body.split("\n")[1:] if l.strip()]
    if lines and SOURCE.match(lines[-1]):
        return SOURCE.match(lines[-1]).group(1)
    m = next((CARD.match(l) for l in lines[:6] if CARD.match(l)), None)
    return m.group(1) if m else None


def runs(note):
    """[(first, last, [item line indexes], heading index or None)] of the note's own menus."""
    src = source(note)
    if not src or CONTENT_SITE.search(urlsplit(src).hostname or ""):
        return []
    site = base(src)
    page = urlsplit(src).path.rstrip("/")
    lines = note.body.split("\n")
    out, cur, code = [], [], False

    def item(i):
        m = ITEM.match(lines[i])
        if not m or len(m.group(1).split()) > 4:
            return False
        u = m.group(2)
        if base(u) != site:
            return False
        return not ("#" in u and urlsplit(u).path.rstrip("/") == page)          # a table of contents

    def close():
        if len(cur) >= 4:
            out.append(list(cur))
        cur.clear()

    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            close()
            continue
        if code or i == 0:
            continue
        if not l.strip():
            continue
        if item(i):
            cur.append(i)
        else:
            close()
    close()
    res = []
    for r in out:
        h = next((j for j in range(r[0] - 1, 0, -1) if lines[j].strip()), None)
        after = next((lines[j].strip() for j in range(r[-1] + 1, len(lines)) if lines[j].strip()), "")
        head = h if h is not None and re.match(r"^#{1,6} \S", lines[h].strip()) and h not in [x for q in out for x in q] \
            and (not after or after.startswith("#") or any(r2[0] > r[-1] and r2[0] == next(
                (j for j in range(r[-1] + 1, len(lines)) if lines[j].strip()), -1) for r2 in out)) else None
        res.append((r[0], r[-1], r, head))
    for block in sidebars(lines, site, page):                 # menus under headings of their own
        res = [r for r in res if not set(r[2]) <= set(block)]
        if not any(set(r[2]) & set(block) for r in res):
            res.append((block[0], block[-1], block, None))
    return sorted(res)


def sidebars(lines, site, page=None):
    """Blocks of three or more short headings, each over links to the site (up to eight words), four or more
    links in all: a site's sidebar ("Latest", "Most read", "From the archive", each with its links)."""
    out, cur, heads, items, code = [], [], 0, 0, False

    def close():
        if heads >= 3 and items >= 4:
            out.append(list(cur))

    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i == 0 or not l.strip():
            continue
        m = LONG_ITEM.match(l)
        inward = any("#" in u and urlsplit(u).path.rstrip("/") == page for u in re.findall(r"\]\((https?://[^)\s]+)\)", l))
        if inward:                                       # a table of contents of the page itself
            close()
            cur, heads, items = [], 0, 0
        elif not code and re.match(r"^#{1,6} \S", l.strip()) and len(l.split()) <= 8:
            heads += 1
            cur.append(i)
        elif not code and m and len(m.group(1).split()) <= 8 and base(m.group(2)) == site:
            items += 1
            cur.append(i)
        else:
            close()
            cur, heads, items = [], 0, 0
    close()
    return out


def is_family(note):
    if note.name in keep_as_is() or note.body.count("](http") < 4:
        return False
    rs = runs(note)
    if not rs:
        return False
    gone = {i for _, _, items, h in rs for i in items + ([h] if h is not None else [])}
    lines = note.body.split("\n")
    prose = sum(len(l.split()) for i, l in enumerate(lines[1:], 1) if i not in gone and l.strip()
                and not re.match(r"\s*(?:[*-] |\d+\. |#|!\[|\[!\[|\*\*\[|<?https?://)", l))
    return prose >= 100                                   # else the page is an index of the site: its links are its text


def extract(note):
    rs = runs(note)
    lines = note.body.split("\n")
    gone = {}
    for _, _, items, h in rs:
        for i in items:
            gone[i] = "menu"
        if h is not None:
            gone[h] = "menu heading"
    out, removed = [], False
    for i, l in enumerate(lines):
        if i in gone:
            removed = True
            continue
        if not l.strip() and removed and out and not out[-1].strip():
            continue
        if l.strip():
            removed = False
        out.append(l)
    notes_ = []
    for _, _, items, h in rs:
        labels = [(LONG_ITEM.match(lines[i]).group(1).strip() if LONG_ITEM.match(lines[i]) else lines[i].strip()) for i in items]
        n_links = sum(1 for i in items if LONG_ITEM.match(lines[i]))
        notes_.append((f"{lines[h].strip()} + " if h is not None else "") + f"{n_links} links: " + " · ".join(labels)[:400])
    return Result(note.name, "sitemenus", f"{len(rs)} menu" + ("s" if len(rs) > 1 else ""),
                  "\n".join(out) + note.text[len(note.body):], notes=notes_), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: site menus (each run of menu links dropped)", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
