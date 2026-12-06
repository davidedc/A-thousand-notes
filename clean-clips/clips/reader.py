"""reader: the 3,476 Google Reader starred items, exported to Evernote in 2013. Each starts with the item's
link ("URL: [link](link)"), often a second one ("URL 2: …": the article itself, when the first goes through
the feed's redirector, feedproxy.google.com or feeds.<site>/~r/…, both gone), then a rule ("- - - -"):

    # 817 Alan Turing memorial Monopoly set
    URL: [http://feeds.boingboing.net/~r/…](http://feeds.boingboing.net/~r/…)
    URL 2: [http://boingboing.net/2012/09/08/…](http://boingboing.net/2012/09/08/…)
    - - - -

become a card line under the heading, which loses the export's item number ("817 "):

    # Alan Turing memorial Monopoly set

    **[Alan Turing memorial Monopoly set](http://boingboing.net/2012/09/08/…)** · boingboing.net

The card links the article (URL 2) when there is one. Items starred from ffffound and Zootool (both shut
down) link a page of that service; the page the picture or link came from is in the item, on a line of
its own ("via [http://www.designboom.com/…](…)", "[pixelephant](http://zootool.com/user/pixelephant/) found
this page ( [via](http://…) )"): the card links that page, and the line goes. A "via" that is a picture's
own address leaves the card on the ffffound page (the deadlinks family points it at the Wayback Machine). The item's text, pictures and "via" line stay; lines
holding only spaces (Evernote's) become blank, and runs of blank lines one.

Some items came over without the #starredItemsFromGoogleReader tag; they are recognised by the same layout
(URL lines holding only the link, then the rule).
"""
import re

from .common import FOOTER_SEP, LINK, Result, card

URL_LINE = re.compile(r"^URL( 2)?:\s*(.*)$")
NUMBER = re.compile(r"^\d{1,5}\s+(?=\S)")
VIA_ZOO = re.compile(r"^\[[^\]]*\]\(https?://zootool\.com/user/[^)]*\) found this \w+ \( \[via\]\((\S+?)\) \)\s*$")
VIA_FFFF = re.compile(r"^via\s+(?:\[[^\]]*\]\((\S+?)\)|<?(https?://\S+?)>?)\s*$")
VIA_HOST = re.compile(r"^https?://(?:www\.)?(?:ffffound\.com|zootool\.com)/")
IMAGE = re.compile(r"\.(?:jpe?g|png|gif|webp|bmp)(?:\?|$)", re.I)


def is_family(note):
    lines = [l.strip() for l in note.body_lines() if l.strip()]
    if not lines or not lines[0].startswith("URL:"):
        return False
    if "#starredItemsFromGoogleReader" in note.tags():
        return True
    # The same layout without the tag: URL lines holding only the link, then the rule
    m = URL_LINE.match(lines[0])
    only_link = bool(re.fullmatch(r"\[[^\]]*\]\(\S+\)|<?https?://\S+>?", m.group(2).strip()))
    return only_link and "- - - -" in lines[1:3]


def target(rest):
    m = LINK.search(rest)
    if m:
        return m.group(2)
    m = re.match(r"<?(https?://\S+?)>?$", rest.strip())
    return m and m.group(1)


def extract(note):
    lines = note.body.split("\n")
    urls, i = {}, 1
    while i < len(lines):
        s = lines[i].strip()
        m = URL_LINE.match(s)
        if not s:
            i += 1
        elif m and target(m.group(2)):
            urls["2" if m.group(1) else "1"] = target(m.group(2))
            i += 1
        elif s == "- - - -":
            i += 1
            break
        else:
            break
    if "1" not in urls:
        return None, "no URL line"
    title = NUMBER.sub("", note.heading).strip() or note.heading
    url = urls.get("2") or urls["1"]
    rest = [("" if not l.strip() else l.rstrip()) for l in lines[i:]]
    notes_ = []
    if "2" not in urls and VIA_HOST.match(url):
        vias = [(k, m) for k, l in enumerate(rest) for m in [VIA_ZOO.match(l.strip()) or VIA_FFFF.match(l.strip())] if m]
        if len(vias) == 1:
            k, m = vias[0]
            via = next(g for g in m.groups() if g)
            if not IMAGE.search(via) and not VIA_HOST.match(via):
                notes_.append(f"the card links the page it came from, not {url[:60]}")
                url = via
                rest[k] = ""
    out = []
    for l in rest:
        if l or (out and out[-1]):
            out.append(l)
    while out and not out[-1]:
        out.pop()
    body = f"# {title}\n\n{card(title, url)}" + ("\n\n" + "\n".join(out) if out else "")
    if "2" in urls:
        notes_.append(f"the card links the article, not the feed's redirector {urls['1'][:70]}")
    layout = "article link" if "2" in urls else "page it came from" if url != urls["1"] else "item link"
    return Result(note.name, "reader", layout, body + "\n" + FOOTER_SEP + note.footer,
                  notes=notes_, rename=title != note.heading), None
