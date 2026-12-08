"""taglinks: a blog's tag and category lines keep their words and lose their links. Each word linked a page of the
site that lists its posts with that tag, which a note has no use for, but the words say what the post is about:

    **Tags:** [comics](https://blog.example/tag/comics) [Jane Doe](https://blog.example/tag/Jane%20Doe)
    → **Tags:** comics, Jane Doe

    Filed under: [Kitchens](…) | Tags: [tiles](…), [grout](…)   → Filed under: Kitchens | Tags: tiles, grout
    Posted in [Robots](…) | Tagged [servo](…) |Comments closed   → Posted in Robots | Tagged servo |Comments closed

A line counts when it starts with "Tags", "Tagged", "Labels", "Categories", "Category", "Filed under", "Posted
in", "Topic" or "Keywords" (bold or not, with or without a colon) and a link comes next. Every link on it becomes
its words; two links with only spaces between them get a comma (none before a comment count, "12 Comments").
A link whose words are an address (the post's own, as kottke.org shows it) stays. Code is left alone, and so are notes listed in
keep-as-is.txt.
"""
import re

from .common import ADDRESS, Result
from .furniture import keep_as_is

LABEL = re.compile(r"(?i)^(\s*(?:[*_]{1,2})?(?:tags?|tagged(?: with| as| in)?|labels?|categories|category|filed under|"
                   r"posted in|topics?|keywords)(?:[*_]{1,2})?\s*:?\s*(?:[*_]{1,2})?\s*:?\s*(?:[*_]{1,2})?\s*)(?=\[)")
COMMENTS = re.compile(r"(?i)(?:\d+|no|one) (?:comments?|responses?|replies)|comments?|leave a (?:comment|reply)")
LINK = re.compile(r"(?<!!)\[((?:[^\]\\]|\\.)*)\]\(" + ADDRESS + r"(?:\s+\"[^\"]*\")?\)")


def unlink(line):
    """The line with each link replaced by its words; links side by side get a comma."""
    out, last, n = [], 0, 0
    for m in LINK.finditer(line):
        words = m.group(1).strip()
        if re.match(r"(?i)(?:https?://|www\.)", words):        # the post's own address, shown as such: it stays
            continue
        between = line[last:m.start()]
        if n and not between.strip() and not COMMENTS.fullmatch(words):
            between = ", "
        out.append(between + words)
        last, n = m.end(), n + 1
    out.append(line[last:])
    return "".join(out), n


def changes(note):
    lines = note.body.split("\n")
    rows, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if not i or code or l.startswith(("    ", "\t")) or not LABEL.match(l):
            continue
        new, n = unlink(l)
        if n:
            rows.append((l, new))
            lines[i] = new
    return lines, rows


def is_family(note):
    if note.name in keep_as_is() or "](" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    links = sum(len(LINK.findall(b)) for b, _ in rows)
    return Result(note.name, "taglinks", f"{len(rows)} lines, {links} links", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {b[:220]}\x1f{a[:220]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: tag lines without their links", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
