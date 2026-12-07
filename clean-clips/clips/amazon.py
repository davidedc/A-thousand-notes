"""amazon: links to Amazon lose what only the shop and its affiliates read, and Open Culture's articles lose their
Amazon links.

- A product's address becomes its plain form: "https://www.amazon.com/Some-Title/dp/0123456789" for
  ".../Some-Title/dp/0123456789/ref=sr_1_2?ie=UTF8&qid=…&tag=someone-20", and "/gp/product/…",
  "/exec/obidos/ASIN/…/someone-20" and amzn.com's "/0123456789" alike; the words of the title in it stay.
- Any other Amazon address (a search, an author's page, AWS) loses its "/ref=…" and its tracking fields
  ("tag", "linkCode", "camp", "creative", "pf_rd_…", "qid"…); a search keeps its words.
- An affiliate's wrapper (Amazon's ad server, "assoc-redirect", "/gp/redirect.html?location=…") becomes the
  address it holds.
- An amzn.to link becomes the address it leads to, in that plain form (`python3 -m clips fetch amazon` asks
  amzn.to, sending only the code; a code it no longer knows stays).

A link whose words were its address takes the new address as its words, and a card's site follows it.

In an article clipped from Open Culture (its source is openculture.com), which links the books and films it
mentions to Amazon for its own commission, every Amazon link goes: "[Buy DVD](…)", "[on Amazon](…)" and
"[Kindle](…)" go with their words; any other link keeps its words as plain text ("/[A Book](…)/" →
"/A Book/"); a line that is only an Amazon address goes, and so do Amazon's tracking pictures. Headings and
code stay.
"""
import re
from urllib.parse import parse_qsl, unquote, urlsplit

from .common import Result, domain, md_url
from .furniture import keep_as_is

SHOP = re.compile(r"(?:^|\.)amazon\.(?:com|co\.uk|de|fr|it|es|ca|co\.jp|com\.au|in|nl|com\.br|com\.mx|cn|se|pl|sg|ae|"
                  r"com\.tr|com\.be)$")
NOT_SHOP = re.compile(r"^(?:aws|docs|developer|sellercentral|affiliate-program|advertising|music|primevideo|"
                      r"payments|pay|press|blog|ir|aboutamazon)\.")
AMAZONISH = re.compile(r"(?:^|\.)(?:amazon\.[a-z.]+|amzn\.to|amzn\.com|amazon-adsystem\.com|assoc-amazon\.[a-z.]+|"
                       r"media-amazon\.com|images-amazon\.com|ssl-images-amazon\.com)$")
URL = re.compile(r"https?://[^\s)\]>\"'<]+")
LINK = re.compile(r"(!?)\[((?:[^\[\]\n]|!?\[[^\[\]\n]*\]\([^)\s]*\))*)\]\(([^)\s]+)\)")
ASIN = r"([A-Z0-9]{10})"
PRODUCT = re.compile(r"/(?:dp|gp/product|gp/aw/d|o/ASIN|exec/obidos/ASIN|exec/obidos/tg/detail/-|dp/product)/"
                     + ASIN + r"(?=[/?#]|$)")
TRACK = re.compile(r"^(?:tag|linkCode|linkId|camp|creative|creativeASIN|ascsubtag|adid|ots|ref|ref_|pf_rd_\w+|pd_rd_\w+|"
                   r"qid|sr|ie|_encoding|psc|th|smid|sprefix|crid|dchild|content-id|social_share|imprToken|slotNum|"
                   r"tracking_id|hvadid|hvpos|hvnetw|hvrand|hvpone|hvptwo|hvqmt|hvdev|hvdvcmdl|hvlocint|hvlocphy|"
                   r"hvtargid|psc|language|nodeId_ref|SubscriptionId|me_ref|ref_src)$")
BUY = re.compile(r"(?i)^\s*(?:buy|buy (?:the |a )?(?:dvd|book|cd|blu-?ray|it|now|copy|video|film|movie)(?: here)?|"
                 r"(?:get|order) it(?: here)?|kindle(?: (?:edition|version|from amazon|ebook))?|"
                 r"(?:(?:on|at|from|via) )?amazon(?:\.com)?|audible|audiobook|paperback|hardcover|hardback|"
                 r"(?:buy )?(?:dvd|blu-?ray)|video on demand)\s*$")
_shop_hosts = None


def amazonish(url):
    try:
        return bool(AMAZONISH.search((urlsplit(url).hostname or "").lower()))
    except ValueError:
        return False


def is_oc(note):
    from .sitemenus import source
    src = source(note) or ""
    try:
        return (urlsplit(src).hostname or "").lower().endswith("openculture.com")
    except ValueError:
        return False


def resolved(code):
    from .shortlinks import fetched
    rec = fetched(f"amzn.to/{code}")
    return rec.get("url") if rec else None


def clean(url, depth=0):
    """The address as it should be, or `url` itself."""
    if depth > 4:
        return url
    try:
        u = urlsplit(url)
    except ValueError:
        return url
    host = (u.hostname or "").lower()
    if host.endswith("amazon-adsystem.com"):
        m = re.search(r"/(https?://.+)$", url)
        return clean(m.group(1), depth + 1) if m else url
    if host.startswith("assoc-redirect.amazon."):
        m = re.match(r"^https?://[^/]+/g/r/(https?://.+)$", url)
        return clean(m.group(1), depth + 1) if m else url
    if host == "amzn.to":
        code = u.path.strip("/")
        target = re.fullmatch(r"[A-Za-z0-9]+", code) and resolved(code)
        return clean(target, depth + 1) if target else url
    if host in ("amzn.com", "www.amzn.com"):
        m = re.fullmatch(r"/" + ASIN + r"/?", u.path)
        return f"https://www.amazon.com/dp/{m.group(1)}" if m else url
    if not SHOP.search(host):
        return url
    if u.path.startswith("/gp/redirect.html"):
        loc = dict(parse_qsl(u.query)).get("location", "")
        if loc.startswith("http"):
            return clean(loc, depth + 1)
    if NOT_SHOP.match(host):
        return _untracked(url, u)
    m = PRODUCT.search(u.path.replace("%2F", "/"))
    if m:
        slug = re.match(r"^/([^/]+)/dp/", u.path)
        slug = slug.group(1) + "/" if slug and slug.group(1) not in ("gp", "exec", "dp", "o") else ""
        return f"{u.scheme}://{u.netloc}/{slug}dp/{m.group(1)}"
    return _untracked(url, u)


def _untracked(url, u):
    path = re.sub(r"/ref(?:=|%3D)[^/?#]*", "", u.path, flags=re.I) or "/"
    keep = [p for p in u.query.split("&") if p and not TRACK.match(unquote(p.partition("=")[0]))] if u.query else []
    new = f"{u.scheme}://{u.netloc}{path}" + ("?" + "&".join(keep) if keep else "")
    return new if new.rstrip("/") != url.split("#", 1)[0].rstrip("/") else url


def _bare_urls(text):
    """(start, end, address) of each address in `text`, without the punctuation after it."""
    for m in URL.finditer(text):
        u = m.group(0)
        trimmed = u if text[max(0, m.start() - 2):m.start()] == "](" else re.sub(r"[.,;:!?*]+$", "", u)
        yield m.start(), m.start() + len(trimmed), trimmed


def fix_line(line):
    """(new line, [what changed]) with each Amazon address in its plain form."""
    done = []
    out, last = [], 0
    for a, b, u in _bare_urls(line):
        if not amazonish(u):
            continue
        v = clean(u)
        if v == u:
            continue
        inside = line[max(0, a - 2):a] == "]("
        out.append(line[last:a] + (md_url(v) if inside else v))
        last = b
        done.append(f"{u[:110]} → {v[:110]}")
    if not done:
        return line, []
    new = "".join(out) + line[last:]
    card = re.match(r"^(\s*\*\*\[.*?\]\((\S+?)\)\*\*) · ([^\s·]+)", new)
    if card and card.group(3) in ("amzn.to", "amzn.com") or (card and card.group(3) != domain(card.group(2))
                                                             and re.search(r"amazon|amzn", card.group(3))):
        new = new.replace(f"{card.group(1)} · {card.group(3)}", f"{card.group(1)} · {domain(card.group(2))}", 1)
    return new, done


def oc_line(line):
    """(new line or None to drop it, [what went]) with every Amazon link of an Open Culture article gone."""
    gone = []

    def pic(m):
        if amazonish(m.group(3)):
            gone.append(f"tracking picture: {m.group(3)[:90]}")
            return ""
        return m.group(0)

    def link(m):
        bang, label, target = m.groups()
        if bang or not amazonish(target):
            return m.group(0)
        if re.fullmatch(r"\s*!\[[^\]]*\]\([^)\s]+\)\s*", label):
            gone.append(f"link around a picture: {target[:90]}")
            return label.strip()                         # your picture stays, without the shop's link
        plain = re.sub(r"!\[[^\]]*\]\([^)\s]*\)", "", label).strip()
        if BUY.match(plain) or URL.fullmatch(plain) or not plain:
            gone.append(f"[{plain[:60]}]({target[:80]}) and its words")
            return "\x01"
        gone.append(f"[{plain[:60]}]({target[:80]}) → {plain[:60]}")
        return label

    new = LINK.sub(lambda m: pic(m) if m.group(1) else link(m), line)
    for a, b, u in reversed(list(_bare_urls(new))):
        if amazonish(u):
            gone.append(f"address: {u[:90]}")
            new = new[:a] + "\x01" + new[b:]
    if not gone:
        return line, []
    new = re.sub(r"[ \t]+(?:or|and)[ \t]+\x01", "\x01", new)        # "… or [on Amazon](…)."
    new = re.sub(r"[ \t]*[-–—|·/,][ \t]*\x01", "", new)             # "[Free](…) - [Buy DVD](…)"
    new = re.sub(r"\x01[ \t]*[-–—|·/,][ \t]*", "", new)
    new = re.sub(r"[ \t]*\x01(?=[.,;:!?)])", "", new)
    new = re.sub(r"(?<=\S)[ \t]+\x01[ \t]+(?=\S)", " ", new)
    new = new.replace("\x01", "").rstrip()
    if not re.search(r"[\w!]", re.sub(r"^\s*(?:[*+-]|\d+\.)\s*|^\s*>\s*", "", new)):
        return None, gone
    return new, gone


def lines_outside_code(note):
    code = False
    for i, l in enumerate(note.body.split("\n")):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if i and not code and not l.startswith(("    ", "\t")):
            yield i, l


def codes(note):
    """The amzn.to codes `fetch amazon` asks about: not in an Open Culture article, whose links go."""
    if note.name in keep_as_is() or "amzn.to/" not in note.body or is_oc(note):
        return []
    return [f"amzn.to/{c}" for _, l in lines_outside_code(note)
            for c in re.findall(r"https?://amzn\.to/([A-Za-z0-9]+)", l)]


def changes(note):
    oc = is_oc(note)
    lines = note.body.split("\n")
    marks = []
    for i, l in lines_outside_code(note):
        if not re.search(r"amazon|amzn", l):
            continue
        spans = re.findall(r"`[^`\n]*`", l)
        work = re.sub(r"`[^`\n]*`", "\x00", l)
        new, done = oc_line(work) if oc else fix_line(work)
        if not done:
            continue
        if new is not None:
            for s in spans:
                new = new.replace("\x00", s, 1)
        marks += list(dict.fromkeys(done)) + ([f"line gone: {l.strip()[:100]}"] if new is None else [])
        lines[i] = new
    for i, l in enumerate(lines):                    # a line gone between two blank lines takes one with it
        if l is None and 0 < i < len(lines) - 1 and lines[i - 1] is not None and not lines[i - 1].strip():
            j = i + 1
            while j < len(lines) and lines[j] is None:
                j += 1
            if j < len(lines) and not lines[j].strip():
                lines[j] = None
    return [l for l in lines if l is not None], marks


def is_family(note):
    return note.name not in keep_as_is() and bool(re.search(r"amazon|amzn", note.body)) and bool(changes(note)[1])


def extract(note):
    lines, marks = changes(note)
    if not marks:
        return None, "nothing to change"
    text = "\n".join(lines)
    oc = is_oc(note)
    n = sum(1 for m in marks if not m.startswith("line gone"))
    return Result(note.name, "amazon", f"{n} Amazon links gone" if oc else f"{n} Amazon addresses",
                  text + note.text[len(note.body):], notes=marks), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Amazon links", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) if " → " in x else (x, "(gone)") for x in it["notes"][:40]])
