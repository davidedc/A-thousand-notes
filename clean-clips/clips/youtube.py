"""YouTube pages clipped by Evernote, made into a link card.

A note belongs to this family when it came from Evernote and its body ends with the bare URL of a
YouTube video (Evernote's "source" line). Its page came in one of several layouts (2011–2020,
desktop or mobile, full page or Evernote's simplified clip); the rules below don't depend on the
layout: they look for the video's title, channel, date and description, keep your own pictures
(screenshots, VLC frame grabs: any picture not named like a page picture), and drop the rest of
the page: menus, buttons, counts, other videos and their thumbnails, comments.

A note that holds nothing but the card's facts is "tidy" and is left as it is.
"""
import html
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from .common import LINK, PICTURE, WORK, Note, Result, card, picture_path, picture_ref, picture_size

FETCHED_FILE = WORK / "fetch" / "youtube.json"      # what `python3 -m clips fetch youtube` got from YouTube
_fetched = None
WANTS = set()                                       # videos whose card would gain from a fetch: filled by extract


def fetched(vid):
    global _fetched
    if _fetched is None:
        _fetched = json.loads(FETCHED_FILE.read_text()) if FETCHED_FILE.exists() else {}
    return _fetched.get(vid)

YT = re.compile(r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch|embed/|shorts/|v/)|youtu\.be/)\S*")
SOURCE = re.compile(r"^https?://(?:www\.|m\.)?(?:youtube\.com/watch|youtu\.be/)\S*$")
CHANNEL = re.compile(r"youtube\.com/(?:channel/|user/|c/|@)")
THUMB_STEMS = {"hqdefault", "maxresdefault", "sddefault", "mqdefault", "default", "hq720", "0"}
PAGE_PICTURE = re.compile(r"^(?:image_\d+(?: \d+)?|photo|watch|unnamed|favicon.*|.*\.ico)\.\w+$", re.I)
DATE = re.compile(r"^[•·]?\s*\**(?:(?:Published|Uploaded|Streamed live|Premiered)(?: on)? |(?=[•·]?\d|\w{3,9} \d))"
                  r"(\d{1,2} \w{3,9} \d{4}|\w{3,9} \d{1,2}, \d{4})\**\s*(.*)$")

# Lines that start a part of the page with nothing of the video's own after it.
SECTION = re.compile(r"^(?:#+ )?\**(?:Top Comments|Comments?|\*Comments\*.*|Up next.*|Up Next|Autoplay|"
                     r"Add a public comment\.\.\.|Sort comments|All Comments.*|\*Comments?\*.*)\**\s*$", re.I)
# Lines that end a description.
DESC_STOP = re.compile(r"^(?:#+ )?\**(?:Category|Licence|License|Show more|Show less|Show more Show less|"
                       r"SHOW MORE|SHOW LESS|Loading\.\.\.|Music|Learn more|Music in this video)\**\s*$")
# Page text recognised as such (dropped without listing it in the review).
UI = re.compile(r"""^[\s*#>-]*(?:
      Skip\ navigation|Sign\ in.*|Search|Home|Trending|History|Subscriptions|Library|Get\ YouTube\ Premium|
      Best\ of\ YouTube|Browse\ channels|Open\ App|Tap\ to\ unmute|If\ playback\ doesn't\ begin.*|YouTube|
      Subscribe.*|Subscribed|Unsubscribe|Subscription\ preferences|Share|Save|Report|More|Add\ to|Share\ +More|
      Loading.*|Working\.\.\.|Close|Like\ this\ video\?|Don't\ like\ this\ video\?|Want\ to\ watch\ this\ again\ later\?|
      Sign\ in\ to.*|Rating\ is\ available.*|This\ feature\ is\ not\ available.*|Statistics|Transcript|
      Watch\ later|Watch\ Queue|Queue|Up\ next|Autoplay|When\ autoplay\ is\ enabled.*|Description|
      Standard\ YouTube\ Licen[cs]e|Creative\ Commons.*|Category|Licen[cs]e|Show\ more|Show\ less|
      We've\ redirected\ you.*|Return\ to.*mobile\ YouTube.*|Language:.*|Location:.*|Restricted\ Mode:.*|
      Help|About|Press|Copyright|Creators|Advertise|Developers|Terms|Privacy|Policy\ &\ Safety|Test\ new\ features|
      Send\ feedback|Report\ an\ issue|Reply|View\ all.*|View\ \d+\ repl.*|Read\ more|Remove|Undo|Next|
      Recommended\ for\ you|Mix\ -.*|Playlist|Added\ to.*|Sort\ by|Top\ comments|Newest\ first|Comments.*|
      Cancel\ Unsubscribe|Unsubscribe\ from\ .*|Need\ to\ report\ the\ video\?|YouTube\ Premium|
      Get\ YouTube\ without\ the\ ads\.?|Ok|Review|Our\ Terms\ of\ Service\ have\ been\ updated.*|
      Enjoy\ the\ videos\ and\ music\ you\ love.*|Why\ this\ ad\?.*|Private\ videos\ will\ be\ skipped.*|
      This\ video\ is\ unavailable\.?|Sorry\ about\ that\.?|
      This\ video\ may\ be\ inappropriate\ for\ some\ users\.?|Share\ your\ videos\ with\ friends,\ family,\ and\ the\ world|
      Yes,\ keep\ it\ Undo\ Close|Buy\ .*\ merchandise|.*\ S\d+\ •\ E\d+|Sort\ comments|Notice|
      The\ interactive\ transcript\ could\ not\ be\ loaded\.?|Advertisement|Ad|Skip\ ad.*|Visit\ advertiser.*|
      Film\ &\ Animation|Autos\ &\ Vehicles|Music|Pets\ &\ Animals|Sports|Travel\ &\ Events|Gaming|People\ &\ Blogs|
      Show\ more\ Show\ less|Learn\ more|Got\ it|From\ \d+\ \w+\ \d{4},\ YouTube\ services.*|Back|Live|GB|
      Comedy|Entertainment|News\ &\ Politics|Howto\ &\ Style|Education|Science\ &\ Technology|Nonprofits\ &\ Activism
    )[\s*.]*$""", re.X | re.I)
COUNT = re.compile(r"^[\s*]*(?:[\d.,]+[KM]?\s*)+(?:views?.*|subscribers?|Recommended for you|likes?|dislikes?)?[\s*]*$", re.I)
AGE = re.compile(r"^\d+ (?:second|minute|hour|day|week|month|year)s? ago(?: \(edited\))?$")
BLOB_WORDS = ("Subscribe", "Unsubscribe", "Subscription preferences", "Loading...", "Working...", "Add to",
              "Report", "Statistics", "Rating is available")
DESC_IN_BLOB = re.compile(r"(?:Published|Uploaded|Streamed live|Premiered) on (\d{1,2} \w{3,9} \d{4}|\w{3,9} \d{1,2}, \d{4})"
                          r"\s*(.*?)\s*(?:\bCategory\b.*|\bShow more\b.*|\bLicen[cs]e\b.*)?$")
PLAYER = re.compile(r"^\d+:\d\d(?::\d\d)? / \d+:\d\d(?::\d\d)?(?:Live)?$")
PAGE_LINK = re.compile(r"googleads\.|doubleclick\.net|plus\.google\.com|[?&]wprov=yicw")
META_HEADER = re.compile(r"^#### (?:Song|Artist|Album|Licensed to YouTube by|Writers?|Music|Notice|Category|Licen[cs]e)$")
DURATION_LINK = re.compile(r"^\[\d{1,2}:\d\d(?::\d\d)?")
OLD_FILE_LINK = re.compile(r"\[([^\]]*)\]\(file://[^)]*/notes-vault/(assets/[^)]+)\)")
PAGE_FILE = re.compile(r"^image_\d+(?: \d+)?\.html?$")


def video_id(url):
    try:
        u = urlsplit(url.replace("&amp;", "&"))
    except ValueError:
        return None
    if u.hostname and u.hostname.endswith("youtu.be"):
        vid = u.path.strip("/").split("/")[0]
    else:
        q = parse_qs(u.query)
        vid = (q.get("v") or [""])[0]
        if not vid:
            m = re.search(r"/(?:embed|shorts|v)/([\w-]{11})", u.path)
            vid = m.group(1) if m else ""
    return vid if re.fullmatch(r"[\w-]{11}", vid or "") else None


def canonical(url):
    vid = video_id(url)
    q = parse_qs(urlsplit(url.replace("&amp;", "&")).query)
    t = (q.get("t") or [""])[0]
    return f"https://www.youtube.com/watch?v={vid}" + (f"&t={t}" if t else "")


def unwrap_redirects(text):
    """YouTube's description links go through youtube.com/redirect?q=<target>: link the target."""
    def sub(m):
        label, url = m.group(1), m.group(2)
        u = url.replace("&amp;", "&")
        if "youtube.com/redirect" in u:
            q = parse_qs(urlsplit(u).query).get("q")
            if q:
                return f"[{label}]({q[0]})"
        return f"[{label}]({url.replace('&amp;', '&')})"
    return LINK.sub(sub, text)


def clean_title(t):
    t = re.sub(r"^\(\d+\)\s*", "", t.strip())
    t = re.sub(r"\s*[-–]\s*YouTube$", "", t)
    return t.strip()


def is_family(note):
    if "#fromEvernote" not in note.footer:
        return False
    lines = [l for l in note.body_lines() if l.strip()]
    return bool(lines) and bool(SOURCE.match(lines[-1].strip()))


def plain(line):
    """The line's text without links' URLs and Markdown marks."""
    s = html.unescape(LINK.sub(lambda m: m.group(1), line))
    return re.sub(r"[*_#>]", "", s).strip()


def extract(note: Note):
    """Returns (Result, None), or (None, reason) for a note left as it is."""
    lines = note.body_lines()
    while lines and not lines[-1].strip():
        lines.pop()
    source = lines[-1].strip()
    vid = video_id(source)
    if not vid:
        return None, "no video id in the source line"
    url = canonical(source)
    content = lines[:-1]

    layout = ("mobile" if any(l.strip() in ("Tap to unmute", "Open App") for l in content) else
              "desktop" if any("Skip navigation" in l for l in content) else
              "simplified" if any(l.strip() == "Description" or "views views" in l for l in content) else
              "other")
    has_desc_header = any(l.strip() == "Description" for l in content)
    heading = clean_title(note.heading)
    if not heading or re.match(r"https?://|youtube-com-watch", heading) or heading.lower() == "youtube":
        heading = ""

    page_title = channel = date = thumb = None
    own_label = None                          # the label of a link to the video, a title of last resort
    evidence = False                          # something only a clip of the video's page has
    desc, above, below = [], [], []          # your own text: above the card if it came before the page
    kept, dropped_pics, notes_, clutter = [], [], [], []
    in_section = in_desc = page_started = in_meta = False
    non_blank = [i for i, l in enumerate(content) if l.strip()]

    def next_line(i):
        for j in non_blank:
            if j > i:
                return content[j].strip()
        return ""

    def is_title(text):
        t = clean_title(plain(text)).lower()
        return bool(t) and (t == (page_title or "").lower() or t == heading.lower()
                            or (heading and t in heading.lower() and len(t) > 12))

    for i, raw in enumerate(content):
        line = raw.strip()
        if not line:
            if in_desc and desc and desc[-1] != "":
                desc.append("")
            target = below if page_started else above
            if target and target[-1] != "":
                target.append("")
            continue
        if in_meta and raw.startswith(("\t*", "\t-", "* ", "\t")):
            continue                                     # the values under "#### Song" and the like
        in_meta = False
        line = re.sub(r"\[[^\]]*\]\(\)", "", line).strip()      # links with no address: [0]()
        if not line:
            continue
        old_files = OLD_FILE_LINK.findall(line)
        if old_files and not OLD_FILE_LINK.sub("", line).strip():
            for _, rel in old_files:
                rel = unquote(rel)
                if PAGE_FILE.match(rel.rsplit("/", 1)[-1]):
                    dropped_pics.append(rel)             # a frame of the page, saved by the clipper
                    clutter.append("page file")
                else:
                    below.append(raw.rstrip())
                    notes_.append(f"kept a link to an old location: {rel}")
            continue
        links = LINK.findall(line)

        refs = PICTURE.findall(line)
        if refs:
            page_started = True
            in_desc = False
            for ref in refs:
                rel = picture_path(ref)
                if rel is None:
                    clutter.append("web picture")
                    continue
                base = rel.rsplit("/", 1)[-1]
                stem = base.rsplit(".", 1)[0]
                size = picture_size(rel)
                small = size is not None and min(size) <= 128
                nxt = next_line(i)
                other_video = bool(DURATION_LINK.match(nxt)) or any(
                    video_id(u) not in (None, vid) for _, u in LINK.findall(nxt))
                if stem in THUMB_STEMS and not in_section and not other_video:
                    evidence = True
                    if thumb is None:
                        thumb = rel
                    else:
                        dropped_pics.append(rel)
                elif PAGE_PICTURE.match(base):
                    clutter.append("page picture")
                    if small or other_video or in_section:
                        dropped_pics.append(rel)
                    elif thumb is None and size and size[0] >= 240:
                        thumb = rel                      # the video's own still, as the page showed it
                    else:
                        dropped_pics.append(rel)
                        notes_.append(f"dropped a {size[0]}×{size[1]} page picture: {base}" if size else
                                      f"dropped a page picture: {base}")
                else:
                    kept.append(rel)                     # yours: a screenshot, a frame grab, a file
            continue

        if SECTION.match(line) or SECTION.match(plain(line)):
            in_section, in_desc, page_started = True, False, True
            clutter.append(line)
            continue
        if in_section:
            continue                                     # other videos, comments, the page's foot

        # the video's own URL written out, or its title repeated
        if line == source or YT.fullmatch(line) or is_title(line) and all(video_id(u) in (None, vid) for _, u in links):
            page_started = True
            if is_title(line):
                evidence = True
            in_desc = False
            continue
        if links and all(video_id(u) == vid for _, u in links) and len(LINK.sub("", line).strip()) < 40:
            label = re.sub(r"^\d{1,2}:\d\d(?::\d\d)?", "", links[0][0]).strip()
            if not label.startswith("http") and re.search(r"[^\W\d_]", label) and own_label is None:
                own_label = label
            page_started = evidence = True
            continue                                     # the page's own links to the video

        m = LINK.fullmatch(line)
        if m and m.group(1).startswith("Description"):    # Evernote's simplified clip: description as one link
            text = m.group(1)[len("Description"):].strip()
            if text:
                desc.append(text)
            page_started = True
            continue

        if in_desc:
            if DESC_STOP.match(line) or re.match(r"^\**Category\**\s", plain(line)):
                in_desc = False
                clutter.append(line)
                continue
            if (UI.match(plain(line) or "-") and len(line) < 40) or COUNT.match(plain(line)) or (
                    links and all(CHANNEL.search(u) or "accounts.google" in u for _, u in links)
                    and len(plain(line)) < 60):
                clutter.append(line)                     # buttons and counts between the date and the text
                continue
            desc.append(unwrap_redirects(raw.rstrip()))
            continue

        if line in ("Description", "**Description**"):
            in_desc = page_started = True
            continue

        d = DATE.match(line)
        if d:
            date = d.group(1)
            evidence = True
            if d.group(2) and not has_desc_header:
                desc.append(unwrap_redirects(d.group(2)))
            in_desc = not has_desc_header
            page_started = True
            continue

        if META_HEADER.match(line):
            in_meta = page_started = True
            in_desc = False
            clutter.append(line)
            continue
        if PLAYER.match(line) or (links and all(PAGE_LINK.search(u) for _, u in links)):
            clutter.append(line)
            page_started = True
            continue
        if sum(w in line for w in BLOB_WORDS) >= 3:     # a whole page run into one line (2013–2015)
            b = DESC_IN_BLOB.search(line)
            if b:
                date = date or b.group(1)
                if b.group(2) and not desc:
                    desc.append(b.group(2))
            c = re.match(re.escape(heading) + r"\s+(.+?)\s+Subscribe\b", line) if heading else None
            if c and channel is None and len(c.group(1)) < 60:
                channel = c.group(1)
            clutter.append("page in one line")
            page_started = evidence = True
            continue
        h = re.match(r"^#{1,3} (.+)$", line)
        if h and not UI.match(h.group(1)) and not SECTION.match(h.group(1)):
            if page_title is None:
                page_title = clean_title(h.group(1))
            page_started = evidence = True
            continue

        if m and CHANNEL.search(m.group(2)) and channel is None and m.group(1).strip():
            name = re.sub(r"\s*[\d.,]+[KM]? subscribers?$", "", m.group(1)).strip()
            if name and not UI.match(name):
                channel = name
                page_started = evidence = True
                continue

        if (any(video_id(u) not in (None, vid) for _, u in links) and len(LINK.sub("", line).strip(" *-•·|")) < 40) \
                or DURATION_LINK.match(line):
            clutter.append("other video")                # another video, in a list of suggestions
            page_started = True
            continue
        if COUNT.match(line) or AGE.match(line) or UI.match(line) or UI.match(plain(line)) \
                or not re.sub(r"[\d\s.,:/]", "", plain(line)):
            if not COUNT.match(line):
                clutter.append(line)
            if line.lower().strip("#*. ") == "this video is unavailable":
                notes_.append("the page said: this video is unavailable")
            page_started = True
            continue
        if links and len(plain(line)) < 60 and all(
                CHANNEL.search(u) or "youtube.com" in u or "google." in u for _, u in links):
            clutter.append(line)                         # menus, buttons, channel and hashtag links
            page_started = True
            continue
        if line in ("*", "-", "- - - -", "---", "·", "•", "|"):
            if line == "- - - -" and not page_started:
                page_started = True                      # Evernote puts your text above this line
            continue

        text = unwrap_redirects(raw.rstrip())
        if text not in desc:
            (above if not page_started else below).append(text)

    for part in (desc, above, below):
        while part and part[-1] == "":
            part.pop()
    if not desc and layout != "mobile":                  # a description written without a header
        longs = [t for t in below if len(plain(t)) >= 80 and not LINK.search(t)]
        if len(longs) == 1:
            desc = longs
            below.remove(longs[0])

    if layout in ("mobile", "desktop") or has_desc_header or desc:
        evidence = True
    if own_label and not (page_title or heading):
        # the mobile page of 2017 glued the channel (and the views) to the title: "<title><channel>1,234 views"
        own_label = re.sub(r"\s*[\d.,]+[KM]? views?$", "", own_label)
        names = sorted({c for c, u in LINK.findall(note.body) if CHANNEL.search(u)} | ({channel} if channel else set()),
                       key=len, reverse=True)
        for c in names:
            c = re.sub(r"\s*[\d.,]+[KM]? subscribers?$", "", c).strip()
            if c and own_label.endswith(c) and len(own_label) > len(c) + 3:
                own_label, channel = own_label[:-len(c)].rstrip(), channel or c
                break
    title = page_title or re.sub(r"^(?:DONE|TODO|done|todo)\s+", "", heading) or own_label
    needs_fetch = thumb is None or not title or title == own_label
    yt = fetched(vid) or {}
    added = []
    if yt.get("title"):
        if not title or title == own_label:
            title = yt["title"]                          # YouTube's own title, where the page's was unclear
        channel = channel or yt.get("author_name")
        if thumb is None and yt.get("thumb"):
            thumb = f"assets/{note.name}/youtube-{vid}.jpg"
            added.append((str(WORK / yt["thumb"]), thumb))
    elif title == own_label:
        notes_.append("title taken from a link on the page: check it")
    dead = None
    if yt.get("status") == 404:
        dead = f"YouTube: video not found, checked {yt['checked']}"
        notes_.append("YouTube says this video no longer exists: marked #deadLink")
    if not evidence:
        return None, "not a clip of the video's page"
    if not clutter and not dropped_pics:
        return None, "tidy"
    if needs_fetch:
        WANTS.add(vid)                                   # only notes that will change ask YouTube
    if not title:
        return None, "no title found"
    if heading and title.lower() not in heading.lower():
        notes_.append(f"heading kept as it is: page title was “{title}”")
    for t in above + below:
        if t:
            notes_.append(f"kept text: {plain(t)[:120]}")
    if thumb is None:
        notes_.append("no picture of the video in the clip")

    out = [f"# {heading or title}", ""]
    if above:
        out += above + [""]
    out.append(card(title, url, [channel, date], thumb, desc, dead))
    if below:
        out += [""] + below
    for rel in kept:
        out += ["", f"![]({picture_ref(rel)})"]
    end = "" if note.text.endswith("\n") else None
    text = "\n".join(out) + "\n\n___\n" + note.footer_with_tag("#youtube", "#deadLink" if dead else None)
    if end is None:
        text = text.rstrip("\n")
    return Result(note.name, "youtube", layout, text, kept + ([thumb] if thumb else []),
                  dropped_pics, [t for t in above + below if t], notes_, added), None
