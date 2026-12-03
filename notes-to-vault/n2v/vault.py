"""Index the existing vault (read only): tags, title, text and links of every note."""
import os
import re
from dataclasses import dataclass, field

from . import config, urls

TAG_RE = re.compile(r"(?:\A|\s)(#[A-Za-z][\w/-]*)")
MD_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)\s]*)\)")


@dataclass
class VNote:
    name: str                  # file name without .md
    tags: list
    title: str
    text: str                  # first part of the body, links reduced to their text
    links: set = field(default_factory=set)   # canonical link keys


# A line holding only tags, as FSNotes keeps them at the end of a note ("#a #b #c").
TAG_LINE = re.compile(r"^#[^\s#]\S*(?:[ \t]+#[^\s#]\S*)*[ \t]*$")


@dataclass
class Parsed:
    tags: list                 # tag tokens, verbatim
    lines: list                # the note without its tags line (title line included)
    layout: str                # "top": "tags: …" on line 1; "end": tags on the last line; "none"


def parse_note(raw):
    """Split a vault note into its tags and the rest. Reads both layouts: the old one with
    "tags: #a #b" on line 1, and the FSNotes one with "#a #b" as the last non-empty line."""
    lines = raw.split("\n")
    if lines and lines[0].startswith("tags:"):
        return Parsed(lines[0][5:].split(), lines[1:], "top")
    i = len(lines) - 1
    while i > 0 and not lines[i].strip():
        i -= 1
    if i > 0 and TAG_LINE.match(lines[i]):
        rest = lines[:i]
        while rest and not rest[-1].strip():
            rest.pop()
        return Parsed(lines[i].split(), rest, "end")
    return Parsed([], lines, "none")


def compose(lines, tags, suggested=()):
    """The FSNotes layout: the note, a blank line, an optional "Suggested tags:" line, then the
    tags as the last line. No newline after the tags, as FSNotes itself writes them: dragging a
    note onto a tag then adds the tag to that same line."""
    text = "\n".join(lines).rstrip()
    if sum(1 for l in text.split("\n") if re.match(r"^\s*```", l)) % 2:
        text += "\n```"        # an unclosed code block would swallow the tags (FSNotes ignores tags in code)
    if not tags and not suggested:
        return text + "\n"
    tail = ("Suggested tags: " + ", ".join(t.lstrip("#") for t in suggested) + "\n") if suggested else ""
    return text + "\n\n" + tail + " ".join(tags)


def read_note(path, max_chars=6000):
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    p = parse_note(raw)
    lines = p.lines
    tags = TAG_RE.findall(" " + " ".join(p.tags))
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else ""
    links = {urls.key(u) for u in urls.URL_RE.findall(raw)}
    links.discard(None)
    body = "\n".join(lines[1:])[:max_chars]
    body = MD_LINK.sub(lambda m: m.group(1), body)
    body = urls.URL_RE.sub(" ", body)
    return tags, title, body, links, raw


def load():
    out = []
    for f in sorted(os.listdir(config.VAULT)):
        if not f.endswith(".md"):
            continue
        tags, title, text, links, _ = read_note(config.VAULT / f)
        out.append(VNote(f[:-3], tags, title, text, links))
    return out
