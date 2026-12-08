"""headingtwice: notes whose first line under the heading says the heading again, as a second "# …" line or
as a plain line (Evernote kept a note's title as its first line too, and the vault made it the heading). The
repeat goes and the heading stays; a line that says more than the heading (a longer sentence) is not a repeat.

A repeat that is a link ("## [The title](…)", "[The title](…)", "**[The title](…)**") goes when it links the
clip's own address, which the note keeps on its last line; one that links elsewhere becomes a card,
"**[The title](…)** · example.com", as clips of a link have. A card already ("… · example.com") stays, and so
do a link whose words are an address, one through a dead feed redirector (feedproxy.google.com), and a plain line
that holds an address ("<https://…>": the note's only link to it).

A link card's quote that says no more than the heading goes too (round 27): an old Google Notebook bookmark kept
your comment as the note's heading and again as the quote under its card ("# A tool for drawing maps", then the
card, then "> A tool for drawing maps"). A quote of several lines loses only a first line that repeats the
heading; one that says more stays.

In a clip, a heading further down the first 15 lines that says the heading again in another case, level or
emphasis ("# A SMALL PRESS" or "### *A Small Press*" under "# A small press") goes too (round 22); one that is a
link to elsewhere stays.
"""
import re
from urllib.parse import urlsplit

from . import sitemenus
from .common import FOOTER_SEP, Result, card

ADDRESS = re.compile(r"\s*(?:https?://|www\.|[\w-]+(?:\.[\w-]+)+/)", re.I)   # words that are an address
LINKED = re.compile(r"\s*(?:#{1,6}\s+)?(?:[*_]{2})?\[(?P<label>(?:[^\[\]\n]|\\[\[\]])+)\]\((?P<url>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
                    r"(?:[*_]{2})?\s*")


def norm(s):
    s = re.sub(r"^#{1,6}\s+", "", s.strip())
    s = re.sub(r"(\*\*|__|\*|_)(.+?)\1", r"\2", s)
    return re.sub(r"\W+", " ", s).strip().lower()


def same_page(a, b):
    key = lambda u: (re.sub(r"^www\.", "", (urlsplit(u).hostname or "").lower()), urlsplit(u).path.rstrip("/"),
                     urlsplit(u).query)
    try:
        return key(a) == key(b)
    except ValueError:
        return False


def repeat_at(note):
    """(index of the line that repeats the heading, its link's label and address or None), or None."""
    h = norm(note.heading)
    if not h:
        return None
    lines = note.body.split("\n")
    for i, l in enumerate(lines[1:], 1):
        if l.strip():
            if "](" not in l:
                return (i, None) if norm(l) == h and "://" not in l else None
            m = LINKED.fullmatch(l)
            if m and "![" not in m.group("label") and norm(m.group("label").replace("\\", "")) == h \
                    and not ADDRESS.match(m.group("label")) and "feedproxy.google.com" not in m.group("url") \
                    and re.match(r"https?://", m.group("url")):
                return i, (m.group("label").replace("\\[", "[").replace("\\]", "]"), m.group("url"))
            return None
    return None


def again(note, lines):
    """Indexes of headings in lines[1:16] that say the note's heading again, in a clip."""
    h = norm(note.heading)
    if not h or not sitemenus.source(note):
        return []
    src = sitemenus.source(note)
    out = []
    for i, l in enumerate(lines[1:16], 1):
        if not re.match(r"^#{1,6}\s", l) or norm(l.replace("\\", "")) != h:
            continue
        m = LINKED.fullmatch(l)
        if "](" in l and not (m and same_page(m.group("url"), src)):
            continue                                  # a link elsewhere stays
        out.append(i)
    return out


CARD_LINE = re.compile(r"^\*\*\[(?:[^\]\\]|\\.)*\]\(\S+\)\*\*")
BETWEEN = re.compile(r"^(?:<?https?://\S+>?|\*This link no longer works.*\*)$")


def quote_again(note, lines):
    """Index of a card's first quote line that says only the heading again, or None."""
    h = norm(note.heading)
    if not h:
        return None
    for i, l in enumerate(lines[1:7], 1):
        if not CARD_LINE.match(l.strip()):
            continue
        for j in range(i + 1, min(len(lines), i + 4)):
            s = lines[j].strip()
            if s.startswith(">"):
                q = s.lstrip("> ").strip()
                return j if q and norm(q) == h and "](" not in q else None
            if s and not BETWEEN.match(s):
                return None
        return None
    return None


def is_family(note):
    lines = note.body.split("\n")
    return repeat_at(note) is not None or bool(again(note, lines)) or quote_again(note, lines) is not None


def extract(note):
    r = repeat_at(note)
    if r is None:                                     # only a heading said again further down, or a quote
        lines = note.body.split("\n")
        drop = set(again(note, lines))
        q = quote_again(note, lines)
        if q is not None:
            drop.add(q)
        gone = [lines[i].strip() for i in sorted(drop)]
        out = []
        for i, l in enumerate(lines):
            if i in drop or (not l.strip() and out and not out[-1].strip() and i - 1 in drop):
                continue
            out.append(l)
        body = "\n".join(out)
        layout = ("the heading said again in the card's quote" if quote_again(note, lines) is not None and len(drop) == len(
            [k for k in drop if not lines[k].strip() or lines[k].lstrip().startswith(">")]) else "the heading said again below it")
        return Result(note.name, "headingtwice", layout,
                      body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                      notes=[f"row: {g[:200]}\x1f" for g in gone]), None
    i, link = r
    lines = note.body.split("\n")
    src = sitemenus.source(note) or ""
    if link and not (src and same_page(link[1], src)):
        old = lines[i]
        lines[i] = card(*link)
        body = "\n".join(lines)
        return Result(note.name, "headingtwice", "a link elsewhere, now a card",
                      body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                      notes=[f"row: {old.strip()}\x1f{lines[i]}"]), None
    gone = lines.pop(i)
    while 1 < i < len(lines) and not lines[i].strip() and not lines[i - 1].strip():
        lines.pop(i)                                  # no double blank line where the repeat was
    more = set(again(note, lines))
    if more:
        lines = [l for k, l in enumerate(lines) if k not in more]
        lines = "\n".join(lines).replace("\n\n\n", "\n\n").split("\n")
    body = "\n".join(lines)
    layout = ("a link to the clip's own address" if link else
              "a second heading line" if gone.lstrip().startswith("#") else "a plain line")
    return Result(note.name, "headingtwice", layout, body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[]), None


def review_page(items, intro):
    """A light page: each note's first lines before and after, not the whole note."""
    import html
    head = lambda t: "\n".join(t.split("\n")[:16])
    rows = "".join(f"<tr><td>{html.escape(it['name'])}<br><small>{html.escape(it['layout'])}</small></td>"
                   f"<td><pre>{html.escape(head(it['before']))}</pre></td><td><pre>{html.escape(head(it['after']))}</pre></td></tr>"
                   for it in items)
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: headingtwice</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}td{{vertical-align:top;border-bottom:1px solid #eee;"
            f"padding:4px 8px;max-width:520px}}pre{{white-space:pre-wrap;margin:0;font-size:12px}}</style>"
            f"<h2>Clean clips: headingtwice</h2>{intro}<table><tr><th>Note</th><th>First lines before</th>"
            f"<th>After</th></tr>{rows}</table>")
