"""copyrights: a site's copyright line at the foot of a clip, which the page showed under every article:

    © 2006-2019 Some Magazine, LLC.
    Copyright © 2020 Example Studio. All rights reserved.
    _Copyright 1999-2018 Jane Doe_

A blog's "Powered by WordPress" (Blogger, Tumblr, Octopress…), "Theme by …" and "Blog at WordPress.com" line
goes too (round 21). Only a line of its own in a clip's last 25 lines goes. A licence notice stays: a line with a licence named on
it or within six lines of it (a README's "MIT License", "Permission is hereby granted", the GNU or Free Software
Foundation, Creative Commons). So do quotes, code, tables and notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

COPY = re.compile(r"(?i)^\s*[*_]*(?:copyright\s*)?(?:©|\(c\)|&copy;)\s*(?:copyright\s*)?(?:\d{4}\s*[-–]\s*)?\d{4}\b.{0,120}$|"
                  r"^\s*[*_]*copyright\s+(?:\d{4}\s*[-–]\s*)?\d{4}\b.{0,120}$|^.{0,100}\ball rights reserved\.?[*_]*\s*$")
FOOT = re.compile(r"(?i)^\s*[*_]*(?:(?:proudly )?powered by (?:\[|\*\*)?(?:wordpress|blogger|tumblr|octopress|jekyll|ghost|squarespace|"
                  r"hugo|medium|wix|weebly|typepad|movable type|reddit|wordads)|theme(?: designed)? by .{1,60}|"
                  r"(?:create a free website or )?blog at wordpress\.com\.?)(?:[^\n]{0,80})$")
LICENCE = re.compile(r"(?i)free software foundation|permission is hereby granted|licen[cs]e|\bgnu\b|\bmit\b|apache|"
                     r"creative commons|\bcc[- ]by")
TAIL = 25


def changes(note):
    lines = note.body.split("\n")
    end = len(lines)
    while end > 1 and not lines[end - 1].strip():
        end -= 1
    code, gone, drop = False, [], set()
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if (i == 0 or code or i < end - TAIL or l.startswith(("    ", "\t")) or l.lstrip().startswith((">", "|"))
                or not (COPY.search(l) or FOOT.search(l)) or LICENCE.search("\n".join(lines[max(1, i - 6):i + 7]))):
            continue                                  # a project's licence notice, with its licence near it, stays
        drop.add(i)
        gone.append(l.strip())
    out = []
    for i, l in enumerate(lines):
        if i in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and (i - 1 in drop or (i + 1 < len(lines) and i + 1 in drop)):
            continue                                  # no double blank line where a line went
        out.append(l)
    return out, gone


def is_family(note):
    if note.name in keep_as_is() or not sitemenus.source(note) or not re.search(r"(?i)©|\(c\)|copyright|rights reserved|powered by|theme by|blog at", note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    return Result(note.name, "copyrights", f"{len(gone)} lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {g[:200]}\x1f" for g in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: copyright lines", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
