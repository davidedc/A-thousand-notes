"""tco: links through Twitter's shortener (https://t.co/…) pointed at the page they lead to.

Where each code leads is asked of t.co (`python3 -m clips fetch tco`: only the code is sent, and the
redirect is read, not followed). When it leads to another shortener (bit.ly, goo.gl, ow.ly…), that one is
asked the same way, up to four steps; the first address that is not a shortener is the link's. Tracking
fields (utm_…) are dropped from it, as tidy does.

In the note's body (not its heading, which is the tweet's text as it was saved, nor code blocks):
- `[label](https://t.co/…)` keeps its label and links the page; a label that was the t.co address
  itself becomes the page's address;
- a bare https://t.co/… becomes the page's address;
- `[pic.twitter.com/…](https://t.co/…)` stays: it names the tweet's own picture;
- a link to another note keeps its label: it is that note's heading (the Apple Notes folder lists);
- a code t.co no longer knows, or one that leads to a shortener that no longer answers, stays.
"""
import json
import re

from .common import FOOTER_SEP, WORK, Result, md_url

CODE = r"https?://t\.co/([A-Za-z0-9]+)(?:\?[^\s)\]>\"”]*[^\s)\]>\"”.,;:!?])?"           # t.co's own ?amp=1 goes with it
ANY = re.compile(r"\[([^\]]*)\]\(" + CODE + r"\)|<" + CODE + r">|" + CODE + r"(?![A-Za-z0-9])")
NOTE_LINK = re.compile(r"\[[^\]]*\]\([^()\s]+\.md\)")           # a link to a note: its label is the note's heading
SHORTENERS = {"t.co", "bit.ly", "bitly.com", "j.mp", "goo.gl", "ow.ly", "ht.ly", "buff.ly", "tinyurl.com", "fb.me",
              "wp.me", "dlvr.it", "ift.tt", "is.gd", "trib.al", "lnkd.in", "amzn.to", "shar.es", "su.pr", "tiny.cc",
              "po.st", "rebrand.ly", "hubs.ly", "spoti.fi", "apple.co", "nyti.ms", "wapo.st", "econ.st", "bbc.in",
              "cnn.it", "reut.rs", "ti.me", "mitsha.re", "tcrn.ch", "engt.co", "flip.it", "zpr.io"}
FETCHED_FILE = WORK / "fetch" / "tco.json"
_fetched = None


def fetched(code):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(code)


def codes(note):
    out = []
    for line in body_lines_outside_code(note):
        for m in ANY.finditer(line):
            out.append(m.group(2) or m.group(3) or m.group(4))
    return out


def body_lines_outside_code(note):
    in_code = False
    for i, line in enumerate(note.body.split("\n")):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if i and not in_code:
            yield line


def is_family(note):
    return "t.co/" in note.body and bool(codes(note))


def page(code):
    """The page a code leads to, or None."""
    from .tidy import fix_url
    rec = fetched(code)
    if not rec or not rec.get("url"):
        return None
    return fix_url(md_url(rec["url"]))


def extract(note):
    changes, kept = [], []
    spans = []

    def sub(m):
        label, code = m.group(1), m.group(2) or m.group(3) or m.group(4)
        if any(a <= m.start() < b for a, b in spans):
            return m.group(0)
        if label is not None and label.startswith("pic.twitter.com"):
            return m.group(0)
        url = page(code)
        if not url:
            rec = fetched(code)
            kept.append(f"t.co/{code}: {'not asked yet' if rec is None else rec.get('status')}")
            return m.group(0)
        changes.append(f"t.co/{code} → {url[:100]}")
        if label is not None:
            if re.fullmatch(r"\s*" + CODE + r"\s*", label):
                label = url
            return f"[{label}]({url})"
        return f"<{url}>" if m.group(3) else url

    lines = note.body.split("\n")
    in_code = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if i and not in_code and "t.co/" in line:
            spans = [mm.span() for mm in NOTE_LINK.finditer(line)]
            lines[i] = ANY.sub(sub, line)
    if not changes:
        return None, "nothing to point elsewhere" if not kept else "t.co no longer knows its links"
    notes_ = changes + [f"left as it is: {k}" for k in kept]
    text = "\n".join(lines) + (FOOTER_SEP + note.footer if FOOTER_SEP in note.text else "")
    return Result(note.name, "tco", f"{len(changes)} links", text, notes=notes_), None


def review_page(items, intro):
    from .tidy import review_page as tidy_page
    page = tidy_page(items, intro).replace("Clean clips: tidy", "Clean clips: t.co links")
    return page.split("<h3>Changes</h3>")[0] + "<h3>Each note</h3>" + page.split("<h3>Each note</h3>", 1)[1]
