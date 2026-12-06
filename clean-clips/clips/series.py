"""series: picture notes saved one by one under the same heading (a gallery saved a picture at a time, 3 notes
or more, the same day) become one note: the heading, then each note's pictures with their description, in the order they were
saved. The note kept is the first saved, with its dates; the tags of all of them are kept; the others are set
aside with their folders (moved out of the vault on apply, not deleted), like merged duplicates. A picture whose
file is the same, byte for byte, as one already in the gallery is not carried twice.

Only notes saved the same day that hold nothing but pictures (with a description by Claude, or the address the
picture came from, which the gallery carries once) are merged; notes under that heading
with text of their own, and notes another note links, stay as they are. A description written for a note in
this same build (descriptions.json, "keep_title") is carried with its pictures.
"""
import json
import os
import re
from collections import defaultdict

from .common import PICTURE, VAULT, WORK, picture_path, picture_ref, sha1
from .described import LABEL, pictures as pictures_of
from .dupes import dates, split_tags
from .firstline import says_nothing

SOURCE = re.compile(r"^<?https?://\S+?>?$|^\[https?://[^\]]*\]\(https?://[^)\s]+\)$")
PIC_LINE = re.compile(r"^(?:!\[[^\]]*\]\(([^)\s]+)\)|\[!\[[^\]]*\]\(([^)\s]+)\)\]\(([^)\s]+)\))$")
MIN = 3


def only_pictures(note):
    lines = [l.strip() for l in note.body.split("\n")[1:] if l.strip()]
    return (bool(lines) and all(PIC_LINE.match(l) or l.startswith(LABEL) or SOURCE.match(l) for l in lines)
            and any(PIC_LINE.match(l) for l in lines))


def groups(notes, linked):
    by = defaultdict(list)
    for name, note in notes.items():
        h = re.sub(r"\s+", " ", note.heading or "").strip().lower()
        if h and len(h) > 3 and not says_nothing(h) and only_pictures(note) and not linked.get(name):
            by[(h, (dates(note)[0] or "")[:10])].append(name)         # saved the same day
    return {h: v for h, v in by.items() if len(v) >= MIN}


def described_later(note):
    """A description made for this note in this build (keep_title), if the note does not show one yet."""
    path = WORK / "describe" / "descriptions.json"
    if not hasattr(described_later, "d"):
        described_later.d = json.loads(path.read_text()) if path.exists() else {}
    d = described_later.d.get(note.name)
    if d and d.get("keep_title") and d.get("pics") == pictures_of(note) and LABEL not in note.body:
        return re.sub(r"\s+", " ", d["description"]).strip()
    return None


def merge(names, notes):
    ns = sorted((notes[n] for n in names), key=lambda n: (dates(n)[0] or "9999", n.name))
    base = ns[0]
    text, tags = split_tags(base.text)
    _, footer = text.rsplit("\n___\n", 1)
    added, blocks, flags, have, sources = [], [], [], [], set()
    for n in ns:
        for t in split_tags(n.text)[1]:
            if t not in tags:
                tags.append(t)
        block, carried = [], 0
        later = described_later(n)
        if later:
            block.append(f"{LABEL} {later}")
        for l in [l.strip() for l in n.body.split("\n")[1:] if l.strip()]:
            if l.startswith(LABEL):
                block.append(l)
                continue
            if SOURCE.match(l):                          # where the picture came from: once in the gallery
                if l not in sources:
                    sources.add(l)
                    block.append(l)
                continue
            m = PIC_LINE.match(l)
            ref = m.group(1) or m.group(2)
            rel = picture_path(ref)
            if not rel or not (VAULT / rel).is_file():
                block.append(l)
                continue
            digest = sha1(VAULT / rel)                    # byte for byte: minimal pictures look alike when small
            if digest in have:
                flags.append(f"the same picture again, not carried: {n.name}/{os.path.basename(rel)}")
                continue
            have.append(digest)
            if n is base:
                block.append(l)
                carried += 1
                continue
            dst = f"assets/{base.name}/{os.path.basename(rel)}"
            k = 2
            while (VAULT / dst).exists() or dst in [d for _, d in added]:
                stem, ext = os.path.splitext(os.path.basename(rel))
                dst, k = f"assets/{base.name}/{stem}-{k}{ext}", k + 1
            added.append((str(VAULT / rel), dst))
            block.append(f"![]({picture_ref(dst)})" if m.group(1) else f"[![]({picture_ref(dst)})]({m.group(3)})")
            carried += 1
        if carried:
            blocks.append("\n\n".join(block))
        elif n is not base:
            flags.append(f"{n.name}: all its pictures were already in the gallery")
    new = f"# {base.heading}\n\n" + "\n\n".join(blocks) + "\n\n___\n" + footer.strip("\n") + "\n\n" + " ".join(tags) + "\n"
    return base.name, new, added, [n.name for n in ns[1:]], [f"{len(ns)} notes saved one by one under this heading"] + flags


def check(notes, base, new, added, group):
    problems = []
    old_body, old_dates = split_tags(notes[base].text)[0].rsplit("\n___\n", 1)
    new_body, new_dates = split_tags(new)[0].rsplit("\n___\n", 1)
    if new_dates.strip() != old_dates.strip():
        problems.append("the kept note's dates changed")
    lines = {l.strip() for l in new_body.split("\n")}
    if any(l.strip() not in lines for l in old_body.split("\n") if l.strip()):
        problems.append("a line of the kept note was lost")
    tags = set(split_tags(new)[1])
    for n in group:
        if not set(split_tags(notes[n].text)[1]) <= tags:
            problems.append(f"a tag of {n} was lost")
    dsts = {d for _, d in added}
    for src, dst in added:
        if (VAULT / dst).exists() or not os.path.isfile(src):
            problems.append(f"cannot copy {src} to {dst}")
    for ref in PICTURE.findall(new):
        rel = picture_path(ref)
        if rel and not (VAULT / rel).is_file() and rel not in dsts:
            problems.append(f"links a missing file: {rel}")
    return problems


def build_plan(notes, log=print):
    linked = defaultdict(set)
    names = set(notes)
    for name, note in notes.items():
        for target in re.findall(r"\]\(([^)\s]+?)\.(?:md|markdown)\)", note.text):
            t = os.path.basename(target)
            if t in names and t != name:
                linked[t].add(name)
    out = []
    for (h, day), g in sorted(groups(notes, linked).items()):
        base, new, added, removed, flags = merge(g, notes)
        problems = check(notes, base, new, added, g)
        if problems:
            log(f"  series left as it is: {h}: {'; '.join(problems[:2])}")
            continue
        out.append((base, new, added, removed, flags, g))
    return out
