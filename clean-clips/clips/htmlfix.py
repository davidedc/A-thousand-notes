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
"""
import base64
import html
import re

from .common import FOOTER_SEP, VAULT, WORK, Result, picture_ref

ENTITY = re.compile(r"&(?:#\d{2,6}|#x[0-9a-fA-F]{2,5}|[a-zA-Z][a-zA-Z0-9]{1,7});")
PROTECT = re.compile(r"`[^`\n]+`|\]\([^)\s]*\)|<?https?://[^\s)\]>]+>?")
DATA_PIC = re.compile(r"(!?)\[([^\]]*)\]\(data:image/([a-zA-Z+]+);base64,([A-Za-z0-9+/=\s]+?)\)")


def is_family(note):
    body = re.sub(r"```.*?```", "", note.body, flags=re.S)
    return "data:image" in note.body or bool(ENTITY.search(PROTECT.sub("", body)))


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
    if about_entities(note) and "data:image" not in note.body:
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
    body = "\n".join(lines)
    if body == note.body:
        return None, "nothing to fix"
    text = body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body
    return Result(note.name, "htmlfix", "pictures written out" if added else "entities", text, notes=notes_,
                  added=added, rename=body.split("\n", 1)[0] != note.body.split("\n", 1)[0]), None
