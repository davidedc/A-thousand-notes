"""proxylinks: links that reach a page through someone else's copy of it point at the page itself, with nothing
fetched (the page's address is in the link):

    https://www.google.co.uk/amp/s/www.example.com/a-post/amp/   → https://www.example.com/a-post/
    https://amp.theguardian.com/film/2016/a-review                → https://www.theguardian.com/film/2016/a-review
    https://www.example.com/2017/04/a-post/amp/                   → https://www.example.com/2017/04/a-post/
    https://www.example.com/story-123.amp  ·  …?amp=1             → https://www.example.com/story-123
    http://webcache.googleusercontent.com/search?q=cache:Ab12:www.example.org/a-page+&cd=1  → http://www.example.org/a-page
    https://translate.google.com/translate?sl=ja&tl=en&u=https%3A%2F%2Fexample.jp%2F        → https://example.jp/
    https://youtu.be/abc123XYZ_0?t=42                             → https://www.youtube.com/watch?v=abc123XYZ_0&t=42
    http://instagr.am/p/AbC12dE/                                  → https://www.instagram.com/p/AbC12dE/
    https://click.linksynergy.com/fs-bin/click?id=X&RD_PARM1=https%3A%2F%2Fshop.example%2Fitem  → https://shop.example/item

AMP is Google's "accelerated" copy of a page, a cache's copy is Google's saved copy, and a translator's is
Google's translation of it. A youtu.be or instagr.am link becomes YouTube's or Instagram's usual address, so a link
to them reads the same everywhere. Tracking fields go from every link too (as `tidy` drops them: utm_…, fbclid…; and Taobao's spm,
the Telegraph's WT.mc_id, Instagram's igsh), and a "#utm_…" ending.

Where the address shows as the link's words, or in a card's " · site" part, they change with it. The heading,
code and inline code stay, and so do notes listed in keep-as-is.txt. Google's text-to-speech links
(translate_tts) are left alone: they are not a copy of a page. "&amp;" in an address is an escaped "&", not AMP.
"""
import re
from urllib.parse import parse_qsl, unquote, urlsplit

from .common import Result, domain
from .furniture import keep_as_is
from .tidy import tracking

URL = re.compile(r"https?://[^\s<>\"'\])`]+")
TRAIL = ".,;:!?*_"
AMP_HOSTS = {"amp.reddit.com": "www.reddit.com", "amp.theguardian.com": "www.theguardian.com",
             "amp.economist.com": "www.economist.com", "amp.businessinsider.com": "www.businessinsider.com",
             "amp.thisisinsider.com": "www.thisisinsider.com", "amp.ft.com": "www.ft.com", "amp.cnn.com": "edition.cnn.com",
             "amp.usatoday.com": "www.usatoday.com", "amp.independent.co.uk": "www.independent.co.uk",
             "amp.washingtonpost.com": "www.washingtonpost.com"}
EXTRA_TRACKING = {"spm", "wt.mc_id", "igsh", "amp_page", "outputtype"}
YT_KEEP = {"t", "start", "list", "index"}
ANY = re.compile(r"(?i)google\.[a-z.]+/amp/|\.cdn\.ampproject\.org/|webcache\.googleusercontent|translate\.google|linksynergy\.com|"
                 r"//amp\.|/amp\b|\.amp\b|[?&#]amp\b|youtu\.be/|instagr\.am/|[?&#](?:utm_|fbclid|gclid|igsh|spm=|wt\.mc_id|mc_[ce]id|cmpid|ncid)")


def unwrap(u):
    """The page's own address when u is a copy of it (AMP cache, Google's cache, Google Translate), else u."""
    m = re.match(r"(?i)https?://(?:www\.)?google\.[a-z.]+/amp/(s/)?(.+)", u) or \
        re.match(r"(?i)https?://[^/]+\.cdn\.ampproject\.org/(?:[a-z]/)*(s/)?(.+)", u)
    if m:
        rest = re.sub(r"%(3[fF]|3[dD]|26|23)", lambda x: unquote(x.group(0)), m.group(2))
        return ("https://" if m.group(1) else "http://") + rest
    s = urlsplit(u)
    host = (s.hostname or "").lower()
    if host == "webcache.googleusercontent.com" and s.path == "/search":
        q = dict(parse_qsl(s.query)).get("q", "")
        m = re.match(r"cache:[\w-]+:(\S+)", q)            # "+" in the query is a space: the search words follow
        if m:
            t = m.group(1).strip()
            return t if re.match(r"https?://", t) else "http://" + t
    if host in ("click.linksynergy.com", "linksynergy.com"):  # an affiliate's redirect: the shop's page is in RD_PARM1
        q = {k.lower(): v for k, v in parse_qsl(s.query)}
        t = q.get("rd_parm1") or q.get("murl") or ""
        for _ in range(3):
            if re.match(r"https?://", t):
                return t
            t = unquote(t)
    if re.fullmatch(r"translate\.google(?:usercontent)?\.[a-z.]+", host) and s.path in ("/translate", "/translate_c"):
        t = dict(parse_qsl(s.query)).get("u", "")
        if re.match(r"https?://", t):
            return t
    return u


def youtube(u):
    m = re.match(r"https?://youtu\.be/([\w-]{6,})/?(?:\?([^#]*))?(#.*)?$", u)
    if not m:
        return u
    keep = [(k, v) for k, v in parse_qsl(m.group(2) or "", keep_blank_values=True) if k in YT_KEEP]
    return "https://www.youtube.com/watch?v=" + m.group(1) + "".join(f"&{k}={v}" for k, v in keep) + (m.group(3) or "")


def instagram(u):
    m = re.match(r"https?://instagr\.am/(.+)$", u)
    return "https://www.instagram.com/" + m.group(1) if m else u


def strip_amp(u):
    s = urlsplit(u)
    host = (s.hostname or "").lower()
    netloc = s.netloc
    if host in AMP_HOSTS and not s.path.startswith("/amp/"):
        netloc = netloc.lower().replace(host, AMP_HOSTS[host])
    path = s.path
    if len(path) > 5:
        path = re.sub(r"(?<=\.html)/amp/?$|(?<=\.htm)/amp/?$", "", path)
        path = re.sub(r"(?<=[^/])/amp/$", "/", path)
        path = re.sub(r"(?<=[^/])/amp$", "", path)
        path = re.sub(r"\.amp(\.html?)?$", r"\1", path)
    parts = [p for p in s.query.split("&")] if s.query else []
    kept = []
    for p in parts:
        k, _, v = p.partition("=")
        key = unquote(k)
        if key == "amp" or (key.lower() == "outputtype" and v.lower() == "amp") or tracking(key, host, path) \
                or key.lower() in EXTRA_TRACKING:
            continue
        kept.append(p)
    frag = s.fragment
    if frag and all(re.match(r"utm_\w+=", x) for x in frag.split("&")):
        frag = ""
    if netloc == s.netloc and path == s.path and kept == parts and frag == s.fragment:
        return u
    out = f"{s.scheme}://{netloc}{path}" + (f"?{'&'.join(kept)}" if kept else "") + (f"#{frag}" if frag else "")
    return out


def rewrite(u):
    for _ in range(3):
        new = strip_amp(instagram(youtube(unwrap(u))))
        if new == u:
            break
        u = new
    return u


def changes(note):
    lines = note.body.split("\n")
    rows, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if i == 0 or code or l.startswith(("    ", "\t")) or not ANY.search(l):
            continue
        pairs = {}
        for m in URL.finditer(re.sub(r"`[^`\n]*`", lambda x: " " * len(x.group(0)), l)):
            u = m.group(0).rstrip(TRAIL)
            if "translate_tts" in u:
                continue
            new = rewrite(u)
            if new != u:
                pairs[u] = new
        if not pairs:
            continue
        new_line = l
        for old, new in sorted(pairs.items(), key=lambda kv: -len(kv[0])):
            new_line = new_line.replace(old, new)
            a, b = domain(old), domain(new)
            if a != b:
                new_line = re.sub(r"(\)\*\*\s*·\s*)" + re.escape(a) + r"\b", lambda x: x.group(1) + b, new_line)
        if new_line != l:
            rows.append((l, new_line, pairs))
            lines[i] = new_line
    return lines, rows


def kind(old, new):
    if re.search(r"(?i)webcache\.", old):
        return "Google's cached copy"
    if re.search(r"(?i)linksynergy\.", old):
        return "an affiliate's redirect"
    if re.search(r"(?i)translate\.google", old):
        return "Google Translate"
    if re.search(r"(?i)youtu\.be/", old):
        return "youtu.be"
    if re.search(r"(?i)instagr\.am/", old):
        return "instagr.am"
    if re.search(r"(?i)/amp\b|\.amp\b|//amp\.|[?&]amp\b|ampproject", old):
        return "AMP"
    return "tracking fields"


def is_family(note):
    if note.name in keep_as_is() or not ANY.search(note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    kinds = sorted({kind(o, n) for _, _, p in rows for o, n in p.items()})
    links = sum(len(p) for _, _, p in rows)
    return Result(note.name, "proxylinks", f"{links} links ({', '.join(kinds)})", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {o[:200]}\x1f{n[:200]}" for _, _, p in rows for o, n in p.items()]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: links to the page itself", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
