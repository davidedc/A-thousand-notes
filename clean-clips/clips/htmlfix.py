"""htmlfix: what an import left as HTML in a note's text.

- Entities written out in the text ("&nbsp;", "&amp;", "&quot;", "&#39;", "&#8217;"…) become the characters
  they stand for ("&nbsp;" a plain space). "&lt;" and "&gt;" stay, since as "<" and ">" they could start a
  tag the note would then hide; and nothing changes inside code (``` blocks, `inline`), link addresses or
  bare web addresses.
- A note about entities themselves (one that names them or talks of escaping, or shows one beside the
  character it stands for, as a list of them does) keeps them all.
- A note whose heading changes is marked for a new name (its name was made from the entity: "won-39-t").
- Pictures held in the text itself as data (`![](data:image/png;base64,…)`, or a link to one,
  `[caption](data:image/png;base64,…)`, as a clipped page's picture links were saved) are written out as
  files in the note's folder, assets/<note>/embedded-N.<type>, and linked like any other picture; one that
  is byte for byte a file the note already has links that file instead.
- Text decoded the wrong way when it was clipped (UTF-8 read as Windows-1252: "â€™" for "’", "Ã©" for "é",
  "Â©" for "©", "ã‚¢" for "ア") is read back the right way, outside code. Only a run that turns into one
  ordinary character (a letter with an accent, a quotation mark, a dash, ©, °, «, an arrow, Japanese kana, a
  Chinese character) changes; a note whose odd characters are meant (code golf in Unicode) keeps them. A
  closing quotation mark that lost its last byte ("â€" before a space) and a no-break space that lost its
  second ("andÂ more") are read back too.
- Invisible characters a page left in the text (zero-width space, byte-order mark, word joiner) go, outside
  code; the zero-width joiners that hold emoji and some scripts together stay.
"""
import base64
import html
import re

from .common import FOOTER_SEP, VAULT, WORK, Result, picture_ref

ENTITY = re.compile(r"&(?:#\d{2,6}|#x[0-9a-fA-F]{2,5}|[a-zA-Z][a-zA-Z0-9]{1,7});")
PROTECT = re.compile(r"`[^`\n]+`|\]\([^)\s]*\)|<?https?://[^\s)\]>]+>?")
DATA_PIC = re.compile(r"(!?)\[([^\]]*)\]\(data:image/([a-zA-Z+]+);base64,([A-Za-z0-9+/=\s]+?)\)")


MOJIBAKE = re.compile("[\u00c2-\u00f4][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc"
                      "\u2013\u2014\u2018\u2019\u201a\u201c\u201d\u201e\u2020\u2021\u2022\u2026\u2030\u2039\u203a"
                      "\u20ac\u2122]{1,2}")


def as_bytes(run):
    """The bytes a run was read from: each character back to its Windows-1252 byte, or, for the five bytes
    Windows-1252 leaves undefined (kept as control characters), to that byte."""
    out = bytearray()
    for c in run:
        try:
            out += c.encode("cp1252")
        except UnicodeEncodeError:
            if ord(c) > 255:
                return None
            out.append(ord(c))
    return bytes(out)


def ordinary(ch):
    return ("\u00a0" <= ch <= "\u024f" or "\u2010" <= ch <= "\u2044" or ch in "\u20ac\u2122"
            or "\u2190" <= ch <= "\u21ff"                      # arrows
            or "\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff")   # Japanese kana, Chinese characters


def mended(run):
    """The character a run of mis-decoded UTF-8 stands for, or None when it isn't an ordinary one."""
    b = as_bytes(run)
    try:
        ch = b.decode("utf-8") if b else ""
    except UnicodeDecodeError:
        return None
    if len(ch) == 1 and ordinary(ch):
        return ch
    return None


# A closing quotation mark (E2 80 9D) whose last byte, undefined in Windows-1252, was dropped: "â€" left before
# a space or a mark. The other quotation marks and dashes keep their last byte, so they read back above.
LOST_QUOTE = re.compile("\u00e2\u20ac(?=[\\s\\].,;:)!?]|$)")
# A no-break space (C2 A0) whose second byte became an ordinary space somewhere on the way: "Â " after a word.
LOST_NBSP = re.compile("(?<=[^\\W\\d_]|[.,;:])\u00c2(?= )")


# A Japanese or Chinese character whose middle or last byte (A0, a no-break space) became an ordinary space.
WIDE_NBSP = re.compile("[\u00e3-\u00e9](?: [\u0080-\u00bf\u0152-\u203a\u20ac\u2122]|[\u0080-\u00bf\u0152-\u203a\u20ac\u2122] )")


def wide(m):
    b = as_bytes(m.group(0).replace(" ", "\u00a0"))
    try:
        ch = b.decode("utf-8") if b else ""
    except UnicodeDecodeError:
        return m.group(0)
    return ch if len(ch) == 1 and ("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff") else m.group(0)


def fix_mojibake(line):
    def one(m):
        ch = mended(m.group(0))
        return (" " if ch == "\u00a0" else ch) if ch else m.group(0)

    def part(t):
        return WIDE_NBSP.sub(wide, LOST_NBSP.sub("", LOST_QUOTE.sub("\u201d", MOJIBAKE.sub(one, t))))
    pieces = re.split(r"(`[^`\n]+`)", line)                 # inline code keeps what it shows
    return "".join(x if i % 2 else part(x) for i, x in enumerate(pieces))


def garbled(body):
    if "mojibake" in body.lower():                           # a note about it shows it on purpose
        return False
    body = re.sub(r"`[^`\n]+`", "", body)
    return (any(mended(m.group(0)) for m in MOJIBAKE.finditer(body)) or bool(LOST_QUOTE.search(body))
            or bool(LOST_NBSP.search(body)))


ZERO_WIDTH = re.compile("[\u200b\ufeff\u2060\u180e]")   # invisible; the joiners U+200C/U+200D stay (emoji, scripts)


def is_family(note):
    body = re.sub(r"```.*?```", "", note.body, flags=re.S)
    return ("data:image" in note.body or bool(ENTITY.search(PROTECT.sub("", body)))
            or garbled(body) or bool(ZERO_WIDTH.search(body)))


def unescape(m):
    e = m.group(0)
    if e.lower() in ("&lt;", "&gt;", "&#60;", "&#62;", "&#x3c;", "&#x3e;"):
        return e
    ch = html.unescape(e)
    if ch == e:
        return e                                         # not an entity Python knows: left as it is
    return " " if ch == "\xa0" else ch


def fix_text(line):
    out, last = [], 0
    for m in PROTECT.finditer(line):
        out.append(ENTITY.sub(unescape, line[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(ENTITY.sub(unescape, line[last:]))
    return "".join(out)


def about_entities(note):
    if re.search(r"\bentit(?:y|ies)\b|\bescap", note.body, re.I):
        return True
    for l in note.body.split("\n"):
        for e in ENTITY.findall(l):
            ch = html.unescape(e)
            if ch != e and ch.strip() and ch in l.replace(e, ""):
                return True
    return False


def extract(note):
    body, notes_, added = note.body, [], []
    if about_entities(note) and "data:image" not in note.body and not garbled(note.body):
        return None, "a note about entities: they stay"
    k = 0

    def picture(m):
        nonlocal k
        bang, alt, kind, data = m.group(1), m.group(2), m.group(3).lower(), base64.b64decode(re.sub(r"\s+", "", m.group(4)))
        folder = VAULT / "assets" / note.name
        same = next((f for f in (sorted(folder.iterdir()) if folder.is_dir() else [])
                     if f.is_file() and f.stat().st_size == len(data) and f.read_bytes() == data), None)
        if same:
            rel = f"assets/{note.name}/{same.name}"
            notes_.append(f"picture held as data in the text: the same as {rel}, linked instead")
        else:
            k += 1
            ext = {"jpeg": "jpg", "svg+xml": "svg"}.get(kind, kind)
            src = WORK / "extract" / note.name / f"embedded-{k}.{ext}"
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(data)
            rel = f"assets/{note.name}/embedded-{k}.{ext}"
            added.append((str(src), rel))
            notes_.append(f"picture held as data in the text written out as {rel} ({len(data) // 1024} KB)")
        return f"{bang}[{alt}]({picture_ref(rel)})"

    body = DATA_PIC.sub(picture, body)
    lines, in_code, n = body.split("\n"), False, 0
    keep_entities = about_entities(note)
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and not keep_entities and "&" in l:
            new = fix_text(l)
            if new != l:
                n += 1
                if n <= 3:
                    notes_.append(f"entities: {l.strip()[:70]} → {new.strip()[:70]}")
                lines[i] = new
    if n > 3:
        notes_.append(f"… entities in {n} lines in all")
    in_code, n = False, 0
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and i > 0 and "mojibake" not in note.body.lower():
            new = fix_mojibake(l)
            if new != l:
                n += 1
                if n <= 3:
                    notes_.append(f"characters: {l.strip()[:70]} → {new.strip()[:70]}")
                lines[i] = new
    if n > 3:
        notes_.append(f"… characters read back in {n} lines in all")
    in_code, n = False, 0
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and ZERO_WIDTH.search(l):
            n += len(ZERO_WIDTH.findall(l))
            lines[i] = ZERO_WIDTH.sub("", l)
    if n:
        notes_.append(f"invisible characters removed: {n}")
    body = "\n".join(lines)
    if body == note.body:
        return None, "nothing to fix"
    text = body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body
    layout = ("pictures written out" if added else "entities" if any(x.startswith(("entities", "… entities")) for x in notes_)
              else "characters" if any(x.startswith(("characters", "… characters")) for x in notes_) else "invisible characters")
    return Result(note.name, "htmlfix", layout, text, notes=notes_,
                  added=added, rename=body.split("\n", 1)[0] != note.body.split("\n", 1)[0]), None
