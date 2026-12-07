"""postnav: the links a blog puts above or below a post to its neighbours, and a list page's page numbers, go.

A line goes when it is nothing but such links, and every one of them stays on the site the clip came from:

    Previous Post [A post before this one](https://example.org/2019/03/02/a-post-before-this-one/)
    [← An older post](https://example.org/older/)          [A newer post →](https://example.org/newer/)
    [←](https://example.org/older/) Previous Post          [Next Article: A newer post](https://example.org/newer/)
    [« Previous](…) • [Contents](…) • [Next »](…)          Prev / [Next](https://example.org/newer/)
    Previous 1 [2](…?page=2) [3](…?page=3) … [75](…?page=75) Next
    Page 1 of 151 [2](https://example.org/page/2/) [3](https://example.org/page/3/)
    [Next](https://example.org/page/2)                       [« earlier](https://example.org/?start=20)

So does a line that is only a "Read more" or "More" link ("Continue reading →", "Read the full story", "More »")
to the very page the note was clipped from, which the note keeps on its last line.

A line with words of its own ("Previous post on this can be found [here](…)", "Previously, [a post](…)") stays,
and so do links to other sites, guillemets used as quotation marks ("[« A title » – a review](…)"), lines in
code or quotes, and "Read more »" links to another page.
"""
import re

from .common import Result, domain
from .furniture import keep_as_is

NAV = r"(?:previous|prev|next|older|newer|earlier|later)\b"
PAGE_WORD = r"(?:previous|prev|next|older|newer|earlier|later|first|last|pre)\b"
NAV_WORDS = re.compile(r"(?i)^(?:[«‹←<]+\s*)?(?:" + NAV + r"|pre\b)(?:\s+(?:post|article|entry|story|posts|entries|page|"
                       r"photo|image|item|episode))?\s*:?\s*(?:[»›→>]+)?$")
GLUED = re.compile(r"^(?:Previous|Prev|Next|Older|Newer|PREVIOUS|NEXT)(?:\s*(?:[Pp]ost|[Aa]rticle|[Ee]ntry|[Ss]tory))?(?=[A-Z])")
ARROW = re.compile(r"^(?:←\s*\S+(?:\s+\S+){2,}|\S+(?:\s+\S+){2,}\s*→|[←→«»‹›])$")
GENERIC = re.compile(r"(?i)^(?:[←«‹]\s*)?(?:read more|more|continue reading|all\b.*|view all.*|see all.*|other .*|"
                     r"leave a comment|comments?|permalink|share|back|home|top|up|index|contents|trail|"
                     r"back to .*|go to .*|download.*|buy.*|learn more|details|full story|"
                     r"plans|features|education|nonprofit|customer stories|about|faq|blog|archives?|show all|install|"
                     r"close project|preview.*|more like this)(?:\s*[→»›])?$")
SEP = r"[\s|•·/:–—\-,.()\[\]]*"
PSEP = r"[\s|•·–—\-,()\[\]]*"
PAGES = re.compile(r"(?i)^(?:(?:page \d+ of \d+|" + PAGE_WORD + r"(?: page)?|\d{1,4}|…|\.\.\.|[«»‹›←→<>]+)" + PSEP + r")+$")


def plain(line):
    s = re.sub(r"^\s*(?:[*+-]\s+|\d+\.\s+|#{1,6}\s*)", "", line).strip()
    return re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s).strip(" *_")


def same_site(url, site):
    d = domain(url)
    return bool(d) and bool(site) and (d == site or d.endswith("." + site) or site.endswith("." + d)
                                       or d.split(".")[-2:] == site.split(".")[-2:])


def kind(line, site):
    """Why a line is a neighbour or page link, or None."""
    s = line.strip()
    if not s or s.startswith(">") or "](" not in s or s.startswith("!") or len(plain(s)) > 160:
        return None
    links = re.findall(r"(?<!!)\[((?:[^\[\]]|\[[^\]]*\])*)\]\((https?://[^)\s]+)\)", s)
    if not links or len(links) > 30 or not all(same_site(u, site) for _, u in links):
        return None
    if re.search(r"!\[", s):
        return None
    labels = [re.sub(r"\s+", " ", t).strip(" *_") for t, _ in links]
    outside = re.sub(r"^\s*(?:[*+-]\s+|\d+\.\s+|#{1,6}\s*)", "", s)
    outside = re.sub(r"(?<!!)\[(?:[^\[\]]|\[[^\]]*\])*\]\([^)]*\)", " ", outside).strip(" *_")
    p = plain(s)
    if PAGES.match(p):
        if all("#" in u for _, u in links) and len({u.split("#")[0] for _, u in links}) == 1:
            return None                              # places on one page ("#…"), not its pages
        nums = [int(x) for x in re.findall(r"\d+", re.sub(r"(?i)page \d+ of \d+", "", p))]
        rising = len(nums) >= 3 and all(b > a for a, b in zip(nums, nums[1:]))
        if re.search(r"(?i)\b" + PAGE_WORD + r"|[«»‹›←→]", p) or rising:
            return "page numbers"
        return None
    # every link is a neighbour: a nav word, an arrow, or a title next to a nav word outside the links
    words_out = re.sub(SEP, " ", outside).split()
    nav_out = [w for w in words_out if NAV_WORDS.match(w) or re.fullmatch(r"(?i)post|article|entry|story|[«»‹›←→]+", w)]
    if len(nav_out) != len(words_out):
        return None                                  # words of its own around the links
    ok = 0
    for t in labels:
        if GENERIC.match(t):
            return None
        if NAV_WORDS.match(t) or re.fullmatch(r"[←→«»‹›<>]+", t):
            ok += 1
        elif re.match(r"(?i)^(?:[«‹←]\s*)?" + NAV + r"\s*(?:post|article|entry|story)\b\s*:?\s*\S", t) \
                or re.match(r"(?i)^(?:[«‹←]\s*)?" + NAV + r"\s*:\s*\S", t) or GLUED.match(t):
            ok += 1                                  # "Next Article: A title", "Previous PostA title", "NewerA title"
        elif ARROW.match(t):
            ok += 1                                  # "← A title", "A title →"
        elif any(re.match(r"(?i)" + NAV, w) for w in nav_out):
            ok += 1                                  # "Previous Post [A title](…)"
        else:
            return None
    return "neighbour posts" if ok == len(labels) else None


READ_MORE = re.compile(r"(?i)\s*(?:[*+-]\s+|\d+\.\s+)?(?:[*_]{1,2})?\[(?:[*_]{1,2})?(?:continue reading|read (?:the )?(?:full|rest|more)|"
                       r"read more|keep reading|full (?:story|article|post)|more)\b[^\]]{0,40}\]\((https?://[^)\s]+)\)"
                       r"(?:[*_]{1,2})?\W{0,4}")


def own_page(url, src):
    key = lambda u: (domain(u), re.sub(r"/(?:index\.html?)?$", "", u.split("://", 1)[-1].split("#")[0].split("/", 1)[-1] if "/" in u.split("://", 1)[-1] else ""))
    return key(url) == key(src)


def plan(note):
    from .sitemenus import source
    src = source(note) or ""
    site = domain(src)
    if not site:
        return {}
    lines = note.body.split("\n")
    code, hits = False, {}
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if i == 0 or code or l.startswith("    "):
            continue
        m = READ_MORE.fullmatch(l)
        k = "read more, to this page" if m and own_page(m.group(1), src) else kind(l, site)
        if k:
            hits[i] = k
    return hits


def is_family(note):
    return note.name not in keep_as_is() and bool(plan(note))


def extract(note):
    hits = plan(note)
    if not hits:
        return None, "nothing to change"
    lines = note.body.split("\n")
    out, gap = [], False
    for i, l in enumerate(lines):
        if i in hits:
            gap = True
            continue
        if not l.strip() and gap and out and not out[-1].strip():
            continue
        gap = gap and not l.strip()
        out.append(l)
    kinds = sorted(set(hits.values()))
    return Result(note.name, "postnav", f"{len(hits)} lines ({', '.join(kinds)})", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"gone: {lines[i].strip()}" for i in sorted(hits)]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: links to neighbouring posts and page numbers", intro, items,
                      lambda it: [(x[6:], "") for x in it["notes"] if x.startswith("gone: ")])
