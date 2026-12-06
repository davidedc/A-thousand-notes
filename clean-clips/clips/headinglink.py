"""headinglink: one-line notes (a heading and nothing under it) whose heading holds a web address, as in
"check this out https://example.com/some-page" or "DONE watch https://youtu.be/…". In the heading an address the
sentence ends with goes, unless the words before it need it ("works with", "check", "the movie of"); there, and
in the middle of a sentence, it becomes its short form ("example.com/some-page") or the video's title in quotes,
so the sentence still reads; so does an address after only a word or two ("print this example.com/a.png"). A heading that was only an address takes the card's label (a leading DONE or TODO
stays). Under the heading, each address becomes a
card: a YouTube or Vimeo video's title, asked of the site with the video's number (`fetch youtube`, `fetch
vimeo`), else the words in the address and the site. Every note changed is marked for a new name.
"""
import re
from urllib.parse import unquote_plus


from . import tidy
from .common import Result, card, domain
from .firstline import cut, says_nothing
from .tidy import words

URL = re.compile(r"(?:https?://|www\.)[^\s<>\"]+(?:(?<=[=+])\"[^\s\"]*\"[^\s<>\"]*)*")   # a search's "quoted words" too
PREFIX = re.compile(r"^(?:DONE|TODO)\b\s*", re.I)


def addresses(heading):
    out = []
    for m in URL.finditer(heading):
        u = m.group(0).rstrip(".,;:!?)]'\"")
        if u.count("(") < u.count(")"):
            u = u.rstrip(")")
        out.append((m.start(), m.start() + len(u), u if u.startswith("http") else "http://" + u))
    return out


def is_family(note):
    if not note.heading or [l for l in note.body.split("\n")[1:] if l.strip()]:
        return False
    return bool(addresses(note.heading))


def video_title(url):
    from .youtube import fetched as yt
    from .vimeo import fetched as vm
    m = re.search(r"(?:youtube\.com/watch\?(?:\S*?&)?v=|youtu\.be/)([\w-]{11})", url)
    if m:
        r = yt(m.group(1))
        return (r or {}).get("title") if (r or {}).get("status") == 200 else None, (r or {}).get("author_name")
    m = re.search(r"vimeo\.com/(\d+)", url)
    if m:
        r = vm(m.group(1))
        return (r or {}).get("title") if (r or {}).get("status") == 200 else None, (r or {}).get("author_name")
    return None, None


def label(url):
    title, author = video_title(url)
    if title:
        return title.strip(), author
    g = re.match(r"https?://(?:www\.)?google\.[a-z.]+/search\?(?:\S*?&)?q=([^&#]+)", url)
    if g:
        return "Google search: " + unquote_plus(g.group(1)).strip(), None
    if re.search(r"youtube\.com/watch|youtu\.be/|vimeo\.com/\d", url):    # a video the site no longer has
        return short(url), None
    w = words(url)
    if not w:                                        # words run together in camel case, not a code like "xRb3Qa"
        c = words(re.sub(r"(?<=[a-z])(?=[A-Z])", "-", url))
        w = c if c and all(x.isalpha() for x in c.split()) else ""
    if w and not says_nothing(w):
        return cut(w[:1].upper() + w[1:]), None
    return short(url), None


NEEDS_OBJECT = re.compile(r"(?i)\b(?:with|on|of|to|at|from|in|for|via|by|into|onto|the|a|an|using|use|see|try|check|visit"
                          r"|install|add|download|read|watch|like|about|is|are|was|and|or|out|all)\W*$")


def short(url):
    """An address as a heading can show it: no scheme, no "www.", no query, cut to its site past 45 characters."""
    s = re.sub(r"^https?://(?:www\.)?", "", url).rstrip("/#")
    v = re.search(r"youtube\.com/watch\?(?:\S*?&)?(v=[\w-]{11})", s)
    if v:
        return f"youtube.com/watch?{v.group(1)}"
    s = s.split("?")[0].split("#")[0].rstrip("/") if "?" in s or "#" in s else s
    if len(s) <= 45:
        return s
    k = s.rfind("/", 0, 45)                           # cut at the last "/" that fits
    return (s[:k] if k > 0 else (domain(url) or s[:45])) + "/…"


def extract(note):
    h = note.heading
    found = addresses(h)
    cards, new = [], h
    bare = h
    for a, b, _ in reversed(found):
        bare = bare[:a] + bare[b:]
    only_address = len(re.findall(r"[^\W\d_]", PREFIX.sub("", bare.strip()))) < 3    # the heading was only an address
    for k in range(len(found) - 1, -1, -1):
        a, b, url = found[k]
        after = new[b:]
        title, _ = video_title(url)
        trailing = re.fullmatch(r"[\s.,:;!?)\-–—]*(?:(?:and|or|&|,)[\s.,:;!?]*)*", after) is not None
        said = re.findall(r"[^\W\d_][\w'’/-]*", PREFIX.sub("", new[:a]))
        if trailing and not NEEDS_OBJECT.search(new[:a]) and len(said) > 2:   # "print this", "DONE close" keep it
            new = new[:a].rstrip() + after                   # the sentence ends before it: the card says the rest
        else:
            new = new[:a] + (f"“{title.strip()}”" if title else short(url)) + after
    for _, _, url in found:
        lab, author = label(url)
        cards.append(card(lab, tidy.fix_url(url), [author]))
    new = re.sub(r"\s+", " ", new).strip()
    new = re.sub(r"(?:\s+(?:and|or|&))+\s*$", "", new).rstrip(" :;,-–—(").strip()
    if only_address:                                         # the heading takes the first card's label
        prefix = PREFIX.match(h.strip()).group(0) if PREFIX.match(h.strip()) else ""
        first = re.match(r"\*\*\[((?:[^\]\\]|\\.)*)\]", cards[0]).group(1).replace("\\[", "[").replace("\\]", "]")
        new = f"{prefix.strip()} {first}".strip()
    body = f"# {new}\n\n" + "\n".join(cards) + "\n"
    text = body + note.text[len(note.body):] if note.text.startswith(note.body) else body
    return Result(note.name, "headinglink", "only an address" if only_address else "a sentence with an address",
                  text, notes=[f"heading: {h[:120]} → {new[:120]}"], rename=True), None
