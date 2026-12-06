"""urlheading: notes headed with a bare web address: the old Evernote bookmarks (2006–2012), whose heading
is the address, often followed by the start of the owner's one-line description, and whose body holds the
link and that description as a quote:

    # http://www.example-type-blog.com/2008/04/21/ten-free-display-fonts-for-posters-...
    [http://www.example-type-blog.com/…](http://www.example-type-blog.com/…)
    > Free display fonts, good for posters.

The heading becomes the owner's description when the note has one ("> …", up to 150 characters), else the
words after the address in the heading when they are whole (not cut with "..."), with the site, else the
words in the address and its site ("Ten free display fonts for posters · example-type-blog.com"),
else, for a site's front page, the site ("example.org"); a YouTube
channel's address becomes its name, asked of YouTube (`fetch consent`). A first body line that is just the
link becomes a card line with that title. A YouTube video's address is `ytheading`'s.
"""
import re
from urllib.parse import urlsplit

from .common import FOOTER_SEP, LINK, Result, card, domain
from .tidy import words

URL_HEAD = re.compile(r"^(?:https?://|www\.)\S+")
VIDEO = re.compile(r"(?:youtube\.com/watch|youtu\.be/)")


def is_family(note):
    return bool(URL_HEAD.match(note.heading)) and not VIDEO.search(note.heading)


def full_url(note):
    head = URL_HEAD.match(note.heading).group(0)
    stem = re.sub(r"(?:\.\.\.|…)$", "", head)
    stem = stem if stem.startswith("http") else "http://" + stem
    for l in note.body_lines():
        for u in [m.group(2) for m in LINK.finditer(l)] + re.findall(r"https?://[^\s)\]>]+", l):
            if re.sub(r"^https?://", "", u).startswith(re.sub(r"^https?://", "", stem)):
                return u
    return None if head.endswith(("...", "…")) else stem


def extract(note):
    from .consent import YT_NAMED, fetched
    url = full_url(note)
    if not url:
        return None, "the address in the heading is cut and the body doesn't hold it"
    lines = note.body.split("\n")
    quote = next((l.strip()[1:].strip() for l in lines[1:] if l.strip().startswith(">") and l.strip()[1:].strip()), "")
    quote = re.sub(r"\s+", " ", LINK.sub(r"\1", quote)).strip()
    tail = URL_HEAD.sub("", note.heading).strip(" :-–")
    how = None
    if YT_NAMED.match(url) and (fetched(url) or {}).get("title"):
        title, how = f"{fetched(url)['title']} - YouTube", "YouTube channel: its name, from YouTube"
    elif quote and len(quote) <= 150 and not URL_HEAD.match(quote):
        title, how = quote, "the owner's description"
    elif tail and not tail.endswith(("...", "…")) and re.search(r"[A-Za-z]{3}", tail):
        title, how = f"{tail} · {domain(url)}", "the words after the address"
    elif words(url):
        title, how = f"{words(url)} · {domain(url)}", "the words in the address"
    elif not urlsplit(url).path.strip("/") and not urlsplit(url).query and domain(url):
        title, how = domain(url), "the site: a front page"
    else:
        return None, "no title: no description, and no words in the address"
    title = title.rstrip()
    label = title[: -len(f" · {domain(url)}")] if title.endswith(f" · {domain(url)}") else title
    first = next((i for i, l in enumerate(lines) if i and l.strip()), None)
    if first is not None:
        s = lines[first].strip()
        m = LINK.fullmatch(s)
        if (m and m.group(2) == url and re.sub(r"^https?://", "", m.group(1)).rstrip("/.…") in url) or s.strip("<>") == url:
            lines[first] = card(label, url)
            if first == 1:
                lines.insert(1, "")
    body = f"# {title}\n" + "\n".join(lines[1:])
    return Result(note.name, "urlheading", how, body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[f"heading from {how}"], rename=True), None
