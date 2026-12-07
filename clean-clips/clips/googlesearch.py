"""googlesearch: clips of a Google search page (nearly all Google Images), whose text is mostly Google's own
page parts. What goes:

- lines of Google's own links: the tabs (All, Images, Videos, News, Maps…), search tools and filters
  (Latest, HD, Labelled for Reuse, Past week…), settings, help, feedback, privacy and terms, the page numbers;
- Google's own text lines ("×", "Looks like you've reached the end", "Wait while more content is being
  loaded", "Unable to load more. Retry", "United Kingdom", "Google apps", the "Search modes" and "Page
  navigation" headings…), and empty list items ("1.");
- Google's icons (the SVG pictures of the page), and the links to the Google pages Evernote saved beside each
  thumbnail as image_N.html (file:// links to the vault's old folder); those files are set aside;
- a "Screen-reader users, click here…" link.

A result's title and the line under it with its site ("[Title](page)" then "[example.com](page)" or
"[https://example.com › docs](page)") become one line, "[Title](page) · example.com".

What stays: the pictures (the search's results), the links to the pages they come from, related searches
and anything else. A thumbnail linked to Google's image viewer (/imgres?…&imgrefurl=…) links the page the
picture is on instead, a link through Google's AMP viewer links the page itself, and a source link labelled
"❲3❳" is labelled with its site. A line that is only an address of Google's (the clip's own, which the card
now carries) goes. A card for the search itself
(its words from the heading) goes under the heading, with its address, when the note has none.
"""
import os
import re
from urllib.parse import parse_qs, quote_plus, unquote, urlsplit

from .common import FOOTER_SEP, PICTURE, Result, card, domain, picture_path
from .tidy import blank_runs

GOOGLE = re.compile(r"^(?:[a-z]+\.)?google\.[a-z.]+$|^(?:support|accounts|policies|maps|myaccount)\.google\.[a-z.]+$")
UI = {"all", "images", "news", "shopping", "videos", "video", "books", "flights", "maps", "finance", "more", "tools",
      "search tools", "settings", "help", "send feedback", "feedback", "privacy", "terms", "learn more",
      "use precise location", "latest", "hd", "product", "labelled for reuse", "labeled for reuse", "clip art",
      "line drawing", "gif", "personal", "home", "saved", "more results", "safesearch", "google settings",
      "country: the uk", "past hour", "past 24 hours", "past week", "past month", "past year", "any time", "similar",
      "switch account", "your data in search", "collections", "verbatim", "how search works", "search activity",
      "accessibility feedback", "accessibility help", "skip to main content", "next", "previous", "sign in",
      "sign out", "google apps", "advanced search", "search settings", "languages", "history", "dark theme", "×",
      "web", "visually similar", "view all", "more images", "report images", "account", "search help",
      "give feedback", "all results", "any country", "custom range...", "colour", "usage rights", "type", "size",
      "time", "related images", "google+", "show less", "link copied", ""}
PLAIN = {"×", "all", "images", "videos", "video", "news", "unable to load more. retry", "looks like you've reached the end",
         "wait while more content is being loaded", "product", "colour", "united kingdom", "google apps",
         "# footer links", "usage rights", "tap and hold to copy link", "type", "size", "time", "* any time",
         "* custom range...", "any time", "1.", "# search modes", "# page navigation", "# accessibility links",
         "all results", "* any country", "* all results", "any country", "link copied", "show less",
         "your like or dislike will be posted with your review", "rating",
         "new content loaded successfully. scroll down to read more.", "* views", "* likes", "* published", "google+",
         "- - - -"}
LINK = re.compile(r"(!?)\[((?:[^\]\\]|\\.)*)\]\(([^)\s]*)\)")
NAME = re.compile(r"Google-Search(?:-\d+)?$")
NEW_FORM = re.compile(r"^(?:DONE\s+)?Google (?:image )?search: ")     # the heading searchtitle writes


def host(url):
    try:
        return re.sub(r"^www\.", "", (urlsplit(url).hostname or "").lower())
    except ValueError:
        return ""


def is_family(note):
    if not (NAME.search(note.name) or re.search(r"[-–—] Google Search$", note.heading) or NEW_FORM.match(note.heading)):
        return False
    return sum(1 for l in note.body_lines() if l.strip()) >= 5


def ui_line(s):
    """A line made only of Google's own links (and separators)."""
    links = LINK.findall(s)
    if not links or any(bang for bang, _, _ in links):
        return False
    rest = [w.strip() for w in re.split(r"\s{2,}|[·|•]", LINK.sub("  ", s)) if w.strip()]
    if any(w.lower() not in UI and not re.fullmatch(r"[-–—\s]+", w) for w in rest):
        return False                                 # words that are not Google's: the line stays
    for _, text, url in links:
        t = text.strip().lower()
        if url and not GOOGLE.match(host(url)) and not url.startswith("#"):
            return False
        if t not in UI and not re.fullmatch(r"\d{1,2}", t) and not t.startswith("screen-reader users"):
            return False
    return True


def own_page_links(s, name):
    """The note's own files a line links only by file:// links to saved .html pages, or None."""
    links = LINK.findall(s)
    if not links or LINK.sub("", s).strip():
        return None
    files = []
    for bang, _, url in links:
        if bang or not url.startswith("file://") or not url.lower().endswith(".html"):
            return None
        p = unquote(url[len("file://"):])
        rel = "assets/" + p.split("/assets/", 1)[1] if "/assets/" in p else None
        if not rel or not rel.startswith(f"assets/{name}/"):
            return None
        files.append(rel)
    return files


def norm_q(q):
    return re.sub(r"\s+", " ", q.replace("+", " ")).strip().lower()


def search_url(note):
    """The search's words, from the heading, and its address. The kind (Images or web) and Google's host come
    from the clip's own address (Evernote's last line) when it is a search; else from the note's links to
    Google, and a note of ten pictures or more was an image search."""
    q = re.sub(r"\s*[-–—]\s*Google Search\s*$", "", NEW_FORM.sub("", note.heading))
    q = re.sub(r"^(?:🔎\s*|(?:DONE|TODO)\s+)+", "", q).strip()
    if not q:
        return None, None
    h, isch = None, None
    for l in reversed(note.body.split("\n")):
        b = re.fullmatch(r"<?(https?://\S+?)>?", l.strip())
        if b and GOOGLE.match(host(b.group(1))) and urlsplit(b.group(1)).path == "/search":
            h, isch = host(b.group(1)), "tbm=isch" in b.group(1)
            break
    if h is None:
        hosts = [host(u) for _, _, u in LINK.findall(note.body) if GOOGLE.match(host(u))]
        h = next((x for x in hosts if x.startswith("google.")), "google.com")
        isch = len([p for p in PICTURE.findall(note.body) if not p.lower().endswith(".svg")]) >= 10
    return f"https://{h}/search?q={quote_plus(q)}" + ("&tbm=isch" if isch else ""), q


def same(a, b):
    k = lambda u: re.sub(r"^https?://(?:www\.)?", "", u.replace("&amp;", "&")).rstrip("/")
    return k(a) == k(b)


def relink(m):
    bang, text, url = m.groups()
    u = url.replace("&amp;", "&")
    if GOOGLE.match(host(u)) and urlsplit(u).path == "/imgres":
        ref = parse_qs(urlsplit(u).query).get("imgrefurl")
        if ref:
            return f"{bang}[{text}]({ref[0].replace(' ', '%20').replace('(', '%28').replace(')', '%29')})"
    if GOOGLE.match(host(u)) and urlsplit(u).path.startswith("/amp/s/"):          # Google's AMP viewer: the page itself
        url = "https://" + u.split("/amp/s/", 1)[1]
        text = host(url) if re.fullmatch(r"❲\d+❳|(?:www\.)?[\w-]+(?:\.[\w-]+)+", text) else text
        return f"{bang}[{text}]({url})"
    if re.fullmatch(r"❲\d+❳", text) and host(url):
        return f"{bang}[{host(url)}]({url})"
    return m.group(0)


def extract(note):
    url, q = search_url(note)
    lines = note.body.split("\n")
    out, dropped, n_ui, n_icons, n_pages, n_relinked, n_folded = [lines[0]], [], 0, 0, 0, 0, 0
    in_code = False
    for l in lines[1:]:
        s = l.strip()
        if s.startswith("```"):
            in_code = not in_code
        if in_code or not s:
            out.append(l)
            continue
        pics = PICTURE.findall(s)
        if pics and re.fullmatch(r"(?:\[\s*)?!\[[^\]]*\]\([^)]*\)(?:\s*\]\([^)]*\))?", s) and pics[0].lower().endswith(".svg"):
            rel = picture_path(pics[0])
            if rel:
                dropped.append(rel)
            n_icons += 1
            continue
        files = own_page_links(s, note.name)
        if files:
            dropped += files
            n_pages += 1
            continue
        bare = re.fullmatch(r"<?(https?://\S+?)>?", s)
        if s.lower() in PLAIN or ui_line(s) or (bare and GOOGLE.match(host(bare.group(1)))
                                                and urlsplit(bare.group(1)).path in ("", "/", "/search")):
            n_ui += 1
            continue
        new = LINK.sub(relink, l)
        if new != l:
            n_relinked += 1
        site = LINK.fullmatch(new.strip())
        prev = next((x for x in reversed(out) if x.strip()), "")
        prev_link = LINK.findall(prev)
        if (site and not site.group(1) and prev_link and prev.rstrip().endswith(")") and not prev_link[-1][0]
                and same(prev_link[-1][2], site.group(3))
                and re.fullmatch(r"(?:https?://)?(?:www\.)?[\w.-]+\.[a-z]{2,}(?: › .*)?", site.group(2).strip())):
            j = max(k for k, x in enumerate(out) if x.strip())          # "[title](url)" + "[site](url)": one line
            out[j] = f"{out[j].rstrip()} · {host(site.group(3))}"
            del out[j + 1:]
            n_folded += 1
            continue
        out.append(new)
    changes = []
    out = blank_runs(out, changes)
    while len(out) > 1 and not out[1].strip():
        out.pop(1)
    has_card = any(x.lstrip().startswith("**[") for x in out[1:4])
    if url and not has_card:
        out[1:1] = ["", card(q, url, extra=["Google Images"] if "tbm=isch" in url else []), ""]
    body = "\n".join(out)
    if body == note.body:
        return None, "nothing to drop"
    notes_ = [f"{what}: {n}" for what, n in (("lines of Google's page dropped", n_ui), ("Google icons dropped", n_icons),
                                             ("links to saved Google pages dropped", n_pages),
                                             ("links pointed at the picture's page or labelled with its site", n_relinked),
                                             ("results' site lines joined to their title", n_folded)) if n]
    if url and not has_card:
        notes_.append(f"card for the search: {q}")
    kept = [picture_path(p) for p in PICTURE.findall(body) if picture_path(p)]
    return Result(note.name, "googlesearch", "Google Images" if url and "tbm=isch" in url else "Google search",
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  kept_pictures=kept, dropped_pictures=sorted(set(dropped)), notes=notes_), None
