"""firstline: notes with text under a heading that says nothing ("Untitled", "Note", "New note", "Screenshot",
"Photo", "IMG_0249", a number, "Mailed in note", "Untitled Quick Note", "Screen clip", an Apple Notes date) take their heading from their own first line of text, as Apple Notes titles a
note: its first words, without the Markdown around them (a link shows as its text, a bare address as the
words in it and its site), cut at a word within 80 characters. A line that says no more than the heading
(another file name, a picture's address, a mail signature, an e-mail address) is passed over for the next;
when no line says more, the first address gives its last word and its site ("Lamp · example.com"),
or its site alone. The text itself is left as it is.

A copy merged into the note keeps its own footer above the note's ("___", then "Also saved in Apple Notes ·
created …"): that is not the note's text, and its lines are never read for a heading (round 27).

Notes that are only pictures are not here (`described` titles them from the pictures), and neither are
clips of a tweet (`twitter` makes them a card) nor notes that are only a heading. Every note changed is
marked for a new name.
"""
import re
from urllib.parse import unquote, urlsplit

from .common import FOOTER_SEP, PICTURE, Result, domain
from .tidy import words

SAYS_NOTHING = re.compile(r"^(?:untitled(?: note| document| quick note| snapshot note)?(?: \d+)?|note|new note|notes"
                          r"|screenshot(?: \d+)?|screen ?shot[\d\s.at-]*|screen\s+clip|mailed in note|snapshot|camera roll"
                          r"|(?:photo|note) \d{4}-\d\d-\d\d \d\d:\d\d"
                          r"|photo(?: \d+)?|image|picture|img[_ -]?\d+(?:\.\w+)?(?: \(\d+×\d+\))?|dsc[_ -]?\d+|\d{1,12}|document"
                          r"|home|index)$", re.I)
LINK = re.compile(r"!?\[((?:[^\]\\]|\\.)*)\]\([^)]*\)")
URL = re.compile(r"^<?(https?://\S+?)>?$")
STAMP = re.compile(r"^\[?\d{1,2}[/.]\d{1,2}[/.]\d{2,4},? \d{1,2}:\d\d(?::\d\d)?\]?\s*")
MAX = 80


def plain(line):
    """A line's words without Markdown: headings, quotes, bullets, emphasis, links as their text."""
    s = line.strip()
    s = re.sub(r"^(?:#{1,6}|>|[-*+•]|\d+[.)]|--|//)\s+", "", s)     # Markdown, and a code comment's mark
    s = re.sub(r"^(?:#{1,6}|>|[-*+•]|\d+[.)])\s+", "", s)
    s = LINK.sub(lambda m: m.group(1), s).replace("\\[", "[").replace("\\]", "]")
    s = re.sub(r"(\*\*|__|\*|_|`)(.+?)\1", r"\2", s)
    s = STAMP.sub("", s)
    s = re.sub(r"[\ue000-\uf8ff]", "", s)                # icon-font glyphs a web page drew as letters
    return re.sub(r"\s+", " ", s).strip()


def cut(s):
    s = s.strip().rstrip(":;,")
    if len(s) <= MAX:
        return s
    s = s[:MAX + 1]
    return s[:s.rfind(" ")].rstrip(" ,;:-–—") if " " in s else s[:MAX]


SKIP = re.compile(r"^sent from (?:my )?\w+|^sent with |\S+@\S+\.\w{2,}|^text in the picture", re.I)   # signatures, e-mail
IMAGE = re.compile(r"\.(?:jpe?g|png|gif|webp|bmp|heic)(?:[?#]|$)|googleusercontent\.com|ggpht\.com|cloudfront\.net"
                   r"|media\.tumblr\.com|img\.\w+\.\w+|i\.imgur\.com|pbs\.twimg\.com", re.I)


MERGED = ("Also saved in Apple Notes", "Imported from Apple Notes")


def own_lines(note):
    """The body's lines after the heading, up to the footer of a copy merged into the note."""
    lines = note.body.split("\n")[1:]
    for i, l in enumerate(lines):
        if l.strip() == "___" and next((x.strip() for x in lines[i + 1:] if x.strip()), "").startswith(MERGED):
            return lines[:i]
    return lines


def says_nothing(t):
    from .described import says_nothing as file_name
    return bool(SAYS_NOTHING.match(t.strip())) or file_name(t)


def title_of(note):
    """The heading the first line of the note's text that says something gives it, and where it came from;
    or (None, why). A line that only repeats a file name, a signature or an e-mail address is passed over."""
    first_url = None
    for line in own_lines(note):
        s = line.strip()
        if not s or PICTURE.fullmatch(s) or re.fullmatch(r"\[\s*!\[[^\]]*\]\([^)]*\)\s*\]\([^)]*\)", s):
            continue
        card = re.match(r"^\*\*\[((?:[^\]\\]|\\.)*)\]\(", s)
        if card:                                         # a link card: its label, unless that says nothing either
            t = plain(card.group(1))
            if len(re.findall(r"[^\W\d_]", t)) >= 3 and not says_nothing(t):
                return cut(t), "its first line"
            continue
        m = URL.match(s) or (LINK.fullmatch(s) and URL.match(re.search(r"\]\(([^)]*)\)", s).group(1)))
        if m and (URL.match(s) or URL.match(plain(s))):
            url = m.group(1)
            w = words(url) or words(re.sub(r"(?<=[a-z])(?=[A-Z])", "-", url))   # "UnitConverter.mp4"
            if w and not IMAGE.search(url) and not says_nothing(w):
                return f"{cut(w)} · {domain(url)}", "the address on its first line"
            first_url = first_url or url
            continue
        t = plain(s)
        if len(re.findall(r"[^\W\d_]", t)) >= 3 and not SKIP.search(t) and not says_nothing(t):
            return cut(t), "its first line"
    if first_url and domain(first_url):                  # nothing better: the address's last word and its site
        last = re.sub(r"\.\w{2,4}$", "", unquote(urlsplit(first_url).path.rstrip("/").rsplit("/", 1)[-1]))
        word = last if re.fullmatch(r"[A-Za-z][a-z-]{2,40}\d?", last) and not says_nothing(last) else ""
        return (f"{word[0].upper()}{word[1:]} · " if word else "") + domain(first_url), "the address on its first line"
    return None, "no line of text that says more than the heading"


def is_family(note):
    if not SAYS_NOTHING.match(note.heading.strip()):
        return False
    lines = [l.strip() for l in own_lines(note) if l.strip()]
    return bool(lines) and not all(PICTURE.fullmatch(l) or l.startswith("[![") for l in lines)


def extract(note):
    title, how = title_of(note)
    if not title:
        return None, how
    lines = note.body.split("\n")
    lines[0] = f"# {title}"
    body = "\n".join(lines)
    return Result(note.name, "firstline", how, body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[f"heading: {note.heading} → {title}"], rename=True), None
