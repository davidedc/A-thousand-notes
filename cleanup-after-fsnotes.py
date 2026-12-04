"""Tidy the vault after notes were deleted, restored, renamed or created in FSNotes.

The vault keeps every note's files in its own folder, assets/<note>/. What FSNotes 7.6.2 does
instead (read in its source, and tested on this vault in December 2026):

- Delete moves the note into FSNotes' Trash folder (see below for where it is). It
  moves each file the note shows as an attachment, i.e. linked as ![](…), into the Trash's i/
  (pictures) or files/ (anything else), keeping its name unless the name is taken there, in which
  case the file gets a random one. It does not update the note's links: in the Trash the note's
  pictures are broken, Empty Trash can't find those files to delete them, and a restore can't bring
  them back. In the vault it leaves the note's assets/<note>/ folder, with any file it didn't take
  (files linked as [](…), or not linked).
- Restore moves the note's attachments into the vault's own i/ and files/, again without updating
  the links (only plain [](…) links are updated).
- Both sometimes copy a picture instead of moving it, leaving a copy behind: FSNotes copies a
  picture that a note of the folder shows, and counts the note being moved among them once its
  pictures have been displayed.
- New notes are saved as <name>.markdown unless Settings → General → default extension is .md, and
  a picture pasted into a note goes into the vault's i/.

A build of FSNotes with the fixes for glushchenko/fsnotes#2059 and #2060 does update the ![](…)
links when it moves the files (to i/… and files/… in the Trash, or in the vault after a restore), and
moves a picture rather than copying it. The steps below then have less to do: a trashed note's links
already work, and only the files FSNotes left in the vault are gathered next to it.

FSNotes' Trash is <storage folder>/Trash when the vault is FSNotes' storage folder; the script uses
<vault>/Trash when it exists. With the vault added as an extra folder to FSNotes from the App Store,
the Trash is in iCloud Drive (FSNOTES_ICLOUD_TRASH below), which the script uses otherwise.

What this script does:

1. Deleted notes. For a folder assets/<d>/ whose note is no longer in the vault and that no vault
   note links into, it finds the note in FSNotes' Trash (<d>.md, or <d>_N.md when the Trash already
   held a <d>.md) and gathers the note's files into the Trash's own assets/<note>/ folder, under
   their own names: the ones FSNotes moved into i/ and files/ (recognised by size and modification
   time, which a move keeps, or else by name) and the ones it left in the vault. The trashed note's
   links then work again, Empty Trash deletes the files with the note, and a restore takes them
   back. A file the note doesn't link as ![](…) gets such a link at the end of the note (Empty Trash
   deletes only those). Then the vault's empty folder is removed. If the note is neither in the
   vault nor in FSNotes' Trash, the folder goes to the macOS Trash.
2. Renamed notes. A folder assets/<d>/ without its note, that one vault note links into (and whose
   note isn't in FSNotes' Trash): its files move into that note's own folder, and the links follow.
3. Restored notes, and pictures pasted in FSNotes. A note's links to files in the vault's i/ or
   files/, or to a file of assets/ that isn't there because a restore put it in i/ or files/: the
   files move into the note's own folder (one copy per note if several link the same file), and the
   links follow. Then the empty i/ and files/ are removed.
4. Notes saved as <name>.markdown are renamed <name>.md, as the vault's scripts expect.
5. FSNotes' Trash: a copy FSNotes left behind, byte-identical to a file a note keeps, goes into the
   backup folder (see below); folders of the Trash's assets/ left empty by a restore or by Empty
   Trash are removed; files no trashed note links are reported.
6. Reports, changing nothing: notes linking to a note now in FSNotes' Trash; files in a note's
   folder that the note doesn't link (FSNotes keeps a picture's file when you delete the picture
   from the text); links FSNotes can't follow when it moves their file.

    python3 cleanup-after-fsnotes.py <vault>          # checks only: says what it would do
    python3 cleanup-after-fsnotes.py <vault> --yes    # does it. Quit FSNotes first

Next to the vault, vault-cleanup/ holds assets-index.json.gz, the size and modification time of
every file in assets/ (the vault's and the Trash's), refreshed on every run: that is how a file
FSNotes moved under a random name is recognised. With --yes, every note the script rewrites is
first copied into vault-cleanup/<date-time>/, whose manifest.json lists every move. A note it
rewrites keeps its dates, except that its edit date moves one second later: FSNotes then reads it
again, and the note keeps its place when notes are sorted by date.
"""
import argparse
import collections
import datetime
import filecmp
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import quote, unquote

FSNOTES_ICLOUD_TRASH = os.path.expanduser("~/Library/Mobile Documents/iCloud~co~fluder~fsnotes/Documents/Trash")
NOTE_EXTS = (".md", ".markdown")
TARGET = re.compile(r"\]\(((?:[^()\n]|\([^()\n]*\))+)\)")      # the target of a link or picture
ATTACHMENT = re.compile(r"!\[[^\]\n]*\]\(((?:[^()\n]|\([^()\n]*\))+)\)")
TAG_LINE = re.compile(r"^#[^\s#]\S*(?:[ \t]+#[^\s#]\S*)*[ \t]*$")


def fs_quote(path):
    """A path encoded as FSNotes writes it (Swift's .urlPathAllowed)."""
    return quote(path, safe="!$&'()*+,-./:;=@_~")


def targets(text, pattern=TARGET):
    return {unquote(m.group(1).strip()) for m in pattern.finditer(text)}


def is_local(p):
    return "://" not in p and not p.startswith(("#", "mailto:", "/"))


def retarget(text, new_path):
    """Rewrite each link whose decoded target new_path() maps to a new path."""
    def sub(m):
        new = new_path(unquote(m.group(1).strip()))
        return m.group(0) if new is None else "](" + fs_quote(new) + ")"
    return TARGET.sub(sub, text)


def insert_point(lines):
    """Where added links go: above the footer's '___' if there is one, else above the tags line."""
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


def append_links(text, links):
    lines = text.split("\n")
    at = insert_point(lines)
    before = lines[:at]
    while before and not before[-1].strip():
        before.pop()
    return "\n".join(before + [""] + links + [""] + lines[at:])


def entries(folder):
    return [e for e in sorted(os.listdir(folder)) if e != ".DS_Store"] if os.path.isdir(folder) else []


def size_and_time(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def fsnotes_running():
    return subprocess.run(["pgrep", "-x", "FSNotes"], capture_output=True).returncode == 0


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


class Index:
    """Size and modification time of every file under assets/ (vault and Trash), from the last run."""

    def __init__(self, path):
        self.path = path
        self.old = {}
        if os.path.exists(path):
            with gzip.open(path, "rt") as fh:
                self.old = json.load(fh)

    def get(self, key):
        return self.old.get(key)

    @staticmethod
    def scan(roots):
        now = {}
        for label, root in roots:
            for d in entries(os.path.join(root, "assets")):
                folder = os.path.join(root, "assets", d)
                if d.startswith(".") or not os.path.isdir(folder):
                    continue
                for e in entries(folder):
                    p = os.path.join(folder, e)
                    if os.path.isfile(p):
                        now[f"{label}/assets/{d}/{e}"] = size_and_time(p)
        return now

    def save(self, roots, keep_old):
        data = dict(self.old) if keep_old else {}
        data.update(self.scan(roots))
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with gzip.open(self.path, "wt") as fh:
            json.dump(data, fh)
        return len(data)


class Run:
    def __init__(self, vault, trash, do, backup, exts, index):
        self.vault, self.trash, self.do, self.backup, self.exts, self.index = vault, trash, do, backup, exts, index
        self.manifest = {"vault": vault, "trash": trash, "moved": [], "rewritten": [], "removed": []}
        self.planned = collections.defaultdict(set)     # names taken in a folder by planned moves
        self.claimed = set()                            # files already given to a note in this run
        self.gathered = []                              # where the files gathered for trashed notes are now
        self.adopted = {}                               # vault/assets/<note>/<file> -> where that file is now
        self.pool_cache = {}
        self.found = 0

    def set_aside(self, path, twin):
        """A byte-identical copy FSNotes left behind: into the backup folder, not deleted."""
        if not self.do:
            return
        root = self.trash if path.startswith(self.trash + os.sep) else self.vault
        dst = os.path.join(self.backup, "copies", "trash" if root == self.trash else "vault", os.path.relpath(path, root))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(path, dst)
        self.manifest["moved"].append({"from": path, "to": dst, "copied": False, "identical_to": twin})

    def note_path(self, name):
        return os.path.join(self.vault, name + self.exts.get(name, ".md"))

    def free_name(self, folder, name):
        base, ext = os.path.splitext(name)
        new, i = name, 2
        while os.path.exists(os.path.join(folder, new)) or new in self.planned[folder]:
            new, i = f"{base} {i}{ext}", i + 1
        self.planned[folder].add(new)
        return new

    def find_moved(self, name, known, pools):
        """A file FSNotes moved into one of the pools (i/ and files/): the one with the size and
        modification time recorded for it if known, else the one with its name."""
        files = []
        for pool in pools:
            if pool not in self.pool_cache:
                self.pool_cache[pool] = {os.path.join(pool, e): size_and_time(os.path.join(pool, e))
                                         for e in entries(pool) if os.path.isfile(os.path.join(pool, e))}
            files += [(p, st) for p, st in self.pool_cache[pool].items() if p not in self.claimed]
        if known:
            hits = sorted((os.path.basename(p) != name, p) for p, st in files if st == known)
            found = hits[0][1] if hits else None
        else:
            found = next((p for p, _ in files if os.path.basename(p) == name), None)
        if found:
            self.claimed.add(found)
        return found

    def move(self, src, dst, copy=False):
        if not self.do:
            return
        folder = os.path.dirname(dst)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        if copy:
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
        else:
            shutil.move(src, dst)
        self.manifest["moved"].append({"from": src, "to": dst, "copied": copy})

    def write_note(self, path, text):
        if not self.do:
            return
        where = "trash" if os.path.dirname(path) == self.trash else "vault"
        keep = os.path.join(self.backup, where, os.path.basename(path))
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        if not os.path.exists(keep):
            shutil.copy2(path, keep)
        st = os.stat(path)
        with open(path, "r+b") as fh:       # in place: same file, so its creation date and xattrs stay
            fh.write(text.encode("utf-8"))
            fh.truncate()
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
        self.manifest["rewritten"].append({"note": path, "backup": keep})

    def remove_folder(self, folder):
        if not self.do:
            return
        if os.path.exists(os.path.join(folder, ".DS_Store")):
            os.remove(os.path.join(folder, ".DS_Store"))
        os.rmdir(folder)
        self.manifest["removed"].append(folder)

    def to_macos_trash(self, folder):
        if not self.do:
            return
        r = subprocess.run(["osascript", "-e", f'tell application "Finder" to delete (POSIX file "{folder}" as alias)'],
                           capture_output=True, text=True)
        if r.returncode:
            print(f"    could not move it to the macOS Trash: {r.stderr.strip()}")
        else:
            self.manifest["moved"].append({"from": folder, "to": "macOS Trash", "copied": False})


def trash_notes(trash):
    """{stem: file name} of the notes in FSNotes' Trash."""
    out = {}
    for f in entries(trash):
        stem, ext = os.path.splitext(f)
        if ext in NOTE_EXTS and os.path.isfile(os.path.join(trash, f)):
            out[stem] = f
    return out


def find_in_trash(trash, d):
    """The trashed note for folder d: <d>.md, or <d>_N.md / '<time> <d>.md' (FSNotes' names when
    the Trash already held one). Several: the one moved there last."""
    pat = re.compile(r"(?:\d+ )?" + re.escape(d) + r"(?:_\d+)?\.(?:md|markdown)")
    found = [os.path.join(trash, f) for f in entries(trash) if pat.fullmatch(f)]
    found.sort(key=lambda p: os.stat(p).st_ctime, reverse=True)
    return (found[0] if found else None), found


def deleted_and_renamed(run, notes, lower):
    assets = os.path.join(run.vault, "assets")
    linkers = collections.defaultdict(set)
    for name, text in notes.items():
        for t in targets(text):
            parts = t.split("/")
            if parts[0] == "assets" and len(parts) >= 3:
                linkers[parts[1].lower()].add(name)
    gone = []
    for d in entries(assets):
        folder = os.path.join(assets, d)
        if d.startswith(".") or not os.path.isdir(folder) or d.lower() in lower:
            continue
        run.found += 1
        users = sorted(linkers.get(d.lower(), set()))
        tnote = find_in_trash(run.trash, d)[0]
        if users and (len(users) > 1 or tnote):
            print(f"- assets/{d}/: its note {d}.md is gone, and {', '.join(u + '.md' for u in users[:3])}"
                  f"{'…' if len(users) > 3 else ''} link into it. Left alone: decide which note its files belong to.")
        elif users:
            renamed(run, d, users[0], notes)
        else:
            gone.append((os.stat(tnote).st_ctime if tnote else 0, d))
    for _, d in sorted(gone):            # in the order they were deleted: FSNotes kept the first one's file names
        deleted(run, d)


def renamed(run, d, x, notes):
    assets = os.path.join(run.vault, "assets")
    print(f"- assets/{d}/: its note {d}.md is gone, but {os.path.basename(run.note_path(x))} links into it "
          f"(a renamed note?). Its files move to assets/{x}/ and the links follow.")
    moves = {e: run.free_name(os.path.join(assets, x), e) for e in entries(os.path.join(assets, d))}
    for e, new in moves.items():
        run.move(os.path.join(assets, d, e), os.path.join(assets, x, new))

    def new_path(p):
        head = p[len(f"assets/{d}/"):].split("/")[0] if p.startswith(f"assets/{d}/") else None
        return f"assets/{x}/{moves[head]}" + p[len(f"assets/{d}/{head}"):] if head in moves else None
    text = retarget(notes[x], new_path)
    run.write_note(run.note_path(x), text)
    notes[x] = text
    run.remove_folder(os.path.join(assets, d))


def deleted(run, d):
    folder = os.path.join(run.vault, "assets", d)
    left = entries(folder)
    tnote, all_found = find_in_trash(run.trash, d)
    if tnote is None:
        if left:
            print(f"- assets/{d}/: its note {d}.md is in neither the vault nor FSNotes' Trash. "
                  f"The folder ({len(left)} files: {', '.join(left[:3])}{'…' if len(left) > 3 else ''}) goes to the macOS Trash.")
            run.to_macos_trash(folder)
        else:
            print(f"- assets/{d}/: its note {d}.md is in neither the vault nor FSNotes' Trash; the folder is empty and is removed.")
            run.remove_folder(folder)
        return
    name = os.path.basename(tnote)
    s = os.path.splitext(name)[0]
    dest = os.path.join(run.trash, "assets", s)
    text = read(tnote)
    pools = [os.path.join(run.trash, "i"), os.path.join(run.trash, "files")]
    plan = {}                                   # file name in the note's links -> (where it is now, name in dest)
    for e in left:
        plan[e] = (os.path.join(folder, e), run.free_name(dest, e))
    lost = []
    for p in sorted(targets(text)):
        if not p.startswith(f"assets/{d}/"):
            continue
        head = p[len(f"assets/{d}/"):].split("/")[0]
        if head in plan or (s == d and os.path.exists(os.path.join(dest, head))):
            continue
        src = run.find_moved(head, run.index.get(f"vault/assets/{d}/{head}"), pools)
        if src:
            plan[head] = (src, run.free_name(dest, head))
        else:
            lost.append(head)

    def new_path(p):
        head = p[len(f"assets/{d}/"):].split("/")[0] if p.startswith(f"assets/{d}/") else None
        return f"assets/{s}/{plan[head][1]}" + p[len(f"assets/{d}/{head}"):] if head in plan else None
    new = retarget(text, new_path)
    attached = targets(new, ATTACHMENT)
    extra = [f"assets/{s}/{n}" for _, n in plan.values() if f"assets/{s}/{n}" not in attached]
    if extra:
        new = append_links(new, [f"![]({fs_quote(p)})" for p in extra])
    taken = sum(1 for src, _ in plan.values() if not src.startswith(folder + os.sep))
    also = f" (FSNotes' Trash has {len(all_found)} notes of that name: using the last one deleted)" if len(all_found) > 1 else ""
    print(f"- {d}.md was deleted in FSNotes (now {name} in its Trash){also}. Its files are gathered next to it, in the "
          f"Trash's assets/{s}/: {taken} that FSNotes moved into i/ or files/, and {len(left)} it left in the vault."
          + (f" {len(extra)} {'gets' if len(extra) == 1 else 'get'} an ![](…) link at the end of the note, so that Empty "
             f"Trash deletes {'it' if len(extra) == 1 else 'them'}." if extra else "")
          + " Then the empty vault folder is removed.")
    for head, (src, n) in sorted(plan.items())[:12]:
        where = f"vault/assets/{d}/{head}" if src.startswith(folder + os.sep) else "Trash/" + os.path.relpath(src, run.trash)
        print(f"      {where}  ->  Trash/assets/{s}/{n}")
    if lost:
        print(f"    Not found anywhere, so their links stay broken: {', '.join(lost[:5])}{'…' if len(lost) > 5 else ''}")
    for src, n in plan.values():
        run.move(src, os.path.join(dest, n))
        run.gathered.append(os.path.join(dest, n) if run.do else src)
    if new != text:
        run.write_note(tnote, new)
    run.remove_folder(folder)


def adopt(run, notes):
    """Restored notes and pasted pictures: put the files a note links into its own folder."""
    vault, assets = run.vault, os.path.join(run.vault, "assets")
    pools = [os.path.join(vault, "i"), os.path.join(vault, "files")]
    if not any(os.path.isdir(p) for p in pools):
        return
    wants = collections.defaultdict(dict)      # note -> {linked path: file now}
    users = collections.defaultdict(set)
    for name, text in sorted(notes.items()):
        for p in sorted(targets(text)):
            if not is_local(p):
                continue
            parts = p.split("/")
            src = None
            if parts[0] in ("i", "files") and os.path.isfile(os.path.join(vault, p)):
                src = os.path.join(vault, p)
            elif parts[0] == "assets" and len(parts) == 3 and not os.path.exists(os.path.join(vault, p)):
                known = run.index.get(f"trash/{p}") or run.index.get(f"vault/{p}")
                src = run.find_moved(parts[2], known, pools)
            if src:
                wants[name][p] = src
                users[src].add(name)
    left_for = collections.Counter()
    for name, m in sorted(wants.items()):
        run.found += 1
        moves, dest_for = {}, {}
        for p, src in sorted(m.items()):       # assets/… before files/… and i/…: the file keeps its own name
            if src not in dest_for:            # two links to one file (a restore rewrites only plain links)
                new = f"assets/{name}/{run.free_name(os.path.join(assets, name), os.path.basename(p))}"
                dest_for[src] = new
                left_for[src] += 1
                run.move(src, os.path.join(vault, new), copy=left_for[src] < len(users[src]))
                run.adopted[os.path.join(vault, new)] = src
            moves[p] = dest_for[src]
        n = f"{len(dest_for)} file{'s' if len(dest_for) > 1 else ''}"
        print(f"- {os.path.basename(run.note_path(name))} links {n} that FSNotes put in the vault's i/ or files/ (a "
              f"restore, or pasted in FSNotes). {'They move' if len(dest_for) > 1 else 'It moves'} to assets/{name}/ and the links follow.")
        for src, new in sorted(dest_for.items())[:12]:
            print(f"      vault/{os.path.relpath(src, vault)}  ->  vault/{new}")
        text = retarget(notes[name], moves.get)
        if text != notes[name]:
            run.write_note(run.note_path(name), text)
            notes[name] = text
    for pool in pools:
        if not os.path.isdir(pool):
            continue
        rest = [e for e in entries(pool) if os.path.join(pool, e) not in users]
        run.found += 1
        if rest:
            print(f"- the vault's {os.path.basename(pool)}/ holds {len(rest)} files no note links "
                  f"({', '.join(rest[:3])}{'…' if len(rest) > 3 else ''}): left alone.")
        else:
            print(f"- the vault's {os.path.basename(pool)}/ folder is then empty and is removed.")
            run.remove_folder(pool)


def extensions(run):
    for name, ext in sorted(run.exts.items()):
        if ext == ".md":
            continue
        run.found += 1
        if os.path.exists(os.path.join(run.vault, name + ".md")):
            print(f"- {name}{ext}: FSNotes saved it as {ext}, and {name}.md exists too. Left alone.")
            continue
        print(f"- {name}{ext}: FSNotes saved it as {ext}; renamed {name}.md (same file, dates kept).")
        if run.do:
            os.rename(run.note_path(name), os.path.join(run.vault, name + ".md"))
            run.manifest["moved"].append({"from": run.note_path(name), "to": os.path.join(run.vault, name + ".md"), "copied": False})
            run.exts[name] = ".md"


def same_file(a, b):
    return os.path.isfile(a) and os.path.isfile(b) and os.path.getsize(a) == os.path.getsize(b) \
        and filecmp.cmp(a, b, shallow=False)


def trash_housekeeping(run):
    """FSNotes' Trash: folders of its assets/ whose note left the Trash (restored, or Empty Trash), copies
    FSNotes made instead of moving a file, and files no trashed note links."""
    tn = trash_notes(run.trash)
    linked = set()
    for f in tn.values():
        linked |= {os.path.normpath(os.path.join(run.trash, p)) for p in targets(read(os.path.join(run.trash, f))) if is_local(p)}
    stray = []
    for d in entries(os.path.join(run.trash, "assets")):
        folder = os.path.join(run.trash, "assets", d)
        if not os.path.isdir(folder) or d in tn:
            continue
        copies, others = [], []
        for e in entries(folder):
            kept = os.path.join(run.vault, "assets", d, e)
            kept = kept if os.path.exists(kept) else run.adopted.get(kept)
            (copies if kept and same_file(os.path.join(folder, e), kept) else others).append((e, kept))
        run.found += 1
        if copies:
            one = len(copies) == 1
            print(f"- the Trash's assets/{d}/ holds {len(copies)} cop{'y' if one else 'ies'} of {'a file' if one else 'files'} "
                  f"that {d}.md, back in the vault, has too (FSNotes copied rather than moved {'it' if one else 'them'} "
                  f"when restoring the note): {'it goes' if one else 'they go'} to the backup folder.")
            for e, kept in copies:
                run.set_aside(os.path.join(folder, e), kept)
        if others:
            stray += [f"assets/{d}/{e}" for e, _ in others]
            print(f"- the Trash's assets/{d}/ holds {len(others)} files, and {d}.md is no longer in the Trash: left alone (listed below).")
        else:
            print(f"- the Trash's assets/{d}/ is then empty, and its note is no longer in the Trash: removed.")
            run.remove_folder(folder)
    kept = collections.defaultdict(list)       # size -> files the trashed notes keep
    for p in run.gathered + [os.path.join(run.trash, "assets", d, e) for d in tn
                             for e in entries(os.path.join(run.trash, "assets", d))]:
        if os.path.isfile(p):
            kept[os.path.getsize(p)].append(p)
    for sub in ("i", "files"):
        for e in entries(os.path.join(run.trash, sub)):
            p = os.path.join(run.trash, sub, e)
            if p in linked or p in run.claimed or not os.path.isfile(p):
                continue
            twin = next((k for k in kept[os.path.getsize(p)] if k != p and same_file(p, k)), None)
            if twin:
                run.found += 1
                print(f"- the Trash's {sub}/{e} is a copy of {os.path.relpath(twin, run.trash) if twin.startswith(run.trash) else twin}, "
                      f"which a trashed note keeps (FSNotes copied rather than moved it): it goes to the backup folder.")
                run.set_aside(p, twin)
            else:
                stray.append(f"{sub}/{e}")
    for d in tn:
        stray += [f"assets/{d}/{e}" for e in entries(os.path.join(run.trash, "assets", d))
                  if os.path.join(run.trash, "assets", d, e) not in linked]
    return stray


def reports(run, notes, lower, stray):
    tn = trash_notes(run.trash)
    trash_names = {}
    for stem, f in tn.items():
        trash_names[stem.lower()] = f
        trash_names[re.sub(r"^\d+ |_\d+$", "", stem).lower()] = f
    to_trash, missing = [], 0
    for name, text in sorted(notes.items()):
        for t in targets(text):
            if not t.endswith(NOTE_EXTS) or "/" in t or not is_local(t):
                continue
            other = os.path.splitext(t)[0].lower()
            if other in lower:
                continue
            if other in trash_names:
                to_trash.append(f"{name}.md links to {t}, which is in FSNotes' Trash ({trash_names[other]})")
            else:
                missing += 1
    if to_trash:
        print(f"\nNotes linking to a note now in FSNotes' Trash ({len(to_trash)}): restore it, or edit these links.")
        for l in to_trash[:30]:
            print(f"  {l}")

    unlinked = []
    assets = os.path.join(run.vault, "assets")
    for d in entries(assets):
        folder = os.path.join(assets, d)
        if d.startswith(".") or not os.path.isdir(folder) or d.lower() not in lower:
            continue
        plain = unquote(notes[lower[d.lower()]]).lower()
        unlinked += [f"{d}/{e}" for e in entries(folder) if f"assets/{d}/{e}".lower() not in plain]
    if unlinked:
        print(f"\nFiles in a note's folder that the note doesn't link ({len(unlinked)}). FSNotes doesn't show them and "
              f"won't take them when the note is deleted. Link them (link-unlinked-assets.py) or delete them:")
        for u in unlinked[:30]:
            print(f"  assets/{u}")
    if stray:
        print(f"\nFiles in FSNotes' Trash that no trashed note links ({len(stray)}), so Empty Trash won't delete them:")
        for s in stray[:30]:
            print(f"  Trash/{s}")

    odd = [(n, m.group(1)) for n, text in notes.items() for m in ATTACHMENT.finditer(text)
           if m.group(1).strip().startswith("assets/") and m.group(1).strip() != fs_quote(unquote(m.group(1).strip()))]
    print("\nChecks:")
    print(f"  links to notes in FSNotes' Trash: {len(to_trash)}")
    print(f"  links to notes that exist nowhere (vault or Trash): {missing}")
    print(f"  files in a note's folder that the note doesn't link: {len(unlinked)}")
    print(f"  files in FSNotes' Trash that no trashed note links: {len(stray)}")
    print(f"  ![](assets/…) links written in a form FSNotes doesn't expect: {len(odd)}"
          + (f", e.g. {odd[0][0]}.md: {odd[0][1][:80]}" if odd else ""))


def main():
    ap = argparse.ArgumentParser(description="Tidy the vault after notes were deleted, restored, renamed or created in FSNotes.")
    ap.add_argument("vault")
    ap.add_argument("--yes", action="store_true", help="do it (FSNotes must be quit)")
    ap.add_argument("--trash", help="FSNotes' Trash folder (default: <vault>/Trash if it exists, else FSNotes' "
                                    "Trash in iCloud Drive)")
    ap.add_argument("--state", help="folder for the file index and the backups (default: vault-cleanup/ next to the vault)")
    a = ap.parse_args()
    vault = os.path.abspath(a.vault)
    in_vault = os.path.join(vault, "Trash")
    trash = os.path.abspath(a.trash or (in_vault if os.path.isdir(in_vault) else FSNOTES_ICLOUD_TRASH))
    if a.yes and fsnotes_running():
        sys.exit("Quit FSNotes first: it would react to the files moving (and FSNotes 7.6.2 turns new folders "
                 "in assets/ into sidebar folders, glushchenko/fsnotes#2058). Reopen it afterwards.")
    if not os.path.isdir(trash):
        sys.exit(f"FSNotes' Trash folder not found ({trash}): pass --trash.")
    state = os.path.abspath(a.state or os.path.join(os.path.dirname(vault), "vault-cleanup"))
    backup = os.path.join(state, datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S"))
    notes, exts = {}, {}
    for f in sorted(os.listdir(vault), key=lambda f: not f.endswith(".md")):    # .md first
        stem, ext = os.path.splitext(f)
        if ext in NOTE_EXTS and stem not in notes:
            notes[stem], exts[stem] = read(os.path.join(vault, f)), ext
    lower = {n.lower(): n for n in notes}
    index = Index(os.path.join(state, "assets-index.json.gz"))
    run = Run(vault, trash, a.yes, backup, exts, index)
    print(f"{len(notes)} notes in {vault}\n")
    try:
        deleted_and_renamed(run, notes, lower)
        adopt(run, notes)
        extensions(run)
        stray = trash_housekeeping(run)
        if not run.found:
            print("Nothing to tidy: every folder in assets/ has its note, the vault has no i/ or files/ folder, "
                  "and every note is a .md file.")
        reports(run, notes, lower, stray)
    finally:
        if a.yes and (run.manifest["moved"] or run.manifest["rewritten"] or run.manifest["removed"]):
            os.makedirs(backup, exist_ok=True)
            with open(os.path.join(backup, "manifest.json"), "w") as fh:
                json.dump(run.manifest, fh, indent=1)
            print(f"\nDone. Backups of the rewritten notes and the list of moves: {backup}")
    # The index of file sizes and times: rebuilt after a run that did the work, otherwise added to,
    # so the entries of files FSNotes has moved but this script hasn't handled yet are kept.
    n = index.save([("vault", vault), ("trash", trash)], keep_old=not a.yes)
    print(f"\n(Index of {n} asset files' sizes and times updated: {index.path})")
    if not a.yes and run.found:
        print("\nChecks only: nothing in the vault or the Trash was changed. Quit FSNotes and run again with --yes to do the above.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
