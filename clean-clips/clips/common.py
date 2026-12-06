"""Shared pieces: where things are, reading a note, its pictures, writing a link card."""
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote as _quote, unquote, urlsplit

HOME = Path.home()
VAULT = HOME / "Desktop" / "notes" / "notes-vault"
WORK = HOME / "Desktop" / "notes" / "clean-clips-work"     # preview, review page, backups, manifests

FOOTER_SEP = "\n___\n"
# a link's address may hold one level of balanced brackets, as FSNotes writes them: image_(1).png
ADDRESS = r"((?:[^()\s]|\([^()\s]*\))+)"
PICTURE = re.compile(r"!\[[^\]]*\]\(" + ADDRESS + r"\)")
LINK = re.compile(r"\[([^\]]*)\]\(" + ADDRESS + r"\)")
TAG_LINE = re.compile(r"^#[^\s#]\S*(?:[ \t]+#[^\s#]\S*)*[ \t]*$")


def fsnotes_running():
    """FSNotes (and FSNotes Local, whose executable is also called FSNotes) must be quit before the
    vault is written: it watches the folder and reacts to every file it sees change."""
    return subprocess.run(["pgrep", "-x", "FSNotes"], capture_output=True).returncode == 0


def move_fsnotes_cache(dest):
    """FSNotes keeps each note's title, preview, tags and pictures in a cache of the vault, and only
    reads a note again when its modified date changes. Notes rewritten with their dates kept would
    show their old title and tags, so the cache is moved away (to `dest`; FSNotes builds a new one,
    which makes its next launch a slow one). Returns the caches moved."""
    import shutil
    vault_md5 = hashlib.md5(str(VAULT).encode()).hexdigest()
    moved = []
    for c in (HOME / "Library" / "Containers").glob(f"co.fluder.FSNotes*/Data/Library/Caches/{vault_md5}.cache"):
        d = dest / c.parts[-5]
        d.mkdir(parents=True, exist_ok=True)
        shutil.move(c, d / c.name)
        moved.append(str(c))
    return moved


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class Note:
    name: str               # file name without .md
    text: str
    body: str = ""          # everything before the last "___" line
    footer: str = ""        # the dates line(s) and the tag line, after "___"
    heading: str = ""       # the first line's text, without "# "

    @classmethod
    def read(cls, name, vault=VAULT):
        return cls.parse(name, (vault / f"{name}.md").read_text(encoding="utf-8"))

    @classmethod
    def parse(cls, name, text):
        n = cls(name, text)
        if FOOTER_SEP in text:
            n.body, n.footer = text.rsplit(FOOTER_SEP, 1)
        else:
            n.body = text
        first = n.body.split("\n", 1)[0]
        n.heading = first[2:].strip() if first.startswith("# ") else ""
        return n

    def body_lines(self):
        """The body's lines after the heading, without trailing spaces."""
        return [l.rstrip() for l in self.body.split("\n")[1:]]

    def tags(self):
        last = self.footer.rstrip().rsplit("\n", 1)[-1] if self.footer else ""
        return last.split() if TAG_LINE.match(last) else []

    def footer_with_tag(self, *tags):
        """The footer with `tags` added to its tag line (or a tag line made for them)."""
        new = [t for t in tags if t and t not in self.tags()]
        if not new:
            return self.footer
        f = self.footer.rstrip("\n")
        last = f.rsplit("\n", 1)[-1]
        if TAG_LINE.match(last):
            return f + " " + " ".join(new) + "\n"
        return f + "\n\n" + " ".join(new) + "\n"


def picture_path(ref):
    """'assets/x/image_1%202.png' -> 'assets/x/image_1 2.png' (vault-relative), or None for a web picture."""
    if re.match(r"[a-z]+://", ref):
        return None
    return unquote(ref)


def picture_ref(rel):
    """The form a vault-relative path takes inside ![](…), as FSNotes writes it (Swift's .urlPathAllowed,
    like fs_quote in cleanup-after-fsnotes.py): spaces and other characters escaped, brackets kept."""
    return _quote(rel, safe="!$&'()*+,-./:;=@_~")


_size_cache = {}


def picture_size(rel, vault=VAULT):
    if rel not in _size_cache:
        try:
            from PIL import Image
            with Image.open(vault / rel) as im:
                _size_cache[rel] = im.size
        except Exception:
            _size_cache[rel] = None
    return _size_cache[rel]


def md_url(url):
    return (url or "").replace(" ", "%20").replace("(", "%28").replace(")", "%29")


def domain(url):
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:
        return ""
    return re.sub(r"^(www\d?|m|mobile)\.", "", host.lower())


def quote(lines):
    return "\n".join("> " + l if l else ">" for l in lines)


def card(title, url, extra=(), picture=None, quote_lines=(), dead=None):
    """The link card notes-to-vault writes for a link saved in Apple Notes:
        [![](assets/<note>/<picture>)](<url>)
        **[<title>](<url>)** · <domain> · <extra>…
        > <quote>
    """
    out = []
    u = md_url(url)
    if picture:
        out.append(f"[![]({picture_ref(picture)})]({u})")
    label = title.replace("[", "\\[").replace("]", "\\]")
    parts = [f"**[{label}]({u})**", domain(url)] + [e for e in extra if e]
    out.append(" · ".join(p for p in parts if p))
    if dead:
        out.append(f"*This link no longer works ({dead}).*")
    if quote_lines:
        out.append(quote(list(quote_lines)))
    return "\n".join(out)


@dataclass
class Result:
    """What an extractor makes of one note."""
    name: str
    family: str
    layout: str
    new_text: str
    kept_pictures: list = field(default_factory=list)      # vault-relative, still linked
    dropped_pictures: list = field(default_factory=list)   # vault-relative, no longer linked
    dropped_text: list = field(default_factory=list)       # lines dropped that no rule recognised as page text
    notes: list = field(default_factory=list)              # things to look at in the review
    added: list = field(default_factory=list)              # (file in WORK, vault-relative path) to copy in
    rename: bool = False                                    # the heading now says what the note is: rename it after
    retagged: dict = field(default_factory=dict)            # old tag -> the tag it became (tags)
