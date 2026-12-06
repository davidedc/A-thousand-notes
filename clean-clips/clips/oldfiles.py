"""oldfiles: links to pages Evernote saved beside a clip, written as file:// addresses in the vault's old folder.

When Evernote clipped a page, it sometimes saved copies of the page itself (or of the channel, repository or
search the page was about) as .html files beside the clip, and the note links each one on a line of its own
("[image_3.html](file:///…/notes-vault/assets/<note>/image_3.html)"). The vault has moved since, so the links
lead nowhere, and the files are copies of what the note already holds (one note has 165 of them). Such a line
goes, and its .html file is set aside (moved out of the vault on apply, not deleted). Only lines that link
nothing else, and only files in the note's own folder, count; file:// addresses quoted in a note's text (a
path in a code example, a file on someone else's computer) stay.
"""
import re

from .common import Result
from .googlesearch import own_page_links


def is_family(note):
    return "file://" in note.body and any(own_page_links(l.strip(), note.name) for l in note.body.split("\n"))


def extract(note):
    lines, out, dropped, removed, code = note.body.split("\n"), [], [], False, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        files = None if code or i == 0 else own_page_links(l.strip(), note.name)
        if files:
            dropped += files
            removed = True
            continue
        if not l.strip() and removed and out and not out[-1].strip():
            continue                                     # a blank line that would double up
        if l.strip():
            removed = False
        out.append(l)
    if not dropped:
        return None, "nothing to drop"
    body = "\n".join(out).rstrip("\n") + ("\n" if note.body.endswith("\n") else "")
    return Result(note.name, "oldfiles", "saved pages", body + note.text[len(note.body):],
                  dropped_pictures=sorted(set(dropped)),
                  notes=[f"{len(set(dropped))} links to saved copies of pages dropped, the files set aside"]), None
