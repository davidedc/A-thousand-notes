"""pagechrome: whole lines of a clipped page that are its controls and notices, not its text, in a web clip (a
note whose source address ends it or whose card is near the top):

- skip links: "Skip to main content", "Jump to navigation", "Toggle navigation";
- a wiki's own lines: "This page was last edited on 3 March 2020, at 12:00.", "Retrieved from "https://…"",
  "From Wikipedia, the free encyclopedia", "(Redirected from …)";
- Medium's: "Open in app", "Get started", "Member-only story", "Written by", "1.2K claps", "Recommended from
  Medium" (but not a link: "[Get started](…)" leads to a product's own page), and in a medium.com clip
  "Listen", "Share", "Follow", "Sign up", "Sign in";
- sign-up prompts: "Subscribe to our newsletter", "Enter your email address", "Join our mailing list";
- "Advertisement", "Sponsored", "Ads by Google", "Story continues below advertisement", "Continue reading the
  main story";
- notices for a browser: "Please enable JavaScript…", "Your browser does not support the video tag";
- "Loading…", "Please wait…";
- a blog's share and like lines: "Share this:", "Like this:", "Like Loading…", "Be the first to like this.";
- a picture's buttons: "Enlarge this image", "View larger image", "Toggle caption", "Hide caption";
- cookie notices ("We use cookies…", "Accept all cookies") and translation bars ("Translate this page",
  "Show original").

Only a line that is nothing but such words goes; headings stay ("## Get started" in a project's README is its
text), and so do code and the notes listed in keep-as-is.txt.
"""
import re
from urllib.parse import urlsplit

from .common import Result
from .furniture import keep_as_is
from .sitemenus import source

L = r"(?:\[([^\]]*)\]\([^)]*\)|([^\[\]]*))"
RULES = [(name, re.compile(p, re.I)) for name, p in [
    ("skip link", r"^(?:\[?(?:skip to (?:the )?(?:main )?(?:content|navigation|search|menu)|skip navigation|jump to (?:the )?(?:main )?(?:navigation|search|content)|toggle navigation)\]?(?:\([^)]*\))?\s*)+$"),
    ("wiki line", r"^(?:this page was last (?:edited|modified) on .{6,40}\.?|retrieved from \"?\[?https?://\S+?\"?|from wikipedia, the free encyclopedia|\(redirected from [^)]*\))\s*$"),
    ("Medium", r"^(?:open in app|get started|member-only story|written by|[\d.]+k? claps?|recommended from medium|more from medium|help\s+status\s+(?:writers\s+)?blog\s+careers.*)\s*$"),
    ("sign-up prompt", r"^\W*(?:subscribe to (?:our|the) (?:free )?newsletter|sign up (?:for|to) (?:our|the) (?:free )?newsletter|get (?:our|the) newsletter|join (?:our|the) (?:mailing list|newsletter)|enter your e-?mail(?: address)?(?: here)?|your e-?mail address)\W*$"),
    ("advert", r"^\W*(?:advertisement|sponsored(?: content| post)?|ads by google|story continues below(?: the)? advertisement|continue reading the main story|article continues below)\W*$"),
    ("browser notice", r"^\W*(?:please enable javascript|javascript (?:is|must be) (?:disabled|enabled|required)|you need to enable javascript|this (?:site|page|website) requires javascript|your browser does not support (?:the )?(?:html5 )?(?:video|audio|iframe|canvas)s?(?: tag| element)?)[^\n]{0,120}$"),
    ("loading", r"^\W*(?:loading|please wait)(?:\.{3}|…)?\W*$"),
    ("share and like", r"^\W*(?:share this|like this|like loading(?:\.{3}|…)?|be the first to like this)[:.!]*\s*$"),
    ("picture button", r"^\W*(?:enlarge this image|view larger image|view larger|toggle caption|hide caption|click (?:to|for) (?:enlarge|larger image))\W*$"),
    ("cookie notice", r"^\W*(?:we use cookies\b.{0,200}|this (?:site|website) uses cookies\b.{0,200}|accept(?: all)? cookies|cookie (?:settings|preferences))\s*$"),
    ("translation bar", r"^\W*(?:translate this page|show original|original text)\W*$"),
]]
MEDIUM_ONLY = re.compile(r"^(?:listen|share|follow|sign up|sign in)\s*$", re.I)


def changes(note):
    src = source(note)
    if not src:
        return []
    medium = (urlsplit(src).hostname or "").endswith("medium.com")
    lines = note.body.split("\n")
    out, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        s = l.strip()
        if code or not i or not s or s.startswith("#") or l.startswith(("    ", "\t")) or s == src or len(s) > 300:
            continue
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s).strip(" *_")
        for name, rx in RULES:
            if name == "Medium" and "](" in s:          # "[Get started](…)" is a product's own link
                continue
            if rx.match(text) or rx.match(s):
                out.append((i, name))
                break
        else:
            if medium and MEDIUM_ONLY.match(text):
                out.append((i, "Medium"))
    return out


def is_family(note):
    return note.name not in keep_as_is() and bool(changes(note))


def extract(note):
    gone = changes(note)
    if not gone:
        return None, "nothing to change"
    lines = note.body.split("\n")
    drop = {i for i, _ in gone}
    out = []
    for k, l in enumerate(lines):
        if k in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in drop:
            continue
        out.append(l)
    kinds = sorted({n for _, n in gone})
    return Result(note.name, "pagechrome", ", ".join(kinds), "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{lines[i].strip()} → " for i, _ in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a page's controls and notices", intro, items,
                      lambda it: [(x[:-3], "") for x in it["notes"]])
