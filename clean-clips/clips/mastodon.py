"""mastodon: saved Mastodon posts headed only with their author: "Jane Doe (@jane@example.social)". The heading
takes the start of the post, as tweet cards have it: `Jane Doe on Mastodon: “<start of the post>”`, from the
post's text quoted under the card. Left out of the heading: the "Attached: 1 image" line, the @names a reply
starts with, "RT @name", a repost's "(@name · Jan 5, 2018)" line, addresses and a line of only hashtags. A
post with no text of its own (only pictures, or text the phone read from a picture) stays as it is. The note is
marked for a new name. Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is
from .twitter import flat

HEADING = re.compile(r"^(?P<name>.+?) \(@(?P<user>[\w.]+)@(?P<inst>[\w.-]+\.[a-z]{2,})\)$")
SKIP = re.compile(r"^(?:Attached: \d+ (?:images?|videos?|audios?|files?)|\(@\w+ · [^)]*\)|https?://\S+|#\w+(?:\s+#\w+)*)$")


def post_text(note):
    """The post's words, from the quote under the card: (text, why not)."""
    lines = note.body.split("\n")
    card = next((i for i, l in enumerate(lines[1:8], 1) if l.startswith("**[")), None)
    if card is None:
        return None, "no card"
    quote = []
    for l in lines[card + 1:]:
        if l.startswith("*This link no longer works"):
            continue
        if not l.startswith(">"):
            break
        quote.append(re.sub(r"^> ?", "", l))
    if quote and quote[0].strip().startswith("*Text in the picture:*"):
        return None, "the quote is text read from a picture"
    kept = [q.strip() for q in quote if q.strip() and not SKIP.match(q.strip())]
    text = " ".join(kept)
    text = re.sub(r"^(?:RT\s+)?(?:@[\w.]+(?:@[\w.-]+)?[\s,]*)+", "", text)           # a reply's or a repost's @names
    text = re.sub(r"https?://\S+", "", text)
    text = text.strip()
    if len(re.findall(r"\w", text)) < 3:
        return None, "no text of its own"
    return text, None


def is_family(note):
    return note.name not in keep_as_is() and bool(HEADING.match(note.heading or ""))


def extract(note):
    text, why = post_text(note)
    if not text:
        return None, why
    name = HEADING.match(note.heading).group("name")
    name = re.sub(r"\s*[-–|]?\s+on\s+(?:Patreon|Ko-fi|itch\.io|Twitter|Bluesky)$", "", name)
    heading = f"{name} on Mastodon: “{flat(text, 100)}”"
    lines = note.body.split("\n")
    lines[0] = f"# {heading}"
    return Result(note.name, "mastodon", "heading from the post", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"{note.heading} → {heading}"], rename=True), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Mastodon headings", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
