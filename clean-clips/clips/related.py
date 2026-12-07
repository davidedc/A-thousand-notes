"""related: a site's list of its other posts, which a clip of one of its pages often ends with: a heading such as
"Related posts", "Recent posts", "You may also like", "More from <site>", "Read next", "Popular", "Most read",
with links (and their pictures and snippets) under it. The heading and the list under it go, up to the next
heading of the same or a higher level, when:

- at least half of the lines under it hold a link, a picture or a heading, and no other line runs over 30
  words (a snippet, "5 min read"); a heading with nothing under it goes too;
- little of the note's own text follows it (under 60 words outside links, other such lists left out), so it is
  where the page ends, not a list the article itself gives. The clip's source address on the last line stays.

A list the author gave stays: "Related links" (a page's own pick of links, often with a word on each), a bare
"Recommended", and any heading in a README clipped from GitHub. Code, and notes listed in keep-as-is.txt, are
left alone. The pictures in a list that goes are set aside.
"""
import re

from .common import PICTURE, Result, picture_path
from .footers import is_github
from .furniture import keep_as_is

HEAD = re.compile(r"(?i)^(#{1,6})\s*\**\s*(?:related(?: posts| articles| stories| content| reading)?"
                  r"|you (?:may|might) also (?:like|enjoy)|more (?:from|on) [^#\[\]()]{1,40}"
                  r"|recommended (?:for you|reading|posts|from [^#\[\]()]{1,30})|popular(?: posts| stories| articles)?"
                  r"|trending(?: now| posts)?|read next|up next|more stories|latest (?:posts|news|stories|articles)"
                  r"|recent (?:posts|articles|stories)|most (?:popular|read|viewed))\s*\**\s*:?\s*$")
LINKED = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\([^)\s]*\)")
HAS_LINK = re.compile(r"\]\((?:https?://|assets/)")
SOURCE = re.compile(r"^https?://\S+$")


def level(s):
    return len(s) - len(s.lstrip("#")) if s.startswith("#") else 0


def words_outside_links(line):
    return len(re.sub(r"[#*_>|•·\-]+", " ", LINKED.sub(" ", line)).split())


def sections(lines):
    """[(heading index, end index exclusive)] of the lists that go, last first."""
    n = len(lines)
    code, in_code = False, []
    for l in lines:
        if l.lstrip().startswith("```"):
            code = not code
            in_code.append(True)
            continue
        in_code.append(code)
    nonblank = [k for k in range(n) if lines[k].strip()]
    protect = nonblank[-1] if nonblank and SOURCE.match(lines[nonblank[-1]].strip()) else None
    found = []
    for i in range(1, n):
        s = lines[i].strip()
        if in_code[i] or not HEAD.match(s):
            continue
        lv, j = level(s), i + 1
        while j < n and j != protect and not lines[j].lstrip().startswith("```"):
            t = lines[j].strip()
            if t.startswith("#") and level(t) <= lv:
                break
            j += 1
        body = [lines[k].strip() for k in range(i + 1, j) if lines[k].strip()]
        linky = [x for x in body if HAS_LINK.search(x) or x.startswith("#")]
        if body and (2 * len(linky) < len(body) or any(words_outside_links(x) > 30 for x in body if x not in linky)):
            continue
        found.append((i, j))
    going = []
    for i, j in reversed(found):
        gone = set().union(*(range(a, b) for a, b in going)) if going else set()
        after = sum(words_outside_links(lines[k]) for k in range(j, n) if k != protect and k not in gone)
        if after < 60:
            going.append((i, j))
    return going


def changes(note):
    lines = note.body.split("\n")
    return lines, sections(lines)


def is_family(note):
    if note.name in keep_as_is() or is_github(note) or not re.search(r"(?im)^#{1,6}\s*\**\s*(?:related|you m|more |recommended|popular|trending"
                                                  r"|read next|up next|latest|recent|most )", note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, going = changes(note)
    if not going:
        return None, "nothing to drop"
    drop = set().union(*(range(i, j) for i, j in going))
    out = []
    for k, l in enumerate(lines):
        if k in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and (k - 1 in drop):
            continue
        out.append(l)
    pics = [picture_path(r) for k in sorted(drop) for r in PICTURE.findall(lines[k])]
    n_lines = sum(1 for k in drop if lines[k].strip())
    return Result(note.name, "related", f"{len(going)} list{'s' if len(going) > 1 else ''}, {n_lines} lines",
                  "\n".join(out) + note.text[len(note.body):], dropped_pictures=[p for p in pics if p],
                  notes=[f"{lines[i].strip()[:80]} ({sum(1 for k in range(i + 1, j) if lines[k].strip())} lines under it)"
                         for i, j in sorted(going)]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a site's lists of its other posts", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
