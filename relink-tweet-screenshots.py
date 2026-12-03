"""Show each tweet note's screenshot again.

download-tweet.js saved a screenshot of every tweet next to the note, as
assets/<note>/note-tweet-<number>-screenshot.png, and linked it at the end of the note. In the
vault those links were later lost, so the screenshots were invisible (and FSNotes would leave them
behind when a note is deleted). This puts the link back, as a picture at the end of the note's
body: above the "___ / created: … modified: …" footer and the tags line.

    python3 relink-tweet-screenshots.py <vault>            # dry run: lists what it would change
    python3 relink-tweet-screenshots.py <vault> --yes --backup <dir>

With --yes, every note it changes is first copied to <dir>, and <dir>/manifest.json lists them.
Notes are rewritten in place, so their creation date, edit date and extended attributes stay as
they were. Quit FSNotes first, and afterwards move away its cache of the vault
(~/Library/Containers/co.fluder.FSNotes/Data/Library/Caches/<md5 of the vault path>.cache):
the edit dates don't change, so FSNotes would not notice the new picture otherwise.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from urllib.parse import quote, unquote

SHOT = re.compile(r"^note-tweet-\d+-screenshot\.png$")
TAG_LINE = re.compile(r"^#[^\s#]\S*(?:[ \t]+#[^\s#]\S*)*[ \t]*$")


def insert_point(lines):
    """Index before which the picture goes: the footer's '___' line if there is one near the end,
    else the tags line, else the end. Trailing blank lines before that point are skipped over."""
    end = len(lines)
    while end > 0 and not lines[end - 1].strip():
        end -= 1
    if end > 0 and TAG_LINE.match(lines[end - 1]):
        end -= 1
        while end > 0 and not lines[end - 1].strip():
            end -= 1
    for i in range(end - 1, max(end - 6, -1), -1):
        if lines[i].strip() == "___" and i + 1 < len(lines) and lines[i + 1].startswith("created:"):
            return i
    return end


def fences_open(lines):
    return sum(1 for l in lines if re.match(r"^\s*```", l)) % 2 == 1


def plan(vault):
    changes, skipped = [], []
    assets = os.path.join(vault, "assets")
    for d in sorted(os.listdir(assets)):
        shots = sorted(f for f in os.listdir(os.path.join(assets, d)) if SHOT.match(f)) \
            if os.path.isdir(os.path.join(assets, d)) else []
        if not shots:
            continue
        note = os.path.join(vault, d + ".md")
        if not os.path.isfile(note):
            skipped.append((d, "no note of the same name"))
            continue
        raw = open(note, "rb").read().decode("utf-8")
        plain = unquote(raw)
        missing = [s for s in shots if s not in plain]
        if not missing:
            continue
        lines = raw.split("\n")
        at = insert_point(lines)
        if fences_open(lines[:at]):
            skipped.append((d, "the end of the body is inside a code block"))
            continue
        m = re.search(r"\]\((assets/[^)/]+/)", raw)
        prefix = m.group(1) if m and unquote(m.group(1)) == f"assets/{d}/" else f"assets/{quote(d)}/"
        pics = [f"![]({prefix}{s})" for s in missing]
        before = lines[:at]
        while before and not before[-1].strip():
            before.pop()
        new = "\n".join(before + [""] + pics + [""] + lines[at:])
        changes.append((d, note, raw, new, pics))
    return changes, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vault")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--backup")
    a = ap.parse_args()
    changes, skipped = plan(a.vault)
    print(f"notes to change: {len(changes)}; pictures to link: {sum(len(c[4]) for c in changes)}; skipped: {len(skipped)}")
    for d, why in skipped[:20]:
        print(f"  skipped {d}: {why}")
    if not a.yes:
        print("dry run only: add --yes --backup <dir> to change the notes")
        return 0
    if not a.backup or os.path.exists(a.backup):
        sys.exit("--backup needs a folder that does not exist yet")
    os.makedirs(a.backup)
    manifest = {"vault": os.path.abspath(a.vault), "notes": {}}
    try:
        for d, note, raw, new, pics in changes:
            shutil.copy2(note, os.path.join(a.backup, d + ".md"))
            st = os.stat(note)
            data = new.encode("utf-8")
            with open(note, "r+b") as fh:          # in place: same file, so birth time and xattrs stay
                fh.write(data)
                fh.truncate()
            os.utime(note, ns=(st.st_atime_ns, st.st_mtime_ns))
            manifest["notes"][d + ".md"] = {"before": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
                                            "after": hashlib.sha1(data).hexdigest(), "linked": pics}
    finally:
        with open(os.path.join(a.backup, "manifest.json"), "w") as fh:
            json.dump(manifest, fh, indent=1, sort_keys=True)
    print(f"changed {len(manifest['notes'])} notes; backups and manifest in {a.backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
