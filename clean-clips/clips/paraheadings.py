"""paraheadings: paragraphs a page set as headings (its text styled large, or each paragraph a heading), which a
clip keeps as "## …" lines, so the note reads as a wall of headings. They become plain text:

- a heading of 30 words or more (a link's words count): no title is that long;
- a run of three or more headings of 10 words or more each, with only blank lines between them: a page's
  text, one heading a paragraph (a podcast's transcript, a comment thread);
- a run of eight or more headings of one or two words each, most of them starting lower-case ("a", "red",
  "kite"): a sentence a page showed word by word; the words become one line.

A heading that becomes text and starts with what Markdown reads as a mark ("1. ", "* ", "> ", "#") has the mark
escaped, so it stays text. The note's heading and code are left alone, and so are notes listed in
keep-as-is.txt.

The owner's own writing is left alone: a note with no source address that holds no picture and fewer than three
web links, a note saved from a mail service, and a "# " heading straight under the note's heading (where its
owner put a comment of their own on a clip).
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

HEADING = re.compile(r"(#{1,6})\s+(.*?\S)(?:\s+#+)?\s*")


def words(text):
    return len(re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text).split())


def plain(text):
    text = re.sub(r"^(\d+)\.(\s)", r"\1\\.\2", text)
    text = re.sub(r"^([*+#-])(?=\s)", r"\\\1", text)
    return re.sub(r"^>", r"\\>", text)


def runs(lines, test, at_least):
    """Lists of line indexes: runs of `at_least` or more headings passing `test`, blank lines between allowed."""
    out, cur, code = [], [], False
    for i, l in enumerate(lines + ["."]):
        if l.lstrip().startswith("```"):
            code = not code
        if not l.strip() and i < len(lines):
            continue
        m = HEADING.fullmatch(l) if i and not code else None
        if m and test(m):
            cur.append(i)
            continue
        if len(cur) >= at_least:
            out.append(cur)
        cur = []
    return out


def own_writing(note):
    src = sitemenus.source(note) or ""
    if re.match(r"https?://(?:mail\.google\.com|outlook\.(?:live|office)\.com|mail\.yahoo\.com)/", src):
        return True
    return not src and "![" not in note.body and len(re.findall(r"\]\(https?://", note.body)) < 3


def changes(note):
    lines = note.body.split("\n")
    first = next((i for i, l in enumerate(lines) if i and l.strip()), None)
    rows, new, drop = [], {}, set()
    for run in runs(lines, lambda m: words(m.group(2)) <= 2, 8):
        heads = [HEADING.fullmatch(lines[i]).group(2) for i in run]
        if sum(1 for h in heads if h[:1].islower()) * 10 >= len(heads) * 7:
            new[run[0]] = " ".join(heads)
            drop |= set(range(run[0] + 1, run[-1] + 1))
            rows.append((" / ".join(lines[i] for i in run[:6]) + " …", new[run[0]]))
    long_runs = {i for run in runs(lines, lambda m: words(m.group(2)) >= 10, 3) for i in run}
    code = False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i == 0 or code or i in new or i in drop or (i == first and l.startswith("# ")):
            continue
        m = HEADING.fullmatch(l)
        if m and (i in long_runs or words(m.group(2)) >= 30):
            new[i] = plain(m.group(2))
            rows.append((l, new[i]))
    if not new:
        return None, []
    out = [new.get(i, l) for i, l in enumerate(lines) if i not in drop]
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or "\n#" not in note.body or own_writing(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    out, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    return Result(note.name, "paraheadings", f"{len(rows)} headings made text",
                  "\n".join(out) + note.text[len(note.body):],
                  notes=([] if sitemenus.source(note) else ["no source address: a clip that lost it"])
                  + [f"row: {b[:160]}\x1f{a[:160]}" for b, a in rows[:10]]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: paragraphs set as headings", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
