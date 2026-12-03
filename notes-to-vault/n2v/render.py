"""Turn a piece of a Notes note (runs + attachments) into vault Markdown, and plan its asset files."""
import os
import re
import urllib.parse
from dataclasses import dataclass, field

from PIL import Image

from . import urls

IMAGE_UTIS = {"public.jpeg": "jpeg", "public.png": "png", "public.heic": "heic", "org.webmproject.webp": "webp",
              "com.compuserve.gif": "gif", "public.avif": "avif", "public.tiff": "tiff", "public.svg-image": "svg"}
FILE_UTIS = {"com.adobe.pdf", "public.shell-script", "public.html", "com.apple.m4a-audio"}
SKIP_UTIS = {"public.mpeg-4-audio"}        # fragments of a recording; the recording itself is copied
HASHTAG = re.compile(r"(?<![\w\\/&`])#(?=[^\s#\d.,;:!?)\]'\"])([^\s#,;:!?()\[\]{}\"'.\\`]+)")
HASHTAG_DIGIT = re.compile(r"(?<![\w\\/&`])#(?=\d)")
SUMMARY_MAX = 600
SEARCH_YT = "https://www.youtube.com/results?search_query="
SEARCH_AM = "https://music.apple.com/search?term="


class Net:
    """What `fetch` cached: link checks, thumbnails, transcripts. Empty until a fetch has run."""
    links = {}                 # url -> record
    thumbs = None              # folder of cached thumbnails
    transcripts = None         # folder of cached transcripts (<attachment id>.txt)


NET = Net()


def link_record(url):
    return NET.links.get(url or "", {})


def md_url(url):
    return (url or "").replace(" ", "%20").replace("(", "%28").replace(")", "%29")


@dataclass
class AssetFile:
    src: str
    rel: str                   # path relative to the vault root
    convert: str | None = None # "jpeg": write a JPEG made from src


@dataclass
class Rendered:
    body: str
    assets: list = field(default_factory=list)
    cards: list = field(default_factory=list)       # snapshot.Attachment
    images: list = field(default_factory=list)      # (snapshot.Attachment, src path)
    typed_lines: list = field(default_factory=list) # typed text lines, in order
    ocr: list = field(default_factory=list)         # OCR lines of the piece's pictures
    escaped: list = field(default_factory=list)     # hashtags made literal
    missing: list = field(default_factory=list)     # attachment ids that didn't resolve
    other_atts: int = 0                             # tables, files, drawings


class AssetNamer:
    def __init__(self, folder, taken=()):
        self.folder = folder
        self.taken = {t.lower() for t in taken}
        self.n = 0
        for t in taken:
            m = re.match(r"image_(\d+)\.", t)
            if m:
                self.n = max(self.n, int(m.group(1)))

    def _rel(self, fname):
        self.taken.add(fname.lower())
        return f"assets/{self.folder}/{fname}"

    def image(self, ext):
        self.n += 1
        return self._rel(f"image_{self.n}.{ext}")

    def file(self, original):
        base, ext = os.path.splitext(os.path.basename(original))
        base = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-.") or "file"
        ext = re.sub(r"[^A-Za-z0-9.]", "", ext)
        name, k = base + ext, 2
        while name.lower() in self.taken:
            name, k = f"{base}-{k}{ext}", k + 1
        return self._rel(name)


def image_ext(path):
    try:
        with Image.open(path) as im:
            fmt = (im.format or "").lower()
    except Exception:
        fmt = ""
    fmt = {"jpeg": "jpeg", "png": "png", "gif": "gif", "webp": "webp", "tiff": "tiff"}.get(fmt)
    if fmt:
        return fmt
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    return {"jpg": "jpeg"}.get(ext, ext or "png")


def ocr_lines(text):
    """Notes' OCR summary: one line per text line; lines starting with a tab are alternative readings."""
    out = []
    for line in (text or "").split("\n"):
        if line.startswith("\t"):
            continue
        line = line.strip()
        if line and (not out or out[-1] != line):
            out.append(line)
    return out


def quote(lines):
    return "\n".join("> " + l if l else ">" for l in lines)


def escape_hashtags(text, keep, escaped):
    """'#word' in typed text would become an FSNotes tag: make it literal unless it is a vault tag."""
    def sub(m):
        tag = "#" + m.group(1)
        if tag in keep:
            return m.group(0)
        escaped.append(tag)
        return "\\" + m.group(0)
    text = HASHTAG.sub(sub, text)
    return HASHTAG_DIGIT.sub(lambda m: (escaped.append("#<number>"), "\\#")[1], text)


def inline(run, text, keep, escaped):
    if not text.strip():
        return text
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    core = escape_hashtags(text.strip(), keep, escaped)
    if run.link:
        label = core.replace("]", "\\]")
        core = f"[{label}]({md_url(run.link)})"
        rec = link_record(run.link)
        if rec.get("state") == "dead" and rec.get("wayback"):
            core += f" ([archived copy]({md_url(rec['wayback'])}))"
    if run.weight in (1, 3):
        core = f"**{core}**"
    if run.weight in (2, 3):
        core = f"*{core}*"
    if run.strike:
        core = f"~~{core}~~"
    return lead + core + trail


def card_block(a, assets, namer):
    url = md_url(a.url)
    rec = link_record(a.url)
    title = (a.title or "").strip() or (rec.get("title") or "").strip() or a.url or ""
    out = []
    src = a.previews[0] if a.previews else (
        str(NET.thumbs / rec["thumb"]) if rec.get("thumb") and NET.thumbs else None)
    if src:
        rel = namer.image(image_ext(src))
        assets.append(AssetFile(src, rel))
        out.append(f"[![]({rel})]({url})")
    dom = urls.domain(a.url or "")
    label = title.replace("]", "\\]")
    extra = f" · {rec['channel']}" if rec.get("channel") else ""
    out.append(f"**[{label}]({url})**" + (f" · {dom}" if dom else "") + extra)
    if rec.get("state") == "dead":
        line = f"*This link no longer works ({rec.get('detail', 'dead')}, checked {rec.get('checked', '?')}).*"
        if rec.get("wayback"):
            line += f" [Archived copy]({md_url(rec['wayback'])})"
        out.append(line)
    summary = (a.summary or "").strip()
    if summary and summary != title:
        if len(summary) > SUMMARY_MAX:
            summary = summary[:SUMMARY_MAX].rsplit(" ", 1)[0] + " …"
        out.append(quote([l.strip() for l in summary.split("\n") if l.strip()]))
    return "\n".join(out)


def picture_block(a, src, assets, namer, rendered):
    ext = IMAGE_UTIS.get(a.uti) or image_ext(src)
    out = []
    if ext == "heic":
        rel_jpg = namer.image("jpeg")
        assets.append(AssetFile(src, rel_jpg, convert="jpeg"))
        rel_orig = rel_jpg[:-5] + ".heic"
        assets.append(AssetFile(src, rel_orig))
        out.append(f"![]({rel_jpg})")
        out.append(f"Original: [{os.path.basename(rel_orig)}]({rel_orig})")
    else:
        rel = namer.image(ext)
        assets.append(AssetFile(src, rel))
        out.append(f"![]({rel})")
    rendered.images.append((a, src))
    lines = ocr_lines(a.ocr)
    hw = ocr_lines(a.handwriting)
    song = shazam_song(lines)
    if song:
        title, artist = song
        q = urllib.parse.quote_plus(f"{title} {artist}")
        out.append(f"Song (read from the Shazam screenshot): **{title}** by {artist} · "
                   f"[YouTube]({SEARCH_YT}{q}) · [Apple Music]({SEARCH_AM}{q})")
    if lines:
        rendered.ocr += lines
        out.append(quote(["*Text in the picture:*"] + lines))
    if hw:
        rendered.ocr += hw
        out.append(quote(["*Handwriting in the picture:*"] + hw))
    return "\n".join(out)


def shazam_song(lines):
    """A Shazam result or notification: the two lines under the 'Shazam' header are song, artist."""
    for i, l in enumerate(lines):
        if re.search(r"\bshazam\b", l, re.I):
            rest = [x for x in lines[i + 1:] if not re.search(r"\bshazam\b", x, re.I)]
            if len(rest) >= 2:
                return rest[0], rest[1]
    return None


def transcript_block(a):
    if a.transcript:
        return quote(["*Transcript (made by Notes):*", a.transcript])
    if NET.transcripts:
        f = NET.transcripts / f"{a.ident}.txt"
        if f.exists() and f.read_text().strip():
            text = f.read_text().strip()
            words = re.findall(r"\w+", text.lower())
            label = "*Transcript (made on this Mac by whisper.cpp):*"
            if len(words) >= 4 and len(set(words)) == 1:
                label = "*Transcript (made on this Mac by whisper.cpp; one word repeated, possibly misheard):*"
            return quote([label, text])
    return ""


def table_block(rows):
    if not rows or not rows[0]:
        return ""
    cell = lambda s: s.strip().replace("|", "\\|").replace("\n", "<br>") or " "
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(cell(c) for c in rows[0]) + " |", "|" + "---|" * width]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows[1:]]
    return "\n".join(out)


def attachment_block(a, assets, namer, rendered):
    if a.uti == "public.url":
        rendered.cards.append(a)
        return card_block(a, assets, namer)
    if a.uti in SKIP_UTIS:
        return ""
    rendered.other_atts += a.uti not in IMAGE_UTIS
    if a.uti == "com.apple.notes.table":
        return table_block(a.table) if a.table else "*(a table that could not be read)*"
    if a.uti == "com.apple.notes.gallery":
        parts = [picture_block(c, c.file, assets, namer, rendered) for c in a.children if c.file]
        return "\n\n".join(parts)
    if a.uti in IMAGE_UTIS and a.file:
        return picture_block(a, a.file, assets, namer, rendered)
    if a.uti.startswith("com.apple.paper"):
        if a.fallback and a.fallback.endswith(".png"):
            rel = namer.image("png")
            assets.append(AssetFile(a.fallback, rel))
            return f"![]({rel})"
        if a.fallback:
            rel = namer.file("drawing.pdf")
            assets.append(AssetFile(a.fallback, rel))
            return f"Drawing: [{os.path.basename(rel)}]({rel})"
        return "*(a drawing that could not be read)*"
    if a.file:
        rel = namer.file(a.file)
        assets.append(AssetFile(a.file, rel))
        label = {"com.adobe.pdf": "PDF", "com.apple.m4a-audio": "Recording"}.get(a.uti, "File")
        block = f"{label}: [{os.path.basename(rel)}]({rel})"
        if a.uti == "com.apple.m4a-audio":
            t = transcript_block(a)
            block += ("\n" + t) if t else ""
        return block
    return f"*(attachment {a.uti} without a file)*"


def split_lines(runs):
    """Group runs into lines: [(run, text), ...] per line, newline characters removed."""
    lines, cur = [], []
    for r in runs:
        parts = r.text.split("\n")
        for k, part in enumerate(parts):
            if k:
                lines.append((cur, r))
                cur = []
            if part:
                cur.append((r, part))
    if cur:
        lines.append((cur, cur[-1][0]))
    return lines


def render(piece_runs, attachments, namer, keep_tags, drop_first_line=None):
    """piece_runs: proto.Run list. attachments: ident -> snapshot.Attachment.
    drop_first_line: texts the first typed line is left out for (it repeats the title, the link
    card's own title, or is a name Notes made up such as "Saved Photo")."""
    rendered = Rendered(body="")
    out = []
    code = []
    first_text_seen = False

    def flush_code():
        if code:
            out.append("```\n" + "\n".join(code) + "\n```")
            code.clear()

    for segs, end_run in split_lines(piece_runs):
        para = segs[0][0] if segs else end_run
        if any(r.attachment_id for r, _ in segs):
            flush_code()
            text = "".join(inline(r, t, keep_tags, rendered.escaped) for r, t in segs if not r.attachment_id).strip()
            if text:
                out.append(text)
                rendered.typed_lines.append(text)
            for r, _ in segs:
                if not r.attachment_id:
                    continue
                a = attachments.get(r.attachment_id)
                if a is None:
                    rendered.missing.append(r.attachment_id)
                    continue
                block = attachment_block(a, rendered.assets, namer, rendered)
                if block:
                    out.append("")
                    out.append(block)
                    out.append("")
            continue
        plain = "".join(t for _, t in segs)
        if not first_text_seen and plain.strip():
            first_text_seen = True
            if norm(plain) in {norm(x) for x in (drop_first_line or ())}:
                continue
        if para.style == 4:
            code.append(plain)
            continue
        flush_code()
        if not plain.strip():
            out.append("")
            continue
        rendered.typed_lines.append(plain.strip())
        text = "".join(inline(r, t, keep_tags, rendered.escaped) for r, t in segs)
        indent = "    " * (para.indent or 0)
        if para.style in (0, 1):
            text = "## " + text.strip()
        elif para.style == 2:
            text = "### " + text.strip()
        elif para.style in (100, 101):
            text = indent + "- " + text.strip()
        elif para.style == 102:
            text = indent + "1. " + text.strip()
        elif para.style == 103:
            text = indent + ("- [x] " if para.checked else "- [ ] ") + text.strip()
        if para.quote:
            text = "> " + text
        out.append(text.rstrip())
    flush_code()
    body = "\n".join(out)
    body = re.sub(r"\n{3,}", "\n\n", body).strip("\n")
    rendered.body = body
    return rendered


def norm(s):
    return re.sub(r"\W+", " ", (s or "").lower()).strip()
