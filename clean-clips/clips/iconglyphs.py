"""iconglyphs: characters from a page's icon font (Font Awesome, Material Icons, GitHub's Octicons), which the page
drew as a magnifier, a heart or an arrow, but which are private-use code points with no meaning of their own and
show as empty boxes once clipped:

    [PUA](https://example.org/search)     (a search button)        → goes
    * _PUA_ 2 years ago                                            → * 2 years ago
    [PUA Star](…)                                                  → [Star](…)

(PUA stands for one such character.) A link or emphasis that held only icons goes, except a link to a Hacker
News or Reddit discussion, which is named after the site; a line left empty, with only a list mark, or with only
a count the icon labelled ("* PUA 812": likes, views) goes. Only clips; your own notes keep theirs (the Apple
logo, box drawing). Code, inline code and notes listed in keep-as-is.txt are left alone.
"""
import re
from urllib.parse import urlsplit

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

GLYPH = re.compile("[\ue000-\uf8fe]")                 # the private-use area, without U+F8FF (Apple's logo)


G = GLYPH.pattern


def discussion(url):
    host = urlsplit(url).hostname or ""
    if host.endswith("ycombinator.com") and "item" in url:
        return "Hacker News"
    if host.endswith("reddit.com") and "/comments/" in url:
        return "Reddit"
    return None


def icon_link(m):
    name = discussion(m.group(1))
    return f"[{name}]({m.group(1)})" if name else ""


def fix(line):
    parts = re.split(r"(`[^`\n]*`)", line)
    for k in range(0, len(parts), 2):
        t = parts[k]
        if not GLYPH.search(t):
            continue
        t = re.sub(r"(?<!!)\[\s*(?:" + G + r"\s*)+\]\(([^)\s]*)[^)]*\)", icon_link, t)      # a link of only icons
        t = re.sub(r"(\*\*|__|\*|_)\s*(?:" + G + r"\s*)+\1", "", t)                   # emphasis around only icons
        t = re.sub(r"(?<=\S) {2,}(?:" + G + r")+ +(?=\S)", " \u2013 ", t)                 # an arrow between a title and its text
        t = GLYPH.sub("", t)
        t = re.sub(r"\[\s+", "[", re.sub(r"\s+\]", "]", t))
        t = re.sub(r"(?<=\S) {2,}(?=\S)", " ", t)
        parts[k] = t
    s = "".join(parts)
    return s.rstrip() if s.strip() else ""


def changes(note):
    lines = note.body.split("\n")
    out, rows, code = [], [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i and not code and not l.startswith(("    ", "\t")) and GLYPH.search(l):
            new = fix(l)
            bare = re.sub(r"(?<!!)\[([^\]]*)\]\([^)]*#[^)]*\)", r"\1", new)          # a count linking the page itself
            if (re.fullmatch(r"\s*(?:[*+-]|\d+\.|>|\|)?\s*(?:[\d.,]+\s*[kKmM]?)?\s*", bare)        # nothing left, or a bare count
                    and not re.search(r"\b(?:19|20)\d\d\b", bare)):                                # (a year in an archive stays)
                rows.append((l, ""))
                continue
            if new != l:
                rows.append((l, new))
                l = new
        if not l.strip() and out and not out[-1].strip() and rows and rows[-1][1] == "":
            continue                                  # no double blank line where a line went
        out.append(l)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not GLYPH.search(note.body) or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    n = sum(len(GLYPH.findall(b)) - len(GLYPH.findall(a)) for b, a in rows)
    return Result(note.name, "iconglyphs", f"{n} glyphs, {len(rows)} lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {show(b)[:200]}\x1f{show(a)[:200]}" for b, a in rows]), None


def show(s):
    return GLYPH.sub(lambda m: f"‹U+{ord(m.group(0)):04X}›", s)


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: icon-font glyphs", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
