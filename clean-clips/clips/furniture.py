"""furniture: in Evernote clips of web pages (the note ends with the page's bare URL), the lines that are
nothing but a page's furniture: "Share", "Tweet", "Advertisement", "Sponsored content", "Recommended by",
"Sign in", "Subscribe", "Leave a reply", "12 comments", "Read more", "Skip to content", "Back to top",
a cookie notice, "Open in app", "1,234 views", "0:00 / 3:21". A line goes only when all of it is such a
phrase (links shown as their text, list bullets and emphasis ignored); a line where the phrase is part
of a sentence stays. Prices, "Tags: …" lines and © credits stay: they can say something. Headings and
labels ("## Comments", "**Related Content:**") stay too: what follows them would otherwise read as part
of the page's own text.

Two sites have their own rules. In a GitHub clip, a line goes when all it holds is links to GitHub's own
pages (Explore, Pricing, Marketplace, Terms, Privacy, "Contact GitHub"…) or one of its notices ("You can't
perform that action at this time.", "Failed to load latest commit information.", "© 2020 GitHub, Inc."); a
README's own "Code" or "Issues" heading stays. In a Wikipedia clip, its menus and notices go ("From
Wikipedia, the free encyclopedia", "Open main menu", "Read in another language", "Content is available
under CC BY-SA 3.0…", a lone "edit").
"""
import re

from .common import FOOTER_SEP, PICTURE, Result

JUNK = {
    "subscribe": r"subscribe( now| today| to (our|the) newsletter)?|sign up for (our|the) newsletter|newsletter( sign ?up)?"
                 r"|get (our|the) newsletter|join (our|the) (mailing list|newsletter)|enter your email( address)?|your email address",
    "sign in": r"sign in|log in|login|sign up|register|create (an )?account|already (a member|have an account|a subscriber)\??"
               r"|sign in to [\w .']{1,40}|log in to [\w .']{1,40}|log in or sign up|sign in or register",
    "see more": r"see all|see more|show more|show all|load more|view all|view more|more stories|read more|continue reading"
                r"|keep reading|read the full (story|article)|read full article",
    "related": r"related( articles| posts| stories| content| videos| links)?|you (may|might) also like|recommended( for you)?"
               r"|more like this|trending( now)?|most (popular|read|viewed|shared)|popular (posts|stories)|editor'?s picks"
               r"|what to read next|up next|next article|previous article|next post|previous post|(from )?around the web"
               r"|you may have missed",
    "sponsored": r"sponsored( content| stories| links)?|promoted( stories)?|advertisement|ad|ads by [\w .]{1,30}|recommended by"
                 r"|paid content|partner content|by taboola|sponsored by [\w .&']{1,40}|_?advertisement:?_?",
    "share": r"share|share this( article| post| story| page)?|share on (facebook|twitter|linkedin|pinterest|whatsapp|reddit)"
             r"|tweet|pin it|email|e-mail|print|copy link|share via email|facebook|twitter|linkedin|pinterest|whatsapp"
             r"|reddit|tumblr|flipboard|pocket|email this|share this:?|like this:?|like|loading\.\.\.",
    "follow": r"follow us( on [\w .]{1,40})?|like us on facebook|find us on [\w .]{1,30}|connect with us|stay connected",
    "comments": r"\d+ comments?|comments?( \(\d+\))?|leave a (comment|reply)|post a comment|add a comment|reply|\d+ repl(y|ies)"
                r"|join the (conversation|discussion)|view comments|show comments|report( comment| abuse)?"
                r"|cancel reply|post comment|notify me of (new|follow-up) .{1,60}",
    "cookies": r".*\b(we use cookies|this (web)?site uses cookies|accept (all )?cookies|cookie (policy|settings|preferences))\b.*"
               r"|accept|accept all|got it|privacy policy|terms of (service|use)|manage (cookies|preferences)|do not sell my .*",
    "navigation": r"skip to (main )?content|skip navigation|menu|main menu|search|toggle navigation|open menu|navigation"
                  r"|jump to (navigation|search)|back to top|go to top|close",
    "app": r"open in app|get the app|download (the|our) app|download on the app store|get it on google play"
           r"|continue in app|use the app",
    "counts": r"[\d.,]+[km]? (views|likes|shares|retweets|claps|upvotes|points|followers|subscribers|reactions)",
    "player": r"watch later|autoplay|unmute|tap to unmute|replay|0:00( / [\d:]+)?|[\d:]+ / [\d:]+|full ?screen",
}
GITHUB_PAGES = re.compile(
    r"^https?://(?:(?:help|docs|shop|lab|services|resources|partner|enterprise|education|support|desktop|guides)\.github\.com"
    r"|githubstatus\.com|github\.community|opensource\.guide|github\.blog|(?:www\.)?github\.com/(?:explore|features|about|marketplace"
    r"|pricing|security|site/|contact|blog|status|events|topics|collections|enterprise|nonprofit|customer-stories|team"
    r"|education|join|login|logout|dashboard|trending|sponsors|business|personal|open-source|mobile|why-github|learn"
    r"|pulls|issues|notifications|settings|new|organizations/new|shop|training|integrations|apps|signup|home)\b)")
GITHUB_NOTICE = re.compile(r"^(?:you can.t perform that action at this time\.|failed to load latest commit information\."
                           r"|loading latest commit.*|© 20\d\d github, inc\.|desktop version|sign in sign up|join github today"
                           r"|clone with https|use git or checkout with svn using the web url\.|dismiss|why github\?"
                           r"|you signed (?:in|out) (?:with|in) another tab or window\. reload to refresh your session\.)$")
WIKI_NOTICE = re.compile(r"^(?:from wikipedia, the free encyclopedia|jump to (?:navigation|search)|open main menu|about wikipedia"
                         r"|disclaimers|nearby|random|watch this page|read in another language|desktop|edit|β|mobile view"
                         r"|content is available under cc by-sa .*|text is available under the creative commons.*"
                         r"|this page was last edited on .*|retrieved from .*|cookie statement|developers|statistics"
                         r"|navigation menu|personal tools|not logged in|create account|log in|view history|wikidata item"
                         r"|printable version|download as pdf|permanent link|page information|cite this page|what links here"
                         r"|related changes|special pages|upload file|recent changes|community portal|learn to edit|donate)$")
JUNK_RX = {k: re.compile(r"^(?:" + v + r")[.:!?]*$") for k, v in JUNK.items()}
SOURCE = re.compile(r"^<?https?://\S+>?$")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")


def norm(line):
    l = LINK.sub(r"\1", line)
    l = re.sub(r"[*_#>`|]+", " ", l)
    l = re.sub(r"^\s*([-+•·]|\d+\.)\s+", "", l)
    return re.sub(r"\s+", " ", l).strip().lower()


def is_family(note):
    if "#fromEvernote" not in note.tags():
        return False
    lines = [l.strip() for l in note.body.split("\n") if l.strip()]
    return len(lines) > 2 and bool(SOURCE.match(lines[-1]))


def site_kind(line, site):
    s = line.strip()
    if not s or s.startswith("#") or PICTURE.search(line):
        return None
    if site == "github":
        targets = re.findall(r"\]\(([^)\s]+)\)", s)
        if targets and all(GITHUB_PAGES.match(t) for t in targets) and not re.sub(r"[-*•·|→\s]", "", LINK.sub("", s)):
            return "github menu"
        if GITHUB_NOTICE.match(norm(line)):
            return "github notice"
    if site == "wikipedia" and WIKI_NOTICE.match(norm(line)):
        return "wikipedia menu"
    return None


def site_of(note):
    lines = [l.strip() for l in note.body.split("\n") if l.strip()]
    m = lines and re.match(r"^<?https?://(?:www\.)?(github\.com|[a-z]{2,3}\.(?:m\.)?wikipedia\.org)/", lines[-1])
    return m and ("github" if m.group(1) == "github.com" else "wikipedia")


def kind(line, site=None):
    k = site and site_kind(line, site)
    if k:
        return k
    s = line.strip()
    if PICTURE.search(line) or s.startswith("#") or (s.startswith("**") and s.endswith("**")) or s.rstrip("*_ ").endswith(":"):
        return None                                      # a picture, or a label for what follows: it stays
    n = norm(line)
    if not n or len(n) > 120:
        return None
    return next((k for k, rx in JUNK_RX.items() if rx.match(n)), None)


def extract(note):
    lines = note.body.split("\n")
    out, changes, in_code, removed = [], [], False, False
    site = site_of(note)
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        k = None if (in_code or i == 0) else kind(line, site)
        if k:
            changes.append(f"{k}: {line.strip()[:90]}")
            removed = True
            continue
        if not line.strip() and removed and out and not out[-1].strip():
            continue                                     # a blank line that would double up
        if line.strip():
            removed = False
        out.append(line)
    if not changes:
        return None, "nothing to drop"
    kinds = sorted({c.split(":")[0] for c in changes})
    new_text = "\n".join(out) + FOOTER_SEP + note.footer
    return Result(note.name, "furniture", "+".join(kinds) if len(kinds) <= 3 else f"{len(kinds)} kinds", new_text,
                  notes=changes), None


def review_page(items, intro):
    from .tidy import review_page as tidy_page
    return tidy_page(items, intro).replace("Clean clips: tidy", "Clean clips: page furniture")
