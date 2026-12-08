"""sitename: headings that end with the name of the site the page was on, as browsers title a page:
"How a Lathe Works - YouTube", "old-radio on Flickr - Photo Sharing!", "Graph theory - Wikipedia,
the free encyclopedia", "Posters | Pinterest", "… | Open Culture", "… - Web APIs | MDN", "… | Technology | The
Guardian", "… : Free Download, Borrow, and Streaming : Internet Archive". The site's name goes from the heading,
and from the label of the note's link card when that repeated the heading; the card still names the site
(its "· youtube.com"). A count of unread notifications before the title ("(270) …") and YouTube's play
sign ("▶ …") go too.

The name of any other site goes too when the heading's last part, after " | ", " - ", " – ", " — ", " :: " or
" » ", is the site's own name read from its address (round 24): "… | Tiny Robots" on
tiny-robots.example, "… - Example Patents" on patents.example.com, "… | Example Architects" on example.com
(the name and up to two words a site's name ends with: Blog, Magazine, Documentation, Architects…), "… - Quill"
on quillmagazine.example (a name the address starts with). What is left must still say something: two words or more.
A heading ending " · example.com" is left alone: it is how headings made from
an address are written. "GitHub - " before a repository's name ("GitHub - someone/some-tool: …") goes, and in a
clip or a note with pictures, two spaces or more in the heading, where a page title's separator was lost when it was
saved ("Kite  Some Studio"), become " – " ("Kite – Some Studio"), and one space next to punctuation or after
"by", "and", "of"… ("Update:  someone" → "Update: someone").

Tweet cards keep their form ("<author> on Twitter: “…”"): it is how the tweet cards in this vault are
named. A heading that would be left with nothing but punctuation, or a Reddit share with no post title
("From the woodworking community on Reddit"), stays as it is.

Every note changed is marked for a new name.
"""
import re
import unicodedata
from urllib.parse import urlsplit

from . import sitemenus
from .common import FOOTER_SEP, Result

SITES = (r"YouTube|Wikipedia, the free encyclopedia|Wikipedia|Wikimedia Commons|Flickr - Photo Sharing!?|Flickr"
         r"|Pinterest|Vimeo|GitHub|Stack Overflow|Medium|Hacker News|IMDb|Kickstarter|Reddit|Behance|Dribbble"
         r"|Instagram|Open Culture|The Verge|Google Project Hosting|DesignTAXI\.com|Internet Archive|Google Groups"
         r"|Google Books|VICE|Quora|WIRED|Lobsters|The New York Times|itch\.io|Hackaday|LinkedIn|MIT Technology Review"
         r"|Smashing Magazine|(?:[\w& ]{1,30}\s*\|\s*)?(?:Web Updates - )?Google Developers|Flickr - Fotosharing!?"
         r"|(?:(?:Web APIs|JavaScript|CSS: Cascading Style Sheets|HTML: HyperText Markup Language|HTTP) \| )?MDN(?: Web Docs)?"
         r"|(?:[\w&,' ]{2,30} \| )?The Guardian")
BLOGS = (r"L'OUJEVIPO|How wonderfl!!|Benedict Evans|Don Hopkins|eBay|The New Yorker|Ars Technica|Raspberry Pi"
         r"|Let's Make Robots!|Learning Three\.js|Adafruit Learning System|OpenProcessing|Ponoko – Blog")
SUFFIX = re.compile(r"\s*(?:\s[-|–—·:]|\s?\||\son|\s(?=\sFlickr))\s+(?P<site>" + SITES + r")\s*$"
                    r"|\s*(?:\s[-|–—·«]|\s?\|)\s+(?P<blog>" + BLOGS + r")\s*$")       # sites with words that "on" can end
LONG_TAIL = re.compile(r"\s*(?::\s*Free Download(?:, Borrow,)? (?:and|&) Streaming\s*:\s*Internet Archive"
                       r"|:\s*free download\. Ebooks library\. On-line books store on(?: Z-Library|…|\.\.\.)?)\s*$", re.I)
PREFIX = re.compile(r"^(?:GitHub - (?=[\w.-]+/[\w.-]+)|\(\d{1,5}\+?\)\s+|▶\s*|(?:All sizes|Alle verf\w*baren Gr\w*en)(?:\s{2,}|\s*\|\s*))+")
CARD = re.compile(r"^\*\*\[((?:[^\]\\]|\\.)*)\]\((\S+)\)\*\*(.*)$")


TAIL = re.compile("\\s+(?:\\||-|\u2013|\u2014|::|\u00bb)\\s+|\\s*\\|\\s*")
NOT_A_NAME = {"www", "m", "en", "blog", "blogs", "docs", "doc", "news", "shop", "store", "app", "apps", "api", "web",
              "mobile", "amp", "developer", "developers", "support", "help", "com", "org", "net", "edu", "gov", "co",
              "uk", "io", "ac", "info", "us", "ca", "au", "de", "fr", "it", "es", "nl", "jp", "me", "tv", "html"}
ENDS = {"com", "org", "net", "io", "co", "uk", "blog", "blogs", "magazine", "mag", "documentation", "docs", "architects",
        "news", "online", "official", "site", "website", "store", "shop", "studio", "studios", "design", "media",
        "wiki", "forum", "forums", "community", "labs", "lab", "inc", "ltd", "llc", "press", "journal", "review",
        "network", "tv", "radio", "games", "daily", "weekly", "times", "digital", "group", "foundation", "project",
        "help", "center", "centre", "support", "developer", "developers", "library", "archive", "publishing",
        "books", "gallery", "productions", "music", "records", "podcast", "today", "insider", "hq", "hub",
        "homepage", "home", "page", "app", "apps", "software", "store", "official"}


def words_of(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return [w.lower() for w in re.findall(r"[A-Za-z0-9]+", s)]


def is_site_name(part, host):
    """True when the words are the site's own name read from its address, with up to two words a name ends with."""
    names = [re.sub(r"[^a-z0-9]", "", x) for x in host.lower().split(".")]
    names = [x for x in names if len(x) >= 3 and x not in NOT_A_NAME]
    ws = words_of(part)
    if ws[:1] == ["the"]:
        ws = ws[1:]
    if not ws or len(ws) > 5 or not names:
        return False
    i, hit, ends = 0, False, 0
    while i < len(ws):
        for j in range(len(ws), i, -1):
            k = "".join(ws[i:j])
            if any(n == k or (len(k) >= 4 and n.startswith(k)) for n in names):
                hit, i = True, j
                break
        else:
            if hit and ws[i] in ENDS and ends < 2:
                i, ends = i + 1, ends + 1
                continue
            return False
    return hit


def site_tail(heading, host):
    """The heading without its last part when that part is the site's name, else None."""
    if not host or re.search(r"\s\u00b7\s+\S+\.[a-z]{2,}$", heading):
        return None                                      # "… · example.com": a heading made from an address
    seps = list(TAIL.finditer(heading))
    if not seps:
        return None
    m = seps[-1]
    rest, part = heading[:m.start()].rstrip(" |-\u2013\u2014:\u00bb"), heading[m.end():]
    if not is_site_name(part, host):
        return None
    if len(words_of(rest)) < 2:                          # "Components", "Examples": too little left
        return None
    return rest.strip()


SMALL_END = re.compile(r"(?i)(?:^|\s)(?:by|and|of|with|in|the|a|an|for|to|on|at|from|via|feat\.?|vs\.?|&)$")


def mend_spaces(h):
    """Two spaces or more: a lost separator between words becomes " \u2013 "; by punctuation or a small word, one space."""
    h = h.strip()

    def repl(m):
        before, after = h[:m.start()], h[m.end():]
        if re.search(r"[^\w\s)\]\"\u201d'.!?]$", before) or re.match(r"[^\w\s\"\u201c']", after) or SMALL_END.search(before):
            return " "
        return " \u2013 "
    return re.sub(r"(?<=\S)\s{2,}(?=\S)", repl, h)


def new_heading(heading, host=None, spaces=False):
    h = LONG_TAIL.sub("", PREFIX.sub("", heading))
    h = mend_spaces(h) if spaces else h
    listed = h
    for _ in range(2):                                   # "… on Flickr - Photo Sharing!" or "… | Art | Pinterest"
        m = SUFFIX.search(h)
        if m and m.group("blog") == "Adafruit Learning System":
            h = re.sub(r"^Overview \| ", "", h)         # a guide's first page: "Overview | <the guide> | Adafruit …"
        h = SUFFIX.sub("", h)
    if h == listed:
        h = site_tail(h, host) or h                      # no listed site's name: the site's own, read from its address
    if h == heading:                                     # no site's name, count or ▶: punctuation alone stays
        return None
    h = h.strip().rstrip(" |-–—·:").strip()
    if re.fullmatch(r"From the .{1,40} community", h):    # a Reddit share with no post title: nothing left to say
        return None
    from .firstline import says_nothing
    if says_nothing(h):                                  # "All sizes | Home | Flickr": nothing left to say
        return None
    return h if h != heading and re.search(r"[^\W_]", h) else None


def host_of(note):
    src = sitemenus.source(note)
    return (urlsplit(src).hostname or "").lower() if src else ""


def spaces_ok(note):
    """Two spaces are made one only in a clip or a note with pictures, never in the owner's own note."""
    return bool(sitemenus.source(note)) or "![" in note.body


def is_family(note):
    return bool(note.heading) and new_heading(note.heading, host_of(note), spaces_ok(note)) is not None


def extract(note):
    host, spaces = host_of(note), spaces_ok(note)
    title = new_heading(note.heading, host, spaces)
    if not title:
        return None, "nothing to drop"
    lines = note.body.split("\n")
    lines[0] = f"# {title}"
    label_changed = False
    for i, l in enumerate(lines[1:6], 1):
        m = CARD.match(l.strip())
        if m:
            old = m.group(1).replace("\\[", "[").replace("\\]", "]")
            if old.strip() == note.heading.strip() or new_heading(old, host, spaces) == title:
                label = title.replace("[", "\\[").replace("]", "\\]")
                lines[i] = f"**[{label}]({m.group(2)})**{m.group(3)}"
                label_changed = True
            break
    body = "\n".join(lines)
    m = SUFFIX.search(LONG_TAIL.sub("", PREFIX.sub("", note.heading)))
    if not m and LONG_TAIL.search(note.heading):
        m = re.search(r"(?P<site>Internet Archive|Z-Library)", note.heading) or re.search(r"(?P<site>On-line books store)", note.heading)
    what = re.sub(r"Flickr.*", "Flickr", re.sub(r"Wikipedia.*", "Wikipedia", m.group("site") or m.group("blog"))) if m else "count or ▶ before the title"
    if not m:
        h = LONG_TAIL.sub("", PREFIX.sub("", note.heading))
        h = mend_spaces(h) if spaces else h
        what = ("the site's name, from its address" if site_tail(h, host) else
                "GitHub - before the name" if note.heading.startswith("GitHub - ") else
                "two spaces mended" if not PREFIX.match(note.heading) and not LONG_TAIL.search(note.heading) else what)
    return Result(note.name, "sitename", what,
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[f"heading: {note.heading[:90]} → {title[:90]}" + ("; the card's label too" if label_changed else "")],
                  rename=True), None


def review_page(items, intro):
    from .review import headings_page
    return headings_page("Clean clips: sitename", intro, items)
