"""Read the Notes snapshot: folders, notes, attachments and their files. Never writes to the snapshot:
the database is copied into WORK first (opening SQLite can rewrite its files)."""
import datetime as dt
import os
import shutil
import sqlite3
from dataclasses import dataclass, field

from . import config
from .proto import decode_body, fields
from .tables import decode_table

EPOCH_2001 = dt.datetime(2001, 1, 1, tzinfo=dt.timezone.utc)


def core_time(x):
    """Core Data time (seconds since 2001); None when missing or nonsense (some rows hold garbage)."""
    if x is None or not (0 <= x < 2e9):
        return None
    return EPOCH_2001 + dt.timedelta(seconds=x)


@dataclass
class Attachment:
    pk: int
    ident: str
    uti: str
    note_pk: int | None
    created: dt.datetime | None
    url: str | None = None
    title: str | None = None
    summary: str | None = None
    ocr: str | None = None
    labels: str | None = None
    handwriting: str | None = None
    file: str | None = None            # absolute path of the attachment's file, if any
    previews: list = field(default_factory=list)   # card thumbnails, largest first
    fallback: str | None = None        # rendered image/PDF for drawings
    children: list = field(default_factory=list)   # gallery pages
    parent_pk: int | None = None
    table: list | None = None          # rows of cell strings, for tables
    transcript: str | None = None      # recordings: the transcript Notes made, if any


@dataclass
class Note:
    pk: int
    ident: str
    title: str
    folder: str                        # folder path, e.g. "Travel / Japan"
    created: dt.datetime
    modified: dt.datetime
    body: object                       # proto.Body
    attachments: dict = field(default_factory=dict)   # ident -> Attachment


def working_db():
    config.WORK.mkdir(parents=True, exist_ok=True)
    os.chmod(config.WORK, 0o700)
    dst = config.WORK / "db"
    dst.mkdir(exist_ok=True)
    for name in ("NoteStore.sqlite", "NoteStore.sqlite-wal", "NoteStore.sqlite-shm"):
        src = config.SNAPSHOT / name
        if src.exists():
            shutil.copy2(src, dst / name)
    return sqlite3.connect(dst / "NoteStore.sqlite")


def recording_transcript(data):
    """A recording's mergeable data (not compressed) holds its transcript as a text object
    (field path 3.10.2, like a note's text). Placeholders (U+FFFC) are not text."""
    best = ""

    def walk(b, path):
        nonlocal best
        try:
            fs = list(fields(b))
        except Exception:
            return
        for f, wt, v in fs:
            if wt != 2:
                continue
            p = path + (f,)
            if p[-3:] == (3, 10, 2) or p == (3, 10, 2):
                try:
                    t = v.decode("utf-8").replace("\ufffc", "").strip()
                except UnicodeDecodeError:
                    t = ""
                if len(t) > len(best):
                    best = t
            walk(v, p)
    walk(data, ())
    return best or None


def account_dir():
    accounts = sorted((config.SNAPSHOT / "Accounts").iterdir())
    return accounts[0]


def load():
    db = working_db()
    acc = account_dir()

    folders = {}
    for pk, title, parent in db.execute("SELECT Z_PK, ZTITLE2, ZPARENT FROM ZICCLOUDSYNCINGOBJECT WHERE ZTITLE2 IS NOT NULL"):
        folders[pk] = (title, parent)

    def path(pk):
        parts = []
        while pk in folders:
            title, parent = folders[pk]
            parts.append(title)
            pk = parent
        return " / ".join(reversed(parts))

    # media files: Media/<media id>/<generation>/<file name>
    media_files = {}
    mdir = acc / "Media"
    for ident in os.listdir(mdir):
        for dp, _, fs in os.walk(mdir / ident):
            for f in fs:
                media_files.setdefault(ident, []).append(os.path.join(dp, f))
    previews = {}
    for f in os.listdir(acc / "Previews"):
        ident = f[:36]
        try:
            w, h = f[36:].split("-")[2].split("x")
            area = int(w) * int(h)
        except (IndexError, ValueError):
            area = 0
        pv = acc / "Previews" / f
        if pv.is_dir():                 # newer previews: <name>/<generation>_<uuid>/Preview.png
            inner = sorted(os.path.join(dp, x) for dp, _, xs in os.walk(pv) for x in xs if not x.startswith("."))
            if not inner:
                continue
            pv = inner[-1]
        previews.setdefault(ident, []).append((area, str(pv)))
    # drawings: Fallback{Images,PDFs}/<attachment id>/<generation>_<uuid>/Fallback{Image.png,PDF.pdf}
    fallback = {}
    for sub in ("FallbackImages", "FallbackPDFs"):
        d = acc / sub
        if d.exists():
            for ident in sorted(os.listdir(d)):
                files = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(d / ident) for f in fs
                               if not f.startswith("."))
                if files and ident not in fallback:
                    fallback[ident] = files[-1]

    atts = {}
    for row in db.execute("""
        SELECT a.Z_PK, a.ZIDENTIFIER, a.ZTYPEUTI, a.ZNOTE, a.ZCREATIONDATE, a.ZURLSTRING, a.ZTITLE, a.ZSUMMARY,
               a.ZOCRSUMMARY, a.ZIMAGECLASSIFICATIONSUMMARY, a.ZHANDWRITINGSUMMARY, a.ZPARENTATTACHMENT,
               m.ZIDENTIFIER, m.ZFILENAME, a.ZMERGEABLEDATA1
        FROM ZICCLOUDSYNCINGOBJECT a LEFT JOIN ZICCLOUDSYNCINGOBJECT m ON a.ZMEDIA = m.Z_PK
        WHERE a.ZTYPEUTI IS NOT NULL"""):
        (pk, ident, uti, note_pk, created, url, title, summary, ocr, labels, hw, parent, mident, mname, mdata) = row
        a = Attachment(pk, ident, uti, note_pk, core_time(created), url, title, summary, ocr, labels, hw)
        if mident and mident in media_files:
            exact = [p for p in media_files[mident] if os.path.basename(p) == mname]
            a.file = sorted(exact or media_files[mident])[-1]       # latest generation
        if ident in previews:
            a.previews = [p for _, p in sorted(previews[ident], reverse=True)]
        a.fallback = fallback.get(ident)
        a.parent_pk = parent
        if uti == "com.apple.notes.table" and mdata:
            a.table = decode_table(mdata)
        if uti == "com.apple.m4a-audio" and mdata:
            a.transcript = recording_transcript(mdata)
        atts[pk] = a
    for a in atts.values():                     # gallery pages hang off their gallery
        if a.parent_pk in atts:
            atts[a.parent_pk].children.append(a)
    for a in atts.values():
        a.children.sort(key=lambda c: (c.created or EPOCH_2001, c.ident))
    by_ident = {a.ident: a for a in atts.values()}

    notes = []
    for pk, ident, title, folder, c, m, data in db.execute("""
        SELECT n.Z_PK, n.ZIDENTIFIER, n.ZTITLE1, n.ZFOLDER, n.ZCREATIONDATE3, n.ZMODIFICATIONDATE1, d.ZDATA
        FROM ZICCLOUDSYNCINGOBJECT n JOIN ZICNOTEDATA d ON d.Z_PK = n.ZNOTEDATA
        WHERE COALESCE(n.ZMARKEDFORDELETION, 0) = 0 AND COALESCE(n.ZISPASSWORDPROTECTED, 0) = 0
        ORDER BY n.Z_PK"""):
        if data is None:
            continue
        body = decode_body(data)
        note = Note(pk, ident, (title or "").strip(), path(folder), core_time(c) or core_time(m), core_time(m), body)
        for r in body.runs:
            if r.attachment_id and r.attachment_id in by_ident:
                note.attachments[r.attachment_id] = by_ident[r.attachment_id]
        notes.append(note)
    return notes
