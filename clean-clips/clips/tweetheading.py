"""tweetheading: tweet cards headed only "<author> on Twitter", with nothing of what the tweet said.

The heading takes the start of the tweet's text, as the cards imported from Apple Notes have it:
`<author> on Twitter: “<start of the text>”`, leaving out the @names a reply starts with. The text comes from
X's embed service (`fetch twitter`) when X still has the tweet; for a tweet X no longer has, from the Wayback
Machine's copy of its page taken closest to the note's created date (`fetch tweetwayback`: the tweet's address
and the date are all that is sent). A tweet's text the note did not show yet goes under the card as a quote,
with where it came from (without the t.co link that ends a tweet with a picture: it led to the picture, gone
with the tweet). A tweet that is only pictures, or only the @names it replies to and a picture, has no text to
give and stays as it is (its pictures can be described instead); so does one the Wayback Machine has no copy of.
"""
import html
import json
import re

from .common import WORK, Result
from .twitter import flat, quote_tweet_lines

HEADING = re.compile(r"^(?P<name>.+?) on (?:Twitter|X)$")
CARD = re.compile(r"^\*\*\[[^\]]*\]\((https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/(\w+)/status(?:es)?/(\d+))[^)]*\)\*\*")
TCO = re.compile(r"\s*https?://t\.co/\w+")


def words(text):
    """What the tweet says, for the heading: without t.co links, and without the @names a reply starts with."""
    return re.sub(r"^(?:\.?@\w+[\s,]*)+", "", TCO.sub("", text).strip()).strip()
_cache = {}


def load(name):
    if name not in _cache:
        p = WORK / "fetch" / f"{name}.json"
        _cache[name] = json.loads(p.read_text()) if p.exists() else {}
    return _cache[name]


def card_of(note):
    lines = note.body.split("\n")
    for i, l in enumerate(lines[1:8], 1):
        m = CARD.match(l.strip())
        if m:
            return i, m
    return None, None


def is_family(note):
    return bool(HEADING.match(note.heading or "")) and card_of(note)[0] is not None


def x_text(tid):
    rec = load("twitter").get(tid) or {}
    t = rec.get("tweet")
    if isinstance(t, str):
        try:
            t = json.loads(t)
        except ValueError:
            t = None
    return (t or {}).get("text", "") if isinstance(t, dict) and str(rec.get("status")) == "200" else ""


def wayback(tid):
    return load("tweetwayback").get(tid) or {}


def wanted(note):
    """(tweet id, its address) when X has no text for it: what `fetch tweetwayback` asks about."""
    i, m = card_of(note)
    if i is None or x_text(m.group(3)).strip():
        return None
    return m.group(3), m.group(1)


def extract(note):
    i, m = card_of(note)
    tid = m.group(3)
    text, source = x_text(tid), None
    if not words(text):
        w = wayback(tid)
        text, source = html.unescape(w.get("text", "")), w.get("snapshot_date")    # the page escaped it twice
        text = re.sub(r"(?:\s*https?://t\.co/\w+)+\s*$", "", text)     # the tweet's picture, gone with it
    shown = words(html.unescape(text))
    if not shown:
        return None, ("the tweet has no text (only pictures)" if not source and x_text(tid) == "" and load("twitter").get(tid, {}).get("status") in ("200", 200)
                      else "no text for the tweet (X and the Wayback Machine have none)")
    name = HEADING.match(note.heading).group("name")
    heading = f"{name} on Twitter: “{flat(shown, 100)}”"
    lines = note.body.split("\n")
    lines[0] = f"# {heading}"
    note_text = re.sub(r"\s+", " ", note.body)
    if re.sub(r"\s+", " ", shown)[:60] not in note_text:        # the text is not in the note yet: a quote under the card
        at = i + 1
        while at < len(lines) and lines[at].strip().startswith(("*This link no longer works", "*Replying to")):
            at += 1
        q = ["> " + l if l else ">" for l in quote_tweet_lines(html.unescape(text).strip())]
        if source:
            q += ["", f"*The tweet's text from the Wayback Machine's copy of {source}.*"]
        lines[at:at] = q
    body = "\n".join(lines)
    return Result(note.name, "tweetheading", "from the Wayback Machine" if source else "from X", body + note.text[len(note.body):],
                  notes=[f"heading: {note.heading} → {heading[:140]}"], rename=True), None
