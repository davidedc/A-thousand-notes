"""retitle: new headings written by hand (by Claude, reading each note) for notes whose heading says nothing
and that no rule can title: a page's tagline ("Build software better, together" for a GitHub search or topic),
an app's label ("Link from Twitter", "Feedbin", "Twitter", "Welcome"), a row of "=" signs.

The headings are in WORK/retitle/headings.json, keyed by note name: {"from": the heading as it is, "to": the new
one, "drop": [lines that are only a page's counts or a repeat of the old heading, dropped whole]}. An entry
applies only while the note's heading is still "from". A card whose label repeats the old heading takes the new
one. Every note changed is marked for a new name.
"""
import json
import re

from .common import WORK, Result

_h = None


def headings():
    global _h
    if _h is None:
        p = WORK / "retitle" / "headings.json"
        _h = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _h


def is_family(note):
    d = headings().get(note.name)
    return bool(d) and note.heading.strip() == d["from"]


def extract(note):
    d = headings()[note.name]
    new, old = d["to"].strip(), d["from"]
    lines = note.body.split("\n")
    lines[0] = f"# {new}"
    drop = set(d.get("drop", []))
    out, relabeled = [lines[0]], False
    for l in lines[1:]:
        if l.strip() in drop:
            continue
        m = re.match(r"^(\s*(?:\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)\s*)?\*\*\[)((?:[^\]\\]|\\.)*)(\]\(.*)$", l)
        if m and not relabeled and m.group(2).replace("\\[", "[").replace("\\]", "]").strip() == old:
            l = m.group(1) + new.replace("[", "\\[").replace("]", "\\]") + m.group(3)
            relabeled = True
        out.append(l)
    body = "\n".join(out)
    body = re.sub(r"\n{3,}", "\n\n", body)
    return Result(note.name, "retitle", "new heading", body + note.text[len(note.body):],
                  notes=[f"heading: {old[:80]} → {new[:120]}"] + (["the card takes it too"] if relabeled else []),
                  rename=True), None
