"""signatures: the lines a mail program or app added when a note was mailed or shared into Evernote, each a
line of its own: "Pardon any typos, sent from my mobile.", "Sent with [Reeder](…)", "Sent from my iPhone",
"Sent from my iPad", and Feedbin's "https://feedbin.com/" (with a "--" line right before one of them). A
line where such words are part of other text stays.

Notes shared from Feedbin are headed "Feedbin"; one that holds an article with its own "# Title" line is
headed with that title instead (the pictures-only ones get a heading from `described`).
"""
import re

from .common import FOOTER_SEP, Result

SIG = re.compile(r"^(?:Pardon any typos, sent from my mobile\.?|Sent with \[Reeder\]\([^)]*\)|Sent with Reeder"
                 r"|Sent from my (?:iPhone|iPad|iPod|mobile|BlackBerry.*|Android.*)|https://feedbin\.com/?)$", re.I)


def is_family(note):
    return note.heading == "Feedbin" or any(SIG.match(l.strip()) for l in note.body_lines())


def extract(note):
    lines = note.body.split("\n")
    drop = {i for i, l in enumerate(lines) if i and SIG.match(l.strip())}
    for i in sorted(drop):
        j = i - 1
        while j > 0 and not lines[j].strip():
            j -= 1
        if j > 0 and lines[j].strip() in ("--", "-- "):
            drop.add(j)
    notes_ = [f"dropped: {lines[i].strip()[:80]}" for i in sorted(drop)]
    heading, rename = lines[0], False
    if note.heading == "Feedbin":
        inner = next((i for i, l in enumerate(lines) if i and l.startswith("# ") and len(l) > 3), None)
        if inner is not None:
            heading, rename = lines[inner], True
            drop.add(inner)
            notes_.append(f"heading from the article's title: {lines[inner][2:80]}")
    if not drop:
        return None, "nothing to drop"
    out = [heading]
    for i, l in enumerate(lines[1:], 1):
        if i in drop:
            continue
        if not l.strip() and out and not out[-1].strip():
            continue
        out.append(l)
    while len(out) > 1 and not out[-1].strip():
        out.pop()
    text = "\n".join(out) + "\n" + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else "\n".join(out) + "\n"
    return Result(note.name, "signatures", "Feedbin article" if rename else "signature", text, notes=notes_,
                  rename=rename), None
