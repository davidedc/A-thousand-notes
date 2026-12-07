"""entities: HTML's character codes left as text where a clipped page's HTML kept its own escaping: "Salt &amp;
pepper", "a &lt;-&gt; b", "&quot;words&quot;", "&#233;". Each becomes its character ("Salt & pepper", "a <-> b"); a
no-break space ("&nbsp;") a plain space. A code escaped twice ("&amp;lt;") is read back twice.

What stays:
- "&lt;b&gt;" and the like, which read back would make a tag that Markdown hides;
- addresses (`ampersands` reads those), code (``` blocks, `inline`, indented lines);
- a note that is about these codes: one that names "character entities" (a list of HTML's codes), or says
  "escape" shortly before one (a note on Markdown); and notes listed in keep-as-is.txt.

A heading that changes marks the note for a new name.
"""
import html
import re

from .common import Result
from .furniture import keep_as_is

ENTITY = re.compile(r"&(?:amp|nbsp|quot|lt|gt|apos|#\d{2,5}|#x[0-9a-fA-F]{2,4}|[lr]squo|[lr]dquo|[mn]dash|hellip|"
                    r"eacute|egrave|agrave|ccedil|uuml|ouml|auml|copy|reg|trade|middot|laquo|raquo);")
TAG = re.compile(r"&lt;(?:/|&[#＃](?:x2F|47);)?[A-Za-z!][^\n]{0,40}?&gt;")
ABOUT = re.compile(r"(?i)character (?:mnemonic )?entit|\bescap\w*[^\n]{0,40}&(?:amp|lt|gt);")
KEEP = re.compile(r"\]\([^)]*\)|<https?://[^>\s]*>|https?://[^\s)\]>]+|`[^`\n]*`")


def fix_text(text):
    def one(t):
        was = t
        for _ in range(2):
            new = ENTITY.sub(lambda m: " " if m.group(0) == "&nbsp;" else html.unescape(m.group(0)), t)
            if new == t:
                break
            t = new
        # a tag read back from codes escaped twice ("&amp;lt;b&amp;gt;") goes back to "&lt;b&gt;"
        return re.sub(r"<(/?[A-Za-z!][^<>\n]{0,40})>", lambda m: m.group(0) if m.group(0) in was else f"&lt;{m.group(1)}&gt;", t)
    out, pos = [], 0
    for m in re.finditer(KEEP.pattern + "|" + TAG.pattern, text):
        out.append(one(text[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(one(text[pos:]))
    return "".join(out)


def changes(note):
    lines = note.body.split("\n")
    out, rows, code = [], [], False
    for l in lines:
        if l.lstrip().startswith("```"):
            code = not code
        if code or l.startswith(("    ", "\t")) or "&" not in l:
            out.append(l)
            continue
        new = fix_text(l)
        if new != l:
            rows.append((l.strip(), new.strip()))
        out.append(new)
    return out, rows


def is_family(note):
    if "&" not in note.body or note.name in keep_as_is() or ABOUT.search(note.text):
        return False
    return bool(changes(note)[1])


def extract(note):
    out, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    heading = out[0] != note.body.split("\n")[0]
    return Result(note.name, "entities", f"{len(rows)} lines", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"row: {b[:160]}\x1f{a[:160]}" for b, a in rows[:12]], rename=heading), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: HTML codes left as text", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
