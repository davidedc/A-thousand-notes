"""Decode the body of an Apple Notes note.

ZICNOTEDATA.ZDATA is gzip-compressed protobuf. Layout (as documented by apple_cloud_notes_parser):
  NoteStoreProto { 2: Document }  Document { 2: version, 3: Note }
  Note { 2: note_text (string), 5: AttributeRun (repeated) }
  AttributeRun { 1: length, 2: ParagraphStyle, 5: font_weight, 6: underlined, 7: strikethrough,
                 9: link, 12: AttachmentInfo }
  ParagraphStyle { 1: style_type, 4: indent_amount, 5: Checklist { 2: done }, 8: block_quote }
  AttachmentInfo { 1: attachment_identifier, 2: type_uti }
Run lengths count UTF-16 code units (NSString), so text is sliced in UTF-16.
"""
import gzip
import zlib
from dataclasses import dataclass, field


def _varint(b, i):
    shift = result = 0
    while True:
        c = b[i]
        i += 1
        result |= (c & 0x7F) << shift
        if c < 0x80:
            return result, i
        shift += 7


def fields(b):
    """Yield (field_number, wire_type, value) for one protobuf message."""
    i, n = 0, len(b)
    while i < n:
        key, i = _varint(b, i)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(b, i)
        elif wt == 1:
            v, i = b[i:i + 8], i + 8
        elif wt == 2:
            ln, i = _varint(b, i)
            v, i = b[i:i + ln], i + ln
        elif wt == 5:
            v, i = b[i:i + 4], i + 4
        else:
            raise ValueError(f"unsupported wire type {wt}")
        yield num, wt, v


def first(b, num):
    for f, _, v in fields(b):
        if f == num:
            return v
    return None


@dataclass
class Run:
    text: str                  # the run's text (UTF-16 slice decoded back)
    style: int = -1            # 0 title, 1 heading, 2 subheading, 4 monospaced,
                               # 100 bullet, 101 dash, 102 numbered, 103 checklist
    indent: int = 0
    checked: bool | None = None
    quote: bool = False
    weight: int = 0            # 1 bold, 2 italic, 3 bold italic
    strike: bool = False
    underline: bool = False
    link: str | None = None
    attachment_id: str | None = None
    attachment_uti: str | None = None


@dataclass
class Body:
    text: str
    runs: list = field(default_factory=list)


def decompress(data):
    if data[:2] == b"\x1f\x8b":
        return gzip.decompress(data)
    return zlib.decompress(data)


def decode_body(data):
    raw = decompress(data)
    doc = first(raw, 2)
    note = first(doc, 3)
    text = ""
    run_msgs = []
    for f, _, v in fields(note):
        if f == 2:
            text = v.decode("utf-8")
        elif f == 5:
            run_msgs.append(v)
    u16 = text.encode("utf-16-le")
    pos = 0
    runs = []
    for m in run_msgs:
        r = Run(text="")
        length = 0
        for f, _, v in fields(m):
            if f == 1:
                length = v
            elif f == 2:
                for pf, _, pv in fields(v):
                    if pf == 1:
                        r.style = pv if pv < 2**31 else pv - 2**64
                    elif pf == 4:
                        r.indent = pv
                    elif pf == 5:
                        done = first(pv, 2)
                        r.checked = bool(done)
                    elif pf == 8:
                        r.quote = bool(pv)
            elif f == 5:
                r.weight = v
            elif f == 6:
                r.underline = bool(v)
            elif f == 7:
                r.strike = bool(v)
            elif f == 9:
                r.link = v.decode("utf-8")
            elif f == 12:
                aid = first(v, 1)
                uti = first(v, 2)
                r.attachment_id = aid.decode() if aid else None
                r.attachment_uti = uti.decode() if uti else None
        r.text = u16[pos * 2:(pos + length) * 2].decode("utf-16-le", errors="replace")
        pos += length
        runs.append(r)
    if pos * 2 < len(u16):                      # text not covered by any run
        runs.append(Run(text=u16[pos * 2:].decode("utf-16-le", errors="replace")))
    return Body(text=text, runs=runs)
