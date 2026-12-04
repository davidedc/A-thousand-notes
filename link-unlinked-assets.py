"""Link every file in a note's assets folder that the note doesn't mention.

A note's files live in assets/<note>/. Some of them are no longer linked from the note (old
exports dropped the links of attachments such as .pptx, .zip, .psd), so they are invisible in
FSNotes. Links to them are written as ![](assets/<note>/<file>) whatever the kind of file: that
is how FSNotes itself links an attached file.

- An old link whose text is the file's name and which points into an "assets/<note>/" folder
  somewhere else (file:///…/notes-vault/assets/<note>/, written before the vault moved)
  is replaced where it is. Links inside code blocks are left alone.
- A file with no such link gets a new line at the end of the note's body: above the
  "___ / created: … modified: …" footer and the tags line.

A file counts as linked when its path assets/<note>/<file> appears anywhere in the note, in any
URL encoding and any letter case (the same rule as checkMentionsOfAssetsPostAssetsDirectoryMove.py).

    python3 link-unlinked-assets.py <vault>            # dry run: lists what it would link
    python3 link-unlinked-assets.py <vault> --yes --backup <dir>

With --yes, every note it changes is first copied to <dir>, and <dir>/manifest.json lists them.
Notes are rewritten in place, so their creation date, edit date and extended attributes stay as
they were. Quit FSNotes first, and afterwards move away its cache of the vault
(~/Library/Containers/<FSNotes' app id, e.g. co.fluder.FSNotes>/Data/Library/Caches/<md5 of the vault path>.cache):
the edit dates don't change, so FSNotes would not notice the new links otherwise.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from urllib.parse import quote, unquote

TAG_LINE = re.compile(r"^#[^\s#]\S*(?:[ \t]+#[^\s#]\S*)*[ \t]*$")
OLD_LINK = re.compile(r"!?\[([^\]\n]*)\]\((file://[^)\s]*)\)")


def insert_point(lines):
    """Index before which the links go: the footer's '___' line if there is one near the end,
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


def link(prefix, name):
    """FSNotes's attachment form for any file, picture or not: ![](path). Only links written with
    "![" are attachments to FSNotes (shown as such, and trashed or deleted with their note). The
    brackets stay empty: FSNotes percent-encodes the text in them each time it saves a note."""
    return f"![]({prefix}{quote(name)})"


def plan(vault):
    changes, skipped = [], []
    assets = os.path.join(vault, "assets")
    for d in sorted(os.listdir(assets)):
        folder = os.path.join(assets, d)
        if not os.path.isdir(folder):
            continue
        files = sorted(f for f in os.listdir(folder)
                       if not f.startswith(".") and os.path.isfile(os.path.join(folder, f)))
        if not files:
            continue
        note = os.path.join(vault, d + ".md")
        if not os.path.isfile(note):
            skipped.append((d, "no note of the same name"))
            continue
        raw = open(note, "rb").read().decode("utf-8")
        plain = unquote(raw).lower()
        missing = [f for f in files if f"assets/{d}/{f}".lower() not in plain]
        if not missing:
            continue
        m = re.search(r"\]\((assets/[^)/]+/)", raw)
        prefix = m.group(1) if m and unquote(m.group(1)) == f"assets/{d}/" else f"assets/{quote(d)}/"
        replaced = []
        in_old_folder = re.compile(r"/assets/" + re.escape(d) + r"/(.*)$")

        def fix(m):
            name, t = unquote(m.group(1)), in_old_folder.search(unquote(m.group(2)))
            if name in missing and t and t.group(1) in ("", name):
                replaced.append((m.group(0), link(prefix, name)))
                return link(prefix, name)
            return m.group(0)

        lines, fence = raw.split("\n"), False
        for i, l in enumerate(lines):
            if re.match(r"^\s*```", l):
                fence = not fence
            elif not fence and "file://" in l:
                lines[i] = OLD_LINK.sub(fix, l)
        done = {unquote(new[4:-1]).rsplit("/", 1)[1] for _, new in replaced}
        added = [link(prefix, f) for f in missing if f not in done]
        if added:
            at = insert_point(lines)
            if fences_open(lines[:at]):
                skipped.append((d, "the end of the body is inside a code block"))
                continue
            before = lines[:at]
            while before and not before[-1].strip():
                before.pop()
            lines = before + [""] + added + [""] + lines[at:]
        changes.append((d, note, raw, "\n".join(lines), replaced, added))
    return changes, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vault")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--backup")
    ap.add_argument("--show", action="store_true", help="print every link it would add")
    a = ap.parse_args()
    changes, skipped = plan(a.vault)
    print(f"notes to change: {len(changes)}; old links fixed in place: {sum(len(c[4]) for c in changes)}; "
          f"links added at the end: {sum(len(c[5]) for c in changes)}; skipped: {len(skipped)}")
    for d, why in skipped[:20]:
        print(f"  skipped {d}: {why}")
    if a.show:
        for d, _, _, _, replaced, added in changes:
            print(f"{d}.md")
            for old, new in replaced:
                print(f"    fix  {old}\n      -> {new}")
            for l in added:
                print(f"    add  {l}")
    if not a.yes:
        print("dry run only: add --yes --backup <dir> to change the notes")
        return 0
    if not a.backup or os.path.exists(a.backup):
        sys.exit("--backup needs a folder that does not exist yet")
    os.makedirs(a.backup)
    manifest = {"vault": os.path.abspath(a.vault), "notes": {}}
    try:
        for d, note, raw, new, replaced, added in changes:
            shutil.copy2(note, os.path.join(a.backup, d + ".md"))
            st = os.stat(note)
            data = new.encode("utf-8")
            with open(note, "r+b") as fh:          # in place: same file, so birth time and xattrs stay
                fh.write(data)
                fh.truncate()
            os.utime(note, ns=(st.st_atime_ns, st.st_mtime_ns))
            manifest["notes"][d + ".md"] = {"before": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
                                            "after": hashlib.sha1(data).hexdigest(),
                                            "fixed": [{"old": o, "new": n} for o, n in replaced], "added": added}
    finally:
        with open(os.path.join(a.backup, "manifest.json"), "w") as fh:
            json.dump(manifest, fh, indent=1, sort_keys=True)
    print(f"changed {len(manifest['notes'])} notes; backups and manifest in {a.backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
