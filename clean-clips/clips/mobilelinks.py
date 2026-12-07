"""mobilelinks: links to a site's phone layout, saved from a phone or clipped from a mobile page, point at the
same page on the site's usual address, so they open in the desktop layout on a computer. Only the host
changes; the path and the rest of the address stay:

    https://en.m.wikipedia.org/wiki/Example    → https://en.wikipedia.org/wiki/Example
    https://m.youtube.com/watch?v=abc123       → https://www.youtube.com/watch?v=abc123
    https://mobile.twitter.com/someone         → https://twitter.com/someone
    https://m.imdb.com/title/tt0000001/        → https://www.imdb.com/title/tt0000001/
    https://m.soundcloud.com/someone/a-track   → https://soundcloud.com/someone/a-track

Wikipedia's sister sites (Wiktionary, Wikiquote…) in any language too. The host is changed wherever the body
shows it: in a link's address, in link words that are the address, and in a card's " · site" part
(" · en.m.wikipedia.org" → " · en.wikipedia.org"). The heading, code and inline code stay; so do notes listed
in keep-as-is.txt. Sites whose mobile pages have other addresses are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

WIKI = r"(?:wikipedia|wiktionary|wikiquote|wikibooks|wikisource|wikivoyage|wikinews|wikiversity|wikimedia|mediawiki)"
HOSTS = [
    (re.compile(r"\b([a-z]{2,3}(?:-[a-z]{2,8})?)\.m\.(" + WIKI + r")\.org\b"), r"\1.\2.org", None),
    (re.compile(r"(?<![\w.-])m\.(" + WIKI + r")\.org\b"), r"www.\1.org", r"\1.org"),
    (re.compile(r"(?<![\w.-])m\.youtube\.com\b"), "www.youtube.com", "youtube.com"),
    (re.compile(r"(?<![\w.-])(?:mobile|m)\.twitter\.com\b"), "twitter.com", None),
    (re.compile(r"(?<![\w.-])m\.imdb\.com\b"), "www.imdb.com", "imdb.com"),
    (re.compile(r"(?<![\w.-])m\.soundcloud\.com\b"), "soundcloud.com", None),
]
ANY = re.compile("|".join(rx.pattern for rx, _, _ in HOSTS))
CODE_SPAN = re.compile(r"`[^`\n]*`")


def fix(segment):
    """The segment with each mobile host changed; a card's " · site" part takes the site's short form."""
    for rx, to, short in HOSTS:
        if short:
            segment = re.sub(r"(\)\*\* · )" + rx.pattern, lambda m: m.group(1) + m.expand(short.replace(r"\1", r"\2")), segment)
        segment = rx.sub(to, segment)
    return segment


def fix_line(line):
    out, pos = [], 0
    for m in CODE_SPAN.finditer(line):
        out.append(fix(line[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(fix(line[pos:]))
    return "".join(out)


def changes(note):
    lines = note.body.split("\n")
    changed, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if code or i == 0 or l.startswith(("    ", "\t")) or not ANY.search(l):
            continue
        new = fix_line(l)
        if new != l:
            changed.append((i, l, new))
    return lines, changed


def is_family(note):
    if note.name in keep_as_is() or not ANY.search(note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, changed = changes(note)
    if not changed:
        return None, "nothing to change"
    n = sum(len(ANY.findall(old)) - len(ANY.findall(new)) for _, old, new in changed)
    for i, _, new in changed:
        lines[i] = new
    return Result(note.name, "mobilelinks", f"{n} address{'es' if n != 1 else ''}",
                  "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"{old} → {new}" for _, old, new in changed][:40]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: mobile addresses", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
