"""Tweets clipped by Evernote, made into a link card.

A note belongs to this family when it came from Evernote, its body ends with the bare URL of a tweet
(Evernote's source line), and it holds some of the page around the tweet: "Log in", the cookie
banner, "Something went wrong" (also as a "# " line), "# Conversation", the counts of retweets and likes;
or, under a heading that says nothing ("Untitled"), just the tweet as the page showed it (its author's
name and handle, then its text). Notes written around a tweet link, without the page, are not part of it.

The card is made from what X's embed service says about the tweet (`python3 -m clips fetch twitter`
asks it, and keeps the answers in WORK/fetch/): the author, the date, the text with its links shown
in full, the tweet it replies to (cut short), the tweet it quotes, and its own pictures (a still for
a video or a GIF). The author's own follow-ups that the page shows (a thread, often the code of a
tweetcart) are added after the tweet. When X no longer has the tweet, the card is made from the
tweet as the clip shows it, and marked as a dead link; a note whose clip doesn't show it either is
left as it is.

A note whose heading says nothing ("Untitled", "Shared content", "Twitter") gets the tweet's, as
in the link cards of the notes imported from Apple Notes: `<author> on Twitter: “<start of the text>”`.

Kept from the clip: pictures that aren't the page's own, and text that is neither the page's (menus,
buttons, counts, other people's replies) nor the tweet's, above or below the card as it was.
"""
import html
import json
import re
from datetime import datetime

from .common import PICTURE, VAULT, WORK, Note, Result, card, picture_path, picture_ref, picture_size, quote

SOURCE = re.compile(r"^https?://(?:www\.|mobile\.|m\.)?(?:twitter|x)\.com/(\w+)/status(?:es)?/(\d+)\S*$")
STATUS = re.compile(r"(?:twitter|x)\.com/(\w+)/status(?:es)?/(\d+)")
PROFILE = re.compile(r"^\[(?!Replying to)(?P<label>[^\]]+)\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/"
                     r"(?!(?:signup|login|logout|session|i|search|hashtag|home|explore|settings|notifications|messages"
                     r"|intent|share|tos|privacy|help|download|account)\b)(?P<handle>\w{1,15})/?\)"
                     r"(?: · \[[^\]]+\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/(?P=handle)/status/(?P<id>\d+)\))?$", re.I)
DATED_AUTHOR = re.compile(r"^\[[^\]]{1,12}\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/(?P<handle>\w{1,15})/status/"
                          r"(?P<id>\d+)\) (?:\*\*(?P<label>[^*]+)\*\*\s*\W?@(?P=handle)"           # 2016: [Nov 22](…) **Name** @handle
                          r"|\[(?P<label2>[^\]]+)\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/(?P=handle)/?\))$")  # 2017
STAMP = re.compile(r"^\[?\d{1,2}:\d\d\s?[ap]m\s?[·-]\s?(?P<date>\d{1,2} \w{3,9} \d{4})", re.I)
TAG_LINK = re.compile(r"\[([#@＃]\w+)\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/[^)]*\)")
EVERNOTE_TITLE = re.compile(r"^(?:\(\d+\) )?(?P<name>.+?) on Twitter\b")
EVERNOTE_TITLE_TEXT = re.compile(r"^(?:\(\d+\) )?(?P<name>.+?) on Twitter(?:: [\"“](?P<text>.*?)[\"”]?)?\s*$")
GENERIC_HEADING = re.compile(r"^(?:|Untitled|Shared content|Twitter|Tweet / Twitter|Tweet|X|Post / X|Conversation"
                             r"|Something went wrong.*)$", re.I)

# Lines that only Twitter's page has: one of them makes a note a clip of the page.
MARK = re.compile(r"""^(?:Log\ in|Sign\ up|Not\ now|Download\ the\ app|Switch\ to\ the\ app|See\ new\ Tweets
  |Something\ went\ wrong.*|Sorry,\ Twitter\ is\ taking\ too\ long.*|\#{1,3}\ Conversation|By\ using\ Twitter.*
  |\[(?:Log\ in|Sign\ up)\]\(.*|.*\[View\ keyboard\ shortcuts\].*|Replying\ to(?:\ .*)?
  |\[\d[\d,.]*[KM]?\ (?:Retweets?|Likes?|Quote\ Tweets?)\]\(.*|\*\ \[(?:Retweets|Likes)\ \d.*
  |\d[\d,.]*\ retweets?\ \d[\d,.]*\ likes?|Tweet\ text.*|Embed\ Tweet|Copy\ link\ to\ Tweet|Who\ to\ follow
  |Back\ to\ top|Conversation|\[(?:Retweets|Likes|Quote\ Tweets?)\]\(.*
  |\*\ \[(?:Reply|Retweet|Favorite|[\d,.]+\ (?:Retweets?|Favorites?))\]\(.*)$""", re.X)

# Every line of the page that isn't a tweet's text.
UI = re.compile(r"""^(?:(?:\#\ )?Sorry,\ that\ page\ doesn.t\ exist!.*|Why\ not\ try\ a\ \[?search(?:\]\([^)]*\))?\ to\ find\ something\ else\?|
    \#{1,3}|·|Close|Log\ in|Sign\ up|Not\ now|Download\ the\ app|Try\ again|Retry|Refresh|See\ new\ Tweets|GIF
  |Tweet|Quote\ Tweet|Show\ this\ thread|Follow|Following|Reply|Retweet|Like|Retweeted|Liked|Replying\ to
  |Embed\ Tweet|Copy\ link\ to\ Tweet|Promoted|Who\ to\ follow|Back\ to\ top|Translate\ Tweet|Show\ more\ replies
  |More\ replies|Show\ replies|Thread|We.ve\ updated\ our\ \[?Privacy.*|\d+\.|\#{1,3}\ (?:Ancestors|Replies)|\*\*Replies\*\*|\*\*[\d,.]+[KM]?\*\*\ Retweets?.*
  |·\ \d+[smhd]|·\ \w{3}\ \d{1,2}|Your\ browser\ doesn.t\ support\ the\ playback\ of\ this\ video\.?|[Ii]n\ reply\ to\ @\w+|Show\ more|Show\ less|Conversation|\*|Favorite|Favorited|More|Open\ in\ app|Open\ in\ Twitter\ App
  |See\ what.s\ happening\ on\ Twitter|\[?\d{1,2}:\d\d\s?[AaPp][Mm]\s?[·-]\s?\d{1,2}\ \w{3,9}\ \d{4}.*
  |Get\ the\ most\ out\ of\ Twitter.*|Twitter\ is\ the\ best\ place.*|By\ using\ Twitter.*|Something\ went\ wrong.*
  |Sorry,\ Twitter\ is\ taking\ too\ long.*|Never\ miss\ a\ Tweet.*|Switch\ to\ the\ app|Twitter\ is\ better\ on\ the\ app
  |\#{1,3}\ (?:Conversation|Thread|To\ view\ keyboard\ shortcuts.*|\[View\ keyboard\ shortcuts\].*|Something\ went\ wrong.*
          |New\ to\ Twitter\?|Relevant\ people|What’s\ happening|Trends.*)
  |\[(?:Log\ in|Sign\ up)\]\(.*|\[?Replying\ to\ .*|Tweet\ text.*|\[?Reply\ to\ .*
  |\d[\d,.]*[KM]?|\d[\d,.]*[KM]?\ views?.*|\d{1,2}:\d\d(?:\ /\ \d{1,2}:\d\d)?
  |\[\d[\d,.]*[KM]?\ (?:Retweets?|Likes?|Quote\ Tweets?|Replies|Comments?)\]\(.*
  |\[(?:\d[\d,.]*[KM]?|Retweets?|Likes?|Quote\ Tweets?)\]\(https?://(?:mobile\.)?twitter\.com/\w+/status/\d+/.*
  |\*\ \[(?:Reply|Retweet|Favorite|More|[\d,.]+\ (?:Retweets?|Favorites?|Likes?))\]\(.*
  |\*\ \[(?:Retweets|Likes)\ \d.*|\d[\d,.]*\ retweets?\ \d[\d,.]*\ likes?
  |\d+\.\ (?:\[@\w+\]\(https?://(?:mobile\.)?twitter\.com/\w+\).*|\d+\ retweets?.*)
  |\[\d{1,2}\ \w{3}(?:\ \d{4})?\]\(.*|\[\d{1,2}[smhd]\]\(.*
  |\[[^\]]*\]\(https?://help\.twitter\.com.*|.*·\ \[Twitter\ (?:Web\ App|for\ [\w ]+)\]\(.*
  |\#{1,3}\ .*(?:\ on\ Twitter|\ /\ Twitter|\ on\ X|\ /\ X)\b.*)$""", re.X)

FETCHED_FILE = WORK / "fetch" / "twitter.json"
_fetched = None


def fetched(tid):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(tid) or {}


def source(note):
    lines = [l.strip() for l in note.body_lines() if l.strip()]
    m = SOURCE.match(lines[-1]) if lines else None
    return (m.group(1), m.group(2)) if m else None


def page_lines(note):
    """The body's lines after the heading, without the source line at the end."""
    lines = note.body_lines()
    while lines and not lines[-1].strip():
        lines.pop()
    return lines[:-1]


def is_family(note):
    if "#fromEvernote" not in note.footer or not source(note):
        return False
    lines = page_lines(note)
    return (any(MARK.match(re.sub(r"^#{1,3}\s+", "", l.strip())) for l in lines)
            or (GENERIC_HEADING.match(note.heading) is not None and bool(blocks(lines))))


def blocks(lines):
    """The tweets a page shows, in order: dicts with the author's handle and name, the tweet's id if the
    page links it, the index of the author's line and the indexes of the lines after it. A tweet starts
    at a line that only links its author's profile (not one after "Replying to")."""
    out, cur, prev = [], None, ""
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        m = PROFILE.match(re.sub(r"^\d+\.\s+", "", line)) or DATED_AUTHOR.match(line)
        if m and not prev.startswith("Replying to"):
            h = m.group("handle")
            label = m.group("label") or (m.groupdict().get("label2") or "").strip()
            if not (cur and cur["handle"].lower() == h.lower() and not cur["lines"]):   # name, then @handle
                name = label[:-len(h) - 1] if label.endswith("@" + h) else None if label.startswith("@") else label
                name = name and re.sub(r"[\s\u200e\u200f–-]+$", "", name.strip()) or None
                cur = {"handle": h, "name": name, "id": m.group("id"), "start": i, "lines": []}
                out.append(cur)
            prev = line
            continue
        if cur is not None:
            s = STATUS.search(line)
            if s and cur["id"] is None and s.group(1).lower() == cur["handle"].lower():
                cur["id"] = s.group(2)
            cur["lines"].append(i)
        prev = line
    return out


def ids_to_fetch(note):
    """The tweet, and the author's later tweets that the page shows (a thread, or replies)."""
    handle, tid = source(note)
    ids = [tid]
    for b in blocks(page_lines(note)):
        if b["handle"].lower() == handle.lower() and b["id"] and b["id"] not in ids and int(b["id"]) > int(tid):
            ids.append(b["id"])
    return ids


def tweet_text(t):
    """The text a reader sees: within display_text_range, t.co links shown as their target, the
    link to the tweet's own pictures left out."""
    cps = list(t.get("text", ""))                      # X's indices count code points
    lo, hi = t.get("display_text_range") or [0, len(cps)]
    reps = []
    ents = t.get("entities") or {}
    for u in ents.get("urls", []):
        if not u.get("expanded_url"):
            continue                                   # a word X linked by itself (e.g. "Itch.io"): left as written
        reps.append((*u["indices"], f"[{u.get('display_url') or u['expanded_url']}]({u['expanded_url']})"))
    for m in ents.get("media", []):
        reps.append((*m["indices"], ""))
    out, i = [], lo
    for a, b, r in sorted(reps):
        if a < i or a >= hi:
            continue
        out += ["".join(cps[i:a]), r]
        i = b
    out.append("".join(cps[i:hi]))
    return html.unescape("".join(out)).strip()


def snowflake_date(tid):
    """The day a tweet was posted, from its number (tweets since November 2010 carry their time in it)."""
    ms = (int(tid) >> 22) + 1288834974657
    return datetime.utcfromtimestamp(ms / 1000).strftime("%-d %b %Y") if int(tid) > 30000000000000000 else None


def when(t):
    try:
        d = datetime.strptime(t["created_at"][:19], "%Y-%m-%dT%H:%M:%S")
    except (KeyError, ValueError):
        return None
    return f"{d.day} {d.strftime('%b %Y')}"


def flat(text, limit):
    """One line, links shown as their text, cut at a word near `limit`."""
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0] if " " in s[limit // 2:limit] else s[:limit]
    return cut.rstrip(" ,.;:") + "…"


def norm(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[\W_]+", "", html.unescape(s).lower())


def picture_kind(rel):
    if rel.lower().endswith(".svg"):
        return "emoji"
    size = picture_size(rel)
    if not size:
        return "unreadable"
    if min(size) <= 120:
        return "small"
    try:
        from PIL import Image
        with Image.open(VAULT / rel) as im:
            if getattr(im, "n_frames", 1) > 1:
                return "animation"
    except Exception:
        pass
    return "big"


def clip_tweet(lines, blk):
    """The tweet as a mobile page shows it: (text lines, picture paths, date)."""
    text, pics, date = [], [], None
    for i in blk["lines"]:
        line = lines[i].strip()
        st = STAMP.match(line)
        if st:
            date = st.group("date")
            break
        pics += [picture_path(r) for r in PICTURE.findall(line) if picture_path(r)]
        rest = re.sub(r"!\[[^\]]*\]\([^)\s]+\)", "", line).strip()
        if rest and not UI.match(rest) and not PROFILE.match(rest):
            text.append(TAG_LINK.sub(r"\1", rest))
    return text, pics, date


def quote_tweet_lines(text):
    lines = [l.rstrip() for l in text.split("\n")]
    lines[0] = "“" + lines[0]
    lines[-1] = lines[-1] + "”"
    return lines


def from_x(t, tid, follow_ids=()):
    """The card's parts from X's answer for tweet `tid`: author, date, text, the lines of the card's quote
    (the tweet it replies to, the tweet, the tweet it quotes, the author's follow-ups among `follow_ids`
    that reply to it), and the pictures and videos."""
    name, screen, date = t["user"]["name"], t["user"]["screen_name"], when(t)
    quote_lines, media, texts, extra_kind = [], [], [], None
    body = tweet_text(t)
    texts.append(body)
    parent = t.get("parent")
    if parent and parent.get("user"):
        ptxt = tweet_text(parent)
        texts.append(ptxt)
        quote_lines += [("REPLYING", parent['user']['name'], parent['user']['screen_name'], ptxt), ""]
    if body:
        quote_lines += quote_tweet_lines(body)
    media += t.get("mediaDetails", [])
    if media and media[0].get("type") in ("video", "animated_gif"):
        extra_kind = "GIF" if media[0]["type"] == "animated_gif" else "video"
    q = t.get("quoted_tweet")
    if q and q.get("user"):
        qtxt = tweet_text(q)
        texts.append(qtxt)
        qurl = f"https://twitter.com/{q['user']['screen_name']}/status/{q['id_str']}"
        quote_lines += ["", f"Quoting [{q['user']['name']} (@{q['user']['screen_name']})]({qurl})"
                        + (f" · {when(q)}" if when(q) else "") + ":"]
        quote_lines += ["> " + l if l else ">" for l in quote_tweet_lines(qtxt)] if qtxt else []
        media += q.get("mediaDetails", [])
    thread = {tid}
    for sid in sorted(follow_ids, key=int):
        f = fetched(sid).get("tweet")
        if (f and f["user"]["screen_name"].lower() == screen.lower()
                and f.get("in_reply_to_status_id_str") in thread):
            thread.add(sid)
            ftxt = tweet_text(f)
            texts.append(ftxt)
            if ftxt:
                quote_lines += [""] + quote_tweet_lines(ftxt)
            media += f.get("mediaDetails", [])
    return dict(name=name, screen=screen, date=date, body=body, quote_lines=quote_lines, media=media,
                extra_kind=extra_kind, texts=texts, thread=thread)


def resolve_replying(quote_lines, name, screen):
    """The "Replying to" line, once the card's name is known: the same author goes by the card's name."""
    for k, x in enumerate(quote_lines):
        if isinstance(x, tuple):
            _, pname, pscreen, ptxt = x
            pname = name if pscreen.lower() == screen.lower() else pname
            quote_lines[k] = f"Replying to {pname} (@{pscreen}): “{flat(ptxt, 200)}”"


def extract(note: Note):
    """Returns (Result, None), or (None, reason) for a note left as it is."""
    handle, tid = source(note)
    url = f"https://twitter.com/{handle}/status/{tid}"
    lines = page_lines(note)
    blks = blocks(lines)
    main = (next((b for b in blks if b["id"] == tid), None)
            or next((b for b in blks if b["handle"].lower() == handle.lower()), None))
    rec = fetched(tid)
    t = rec.get("tweet") if rec.get("status") == 200 else None
    if t is None and rec.get("status") not in ("gone", 404):
        return None, "not asked of X yet (run fetch twitter)"
    notes_ = []

    # --- what the card says
    quote_lines, media, texts, extra_kind, thread = [], [], [], None, set()
    if t:
        x = from_x(t, tid, ids_to_fetch(note)[1:])
        name, screen, date, body, extra_kind = x["name"], x["screen"], x["date"], x["body"], x["extra_kind"]
        quote_lines, media, texts, thread = x["quote_lines"], x["media"], x["texts"], x["thread"]
        if len(thread) > 1:
            notes_.append(f"the author's {len(thread) - 1} follow-up tweet(s) added after the tweet")
        dead = None
    else:
        ctext, cpics, date = clip_tweet(lines, main) if main else ([], [], None)
        if not ctext and not any(picture_kind(p) in ("big", "animation") for p in cpics):
            # the page never loaded, and X has no copy: a card for the link, with what the note's title says
            m = EVERNOTE_TITLE_TEXT.match(note.heading)
            name, screen = (m and m.group("name")) or f"@{handle}", handle
            body = (m and m.group("text")) or ""
            date = snowflake_date(tid)
            if body:
                texts.append(body)
                quote_lines += quote_tweet_lines(body)
            dead = f"X: tweet not found, checked {rec['checked']}; the clip shows only Twitter's page"
            notes_.append("the page never loaded and X no longer has the tweet: a card for the link"
                          + (", its text from the note's title" if body else ""))
            main = None
        else:
            name, screen = main["name"] or main["handle"], main["handle"]
            body = "\n".join(ctext)
            texts.append(body)
            k = blks.index(main)
            to = next((re.search(r"Replying to \[?@(\w+)", lines[i]) for i in main["lines"]
                       if "Replying to" in lines[i]), None)
            if k and to and blks[k - 1]["handle"].lower() == to.group(1).lower():
                p = blks[k - 1]
                ptxt = "\n".join(clip_tweet(lines, p)[0])
                if ptxt:
                    texts.append(ptxt)
                    quote_lines += [f"Replying to {p['name'] or p['handle']} (@{p['handle']}): “{flat(ptxt, 200)}”", ""]
            if body:
                quote_lines += quote_tweet_lines(body)
            dead = f"X: tweet not found, checked {rec['checked']}"
            notes_.append("X no longer has this tweet: card made from the clip, marked #deadLink")
    all_text = norm("\n".join(texts))
    m = EVERNOTE_TITLE.match(note.heading)
    clip_name = (main and main["name"]) or (m and m.group("name"))
    if clip_name:
        clip_name = re.sub(r"[\s\u200e\u200f–-]+$", "", clip_name.strip())
        if clip_name and clip_name != name:
            name = clip_name                       # the name when the tweet was saved; X gives today's

    resolve_replying(quote_lines, name, screen)

    # --- the clip's lines: page, tweet, or the note owner's
    main_lines = set()
    if main:
        for i in main["lines"]:
            if STAMP.match(lines[i].strip()):
                break
            main_lines.add(i)
            if lines[i].strip() == "GIF" and not extra_kind:
                extra_kind = "GIF"
    in_block = {i for b in blks for i in b["lines"]} | {b["start"] for b in blks}
    first_page = None
    owner = []                                     # indexes of the lines kept as the owner's text
    clip_main_pics, outside_big, kept, dropped = [], [], [], []
    starts = {b["start"] for b in blks}
    nonblank = [i for i, l in enumerate(lines) if l.strip()]
    next_line = {a: b for a, b in zip(nonblank, nonblank[1:])}
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        refs = [r for r in PICTURE.findall(line) if picture_path(r)]
        rest = re.sub(r"!\[[^\]]*\]\([^)\s]+\)", "", line).strip()
        for ref in refs:
            rel = picture_path(ref)
            kind = picture_kind(rel)
            size = picture_size(rel)
            if kind in ("emoji", "small", "unreadable") or (next_line.get(i) in starts and size[0] == size[1]):
                dropped.append(rel)                # emoji, icons, avatars
            elif i in main_lines:
                clip_main_pics.append((rel, kind))
            elif i in in_block:
                dropped.append(rel)                # other people's pictures
            else:
                outside_big.append((rel, kind))
        page = (i in in_block or UI.match(rest) or PROFILE.match(rest) or STAMP.match(rest)
                or (len(norm(rest)) >= 2 and norm(rest) in all_text) or (refs and not rest)
                or (rest and not norm(rest)))
        if page:
            if first_page is None:
                first_page = i
        elif rest:
            owner.append(i)
    if not blks:
        clip_main_pics, outside_big = outside_big, []      # a page without author lines: its pictures are the tweet's

    # --- the card's pictures
    x_files = [m["_file"] for m in media if m.get("_file")]
    card_pics, added = [], []
    anim = [rel for rel, kind in clip_main_pics if kind == "animation"]
    if x_files:
        dropped += [rel for rel, kind in clip_main_pics if rel not in anim]
        card_pics += anim
        for m in media:
            f = m.get("_file")
            if not f or (anim and m.get("type") == "animated_gif"):
                continue
            rel = f"assets/{note.name}/{f.rsplit('/', 1)[-1]}"
            if rel not in card_pics:
                card_pics.append(rel)
                added.append((str(WORK / f), rel))
        if clip_main_pics:
            notes_.append(f"the clip's {len(clip_main_pics)} copies of the tweet's pictures replaced by X's"
                          + (" (the clip's animated GIF kept)" if anim else ""))
    else:
        card_pics += [rel for rel, _ in clip_main_pics]
        if media:
            notes_.append("X lists pictures for this tweet but none could be fetched")
    for rel, _ in outside_big:
        kept.append(rel)
        notes_.append(f"picture kept as the owner's: {rel.rsplit('/', 1)[-1]}")

    # --- the owner's text, in runs as it was, above or below the card
    above, below, run, last, start = [], [], [], None, None

    def close():
        if run:
            (above if first_page is None or start < first_page else below).append("\n".join(run).strip("\n"))

    for i in owner:
        if run and all(not lines[j].strip() or j in owner for j in range(last + 1, i)):
            run += lines[last + 1:i + 1]
        else:
            close()
            run, start = [lines[i]], i
        last = i
    close()
    if t is None and main is None and owner:
        return None, "X no longer has the tweet, and the clip shows text in a layout the rules don't read"
    for chunk in above + below:
        notes_.append(f"kept text: {flat(chunk, 120)}")

    # --- the note
    heading = note.heading
    if GENERIC_HEADING.match(heading.strip()):
        heading = f"{name} on Twitter" + (f": “{flat(body, 100)}”" if body else "")
    extra = [f"@{screen}", date, extra_kind]
    out = [f"# {heading}", ""]
    if above:
        out += ["\n\n".join(above), ""]
    out.append(card(f"{name} on Twitter", url, extra, card_pics[0] if card_pics else None, [], dead))
    if quote_lines:
        out.append(quote(quote_lines))
    for rel in card_pics[1:]:
        out += ["", f"![]({picture_ref(rel)})"]
    if below:
        out += ["", "\n\n".join(below)]
    for rel in kept:
        out += ["", f"![]({picture_ref(rel)})"]
    text = "\n".join(out) + "\n\n___\n" + note.footer_with_tag("#twitter", "#deadLink" if dead else None)
    if not note.text.endswith("\n"):
        text = text.rstrip("\n")
    layout = ("X" if t else "clip" if main else "link only") + (" + thread" if len(thread) > 1 else "")
    added_rels = {rel for _, rel in added}
    return Result(note.name, "twitter", layout, text, kept + [p for p in card_pics if p not in added_rels],
                  sorted(set(dropped)), above + below, notes_, added), None
