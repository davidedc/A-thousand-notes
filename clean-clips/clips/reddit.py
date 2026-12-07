"""reddit: a thread clipped from Reddit keeps its post and its comments and loses the page around them.

Each comment's header, in any of the site's layouts over the years, becomes one line:

    [–] [someone](https://www.reddit.com/user/someone) 12 points13 points14 points 3 days ago [(1 child)](#)
    level 2 [someone](https://www.reddit.com/user/someone/)  /  7 points · [3 days ago](…)
    someone  /  3d
    [someone](https://www.reddit.com/user/someone) 3d

all become "*u/someone, 4 Mar 2016*", the date counted back from the day you clipped the page ("3d" before
it; a month or more gives the month, a year or more the year). The post's own line ("submitted 3 days ago by
[someone](…)") becomes "*posted by u/someone, 4 Mar 2016*", and the poster's comments say "(who posted it)". A
header whose comment the clip did not keep (only the header was saved) goes.

What goes: vote counts (a number alone on a line), "permalink", "parent", "save", "give gold", "Reply Share
Report Save", "level 2", "Continue this thread", "load more comments", sort menus ("sorted by: best", "Sort
by"), "Write a comment", "Log in or sign up", the cookie notice, "Get infinite scroll, chat, and more with our
app", "Share this Link", "This thread is archived", "N users here now"; the menu of subreddits above the page
(lines that only link to subreddits, three or more together); the subreddit's sidebar between "this post was
submitted on" and the post's title; and the site's footer after the comments ("about", "help", "Use of this
site constitutes acceptance…", "Rendered by PID…"). A user's small picture (128 px at most) just above a
header is set aside. The post, every comment's words, code, your own pictures and the source line stay.
"""
import re
from datetime import datetime, timedelta

from .common import PICTURE, Result, picture_path, picture_size
from .furniture import keep_as_is

UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|days?|weeks?|months?|years?)"
AGE_AGO = r"\d+ " + UNIT + r" ago"
AGE_SHORT = r"\d+(?:y|mo|w|d|h|m|s)"
USER = r"(?:\[(?:/?u/)?(?P<name>[\w-]{2,24})\]\(https?://[^)\s]*/u(?:ser)?/[^)\s]*\)|_?(?P<gone>\[deleted\])_?)"
OLD = re.compile(r"^\[(?:[–-]|❲–❳)\](?:\([^)]*\))?\s*" + USER + r"(?P<flair>(?:\s*\[\s*\[[^\]]*\]\([^)]*\)\s*\])*)"
                 r"\s*(?:-?\d+\s*points?\s*)*(?:\[?score hidden\]?\s*)?(?P<age>" + AGE_AGO + r")?\*?\s*"
                 r"(?:\[?\(\d+ child(?:ren)?\)\]?(?:\([^)]*\))?)?\s*$", re.I)
OLD_BARE = re.compile(r"^" + USER + r"(?P<flair>(?:\s*\[\s*\[[^\]]*\]\([^)]*\)\s*\])*)\s*(?:-?\d+\s*points?\s*)+"
                      r"(?P<age>" + AGE_AGO + r")?\*?\s*(?:\[?\(\d+ child(?:ren)?\)\]?(?:\([^)]*\))?)?\s*$", re.I)
LEVEL = re.compile(r"^level \d+\s*(?:" + USER + r"|\[deleted\])\s*$", re.I)
META = re.compile(r"^(?:.{0,60}?\s)?(?:(?:-?[\d.]+k? points?|score hidden) · )?\[(?P<age>" + AGE_AGO + r")\]\([^)]*\)"
                  r"(?: · .{0,40})?$", re.I)
NEW2 = re.compile(r"^" + USER + r"(?:\s+[^\[\]()]{1,60}?)?\s+(?P<age>" + AGE_SHORT + r")\s*$")
NEW3 = re.compile(r"^" + USER + r"(?:\s+[^\[\]()]{1,60})?\s*$")     # the age on the line after
LISTING = re.compile(r"^\[r/\w+\]\([^)]*\)(?:\s+\[[^\]]+\]\([^)]*\))?\s+(?P<age>" + AGE_SHORT + r")\s+" + USER + r"\s*$")
NAME_LINE = re.compile(r"^(?P<name>[\w-]{3,24}|\[deleted\])$")
FLAIR = re.compile(r"^[^\[\]()]{1,40}$")
POSTED_ON = re.compile(r"(?i)^this post was submitted on (\d{1,2} \w{3} \d{4})$")
DOMAIN_TAG = re.compile(r"\s*\(\s*\[[^\]]+\]\(https?://(?:[\w-]+\.)?reddit\.com/domain/[^)]*\)\s*\)")
AGE_LINE = re.compile(r"^(?P<age>" + AGE_SHORT + r"|" + AGE_AGO + r")$")
BYLINE = re.compile(r"^#*\s*submitted\s*(?P<age>" + AGE_AGO + r")?\s*\*?\s*by\s+" + USER + r"\s*$", re.I)
POSTED_BY = re.compile(r"^posted by\s+" + USER + r"\s*$", re.I)
BY_ALONE = re.compile(r"^by\s+" + USER + r"\s*$", re.I)
SCORE = re.compile(r"^(?:-?\d[\d,.]*k?|•)(?:\s+-?\d[\d,.]*k?)*$")
CHROME = re.compile(
    r"(?i)^(?:cookies help us deliver our services.*|i agree|log in / register|log ?in|sign ?up|log in or sign up.*|"
    r"want to join\? login or register in seconds\|?|open in app|get app|get the reddit app.*|"
    r"get infinite scroll, chat, and more with our app\.?|share this link|preparing your link|share link|share(?: \d+)?|"
    r"best|top|new|hot|controversial|old|q&a|rising|sorted by:?(?: ?\w+)?|sort by:?(?: ?\w+)?|"
    r"(?:all )?[\d,]+ comments?\**(?: ?sorted by ?\w*)?|show all [\d,]+ comments?|write a comment|add a comment|"
    r"you are viewing a single comment's thread\.?.*|get the full reddit experience with our app\.?|"
    r"keep browsing /?r/\w+ get the reddit app|share comment|next|prev|(?:• ?)+|"
    r"this thread is archived|new comments cannot be posted and votes cannot be cast\.?|"
    r"archived post\. new comments cannot be posted and votes cannot be cast\.?|"
    r"permalink|parent|embed|save|give gold|report|reply|reply share report save(?: follow)?|share report save|"
    r"continue (?:this )?thread(?: →)?|level \d+ ?comment deleted by user.*|readers|load more comments(?: \(\d+ repl(?:y|ies)\))?|\d+ more repl(?:y|ies)|level \d+|"
    r"\(\d+ child(?:ren)?\)|view discussions? in \d+ other communit(?:y|ies)|view entire discussion \(\d+ comments?\)|"
    r"share cancel|this post was submitted on(?: .{0,20})?|[\d,]+ users here now|shortlink:|"
    r"(?:\d+ )?points? \(\d+% upvoted\)|\d+% upvoted|submit a new (?:link|text post)|(?:un)?subscribe(?: (?:un)?subscribe)?|"
    r"[\d,.]+k? (?:subscribers|readers|members)(?: ● [\d,.]+k? online)?(?: subscribe)?|moderators|"
    r"message the moderators|about moderation team.*|created by .{1,40} a community for .{0,30}|my subreddits|more »|"
    r"edit subscriptions|no comments|view more: ‹ prev(?: \| | )?next ›|view more:.*|[–+]|"
    r"π rendered by pid .*|rendered by pid .*|use of this site constitutes acceptance of our user agreement.*|"
    r"reddit and the alien logo are registered trademarks of reddit inc\.?|advertise - \w+|close this window|"
    r"you'll need to login or register to do that|view r/\w+ in the app because you deserve the best\.?|"
    r"view r/\w+ in the official reddit app for the best experience\.?|50% faster|infinite scroll|autoplay gifs|continue|"
    r"or go to the mobile site|use app|post is archived|english|share [\d,]+ comments?|vote|award|[\d.]+k? awards?|more posts from the \w+ community)$")
TAIL = re.compile(r"(?i)^(?:about|get the full reddit experience with our app\.?|use of this site constitutes acceptance.*|π rendered by pid .*|view more: ‹ prev.*|"
                  r"get infinite scroll, chat, and more with our app\.?|share this link|more posts from the \w+ community)$")
SIDEBAR = re.compile(r"(?i)^(?:this post was submitted on(?: .{0,20})?|[\d,]+ users here now)$")
REDDIT_LINK = re.compile(r"\]\(https?://(?:[\w-]+\.)?(?:reddit\.com|redd\.it|redditgifts\.com|reddithelp\.com)[^)]*\)")


ANOTHER = "*another comment*"


def is_reddit(note):
    from .sitemenus import source
    src = source(note) or ""
    return bool(re.match(r"https?://(?:[\w-]+\.)?reddit\.com/", src))


def plain(line):
    s = re.sub(r"^\s*(?:[*+-]\s+(?:-\s+)?|\d+\.\s+|#{1,6}\s*|>\s*)", "", line).strip()
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"^\*\*(.*)\*\*$", r"\1", s).strip(" *_")


def words(line):
    """The words of a line outside its links."""
    return re.sub(r"!?\[[^\]]*\]\([^)]*\)", "", line).split()


def created(note):
    m = re.search(r"created: (\d{4}-\d\d-\d\d)", note.footer)
    return datetime.strptime(m.group(1), "%Y-%m-%d") if m else None


def when(age, note):
    """The date a page's "3d" or "2 years ago" was, counted back from the note's created date."""
    day = created(note)
    if not age or not day:
        return None
    m = re.match(r"(\d+)\s*([a-z]+)", age.lower())
    n, u = int(m.group(1)), m.group(2)
    if u.startswith(("s", "mi", "h")) or u == "m":
        return f"{day.day} {day:%b %Y}"
    if u.startswith(("d", "w")):
        d = day - timedelta(days=n * (7 if u.startswith("w") else 1))
        return f"{d.day} {d:%b %Y}"
    if u.startswith("mo"):
        return f"{day - timedelta(days=round(n * 30.44)):%b %Y}"
    return str(day.year - n)


MENU_PAGE = re.compile(r"https?://(?:[\w-]+\.)?reddit\.com/(?:(?:r|u|user)/[\w-]+/?|subreddits/?|r/all/?|r/random/?)?(?:[?#].*)?$")


def nav(line):
    """A line whose links all go to Reddit's subreddit, user or front pages, with no other words (a menu)."""
    links = re.findall(r"\[[^\]]*\]\(([^)\s]*)\)", line)
    if not links or not all(MENU_PAGE.match(u) for u in links):
        return False
    rest = re.sub(r"\[[^\]]*\]\([^)]*\)", "", line)
    return len(re.sub(r"^\s*(?:[*+-]\s+(?:-\s+)?)", "", rest).split()) <= 1


def plan(note):
    lines = note.body.split("\n")
    n = len(lines)
    code, fence = False, [False] * n
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            fence[i] = True
        elif code or l.startswith("    ") and not l.lstrip().startswith(("*", "-", "+")):
            fence[i] = True
    last = max((i for i, l in enumerate(lines) if l.strip()), default=0)
    source_line = last if re.match(r"^<?https?://\S+>?$", lines[last].strip()) else None
    drop, repl, headers = set(), {}, []           # headers: (index of the line kept, name, date, submitter)

    def nxt(i, skip=()):
        j = i + 1
        while j < n and (not lines[j].strip() or j in skip):
            j += 1
        return j

    # comment headers and the post's byline (dated as the page says, when it says)
    posted_on = next((POSTED_ON.match(plain(l)).group(1).lstrip("0") for l in lines if POSTED_ON.match(plain(l))), None)
    i = 1
    while i < n:
        if fence[i]:
            i += 1
            continue
        s = lines[i].strip()
        m = OLD.match(s) or OLD_BARE.match(s) or NEW2.match(s) or LISTING.match(s)
        if m:
            headers.append((i, m.group("name") or "[deleted]", when(m.group("age"), note),
                            "[S]" in (m.groupdict().get("flair") or "")))
            i += 1
            continue
        m = NEW3.match(s)
        if m and i + 1 < n and AGE_LINE.match(lines[i + 1].strip()):
            headers.append((i, m.group("name") or "[deleted]", when(lines[i + 1].strip(), note), False))
            drop.add(i + 1)
            i += 2
            continue
        m = LEVEL.match(s)
        if m:
            j = nxt(i)
            mm = j < n and META.match(lines[j].strip())
            if mm:
                drop.add(j)
            headers.append((i, m.group("name") or "[deleted]", when(mm.group("age") if mm else None, note), False))
            i = (j + 1) if mm else i + 1
            continue
        m = NAME_LINE.match(s)
        if m and not CHROME.match(s) and s.lower() != "submitted":   # name / a flair ("Applied Math") / age ("7d")
            j, flair = i + 1, None
            if j < n and lines[j].strip() and FLAIR.match(lines[j].strip()) and not AGE_LINE.match(lines[j].strip()):
                flair, j = j, j + 1
            if j < n and not lines[j].strip():
                j += 1
            if j < n and AGE_LINE.match(lines[j].strip()):
                headers.append((i, m.group("name"), when(lines[j].strip(), note), False))
                drop |= {j} | ({flair} if flair is not None else set())
                i = j + 1
                continue
        m = BYLINE.match(s)
        if m:
            date = posted_on if posted_on and not repl else when(m.group("age"), note)
            repl[i] = f"*posted by u/{m.group('name') or '[deleted]'}" + (f", {date}" if date else "") + "*"
            i += 1
            continue
        m = POSTED_BY.match(s)                           # "Posted by [u/someone](…)" / "[1 month ago](…)"
        j = nxt(i)
        mm = m and j < n and META.match(lines[j].strip())
        if mm:
            repl[i] = f"*posted by u/{m.group('name') or '[deleted]'}, {when(mm.group('age'), note)}*"
            drop.add(j)
            i = j + 1
            continue
        if re.fullmatch(r"(?i)submitted", s):            # "submitted" / "3 hours ago" / "by [someone](…)"
            j = nxt(i)
            k = nxt(j)
            if j < n and k < n and re.fullmatch(AGE_AGO, lines[j].strip()) and BY_ALONE.match(lines[k].strip()):
                name = BY_ALONE.match(lines[k].strip()).group("name")
                repl[i] = f"*posted by u/{name}, {when(lines[j].strip(), note)}*"
                drop |= {j, k}
                i = k + 1
                continue
        i += 1
    posters = {nm for idx, nm, _, sub in headers if sub} | {re.search(r"u/([\w-]+)", r).group(1) for r in repl.values()
                                                             if re.search(r"u/([\w-]+)", r)}
    for i in range(1, n):                            # "( [youtube.com](…/domain/youtube.com/) )" after a post's title
        if not fence[i] and DOMAIN_TAG.search(lines[i]):
            repl[i] = DOMAIN_TAG.sub("", lines[i])

    # the page around them
    for i in range(1, n):
        if fence[i] or i == source_line or i in drop:
            continue
        p = plain(lines[i])
        if PICTURE.search(lines[i]) and not p.strip():
            continue
        if CHROME.match(p) or SCORE.match(p):
            drop.add(i)
    runs, cur = [], []
    for i in range(1, n):                            # menus of subreddits: three or more such lines together
        if not lines[i].strip():
            continue
        if not fence[i] and nav(lines[i]) and i not in {h[0] for h in headers}:
            cur.append(i)
        else:
            if len(cur) >= 3:
                runs += cur
            cur = []
    if len(cur) >= 3:
        runs += cur
    drop |= set(runs)
    side = next((i for i in range(1, n) if not fence[i] and SIDEBAR.match(plain(lines[i]))), None)
    post = next((i for i in sorted(repl) if repl[i].startswith("*posted by")), None)
    if side is not None and post is not None and side < post:
        title = max((k for k in range(side, post) if lines[k].strip() and k not in drop
                     and not SCORE.match(plain(lines[k]))), default=None)
        title = title if title is not None and re.search(r"\]\(", lines[title]) and not SIDEBAR.match(plain(lines[title])) else None
        end = title if title is not None else post
        drop |= {k for k in range(side, end) if not PICTURE.search(lines[k])}
    after = max([h[0] for h in headers] + [i for i in repl], default=0)
    pics = []
    tail = next((i for i in range(after + 1, n) if not fence[i] and TAIL.match(plain(lines[i]))
                 and (plain(lines[i]).lower() != "about" or any(plain(lines[k]).lower() == "help"
                                                                for k in range(i + 1, min(n, i + 5))))), None)
    if tail is not None:
        stop = source_line if source_line is not None else n
        span = [k for k in range(tail, stop) if lines[k].strip()]
        if all(len(plain(lines[k]).split()) <= 30 for k in span):
            drop |= set(range(tail, stop))
            pics += [picture_path(m.group(1)) for k in span for m in PICTURE.finditer(lines[k]) if picture_path(m.group(1))]

    # headers: one line each, or none when the clip kept no words of the comment
    kept_heads = 0
    for idx, name, date, sub in headers:
        k = nxt(idx, drop)
        while k < n and (k in drop or (PICTURE.search(lines[k]) and small_picture(lines[k], note))):
            k = nxt(k, drop)
        ends = lambda k: k >= n or k in {h[0] for h in headers} or k == source_line or (tail is not None and k >= tail)
        if not ends(k) and plain(lines[k]) in ("[deleted]", "[removed]") and ends(nxt(k, drop)):
            drop.add(k)                              # a deleted comment: its header and "[deleted]" both go
            k = n
        if ends(k):
            drop.add(idx)
        else:
            who = (name if name == "[deleted]" else f"u/{name}") + (" (who posted it)" if sub or name in posters and name != "[deleted]" else "")
            repl[idx] = f"*{who}" + (f", {date}" if date else "") + "*"
            kept_heads += 1
        b = idx - 1
        while b > 0 and not lines[b].strip():
            b -= 1
        if b > 0 and small_picture(lines[b], note):  # the user's picture over the header
            drop.add(b)
            pics.append(picture_path(PICTURE.search(lines[b]).group(1)))
    # in layouts that show no header over a top-level comment, its vote count is all that parts it from the one
    # before: there the count becomes "*another comment*" instead of going
    heads = {h[0] for h in headers if h[0] not in drop}
    for i in sorted(drop):
        if fence[i] or not heads or i < min(heads) or not SCORE.match(plain(lines[i])):
            continue
        b = i - 1
        while b > 0 and (not lines[b].strip() or b in drop):
            b -= 1
        k = nxt(i, drop)
        while k < n and small_picture(lines[k], note):
            k = nxt(k, drop)
        if b in heads or b in repl or k >= n or k in heads or k in repl or k == source_line \
                or (tail is not None and k >= tail) or not words(lines[b]) or len(words(lines[k])) < 3 \
                or lines[k].lstrip().startswith("#"):
            continue
        drop.discard(i)
        repl[i] = ANOTHER
    return drop, repl, kept_heads, len(headers) - kept_heads, pics


def small_picture(line, note):
    m = re.fullmatch(r"\s*!\[[^\]]*\]\(([^)\s]+)\)\s*", line)
    if not m:
        return False
    rel = picture_path(m.group(1))
    if not rel or not rel.startswith(f"assets/{note.name}/"):
        return False
    size = picture_size(rel)
    return bool(size) and max(size) <= 128


def is_family(note):
    return note.name not in keep_as_is() and is_reddit(note) and bool(plan(note)[0] or plan(note)[1])


def extract(note):
    drop, repl, kept, gone, pics = plan(note)
    if not drop and not repl:
        return None, "nothing to change"
    lines = note.body.split("\n")
    out = []
    for i, l in enumerate(lines):
        if i in drop:
            if out and not out[-1].strip():
                continue
            out.append("")                           # keep paragraphs apart where a line went
            continue
        if i in repl:
            l = repl[i]
        if not l.strip() and out and not out[-1].strip() and (i - 1 in drop or i + 1 in drop):
            continue
        out.append(l)
    while len(out) > 1 and not out[1].strip():
        out.pop(1)
    body = "\n".join(out)
    body = re.sub(r"\n{3,}", lambda m: "\n\n", body) if drop else body
    another = sum(1 for v in repl.values() if v == ANOTHER)
    marks = [f"{kept} comment headers made one line" if kept else "", f"{gone} headers with no words under them gone" if gone else "",
             f"{another} vote counts between comments with no header became “another comment”" if another else ""]
    lost = [l.strip() for i, l in enumerate(lines) if i in drop and l.strip() and not PICTURE.search(l)]
    return Result(note.name, "reddit", f"{len(lost)} lines, {kept} headers", body + note.text[len(note.body):],
                  dropped_pictures=pics, notes=[m for m in marks if m] + [f"gone: {x[:100]}" for x in lost[:200]]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Reddit threads", intro, items,
                      lambda it: [(x[6:], "") if x.startswith("gone: ") else (x, "") for x in it["notes"]])
