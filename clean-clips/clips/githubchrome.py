"""githubchrome: a page clipped from GitHub loses the site's buttons and menus and keeps the repository's words.

Always page text, wherever it stands (a whole line, bold or a heading or a link):
    "README.md" alone (the label over the readme), "View all of README.md", "Go back", "Launching GitHub Desktop",
    "Launching Xcode", "Launching Visual Studio Code", "If nothing happens, download GitHub Desktop and try again.",
    "Download ZIP", "Clone with HTTPS", "Clone or download", "Use Git or checkout with SVN using the web URL.",
    "Open with GitHub Desktop", "Permalink", "Copy permalink", "Copy path", "Raw", "Blame", "Go to file",
    "Go to line", "Find file", "Add file", "Create new file", "Upload files", "New pull request",
    "Switch branches/tags", "Nothing to show", "Branch: master", "Latest commit", "12 commits", "3 branches",
    "5 tags", "+ 4 releases", "Join GitHub today", "GitHub is home to over 50 million developers…", "Sign up",
    "Sign in", "Skip to content", "Learn & contribute", "Connect with others", "No packages published".
Page text only next to other page text (two or more such lines together, blank lines aside), as these words
can be a readme's own headings:
    "Code", "Issues", "Pull requests", "Actions", "Projects", "Wiki", "Security", "Insights", "Pulse", "Graphs",
    "Star", "Fork", "Watch", "Unstar", "Stars", "Forks", "Watchers", "Notifications", "Sponsor", "master", "main",
    "About", "Releases", "Packages", "Contributors", "Languages", "Readme", "More", "Explore", "Pricing". A weak
    heading goes only when page text, or nothing, follows it. A count goes when it follows "Star", "Fork", "Issues"…
Lines in code stay, and so does everything else.
"""
import re

from .common import Result
from .furniture import keep_as_is

STRONG = re.compile(
    r"(?i)^(?:readme(?:\.md)?|view all of readme\.md|go back|launching (?:github desktop|xcode|visual studio(?: code)?)|"
    r"if nothing happens, download (?:github desktop|xcode|the github extension for visual studio) and try again\.?|"
    r"your codespace will open once ready\.?|there was a problem preparing your codespace, please try again\.?|"
    r"download zip|clone with (?:https|ssh)|clone or download|use git or checkout with svn using the web url\.?|"
    r"open (?:with|in) (?:github )?desktop|permalink|copy permalink|copy path|raw|blame|go to file|go to line l?|"
    r"find file|add file|create new file|upload files|new pull request|switch branches/tags|nothing to show|"
    r"branch: ?\w+|latest commit|failed to load latest commit information\.?|[\d,]+ commits?|[\d,]+ branch(?:es)?|"
    r"[\d,]+ tags?|\+ ?[\d,]+ releases?|join github today|github is home to over [\d,]+ million developers.*|"
    r"sign up|sign in|skip to content|learn & contribute|connect with others|no packages published|"
    r"no releases published|no description, website, or topics provided\.?)$")
WEAK = re.compile(
    r"(?i)^(?:code|issues(?: \d+)?|pull requests(?: \d+)?|actions|projects(?: \d+)?|wiki|security|insights|pulse|graphs|"
    r"star|fork|watch|unstar|unwatch|stars?|forks?|watchers|notifications|sponsor|master|main|about|releases|packages|"
    r"contributors(?: \d+)?|languages|readme|more|explore|pricing|\d+ (?:seconds?|minutes?|hours?|days?|"
    r"weeks?|months?|years?) ago)$")


COUNTED = re.compile(r"(?i)^(?:star|fork|watch|unstar|unwatch|stars|forks|watchers|issues|pull requests|contributors|"
                     r"used by|releases)$")
COUNT = re.compile(r"^[\d,.]+k?$")


def plain(line):
    s = re.sub(r"^\s*(?:[*+-]\s+|\d+\.\s+|#{1,6}\s*)", "", line).strip()
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[_*]", "", s).strip()


def is_github(note):
    from .sitemenus import source
    return bool(re.match(r"https?://(?:www\.)?(?:github\.com|gist\.github\.com)/", source(note) or ""))


def plan(note):
    lines = note.body.split("\n")
    n = len(lines)
    fence, code = [False] * n, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            fence[i] = True
        elif code:
            fence[i] = True
    last = max((i for i, l in enumerate(lines) if l.strip()), default=0)
    kind = {}
    for i in range(1, n):
        if fence[i] or not lines[i].strip() or i == last or "![" in lines[i]:
            continue
        p = plain(lines[i])
        if re.fullmatch(r"(?i)readme(?:\.md)?", p) and "](" in lines[i]:
            continue                                 # a file in the repository's list of files, not the label
        if STRONG.match(p):
            kind[i] = "strong"
        elif WEAK.match(p):
            kind[i] = "weak"
    drop = {i for i, k in kind.items() if k == "strong"}
    order = [i for i in range(1, n) if lines[i].strip()]
    for pos, i in enumerate(order):                  # a weak line goes when the line before or after it is page text
        if kind.get(i) != "weak":
            continue
        before = order[pos - 1] if pos > 0 else None
        after = order[pos + 1] if pos + 1 < len(order) else None
        if lines[i].lstrip().startswith("#"):        # a heading: only when what follows is page text too, or nothing
            if after is None or after == last or kind.get(after):
                drop.add(i)
        elif kind.get(before) or kind.get(after) or after == last:
            drop.add(i)
    for pos, i in enumerate(order):                  # a count right under "Star", "Fork", "Issues"…
        if pos and COUNT.match(plain(lines[i])) and not fence[i] and COUNTED.match(plain(lines[order[pos - 1]])):
            drop.add(i)
    return drop


def is_family(note):
    return note.name not in keep_as_is() and is_github(note) and bool(plan(note))


def extract(note):
    drop = plan(note)
    if not drop:
        return None, "nothing to change"
    lines = note.body.split("\n")
    out, gap = [], False
    for i, l in enumerate(lines):
        if i in drop:
            gap = True
            continue
        if not l.strip() and gap and out and not out[-1].strip():
            continue
        gap = gap and not l.strip()
        out.append(l)
    return Result(note.name, "githubchrome", f"{len(drop)} lines", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"gone: {lines[i].strip()}" for i in sorted(drop)]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: GitHub's buttons and menus", intro, items,
                      lambda it: [(x[6:], "") for x in it["notes"] if x.startswith("gone: ")])
