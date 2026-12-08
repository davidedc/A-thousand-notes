"""googleextras: in a clip of a Google search, the blocks Google adds around the results, which `googlesearch` left:

- "Related searches", "Searches related to …", "People also search for", "People also ask": the label and what
  follows it, links to other Google searches ("[some other words](https://www.google.com/search?q=…)"), short
  suggestions and carousel items ("Another Book: Why Th...Some Author"), questions;
- the knowledge panel's buttons and labels ("Feedback", "Show less", "More about …"), the tabs left as plain
  lines ("Videos", "News", "Maps", "Shopping"…, three or more in a row), and the location line at the foot
  ("Springfield - Reported by this phone - Use precise location", with its "Learn more" link), and the account
  line ("someone@example.com - Switch account").

A block ends at a heading, a picture, an address on a line of its own (the note's own source line), a link to a
page that is not Google's, a result (a title over its "https://example.com › …" line), or a longer line;
pictures and results stay. Only Google search clips (Google Search, Google Images); notes listed in keep-as-is.txt are
left alone.
"""
import re
from urllib.parse import urlsplit

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

LABEL = re.compile(r"(?i)^\s*(?:#{1,6}\s*)?[*_]*(?:related searches|searches related to .{1,80}|people also search for|people also ask)[*_]*\s*:?\s*$")
ALONE = re.compile(r"(?i)^\s*(?:#{1,6}\s*)?[*_]*(?:feedback|show less|show more|see more|more about .{1,120}|"
                   r".{0,40}\s-\s(?:reported by this phone|based on your (?:places|past activity|ip address|internet address))\b.*|"
                   r"use precise location|update location|\S+@\S+\s+-\s+switch account|\[learn more\]\(https?://support\.google\.[^)]*\)\s*)[*_]*\s*$")
TAB = re.compile(r"(?i)^\s*(?:all|images|videos|news|maps|shopping|books|flights|finance|search tools|tools|more|settings)\s*$")
GLINK = re.compile(r"\]\((https?://[^)\s]+)\)")


def google(url):
    h = (urlsplit(url).hostname or "").lower()
    return bool(re.match(r"^(?:www\.|support\.)?google\.[a-z.]+$", h))


def is_search(note):
    src = sitemenus.source(note) or ""
    return (google(src) and "/search" in src) or bool(re.search(r"(?i)google-(?:image-)?search", note.name))


BARE = re.compile(r"^<?https?://\S+>?$")
CRUMB = re.compile(r"^`?https?://\S+ › ")                 # a result's site line: "https://example.com › docs"


def in_block(lines, j):
    s = lines[j].strip()
    if not s:
        return True
    nxt = next((x.strip() for x in lines[j + 1:j + 3] if x.strip()), "")
    if s.startswith("#") or "![" in s or BARE.match(s) or CRUMB.match(s) or CRUMB.match(nxt):
        return False                                  # a heading, a picture, an address, or a result
    links = GLINK.findall(s)
    if links:
        return all(google(u) for u in links) and len(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)) <= 120
    return len(s) <= 80 or (s.endswith("?") and len(s) <= 140)


def changes(note):
    lines = note.body.split("\n")
    drop, code = set(), False
    i = 1
    while i < len(lines):
        l = lines[i]
        if l.lstrip().startswith("```"):
            code = not code
        if code:
            i += 1
            continue
        if LABEL.search(l):
            drop.add(i)
            j = i + 1
            while j < len(lines) and in_block(lines, j) and not LABEL.search(lines[j]):
                if lines[j].strip():
                    drop.add(j)
                j += 1
            i = j
            continue
        if ALONE.search(l):
            drop.add(i)
        elif TAB.search(l):
            k, tabs = i, []
            while k < len(lines) and (TAB.search(lines[k]) or not lines[k].strip()):
                if lines[k].strip():
                    tabs.append(k)
                k += 1
            if len(tabs) >= 3:
                drop.update(tabs)
                i = k
                continue
        i += 1
    out = []
    for k, l in enumerate(lines):
        if k in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and (k - 1 in drop or k + 1 in drop):
            continue                                  # no double blank line where lines went
        out.append(l)
    return out, [lines[k].strip() for k in sorted(drop)]


def is_family(note):
    if note.name in keep_as_is() or not is_search(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    return Result(note.name, "googleextras", f"{len(gone)} lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {g[:200]}\x1f" for g in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Google's extras in search clips", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
