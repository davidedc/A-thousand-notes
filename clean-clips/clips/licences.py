"""licences: the standard text of a software licence, copied whole into a README under its "License" heading:
MIT's three paragraphs ("Permission is hereby granted, free of charge…"), Apache 2.0's notice ("Licensed under
the Apache License, Version 2.0…" to "…limitations under the License."), the GNU GPL's or LGPL's three
paragraphs ("This program is free software…"), and BSD's conditions ("Redistribution and use in source and
binary forms…"), when at least two of its parts are there. The standard paragraphs go and one line names the
licence in their place ("MIT License", "GNU GPL v3"),
unless a line of the section already names it ("The MIT License (MIT)", "…is under the GNU GPL v3 license.").

The rest of the section stays: who holds the copyright ("Copyright (c) 2015 Jane Doe"), what the project says
of its own terms, and any wording that differs from the standard text. Only a section under a heading such as
"License", "Licence", "Licensing" or "Copyright" is read.
"""
import re

from .common import Result
from .furniture import keep_as_is

HEAD = re.compile(r"(?i)^(#{1,6})\s*\**\s*(?:license|licence|licensing|copyright(?: (?:and|&) licen[cs]e)?)\s*\**\s*:?\s*$")

# (licence, the first words of each of its standard paragraphs, the words that end its last one)
TEXTS = [
    ("MIT License", [r"permission is hereby granted, free of charge", r"the above copyright notice and this permission notice",
                     r"the software is provided ['\"]as is['\"]"], None),
    ("Apache License, Version 2.0", [r"licensed under the apache license, version 2\.0", r"you may not use this file except",
                                     r"you may obtain a copy of the license at", r"https?://www\.apache\.org/licenses/license-2\.0",
                                     r"\[?https?://www\.apache\.org/licenses/license-2\.0", r"unless required by applicable law",
                                     r"distributed under the license is distributed", r"without warranties or conditions",
                                     r"see the license for the specific language", r"limitations under the license"], None),
    ("GNU GPL", [r"[\w.+\- ]{1,40} is free (?:software|documentation)[:;,] you can redistribute",
                 r"[\w.+\- ]{1,40} is distributed in the hope that it will be useful",
                 r"you should have received a copy of the gnu"], None),
    ("BSD License", [r"redistribution and use in source and binary forms", r"(?:\d+\.\s*|[*-]\s*)?redistributions of source code must",
                     r"(?:\d+\.\s*|[*-]\s*)?redistributions in binary form must", r"(?:\d+\.\s*|[*-]\s*)?neither the name of",
                     r"this software is provided by the copyright holders"], None),
]
NAMES = {"MIT License": r"\bmit\b", "Apache License, Version 2.0": r"\bapache\b", "GNU GPL": r"\b(?:gnu|gpl|lgpl)\b",
         "GNU AGPL": r"\b(?:gnu|agpl|affero)\b", "GNU LGPL": r"\b(?:gnu|lgpl)\b", "BSD License": r"\bbsd\b"}


def level(s):
    return len(s) - len(s.lstrip("#")) if s.startswith("#") else 0


def standard(line):
    """The licence whose standard paragraph this line opens, or None."""
    t = re.sub(r"[*_`]", "", line).strip().lower()
    for name, starts, _ in TEXTS:
        if any(re.match(s, t) for s in starts):
            return name
    return None


def sections(lines):
    out, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        s = l.strip()
        if code or not HEAD.match(s):
            continue
        lv, j = level(s), i + 1
        while j < len(lines):
            t = lines[j].strip()
            if t.startswith("#") and level(t) <= lv:
                break
            j += 1
        out.append((i, j))
    return out


def changes(note):
    """[(heading index, licence, [indices of the standard text's lines], the line put in their place or None)]"""
    lines = note.body.split("\n")
    found = []
    for i, j in sections(lines):
        drop, name, k = [], None, i + 1
        while k < j:
            lic = standard(lines[k])
            if not lic or (name and lic != name):
                k += 1
                continue
            block = [k]                                # the paragraph runs to the next blank line
            k += 1
            while k < j and lines[k].strip() and not lines[k].lstrip().startswith("```") and not standard(lines[k]):
                block.append(k)
                k += 1
            text = " ".join(lines[x] for x in block).lower()
            if lic == "GNU GPL" and "gnu" not in text:
                continue                               # "free software" under some other licence
            name = lic
            drop += block
        joined = " ".join(re.sub(r"[*_`]", "", lines[x]).strip() for x in drop).lower()
        parts = {k for nm, starts, _ in TEXTS if nm == name for k, st in enumerate(starts) if re.search(st, joined)}
        if len(parts) < 2:
            continue                                   # one sentence alike, not the licence's text
        text = " ".join(lines[x] for x in drop).lower()
        if name == "GNU GPL":
            name = ("GNU AGPL" if "affero" in text else "GNU LGPL" if re.search(r"lesser|library general", text) else "GNU GPL")
            v = re.search(r"version (2\.1|2|3)\b", text)
            name += f" v{v.group(1)}" if v else ""
        rest = " ".join(lines[x] for x in range(i, j) if x not in drop).lower()
        named = re.search(NAMES[name.split(" v")[0] if name.startswith("GNU") else name], rest) or (
            name.startswith("GNU") and "general public license" in rest)
        found.append((i, name, drop, None if named else name))
    return lines, found


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = note.body.lower()
    return any(w in b for w in ("permission is hereby granted", "apache license", "is free software", "free documentation",
                                "redistribution and use")) and bool(changes(note)[1])


def extract(note):
    lines, found = changes(note)
    if not found:
        return None, "nothing to change"
    first = {drop[0]: put for _, _, drop, put in found}
    gone = {k for _, _, drop, _ in found for k in drop}
    out = []
    for k, l in enumerate(lines):
        if k in first and first[k]:
            out.append(first[k])
        if k in gone:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in gone:
            continue
        out.append(l)
    n = sum(len(d) for _, _, d, _ in found)
    return Result(note.name, "licences", ", ".join(sorted({name for _, name, _, _ in found})) + f": {n} lines",
                  "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{lines[i].strip()} — {name}: {len(drop)} lines of its standard text"
                         + (f', "{put}" in their place' if put else "") for i, name, drop, put in found]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a licence's standard text", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
