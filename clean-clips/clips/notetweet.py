"""Tweets saved in 2021–2022 as note-tweet-<n> notes, made into a link card.

Each such note holds a tweet as Twitter's embed widget drew it (avatar, name, "Follow", the text, the
pictures, the time, "Copy link", "Read 8 replies"), a list of the tweet's videos, the tweet's URL,
and a screenshot of the tweet (linked twice: once under a hashed name). The widget's text lost the
tweet's line breaks (it is wrapped at about 70 characters, with markdown escapes), so the card's text
comes from X's embed service, as for the Evernote clips (twitter.py), and the note's own copy is used
when X no longer has the tweet.

The card's picture is the screenshot. Below the text: the tweet's animation (the note has each video
as a GIF, twice, at two sizes: the larger is kept), its photos and link pictures, and its video links.
Avatars, emoji, the widget's icons and the screenshot's copy go.
"""
import html
import re

from datetime import datetime

from PIL import Image

from . import twitter
from .common import PICTURE, VAULT, Note, Result, card, picture_path, picture_ref, picture_size, quote, sha1

SOURCE = re.compile(r"^https?://(?:mobile\.)?twitter\.com/([\w*\\]+)/status/(\d+)(?:\?\S*)?$")
STAMP = re.compile(r"^\[(\d{1,2}:\d\d [AP]M ·\s+\w{3} \d{1,2},\s+\d{4})\]\(", re.S)
NAME = re.compile(r"^\[(?P<label>(?:\\.|[^\[\]\\]|!\[[^\]]*\]\([^)]*\))+)\]\(https://twitter\.com/(?P<handle>\w+)\?ref_src[^)]*\)$", re.S)
VIDEO = re.compile(r"^-\s+<(https://video\.twimg\.com/[^>]+)>$")
ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!<>|~&])")
TRACKING = re.compile(r"\?ref_src=[^)\s]*")
# The widget's own paragraphs, outside the tweet.
CHROME = re.compile(r"""^(?:·|Copy\ link|GIF|View|Automated|The\ following\ media\ includes\ potentially\ sensitive\ content\.?|Video\(s\)\ in\ tweet:|Videos?\ in\ tweet:
  |\[Follow\]\(.*|\[Watch\ on\s+Twitter\]\(.*|\[Read\ the\ full\ conversation\ on\s+Twitter\]\(.*
  |\[Read\ more\ on\s+Twitter\]\(.*|\[Explore\ what.s\ happening\ on\s+Twitter\]\(.*
  |\[Read\ [\d.,]+[KM]?\s+repl(?:y|ies)\]\(.*|(?:\[(?:[\d.,]*[KM]?|Reply|See\s+the\s+latest\s+COVID-19\s+information\s+on\s+Twitter)\]\([^)]*\))+
  |\[Replying\s+to\s.*|\\?\[[\d.,]*[KM]?\\?\]\(https://twitter\.com/intent/.*
  |\[\ ?@\w+\]\(.*|\[\w{3}\ \d{1,2},\s+\d{4}\]\(.*)$""", re.X | re.S)
PIC_ITEM = re.compile(r"\[?!\[[^\]]*\]\(([^)\s]+)\)(?:\]\(([^)\s]+)\))?")
HASHTAG = re.compile(r"\[\s?(\\?[#@＃][^\]]+)\]\(https://twitter\.com/[^)]*\)")
GENERIC_HEADING = re.compile(r"^Tweet from @")


def unescape(s):
    return ESCAPE.sub(r"\1", s)


def paragraphs(note):
    return [p.strip() for p in re.split(r"\n[ \t]*\n", note.body.split("\n", 1)[1] if "\n" in note.body else "")
            if p.strip()]


def source(note):
    for p in reversed(paragraphs(note)):
        m = SOURCE.match(unescape(p))
        if m:
            return m.group(1), m.group(2)
    return None


def is_family(note):
    return note.name.startswith("note-tweet-") and source(note) is not None


def ids_to_fetch(note):
    return [source(note)[1]]


def pictures_only(p):
    """[(vault path, link)] when the paragraph holds only pictures, else None."""
    items = PIC_ITEM.findall(p)
    if not items or PIC_ITEM.sub("", p).strip():
        return None
    return [(picture_path(ref), link) for ref, link in items if picture_path(ref)]


def name_of(p):
    """(name, handle) for a paragraph that only links an author's profile by name."""
    m = NAME.match(p)
    if not m:
        return None
    label = re.sub(r"\s+", " ", PIC_ITEM.sub("", m.group("label"))).strip()
    label = unescape(re.sub(r"\s*@" + re.escape(m.group("handle")) + r"$", "", label, flags=re.I)).strip()
    return None if not label or label.startswith("@") else (label, m.group("handle"))


def widget_text(paras):
    """The tweet's text as the widget shows it: paragraphs, each on one line (its line breaks are the
    widget's), links to hashtags and people as plain text."""
    out = []
    for k, p in enumerate(paras):
        if re.match(r"^\\\[[\w.-]+\.[a-z]{2,}\b", p):
            break                                         # a link's preview, broken up by the conversion: it ends the tweet
        if pictures_only(p) is not None or CHROME.match(p):
            continue
        if k and re.match(r"^\[[^\]]+\]\(https://t\.co/[^)]*\)$", p, re.S) and "t.co" in (paras[k - 1] or ""):
            continue                                      # the title of a link's preview
        p = PIC_ITEM.sub("", p)                           # emoji drawn as pictures
        p = HASHTAG.sub(lambda m: m.group(1), p)
        p = TRACKING.sub("", p)
        p = html.unescape(unescape(re.sub(r"\s*\n\s*", " ", p))).strip()
        if p:
            out.append(p)
    return "\n\n".join(out)


def animation_groups(rels):
    """The note's animations, grouped by what they show (each video is saved at two sizes)."""
    def thumb(rel):
        with Image.open(VAULT / rel) as im:
            im.seek(0)
            return list(im.convert("L").resize((8, 8)).getdata())
    groups = []
    for rel in rels:
        t = thumb(rel)
        for g in groups:
            if sum(abs(a - b) for a, b in zip(t, g[0])) / 64 < 20:
                g[1].append(rel)
                break
        else:
            groups.append((t, [rel]))
    return [g[1] for g in groups]


def extract(note: Note):
    """Returns (Result, None), or (None, reason) for a note left as it is."""
    _, tid = source(note)                              # its handle may be mangled (ID*AA*Carmack)
    paras = paragraphs(note)
    st = next((i for i, p in enumerate(paras) if STAMP.match(p)), None)
    if st is None:
        return None, "no time line: not the widget's layout"
    follows = [i for i in range(st) if paras[i].startswith("[Follow](")]
    upto = follows[-1] if follows else st
    nm = next((i for i in range(upto - 1, -1, -1) if name_of(paras[i])), None)
    if nm is None:
        return None, "no author line"
    clip_name, main_handle = name_of(paras[nm])
    url = f"https://twitter.com/{main_handle}/status/{tid}"
    notes_ = [] if f"/status/{tid}" in paras[st] else ["the time line links another tweet than the note's URL: check"]
    head = nm - 1 if nm and pictures_only(paras[nm - 1]) else nm
    tweet_from = (follows[-1] if follows else nm) + 1
    region = {}                                           # paragraph index -> parent / head / tweet / after
    for i in range(len(paras)):
        region[i] = ("parent" if i < head else "head" if i < tweet_from else "tweet" if i < st else "after")
    parent = next((name_of(paras[i]) for i in range(head) if name_of(paras[i])), None)
    rec = twitter.fetched(tid)
    t = rec.get("tweet") if rec.get("status") == 200 else None
    if t is None and rec.get("status") not in ("gone", 404):
        return None, "not asked of X yet (run fetch twitter)"

    # --- what the card says
    if t:
        x = twitter.from_x(t, tid)
        screen, date, body, extra_kind = x["screen"], x["date"], x["body"], x["extra_kind"]
        quote_lines = x["quote_lines"]
        dead = None
    else:
        screen, extra_kind = main_handle, None
        stamp = re.sub(r"\s+", " ", STAMP.match(paras[st]).group(1))
        d = datetime.strptime(stamp.split(" · ")[1], "%b %d, %Y")
        date = f"{d.day} {d.strftime('%b %Y')}"
        body = widget_text([paras[i] for i in range(tweet_from, st)])
        quote_lines = twitter.quote_tweet_lines(body) if body else []
        if parent:
            ptxt = widget_text([paras[i] for i in range(head) if not name_of(paras[i])])
            if ptxt:
                quote_lines = [("REPLYING", parent[0], parent[1], ptxt), ""] + quote_lines
        dead = f"X: tweet not found, checked {rec['checked']}"
        notes_.append("X no longer has this tweet: text from the note's copy, marked #deadLink")
    name = clip_name                                      # the name when the tweet was saved; X gives today's
    twitter.resolve_replying(quote_lines, name, screen)

    # --- pictures
    shot = next((rel for p in paras for rel, _ in (pictures_only(p) or []) if rel.endswith("-screenshot.png")), None)
    shot_sha = sha1(VAULT / shot) if shot and (VAULT / shot).is_file() else None
    anims, tweet_pics, posters, dropped, kept_after = [], [], [], [], []
    for i, p in enumerate(paras):
        items = pictures_only(p)
        refs = [(rel, None) for rel in map(picture_path, PICTURE.findall(p)) if rel] if items is None else items
        for rel, link in refs:
            if rel == shot:
                continue
            if not (VAULT / rel).is_file():
                dropped.append(rel)
                notes_.append(f"link to a missing file dropped: {rel.rsplit('/', 1)[-1]}")
                continue
            kind = twitter.picture_kind(rel)
            if kind in ("emoji", "small", "unreadable") or sha1(VAULT / rel) == shot_sha:
                dropped.append(rel)
            elif kind == "animation":
                anims.append(rel)
            elif region[i] in ("tweet", "parent"):
                nxt = paras[i + 1] if i + 1 < len(paras) else ""
                if region[i] == "parent" and not (parent and parent[1].lower() == main_handle.lower()):
                    dropped.append(rel)                   # someone else's tweet, replied to
                else:                                     # the tweet, or the author's earlier tweet in a thread
                    (posters if nxt == "GIF" or nxt.startswith("[Watch on") else tweet_pics).append(rel)
            else:
                kept_after.append(rel)
                notes_.append(f"picture kept: {rel.rsplit('/', 1)[-1]}")
    kept_anims = []
    for g in animation_groups(anims):
        best = max(g, key=lambda r: picture_size(r)[0] * picture_size(r)[1])
        kept_anims.append(best)
        dropped += [r for r in g if r != best]
    if kept_anims:
        dropped += posters
    else:
        tweet_pics = posters + tweet_pics
    videos = [m.group(1) for p in paras for l in p.split("\n") for m in [VIDEO.match(l.strip())] if m]

    # --- the owner's text: anything that is neither the widget's nor the tweet's
    owner = []
    for i, p in enumerate(paras):
        if region[i] in ("head", "tweet") or (region[i] == "parent" and parent):
            continue
        if (pictures_only(p) is not None or CHROME.match(p) or name_of(p) or STAMP.match(p)
                or SOURCE.match(unescape(p)) or all(VIDEO.match(l.strip()) for l in p.split("\n"))):
            continue
        owner.append(p)
        notes_.append(f"kept text: {twitter.flat(p, 120)}")

    # --- the note
    heading = note.heading
    if GENERIC_HEADING.match(heading):
        heading = f"{name} on Twitter" + (f": “{twitter.flat(body, 100)}”" if body else "")
    pics = kept_anims + tweet_pics
    card_pic = shot or (pics.pop(0) if pics else None)
    out = [f"# {heading}", ""]
    out.append(card(f"{name} on Twitter", url, [f"@{screen}", date, extra_kind], card_pic, [], dead))
    if quote_lines:
        out.append(quote(quote_lines))
    for rel in pics + kept_after:
        out += ["", f"![]({picture_ref(rel)})"]
    if videos:
        out += [""] + [f"[Video]({v})" for v in videos]
    if owner:
        out += ["", "\n\n".join(owner)]
    text = "\n".join(out) + "\n\n___\n" + note.footer_with_tag("#twitter", "#deadLink" if dead else None)
    if not note.text.endswith("\n"):
        text = text.rstrip("\n")
    kept = ([shot] if shot else []) + pics + kept_after + ([card_pic] if card_pic and card_pic != shot else [])
    return Result(note.name, "notetweet", "X" if t else "note's copy", text, kept, sorted(set(dropped)),
                  owner, notes_, []), None
