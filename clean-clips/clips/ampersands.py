"""ampersands: web addresses written with "&amp;" where they mean "&" (a clipped page's HTML kept its own
escaping: `https://example.com/watch?v=abc&amp;t=30`). A Markdown preview reads "&amp;" back as "&", but an
editor that opens the link as written (FSNotes does) sends "&amp;" to the site, which then sees an option
named "amp;t" and drops it. Inside a link's address (`[text](…)`, `<…>`) and in a bare address, "&amp;"
becomes "&" ("&amp;amp;", escaped twice, too); the note's text and code (``` blocks, `inline`) stay as they are; on
an indented line, which may be code (an HTML example, where "&amp;" is right), only `[text](…)` links change.
"""
import re

from .common import Result

ADDRESS = re.compile(r"\]\([^)\s]*\)|<https?://[^>\s]*>|https?://[^\s)\]>]+")
LINK_ADDRESS = re.compile(r"\]\([^)\s]*\)")
CODE = re.compile(r"`[^`\n]+`")


def fix_line(line, only_links=False):
    if "&amp;" not in line:
        return line, 0
    parts, k, last = [], 0, 0
    spans = [m.span() for m in CODE.finditer(line)]
    for m in (LINK_ADDRESS if only_links else ADDRESS).finditer(line):
        if any(a <= m.start() < b for a, b in spans):
            continue
        a = m.group(0)
        b = a
        while "&amp;" in b:
            b = b.replace("&amp;", "&")
        k += a.count("&amp;")
        parts.append(line[last:m.start()] + b)
        last = m.end()
    return "".join(parts) + line[last:], k


def changes(note):
    lines, out, code, n = note.body.split("\n"), [], False, 0
    for l in lines:
        if l.lstrip().startswith("```"):
            code = not code
        if code:
            out.append(l)
            continue
        l2, k = fix_line(l, only_links=l.startswith("    "))   # an indented line may be code: links only
        out.append(l2)
        n += k
    return "\n".join(out), n


def is_family(note):
    return "&amp;" in note.body and changes(note)[1] > 0


def extract(note):
    body, n = changes(note)
    if not n:
        return None, "nothing to change"
    return Result(note.name, "ampersands", "addresses", body + note.text[len(note.body):],
                  notes=[f"{n} “&amp;” in addresses written as “&”"]), None


def review_page(items, intro):
    from .review import lines_page

    def rows(it):
        out = []
        for l in it["before"].split("\n"):
            l2, k = fix_line(l, only_links=l.startswith("    "))
            if k:
                for m in ADDRESS.finditer(l):
                    if "&amp;" in m.group(0):
                        b = m.group(0)
                        while "&amp;" in b:
                            b = b.replace("&amp;", "&")
                        out.append((m.group(0)[:300], b[:300]))
                        break
            if len(out) >= 2:
                break
        return out
    return lines_page("Clean clips: ampersands (the first two addresses of each note)", intro, items, rows)
