"""commentstubs: what is left of a page's comment section when it held no comments. Comments themselves stay.

- a heading or a line saying there are none: "No comments", "No comments yet.", "Comments (0)", "0 comments on
  commit …", "No comments have so far been submitted…", "There are no reviews yet. Be the first…";
- a comment form: a "Post a comment", "Leave a Reply" or "Add a comment" heading (or line), with the form's own
  lines under it ("Name *", "Email", "Website", "Your email address will not be published…", "Subscribe via
  e-mail", "Comment viewing options", "Threaded list - expanded", "Attach files by dragging & dropping…");
- a "Comments", "12 Responses" or "Reviews" heading with nothing under it before a heading of its own rank or
  the page's "About me" (what is left once the above went); commenters' names set as headings of another rank
  keep it;
- Blogger's "Links to this post" heading with only its "Create a Link" under it;
- a comment form whose heading went before (round 22): two of its lines together ("Name *" over "Website"), or a
  line only a form has ("Required fields are marked *", "Click here to cancel reply.", "Confirm you are NOT a
  spammer"). A list of fields ("* Name", "* Email") stays: it may be a page's own table of fields.

Only clips (notes with a source address) are read. Code is left alone, and so are notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

HEADING = re.compile(r"^\s*(#{1,6})\s+(.*?)\s*$")
EMPH = re.compile(r"^[*_`\s]+|[*_`:\s]+$")
NONE = re.compile(r"(?i)no comments?(?: yet)?\.?|comments? \(0\)|0 comments?(?: on (?:commit|this|the) .{0,60})?|"
                  r"no comments have (?:so far )?been (?:submitted|posted|made).{0,200}|"
                  r"(?:there are )?no (?:comments|responses|reviews)(?: yet)?\.? be the first.{0,80}|"
                  r"be the first to (?:comment|respond|review).{0,40}|"
                  r"we are no longer accepting comments.{0,40}|comments? (?:are )?closed\.?")
FORM_HEAD = re.compile(r"(?i)post a comment|leave a (?:comment|reply)|add (?:a )?comment|write a comment|"
                       r"comment viewing options|share what you think|comment on this")
FORM_LINE = re.compile(r"(?i)(?:[*+-]\s+)?(?:name|e-?mail(?: address)?|website|homepage|url|comment|message|"
                       r"name \*|e-?mail \*|website \(optional\)|e-?mail \(will not be published\)|real name|enter your comment(?: here)?\.?|"
                       r"name\s+homepage\s+e-?mail\s+\(will not appear online\)|"
                       r"e-?mail address\s+we won.t publish your e-?mail.{0,80}|"
                       r"your e-?mail address will not be published\.?.{0,60}|required fields are marked.{0,120}|"
                       r"subscribe via e-?mail|preview post comment.{0,5}|newest first(?: newest first)?|"
                       r"oldest first|threaded list - (?:expanded|collapsed)|flat list - (?:expanded|collapsed)|"
                       r"date - (?:newest|oldest) first|\d+ comments per page|select your preferred way to display "
                       r"the comments.{0,80}|save settings|share what you think|"
                       r"attach files by dragging & dropping.{0,200}|uploading your files.{0,200}|"
                       r"you.re not receiving notifications from this thread\.?|please \[?sign in\]?(?:\([^)]*\))? to comment\.?|"
                       r"notify me of (?:new|follow-up) .{1,60}|post comment|submit comment|(?:click here to )?cancel reply\.?|confirm you are not a spammer)\s*\*?")
ONLY_FORM = re.compile(r"(?i)required fields are marked.{0,120}|(?:click here to )?cancel reply\.?|confirm you are not a spammer|"
                       r"your e-?mail address will not be published\.?.{0,60}|notify me of (?:new|follow-up) .{1,60}|"
                       r"save my name, e-?mail.{0,120}|post comment|submit comment")
SECTION = re.compile(r"(?i)(?:\d+\s+)?(?:comments?|responses?|replies|reviews?|discussion)(?: \(\d+\))?")
ABOUT = re.compile(r"(?i)about (?:me|the author|\w+)$")


def text_of(line):
    m = HEADING.match(line)
    t = EMPH.sub("", m.group(2) if m else line.strip())
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)


def form_after(lines, i, drop, gone):
    """The comment form's own lines right under line i."""
    for j in range(i + 1, min(len(lines), i + 16)):
        if not lines[j].strip():
            continue
        t = text_of(lines[j])
        if HEADING.match(lines[j]) and not FORM_HEAD.fullmatch(t) or not (FORM_LINE.fullmatch(t) or NONE.fullmatch(t)):
            break
        drop.add(j); gone.append((lines[j], "comment form"))


def form_next(lines, i):
    """Whether the next line with words is a comment form's line too, neither a heading nor a list item."""
    nxt = next((x for x in lines[i + 1:i + 4] if x.strip()), "")
    return bool(nxt) and not HEADING.match(nxt) and not re.match(r"\s*[*+-]\s", nxt) and bool(FORM_LINE.fullmatch(text_of(nxt)))


def stubs(lines, gone):
    drop, code = set(), False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code or i == 0 or i in drop or not l.strip() or l.startswith(("    ", "\t")):
            continue
        t, h = text_of(l), HEADING.match(l)
        if NONE.fullmatch(t):
            drop.add(i); gone.append((l, "no comments"))
            form_after(lines, i, drop, gone)
        elif FORM_HEAD.fullmatch(t) and (h or len(t) < 25):
            drop.add(i); gone.append((l, "comment form"))
            form_after(lines, i, drop, gone)
        elif not h and not re.match(r"\s*[*+-]\s", l) and FORM_LINE.fullmatch(t) and (ONLY_FORM.fullmatch(t) or form_next(lines, i)):
            drop.add(i); gone.append((l, "comment form"))
            form_after(lines, i, drop, gone)
        elif h and re.fullmatch(r"(?i)links to this post", t):
            nxt = next(((j, x) for j, x in enumerate(lines[i + 1:], i + 1) if x.strip()), None)
            if nxt and re.fullmatch(r"(?i)\[create a link\]\([^)]*\)", nxt[1].strip()):
                drop |= {i, nxt[0]}; gone += [(l, "Blogger's links to this post"), (nxt[1], "Blogger's links to this post")]
    return drop


def empty_sections(lines, gone):
    drop, code = set(), False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        h = HEADING.match(l)
        if code or i == 0 or not h or not SECTION.fullmatch(text_of(l)):
            continue
        nxt = next((x for x in lines[i + 1:] if x.strip()), "")
        m = HEADING.match(nxt)
        if not nxt or (m and (len(m.group(1)) == len(h.group(1)) or ABOUT.fullmatch(text_of(nxt)))):
            drop.add(i); gone.append((l, "an empty comment section"))
    return drop


def changes(lines):
    """The lines without the comment section's stubs, and [(a line that went, why)]."""
    lines, gone = list(lines), []
    while True:
        drop = stubs(lines, gone) or empty_sections(lines, gone)
        if not drop:
            return lines, gone
        out = []
        for i, l in enumerate(lines):
            if i in drop:
                continue
            if not l.strip() and out and not out[-1].strip() and i - 1 in drop:
                continue
            out.append(l)
        lines = out


def is_family(note):
    if note.name in keep_as_is() or not sitemenus.source(note):
        return False
    low = note.body.lower()
    if not any(w in low for w in ("comment", "repl", "respons", "review", "links to this post", "website", "required fields", "spammer")):
        return False
    return bool(changes(note.body.split("\n"))[1])


def extract(note):
    lines, gone = changes(note.body.split("\n"))
    if not gone:
        return None, "nothing to change"
    orig = note.body.split("\n")
    tail = len(orig) - len("\n".join(orig).rstrip("\n").split("\n"))   # blank lines the body ended with
    while len(lines) > 1 and not lines[-1].strip():
        lines.pop()
    body = "\n".join(lines + [""] * tail)
    return Result(note.name, "commentstubs", f"{len(gone)} lines", body + note.text[len(note.body):],
                  notes=[f"row: {l.strip()[:160]}\x1f" for l, _ in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: empty comment sections", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
