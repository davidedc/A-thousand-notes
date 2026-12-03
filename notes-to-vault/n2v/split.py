"""Split notes that several share-sheet saves were appended to.

Rules (measured on the 3 Dec 2026 snapshot, see the report for every split):
- Only "capture notes" are candidates: at most SPLIT_MAX_WORDS typed words besides the title. A note
  with more typed text was written by hand, and its attachments belong to it.
- Only link cards and pictures count as saves. Tables, drawings, files and audio never split.
- A new save starts at an attachment added SPLIT_GAP_SECONDS or more after the previous one, or at
  a link card added CARD_GAP_SECONDS or more after the previous attachment when it links to a
  different page. A burst of pictures less than a minute apart stays together (a series).
- Text between two saves goes with the later one: the share sheet puts your comment above the item.
- The same link saved again straight after itself is kept once.
"""
from dataclasses import dataclass, field, replace

from . import urls

SPLIT_MAX_WORDS = 30
SPLIT_GAP_SECONDS = 60
CARD_GAP_SECONDS = 8
SAVE_UTIS = ("public.url", "public.jpeg", "public.png", "public.heic", "org.webmproject.webp",
             "com.compuserve.gif", "public.avif", "public.tiff")


@dataclass
class Piece:
    note: object                       # snapshot.Note
    runs: list
    number: int = 1                    # 1-based piece number
    count: int = 1
    dropped: list = field(default_factory=list)   # repeated cards removed
    reason: str = ""                   # why the note was split here


def typed_words(note):
    text = "".join(r.text for r in note.body.runs if not r.attachment_id)
    return max(0, len(text.split()) - len(note.title.split()))


def _lines_apart(runs):
    """Split a text run that starts with a newline into the newline and the rest, so a cut can
    fall between an attachment's line and the text after it."""
    out = []
    for r in runs:
        if not r.attachment_id and r.text.startswith("\n") and len(r.text) > 1:
            out += [replace(r, text="\n"), replace(r, text=r.text[1:])]
        else:
            out.append(r)
    return out


def split(note):
    runs = _lines_apart(note.body.runs)
    atts = [(i, note.attachments.get(r.attachment_id)) for i, r in enumerate(runs) if r.attachment_id]
    pieces_runs, dropped = [list(runs)], []

    # drop a card that repeats the card just before it
    keep = list(runs)
    prev_key = None
    for i, a in atts:
        if a is None:
            continue
        k = urls.key(a.url) if a.uti == "public.url" else None
        if k and k == prev_key:
            dropped.append(a)
            keep[i] = None
        prev_key = k if a.uti == "public.url" else None
    if dropped:
        keep = [r for r in keep if r is not None]
        pieces_runs = [keep]
    runs = pieces_runs[0]

    saves = [(i, note.attachments.get(r.attachment_id)) for i, r in enumerate(runs) if r.attachment_id]
    saves = [(i, a) for i, a in saves if a is not None and a.uti in SAVE_UTIS and a.created]
    if len(saves) < 2 or typed_words(note) > SPLIT_MAX_WORDS or any(
            note.attachments.get(r.attachment_id) is not None and
            note.attachments[r.attachment_id].uti not in SAVE_UTIS for r in runs if r.attachment_id):
        return [Piece(note, runs, dropped=dropped)]

    cuts, reasons = [], []
    for (i0, a), (i1, b) in zip(saves, saves[1:]):
        gap = abs((b.created - a.created).total_seconds())
        new_page = b.uti == "public.url" and urls.key(b.url) != (urls.key(a.url) if a.uti == "public.url" else None)
        if gap >= SPLIT_GAP_SECONDS:
            reasons.append(f"{gap / 60:.1f} min apart" if gap < 3600 else f"{gap / 3600:.1f} h apart")
        elif new_page and gap >= CARD_GAP_SECONDS:
            reasons.append(f"another page, {gap:.0f} s later")
        else:
            continue
        # the cut goes just after the previous attachment's own line: text in between
        # (the comment typed for the next save) moves with the next save
        cut = i0 + 2 if i0 + 1 < i1 and runs[i0 + 1].text == "\n" else i0 + 1
        cuts.append(cut)
    if not cuts:
        return [Piece(note, runs, dropped=dropped)]
    out, start = [], 0
    for c in cuts + [len(runs)]:
        out.append(runs[start:c])
        start = c
    n = len(out)
    return [Piece(note, r, number=k + 1, count=n, dropped=dropped if k == 0 else [],
                  reason=(reasons[k - 1] if k else "")) for k, r in enumerate(out)]
