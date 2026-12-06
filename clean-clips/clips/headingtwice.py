"""headingtwice: notes whose first line under the heading says the heading again, as a second "# …" line or
as a plain line (Evernote kept a note's title as its first line too, and the vault made it the heading). The
repeat goes and the heading stays; a line that says more than the heading (a link, a longer sentence) is not
a repeat.
"""
import re

from .common import FOOTER_SEP, Result


def norm(s):
    s = re.sub(r"^#{1,6}\s+", "", s.strip())
    s = re.sub(r"(\*\*|__|\*|_)(.+?)\1", r"\2", s)
    return re.sub(r"\W+", " ", s).strip().lower()


def repeat_at(note):
    """The index of the line that repeats the heading, or None."""
    h = norm(note.heading)
    if not h:
        return None
    lines = note.body.split("\n")
    for i, l in enumerate(lines[1:], 1):
        if l.strip():
            return i if norm(l) == h and "](" not in l else None
    return None


def is_family(note):
    return repeat_at(note) is not None


def extract(note):
    i = repeat_at(note)
    lines = note.body.split("\n")
    gone = lines.pop(i)
    while 1 < i < len(lines) and not lines[i].strip() and not lines[i - 1].strip():
        lines.pop(i)                                  # no double blank line where the repeat was
    body = "\n".join(lines)
    layout = "a second heading line" if gone.lstrip().startswith("#") else "a plain line"
    return Result(note.name, "headingtwice", layout, body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[]), None


def review_page(items, intro):
    """A light page: each note's first lines before and after, not the whole note."""
    import html
    head = lambda t: "\n".join(t.split("\n")[:4])
    rows = "".join(f"<tr><td>{html.escape(it['name'])}<br><small>{html.escape(it['layout'])}</small></td>"
                   f"<td><pre>{html.escape(head(it['before']))}</pre></td><td><pre>{html.escape(head(it['after']))}</pre></td></tr>"
                   for it in items)
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: headingtwice</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}td{{vertical-align:top;border-bottom:1px solid #eee;"
            f"padding:4px 8px;max-width:520px}}pre{{white-space:pre-wrap;margin:0;font-size:12px}}</style>"
            f"<h2>Clean clips: headingtwice</h2>{intro}<table><tr><th>Note</th><th>First lines before</th>"
            f"<th>After</th></tr>{rows}</table>")
