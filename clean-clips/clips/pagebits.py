"""pagebits: lines a page showed around its text that say nothing once clipped, each on a line of its own:

- a time relative to the day it was clipped: "17 days ago", "6 hrs ago", "Yesterday at 9:15", "3:05 PM";
- a newsletter box: "Subscribe to our newsletter", "Join our mailing list for the latest news.", "Never miss a
  post", "Subscribe", with its "Enter your email address" and "Sign up" lines;
- an advert's label: "Advertisement", "Advertisements", "Report this ad", "Sponsored", "Ad by …";
- the page's own controls: "Skip to footer", "Scroll to top", "Back to top", "Top of page", "Close Menu";
- a browser's excuse: "Your browser does not support Java applets. Click here to get Java…";
- a share button or the like: "Share this story", "Bookmark", "Follow", "Listen", "Open in app", "More from Some
  Magazine" (round 20);
- WordPress's like button and the page's loading lines: "Like this:", "Like Loading…", "Be the first to like
  this.", "Loading…", and a "More" button alone (round 21);
- in an Amazon clip, the shop's controls (round 23): "Add to Cart", "Add to Basket", "Add to List", "Buy Now",
  "In Stock.", "Qty:1"; in a Twitter clip, "Translate Tweet", "Show this thread", "Quote Tweet"; in a YouTube clip,
  a "Subscribe" button with its count ("Subscribe 12K") and an old clip's view count with its word doubled
  ("1,234 views views", round 25). A control that links somewhere goes only when the note
  links there again;
- in a GitHub clip, GitHub's controls (round 22): "Star 1,234", "Fork", "Watch", "Sponsor", "View code", "Go to
  file", "Add file", "Latest commit message", and the repository's tabs ("Issues", "Pull requests", "Wiki"…) as
  plain list items, two or more together; a commit line that names its author or hash, and a README's links,
  stay;
- an embed's placeholder, where a video or a post was shown: "embed", "[Video]", "Embedded content" (round 20); a
  link to the video itself stays.

Round 27 adds:

- a blog's "Post navigation" heading, with the links to the posts before and after it on the same site under it
  ("Previous Post [An older post](…)", "[← A newer post](…)"); and a news site's "Next Up In <section>" heading
  with the links to the site's other stories under it;
- WordPress's bar and footer: "Copy shortlink", "Manage Subscriptions", "Collapse this bar", "Report this content",
  "View site in Reader", "Blog at WordPress.com.", "%d bloggers like this:";
- a "Continue reading…" button, alone or linking the clip's own page (a link to elsewhere stays);
- "Untitled note", a label Google Notebook left on a line of its own;
- the opening a Wikipedia page's text had when it was kept as one line: "Some article From Wikipedia, the free
  encyclopedia Jump to navigation Jump to search" goes and the article's text after it stays;
- in a YouTube clip of a channel or a search, a video's length linked again above its title ("0. [25:19](…)",
  when the title links the same video), and a relative time with a word for its number ("A year ago");
- lines indented as items of a list are read too (they were taken for code, and the times and buttons in
  clipped YouTube listings and WordPress bars stayed); such an item goes when it is a relative time, part of
  WordPress's bar ("Customize" when it links the blog's wp-admin), or a control that links somewhere: an item
  that links nowhere ("* undo" in a list of an editor's commands) is the list's own.

A relative time that links an article (a search result's date) stays: it is the note's link to it.

Only clips (notes with a source address) are read. A line with more on it stays, and so do code, HTML shown as
text, and notes listed in keep-as-is.txt.
"""
import re
from urllib.parse import urlsplit

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

WRAP = r"(?:#{1,6}\s*)?(?:[*+-]\s+)?(?:[*_]{1,3})?\[?"
END = r"\]?(?:\([^)\s]*\))?(?:[*_]{1,3})?\s*[.!:]?\s*"
KINDS = [
    ("a relative time", re.compile(r"(?:an?|one)\s+(?:second|minute|hour|day|week|month|year)\s+ago|\d+\s+(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|yrs?)\s+ago|"
                                   r"(?:yesterday|today) at \d{1,2}:\d{2}\s*(?:[ap]m)?|\d{1,2}:\d{2}\s*[ap]m|just now")),
    ("a newsletter box", re.compile(r"subscribe(?: (?:to (?:our|the) (?:newsletter|mailing list|blog)|now|today|by e-?mail|via e-?mail|via rss))?|"
                                    r"sign up(?: (?:for|to) (?:our|the) newsletter.{0,60}| now)?|join (?:our|the) (?:mailing list|newsletter).{0,90}|"
                                    r"(?:get|join) the newsletter|(?:never|don.t) miss (?:a|an) (?:post|update|story|thing).{0,40}|"
                                    r"enter your e-?mail(?: address)?(?: here)?\.{0,3}|your e-?mail(?: address)?|e-?mail address|"
                                    r"subscribe to (?:our|the) newsletter.{0,60}|newsletter sign ?up")),
    ("an advert's label", re.compile(r"advertisements?|report this ad|sponsored(?: content| links?| post)?|"
                                     r"ad by [\w .&-]{1,30}|paid content|promoted")),
    ("a page control", re.compile(r"skip to (?:main )?(?:content|navigation|footer|search)|jump to (?:navigation|search|content)|"
                                  r"(?:scroll|back|go) to top|top of (?:the )?page|close menu|open menu|toggle navigation")),
    ("a share button", re.compile(r"share(?: this(?: story| post| article| page)?)?|bookmark|follow|listen|save|"
                                  r"more from [A-Z][\w .&-]{1,30}|open in app|member-only story|get the app|top highlight|sign in")),
    ("a like or more button", re.compile(r"like this:?|like loading(?:\.\.\.|…)?|be the first to like this\.?|\d+ bloggers? likes? this\.?|"
                                 r"loading(?:\.\.\.|…)|more")),
    ("WordPress's bar", re.compile(r"copy shortlink|manage subscriptions|collapse this bar|report this content|"
                                   r"view (?:site|post) in reader|(?:create a free website or blog|blog) at wordpress\.com\.?|"
                                   r"%d bloggers like this:?|already have a wordpress\.com account\? log in now\.?|"
                                   r"customi[sz]e(?=\]\(https?://[^)\s]*/wp-admin/)")),
    ("a continue-reading button", re.compile(r"continue reading(?:\s*(?:\.{2,}|…|:|→|»)\s*[^\[\]()]{0,160})?\s*(?:→|»)?")),
    ("a Google Notebook label", re.compile(r"untitled note")),
    ("an embed's placeholder", re.compile(r"embed|embedded (?:video|content|tweet)|\[(?:video|embedded content|embed)\]")),
    ("a browser's excuse", re.compile(r"your browser does(?: not|n.t) support .{1,140}|"
                                      r"(?:you need to |please )?enable javascript .{0,120}|this (?:site|page) requires javascript.{0,80}")),
]
LINE = {k: re.compile(WRAP + r"(?:" + rx.pattern + r")" + END, re.I) for k, rx in KINDS}
GITHUB = re.compile(WRAP + r"(?:(?:star|unstar|fork|watch|unwatch)(?:\s+[\d,.]+k?)?|sponsor|view code|go to file|add file|"
                    r"jump to file|latest commit message)" + END, re.I)
SITE = {"amazon.": re.compile(WRAP + r"(?:add to (?:basket|cart|list|wish ?list)|buy now|in stock\.?|qty:?\s*\d*|quantity:?\s*\d*|"
                               r"see all buying options)" + END, re.I),
        "twitter.com": re.compile(WRAP + r"(?:translate tweet|show this thread|quote tweet)" + END, re.I),
        "youtube.com": re.compile(r"(?:" + WRAP + r"(?:subscribed?\s+[\d.,]+\s*[km]?|[\d.,]+\s*[km]?\s+views\s+views)" + END
                                  + r"|(?:\d+\.\s+)?\[\d{1,2}(?::\d\d){1,2}\]\(https?://[^)\s]+\)\s*)", re.I)}
SITE["x.com"] = SITE["twitter.com"]
LIST_ITEM = re.compile(r"^\s+(?:[*+-]|\d+[.)])\s+\S")   # an indented item of a list, not code
POST_NAV = re.compile(r"(?i)^#{1,6}\s*post navigation\s*$")
NEXT_UP = re.compile(r"(?i)^(?:#{1,6}\s*)?next up in (?:\[[^\[\]]{1,30}\]\(https?://[^)\s]+\)|[^\[\]()#]{1,30})\s*$")
STORY = re.compile(r"^(?:[*-]\s+)?\[[^\[\]]+\]\((https?://[^)\s]+)\)\s*$")
NAV_LINE = re.compile(r"(?i)^(?:(?:previous|next)(?: post)?:?\s*)?(?:\[[^\[\]]*\]\((https?://[^)\s]+)\)[^\[\]]{0,100}?\s*){1,2}$")
WIKI_OPEN = re.compile(r"^(>\s*)?([^.\[\]]{1,120}?)\s+From Wikipedia, the free encyclopedia\s+"
                       r"(?:Jump to:?\s*navigation\s*,?\s*(?:Jump to\s*)?search\s+)?(?=\S)")
TAB = re.compile(r"(?i)^\s*[*+-]\s+(?:code|issues|pull requests|actions|projects|wiki|security|insights|discussions)(?:\s+\d+)?\s*$")


def kind_of(line):
    s = line.strip()
    if not s or "<" in s.replace("<http", "") or len(s) > 200:
        return None
    for k, rx in LINE.items():
        if rx.fullmatch(s):
            link = re.search(r"\]\((https?://[^)\s]*)\)", s)
            if k == "an embed's placeholder" and link:
                return None                           # a link to the video itself stays
            if k == "a relative time" and link and urlsplit(link.group(1)).path.strip("/"):
                return None                           # the only link to an article stays
            if k == "a like or more button" and s.startswith("#") and re.search(r"(?i)^#+\s*[*_]*more\b", s):
                return None                           # a section called "More" stays
            if k == "a share button" and s.startswith("#") and re.search(r"(?i)more from", s):
                return None                           # a heading over the site's other articles stays with them
            return k
    return None


def github_bits(lines):
    """{index: kind} of GitHub's controls in a GitHub clip's lines."""
    out = {}
    for i, l in enumerate(lines):
        if i and GITHUB.fullmatch(l.strip()) and not re.search(r"\]\([^)]*#", l):
            out[i] = "GitHub's controls"
        if i and TAB.match(l):
            near = [j for j in range(max(1, i - 2), min(len(lines), i + 3)) if j != i and TAB.match(lines[j])]
            if near:
                out[i] = "GitHub's controls"
    return out


def bare_host(u):
    try:
        return re.sub(r"^www\.", "", (urlsplit(u).hostname or "").lower())
    except ValueError:
        return ""


def post_nav(lines, host):
    """{index: kind} of a blog's "Post navigation" heading, or a news site's "Next Up In …", and the links to the
    site's other posts under it."""
    out = {}
    for head, item, kind in ((POST_NAV, NAV_LINE, "a blog's post navigation"), (NEXT_UP, STORY, "a site's other stories")):
        for i, l in enumerate(lines):
            if not i or not head.match(l.strip()):
                continue
            out[i] = kind
            for j in range(i + 1, len(lines)):
                s = lines[j].strip()
                if not s:
                    continue
                m = item.match(s)
                if not m or any(bare_host(u) != bare_host("http://" + host) for u in re.findall(r"\]\((https?://[^)\s]+)\)", s)):
                    break
                out[j] = kind
    return out


def changes(note):
    lines = note.body.split("\n")
    host = (urlsplit(sitemenus.source(note) or "").hostname or "").lower()
    gh = github_bits(lines) if host.endswith("github.com") else {}
    for key, rx in SITE.items():
        if key in host if key.endswith(".") else (host == key or host.endswith("." + key)):
            gh.update({i: "the site's controls" for i, l in enumerate(lines) if i and rx.fullmatch(l.strip())
                       and all(note.body.count(u) > 1 for u in re.findall(r"\]\((https?://[^)\s]+)\)", l))})
    gh.update(post_nav(lines, host))
    out, gone, code, after = [lines[0]], [], False, False
    for n, l in enumerate(lines[1:], 1):
        if l.lstrip().startswith("```"):
            code = not code
        k = None if code or (l.startswith(("    ", "\t")) and not LIST_ITEM.match(l)) else (gh.get(n) or kind_of(l))
        if (k and l.startswith(("    ", "\t")) and "](" not in l
                and k not in ("a relative time", "WordPress's bar")):
            k = None                                  # an indented item that links nowhere is the list's own ("* undo")
        if k == "a continue-reading button" and not all(note.body.count(u) > 1 for u in re.findall(r"\]\((https?://[^)\s]+)\)", l)):
            k = None                                  # the only link to the rest of the article stays
        if not k and not code and WIKI_OPEN.match(l):
            new = WIKI_OPEN.sub(lambda m: m.group(1) or "", l, count=1)
            gone.append((f"{l.strip()[:160]}\x1f{new.strip()[:160]}", "a Wikipedia page's opening"))
            l = new
        if k:
            gone.append((l.strip(), k))
            after = True
            continue
        if after and not l.strip() and not out[-1].strip():
            continue                                  # no double blank line where a line went
        if l.strip():
            after = False
        out.append(l)
    return out, gone


def is_family(note):
    if note.name in keep_as_is() or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    kinds = sorted({k for _, k in gone})
    return Result(note.name, "pagebits", f"{len(gone)} lines ({', '.join(kinds)})", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {l[:160]}\x1f" if "\x1f" not in l else f"row: {l}" for l, _ in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: page leftovers", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
