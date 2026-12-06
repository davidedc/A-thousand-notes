"""addresscard: a web address on a line of its own inside a note's text (not the source line Evernote put at
the end) becomes a link card with the page's title, the vault's usual form:

    **[A kettle that tweets when it boils](https://www.example.com/kettle)** · example.com

The title is the page's own (its og:title, else its <title>), asked of the page's site with the address alone
(`fetch pagetitles`); a Google or Bing search is labelled with its words, from the address, without asking.
Not asked, and left as they are: addresses that carry a key, token or signature, Google's and Facebook's own
pages (documents, maps, mail, profiles), a workplace's own tools (Jira, Confluence, an intranet), files (pictures, PDFs, archives), tweets and videos (other rules), short
links, an address holding your own user name, and pages that no longer answer or answer with no real title
("Just a moment…", "Access denied", "Sign in"). Quoted lines and code stay.
"""
import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from urllib.parse import parse_qs, unquote, urlsplit

from .common import FOOTER_SEP, WORK, Result, card
from .furniture import keep_as_is

BARE = re.compile(r"^<?(https?://[^\s<>]+?)>?$")
SKIP_HOST = re.compile(r"(?:^|\.)(?:google\.[a-z.]+|goo\.gl|facebook\.com|fb\.com|twitter\.com|x\.com|t\.co|youtube\.com|youtu\.be|"
                       r"vimeo\.com|bit\.ly|tinyurl\.com|ow\.ly|buff\.ly|is\.gd|j\.mp|dropbox\.com|icloud\.com|live\.com|"
                       r"office\.com|wetransfer\.com|localhost|instagram\.com|linkedin\.com|zoom\.us)$")
WORKPLACE = re.compile(r"(?i)(?:^|[.-])(?:jira|confluence|atlassian|sharepoint|slack|intranet|internal|corp|vpn|"
                       r"gitlab|jenkins|teams|okta|workday|sso|wiki)(?:[.-]|$)|\.(?:local|lan|internal|corp|home|test|vtf)$")
SECRET = re.compile(r"(?i)[?&#;](?:[\w-]*(?:auth|token|key|sig|signature|session|sess|pass|pwd|secret|ticket|code|otp)[\w-]*)=")
FILE = re.compile(r"(?i)\.(?:jpe?g|png|gif|webp|heic|svg|pdf|zip|gz|tgz|rar|7z|dmg|exe|pkg|mp[34]|mov|avi|mkv|wav|flac|"
                   r"ogg|iso|docx?|xlsx?|pptx?|key|numbers|pages|epub|mobi|apk|ipa|tar|bz2|xz|jar|bin)$")
JUNK_TITLE = re.compile(r"(?i)^(?:just a moment|attention required|access denied|forbidden|403|404|not found|page not found|"
                        r"error|sign in|log ?in|login|untitled|index|robot|captcha|are you a robot|security check|"
                        r"redirecting|loading|please wait|site not found|domain|this site can|bad request|object moved|"
                        r"301 moved|302 found|moved permanently|document moved|service unavailable|502|503|server error|"
                        r"default page|welcome to nginx|it works|parked|this domain|buy this domain|suspended|client challenge|"
                        r"build software better|jsfiddle - )|coming soon|(?:buy|expired|for sale).{0,20}domain|domain.{0,20}for sale"
                        r"|[\u4e00-\u9fff]{3}")
SPAM = re.compile(r"(?i)casino|gamstop|betting|\bslots?\b|poker|viagra|cialis|payday|escort|kèo|nhà cái|bóng đá|trực tiếp|togel|judi")
STOP = {"html", "htm", "php", "aspx", "asp", "jsp", "cfm", "shtml", "www", "com", "org", "net", "index", "post", "posts",
        "article", "articles", "blog", "archive", "archives", "item", "entry", "news", "page", "pages", "content", "view",
        "the", "and", "for", "with", "from", "watch", "default", "main", "home", "category", "tag", "tags", "story", "stories"}
_titles = None


def titles():
    global _titles
    if _titles is None:
        p = WORK / "fetch" / "pagetitles.json"
        _titles = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _titles


def search_label(url):
    try:
        u = urlsplit(url)
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    q = parse_qs(u.query).get("q") or parse_qs(u.query).get("as_q")
    if not q or not q[0].strip():
        return None
    if re.search(r"(?:^|\.)google\.[a-z.]+$", host) and u.path in ("/search", "/webhp", "/"):
        return ("Google Images search: " if "tbm=isch" in u.query else "Google search: ") + q[0].strip()
    if re.search(r"(?:^|\.)bing\.com$", host) and u.path.startswith(("/search", "/images/search", "/videos/search")):
        return "Bing search: " + q[0].strip()
    if host == "github.com" and u.path == "/search":
        return "GitHub search: " + q[0].strip()
    return None


def askable(url):
    """Whether `fetch pagetitles` may ask the page's site for this address."""
    from .deadlinks import PRIVATE
    try:
        u = urlsplit(url)
        host = (u.hostname or "").lower()
    except ValueError:
        return False
    if not host or SKIP_HOST.search(host) or WORKPLACE.search(host) or re.fullmatch(r"[\d.]+|\[[0-9a-f:]+\]", host):
        return False
    if SECRET.search(url) or FILE.search(u.path) or "google.com/reader" in url or PRIVATE.search(url):
        return False
    return True


def bare_lines(note):
    """(line index, address) for each address alone on a line in the note's text."""
    lines = note.body.split("\n")
    last = max((i for i, l in enumerate(lines) if l.strip()), default=0)
    out, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if code or i == 0 or i == last or l.startswith("    "):
            continue
        m = BARE.match(l.strip())
        if m:
            out.append((i, m.group(1)))
    return out


def squash(text):
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[\W_]+", "", "".join(c for c in text if not unicodedata.combining(c))).lower()


def words_of(url, host_too=False, last=False):
    """The words of an address's path (only its last part, if asked; and its site's name, if asked), past ids,
    numbers and file endings."""
    u = urlsplit(url)
    path = unquote(u.path).rstrip("/")
    text = (path.rsplit("/", 1)[-1] if last else path) + ("/" + (u.hostname or "") if host_too else "")
    return [w for w in re.split(r"[\W_]+", text.lower()) if len(w) >= 3 and not w.isdigit() and re.search(r"[aeiouy]", w)
            and not re.fullmatch(r"[a-z]*\d[a-z\d]*", w) and w not in STOP]


def says_page(title, url, host_too=False, last=False):
    t = squash(title)
    ws = words_of(url, host_too, last)
    return any(w in t for w in ws) or bool(ws and squash("".join(ws)) in t)


def same_address(a, b):
    n = lambda u: re.sub(r"^https?://(?:www\.|m\.)?|[#].*$|/+$", "", u).lower()
    return n(a) == n(b)


def base_host(url):
    host = (urlsplit(url).hostname or "").lower()
    parts = host.split(".")
    return ".".join(parts[-3:] if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "ac") else parts[-2:])


@lru_cache(None)
def site_titles():
    """Titles a site gives every page asked of it (its own name), not a page's: the same title for three or
    more different addresses of one site that none of them says."""
    seen = defaultdict(set)
    for u, rec in titles().items():
        if rec.get("title"):
            seen[(base_host(u), rec["title"].strip())].add(u)
    return {k for k, us in seen.items() if len(us) >= 3 and not any(says_page(k[1], u) for u in us)}


@lru_cache(None)
def site_words(host, title):
    """Words a site puts in the address of most pages it gives this title ("a new minimal …"): not the page's."""
    us = [u for u, rec in titles().items() if base_host(u) == host and (rec.get("title") or "").strip() == title]
    count = defaultdict(int)
    for u in us:
        for w in set(re.split(r"[\W_]+", unquote(urlsplit(u).path.rstrip("/").rsplit("/", 1)[-1]).lower())):
            count[w] += 1
    return {w for w, c in count.items() if c >= max(3, len(us) * 0.4) and not w.isdigit()}


def title_for(url):
    s = search_label(url)
    if s:
        return s
    rec = titles().get(url) or {}
    t = re.sub(r"\s+", " ", rec.get("title") or "").strip()
    t = re.sub(r"(?i)^home\s*[-|·–—:]\s*|\s*[-|·–—:]\s*home$", "", t)
    m = re.fullmatch(r"(.+?)\s*[|:·–—-]\s*\1", t)
    if m:
        t = m.group(1)                                  # "Science Toys | Science Toys"
    if not t or len(t) < 3 or JUNK_TITLE.search(t) or SPAM.search(t):
        return None
    final = rec.get("final") or url
    if same_address(final, url) and (base_host(url), rec.get("title", "").strip()) in site_titles():
        common = site_words(base_host(url), rec["title"].strip())
        ws = [w for w in re.split(r"[\W_]+", unquote(urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]).lower())
              if w and not re.fullmatch(r"html?|php|aspx?", w)]
        cut = next((i for i, w in enumerate(ws) if w in common), len(ws))
        ws = ws[:cut] if cut else [w for w in ws if w not in common]    # up to the site's own words
        if not any(re.search(r"[a-z]{3}", w) for w in ws):
            return None
        small = {"a", "an", "and", "at", "in", "of", "on", "the", "to", "for"}
        t = f"{t}: " + " ".join(w if (w in small and i) else w[:1].upper() + w[1:] for i, w in enumerate(ws))
        return t[:200]
    if squash(t) in squash(urlsplit(url).hostname or ""):
        return None                                     # the site's name: no more than the address says
    if base_host(final) != base_host(url) and not says_page(t, url, host_too=True):
        return None                                     # sent to another site: a domain sold, or a page gone
    if not same_address(final, url) and words_of(url, last=True) and not says_page(t, url, last=True):
        return None                                     # sent to another page of the site, not the one saved
    return t[:200]


def is_family(note):
    if note.name in keep_as_is() or "http" not in note.body:
        return False
    return any(title_for(u) for _, u in bare_lines(note))


def extract(note):
    lines = note.body.split("\n")
    changed = []
    for i, u in bare_lines(note):
        t = title_for(u)
        if t:
            lines[i] = card(t, u)
            changed.append(f"{u[:90]} → {t[:100]}")
    if not changed:
        return None, "nothing to change"
    return Result(note.name, "addresscard", "address → card", "\n".join(lines) + note.text[len(note.body):],
                  notes=changed), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: addresses made cards", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
