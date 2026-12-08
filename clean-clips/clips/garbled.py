"""garbled: text whose characters were read in the wrong encoding somewhere between the page and the note.

- UTF-8 read as Windows-1252 ("mojibake"): "itâ€™s" → "it’s", "â€“" → "–", "CafÃ©" → "Café", "Â " → a space.
  A run of such characters is turned back into bytes and read again as UTF-8; if that fails, it stays.
- "�", where a character could not be read at all, only where the right one is certain:
  - a "� " opening a line, in a note where three or more lines open so (a list's bullets) → "• ";
  - a "�" inside a word, when exactly one accented letter there makes a word of the system's dictionary
    ("Cura�ao" → "Curaçao"), or before the end of a contraction ("don�t" → "don’t");
  - a word or a few between two "�" ("an �example�") → quotation marks: “example”;
  - a line that is only "�" goes.
  Others stay, and so does a line with more than three: in code, packed programs and game glyphs a "�" can't
  be put back.

Code and inline code are left alone (only mojibake is mended there: it is never meant), and so are notes listed in keep-as-is.txt. A heading that changes marks the
note for a new name.
"""
import re
import unicodedata
from pathlib import Path

from .common import Result
from .furniture import keep_as_is

MOJI = re.compile(r"(?:[\u00c2-\u00f4][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc"
                  r"\u2013\u2014\u2018-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]{1,3})+")
HINT = re.compile(r"â€|[ÃÂ][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013\u2014"
                  r"\u2018-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]")
BAD = "\ufffd"
ACCENTS = "çéèàâêîôûëïüñáíóúãõåæø"
_words = None


def words():
    global _words
    if _words is None:
        p = Path("/usr/share/dict/words")
        _words = {w.strip().lower() for w in p.read_text(errors="replace").split("\n")} if p.exists() else set()
    return _words


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def redecode(run):
    try:
        b = bytearray()
        for c in run:
            try:
                b += c.encode("cp1252")
            except UnicodeEncodeError:
                if ord(c) > 255:
                    return run
                b.append(ord(c))
        out = b.decode("utf-8")
    except UnicodeDecodeError:
        return run
    return out.replace("\u00a0", " ")


def fix_word(m):
    w = m.group(0)
    if re.search(BAD + r"(?:s|t|m|re|ve|ll|d)$", w) and w.count(BAD) == 1:
        return w.replace(BAD, "\u2019")
    if w.count(BAD) != 1:
        return w
    hits = {c for c in ACCENTS if plain(w.replace(BAD, c)).lower() in words()}
    return w.replace(BAD, hits.pop()) if len(hits) == 1 else w


def mojibake(text):
    return MOJI.sub(lambda m: redecode(m.group(0)) if HINT.search(m.group(0)) else m.group(0), text) if HINT.search(text) else text


def fix(line, bullets):
    keep = {}

    def hide(m):
        keep[f"\x00{len(keep)}\x00"] = m.group(0)
        return f"\x00{len(keep) - 1}\x00"
    s = re.sub(r"`[^`\n]*`|\]\([^)]*\)|<https?://[^>]*>|https?://\S+", hide, line)
    s = mojibake(s)
    if BAD in s and s.count(BAD) <= 3:                 # more: a packed program or a game's glyphs, left alone
        if bullets:
            s = re.sub(r"^(\s*)" + BAD + r" ", "\\1\u2022 ", s)
        s = re.sub(r"(?<!\w)" + BAD + r"(\w[^" + BAD + r"\n]{0,60}?\w)" + BAD + r"(?!\w)", "\u201c\\1\u201d", s)
        s = re.sub(r"[A-Za-z]+" + BAD + r"[A-Za-z]+", fix_word, s)
    for k, v in keep.items():
        s = s.replace(k, v)
    return s


def changes(note):
    lines = note.body.split("\n")
    bullets = sum(1 for l in lines if l.lstrip().startswith(BAD + " ")) >= 3      # a list whose bullets were lost
    rows, code, out = [], False, []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if not (BAD in l or HINT.search(l)):
            out.append(l)
            continue
        if code or l.startswith(("    ", "\t")):
            new = mojibake(l)                            # never meant, even in code
        elif i and l.strip() == BAD * len(l.strip()):
            rows.append((l, ""))
            continue
        else:
            new = fix(l, bullets)
        if new != l:
            rows.append((l, new))
        out.append(new)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not (BAD in note.body or HINT.search(note.body)):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    retitled = lines[0] != note.body.split("\n", 1)[0]
    return Result(note.name, "garbled", f"{len(rows)} lines" + (", heading" if retitled else ""),
                  "\n".join(lines) + note.text[len(note.body):], rename=retitled,
                  notes=[f"row: {b[:200]}\x1f{a[:200]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: garbled characters", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
