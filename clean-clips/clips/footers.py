"""footers: lines a page, an app or a site's menu left in a note, which say nothing about it. Unlike furniture,
which reads only web clips and lines that are a single phrase, each rule here is specific enough to apply to
any note, whole lines only, outside code:

- "Download the official Twitter app here" (and "Download the Twitter app"), "Sent from Mail for Windows 10";
- a blog post's footer: "Permalink | Comment On This Post", "Post tags: <links>", "Filed under:
  <links>" (the label and links only);
- a comment form's heading and notice: "Leave a Reply", "Leave a Comment Cancel reply", "Your email address
  will not be published…", "Notify me of follow-up comments via e-mail", "Save my name, email, and website in
  this browser for the next time I comment.", "Post Your Answer", "You must be logged in to post a comment.";
- a forum's counters: "show 3 more comments" (Stack Overflow), and "level 2" over each comment of a Reddit
  thread when the note has three or more such lines;
- a newsletter's sign-up line ("Sign up for our weekly newsletter", "Sign up for the newsletter <name>") and a
  site's own "Follow us on Twitter…" line (one sentence);
- a footer of legal links (a line of nothing but links like "Terms of Use", "Privacy Policy", "Cookie Policy",
  "About", "Contact", at least one of them legal);
- a cookie or consent notice: a line that opens with "This site uses cookies", "We use cookies", "By using our
  site, you acknowledge…", "By continuing to browse…", "By signing up, you agree to our Privacy Policy…" and
  the like (a quoted line, "> …", stays: the owner may be quoting it);
- in a clip of a GitHub page (its card or first lines link github.com), GitHub's own menus: "Skip to content",
  "Pull requests", "Marketplace", "Explore", "Pricing", "Signed in as …", "Your profile", "Sign out",
  "Watching / Not watching / Ignoring …", "Star 12", "Fork", when the note has three or more such lines.

- in a clip, a site's footer laid out as a list (round 23): three or more lines in a row that are each a short
  link (up to four words: "About", "Contact Us", "Privacy Policy", "Careers", "Advertise"), two or more of them
  and a third of them the site's own pages of that kind, with little of the note after it (under 120 words);
  a heading of up to four words right over it goes with it.

Notes listed in keep-as-is.txt are left alone. A © line stays, even with a legal link in it.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

LINKED = re.compile(r"!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]*)\)")


def text_of(line):
    return re.sub(r"\s+", " ", LINKED.sub(r"\1", line)).strip()


RULES = [
    ("twitter app", re.compile(r"^(?:download the official twitter app here|download the twitter app)\.?$", re.I)),
    ("mail app", re.compile(r"^sent from mail for windows(?: 1[01])?$", re.I)),
    ("post footer", re.compile(r"^permalink \| comment on this post(?: \(\d+\))?(?: \| add to)?$", re.I)),
    ("comment form", re.compile(r"^#{0,6} ?leave a (?:reply|comment)(?: cancel reply)?$|^(?:please be polite\. we appreciate that\. )?"
                                r"your email address will not be published\b.{0,120}$", re.I)),
    ("comment form", re.compile(r"^notify me of (?:follow-?up comments|new (?:posts|comments))(?: (?:via|by) e-?mail)?\.?"
                                r"(?: you can also subscribe without commenting\.?)?$|^save my name, email, and website in this browser"
                                r" for the next time i comment\.?$|^post your answer(?: discard)?$"
                                r"|^you must be logged in to post a comment\.?$", re.I)),
    ("more comments", re.compile(r"^show \d+ more comments?$", re.I)),
    ("reddit levels", re.compile(r"^level \d+$", re.I)),
    ("newsletter", re.compile(r"^(?:#{1,6} ?)?(?:\* )?sign up for (?:the|our) (?:[\w' ]{1,30} )?newsletter(?: [\w ]{1,25})?\.?"
                              r"(?: subscribe)?$|^(?:#{1,6} ?)?sign up for our newsletter$|^sign up for our (?:daily |weekly )?newsletter"
                              r"(?: and get [^.]{1,80})?\.?$", re.I)),
    ("follow us", re.compile(r"^(?:you can )?(?:follow|like) us(?: on\b[^.]{0,160})?[.:]?$", re.I)),
    ("cookie notice", re.compile(r"^(?:remove)?(?:this (?:web ?)?site uses cookies|we use (?:first and third-party )?cookies"
                                 r"|we and our partners use cookies|[\w.]+ uses cookies|by using (?:our|this) (?:site|website)"
                                 r"|by continuing to (?:use|browse)|by clicking (?:on )?(?:or navigating|\"post your answer\")"
                                 r"|to help personali[sz]e content|by signing up, you agree to our privacy|by joining i agree to the"
                                 r"|to make medium work|accept cookies for|by agreeing, you consent to the placing of cookies"
                                 r"|i'm okay with mozilla handling my info)\b.{0,600}$", re.I)),
]
LEGAL = re.compile(r"^(?:terms(?: of (?:service|use)| (?:and|&) conditions)?|privacy(?: (?:policy|notice|statement))?"
                   r"|(?:privacy and )?cookies?(?: policy)?|legal|gdpr(?: commitment)?|user agreement)$", re.I)
FOOTER_WORD = re.compile(r"^(?:about(?: us)?|contact(?: us)?|updates|help(?: cent(?:er|re))?|faq|sitemap|site map|advertise"
                         r"|careers|jobs|accessibility|desktop|view full site|communications preferences|licensing faq"
                         r"|platform status|refunds|press|blog|status|copyright|imprint|impressum|cookie settings"
                         r"|do not sell my (?:personal )?info(?:rmation)?|how we use your data)$", re.I)
LISTED = re.compile(r"^(?:filed (?:under|in)|post tags):?$", re.I)
GH_ITEM = re.compile(r"^(?:skip to content|this repository|pull requests(?: \d+)?|issues(?: \d+)?|marketplace|explore|pricing"
                     r"|notifications|help|settings|sign out|sign in|sign up|your (?:profile|stars|gists|repositories|projects"
                     r"|organizations)|new (?:repository|gist|organization)|import repository|integrations|enterprise"
                     r"|features →|why github\?|fork|star|unstar|watch|unwatch|\d+|signed in as .{1,40}"
                     r"|(?:not )?watching be notified .*|ignoring never be notified.*|stop ignoring|explore github →"
                     r"|customer stories →|security →|learn & contribute|connect with others|open source guides|dashboard|profile|code"
                     r"|pulse|graphs|wiki(?: \d+)?|insights|projects(?: \d+)?|security(?: \d+)?|actions|network|packages|discussions"
                     r"|(?:reference in )?new issue|gist|go to file t|in this (?:repository|organization) all github ↵ jump to ↵|code review"
                     r"|project management|team management|code hosting|mobile|topics|collections|learning lab|events"
                     r"|stats & graphs|git access|branches|tags|releases|[\d,]+ (?:branch|branches|releases?|contributors?|commits?|tags?))$", re.I)


def links_only(line):
    """[(label, url)] when a line holds nothing but links and separators, else None."""
    links = LINKED.findall(line)
    rest = re.sub(r"[\s|•·,*\-–—/]+", "", LINKED.sub("", line))
    return links if links and not rest else None


def rule_of(line, github=False):
    s = line.strip()
    if not s or s.startswith((">", "```")) or "©" in s or s.startswith("![") or "](assets/" in s:
        return None
    t = text_of(s)
    for name, rx in RULES:
        if rx.match(t):
            return name
    m = re.match(r"^(?:\*\*)?((?:filed (?:under|in)|post tags):?)(?:\*\*)?\s*(.*)$", s, re.I)
    if m and LISTED.match(m.group(1)) and (not m.group(2).strip() or links_only(m.group(2))):
        return "post footer"
    links = links_only(s)
    if links and any(LEGAL.match(l.strip()) for l, _ in links) and all(LEGAL.match(l.strip()) or FOOTER_WORD.match(l.strip())
                                                                       for l, _ in links):
        return "legal links"
    if github:
        flat = re.sub(r"\[([^\[\]]*)\]", lambda m: "[" + re.sub(r"\s+", " ", m.group(1)).strip() + "]", re.sub(r"\]\([^)]*\)", "]", s))
        items = [x for x in re.split(r"\s{2,}|\]\s*\[|\s*\|\s*", re.sub(r"^\s*[*-]\s+", "", flat))
                 if x.strip("[] ")]
        urls = [u for _, u in LINKED.findall(s)]
        words = [x.strip("[]* ").replace("**", "") for x in items]
        if (words and not all(w.isdigit() for w in words) and all(GH_ITEM.match(w) for w in words)
                and all(re.match(r"https?://(?:[\w-]+\.)?github\.com/", u) or u.startswith("#") for u in urls)):
            return "github menu"
    return None


ITEM = re.compile(r"^\s*(?:[*+-]\s+)?\[([^\[\]\n]{1,40})\]\((https?://[^)\s]+)\)\s*$")
CORP = re.compile(r"(?i)\b(?:privacy|terms|cookies?|about|contact|careers|jobs|advertis\w*|press|sitemap|site map|faq|help|"
                  r"accessibility|legal|imprint|impressum|rss|newsletters?|media kit|work with us|community guidelines|ethics|"
                  r"do not sell|licensing|dmca)\b")


def short_item(line):
    m = ITEM.match(line)
    return m if m and len(m.group(1).split()) <= 4 else None


def footer_lists(lines):
    """Indexes of a site's footer laid out as a list near the clip's end, with a short heading right over it."""
    out, i, n = set(), 1, len(lines)
    while i < n:
        if not short_item(lines[i]):
            i += 1
            continue
        j, items = i, []
        while j < n and (not lines[j].strip() or short_item(lines[j])):
            if lines[j].strip():
                items.append(j)
            j += 1
        corp = sum(1 for k in items if CORP.search(short_item(lines[k]).group(1)))
        after = re.sub(r"\]\([^)]*\)|https?://\S+", " ", " ".join(x for x in lines[j:] if not short_item(x)))
        if len(items) >= 3 and corp >= 2 and corp * 3 >= len(items) and len(re.findall(r"[A-Za-z]{2,}", after)) < 120:
            out.update(items)
            above = next((k for k in range(i - 1, 0, -1) if lines[k].strip()), None)
            if above and re.match(r"^#{1,6}\s+[^\[\]()]{1,40}$", lines[above].strip()) and len(lines[above].split()) <= 5:
                out.add(above)
        i = j
    return out


def is_github(note):
    top = "\n".join(note.body.split("\n")[:12])
    return bool(re.search(r"\]\(https?://(?:www\.)?github\.com/[\w.-]+/[\w.-]+", top) or "](https://github.com/" in top)


def changes(note):
    lines, gh = note.body.split("\n"), is_github(note)
    marks, code = {}, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if code or i == 0:
            continue
        r = rule_of(l, gh)
        if r:
            marks[i] = r
    for menu in ("github menu", "reddit levels"):      # alone, either could be a line of the note's own text
        if sum(1 for r in marks.values() if r == menu) < 3:
            marks = {i: r for i, r in marks.items() if r != menu}
    if sitemenus.source(note):
        code_lines = set()
        for i, l in enumerate(lines):
            if l.lstrip().startswith("```"):
                code = not code
            if code:
                code_lines.add(i)
        for i in footer_lists(lines):
            if i not in code_lines:
                marks.setdefault(i, "a footer list")
    for i, l in enumerate(lines):                    # an empty bullet inside a menu goes with it
        if l.strip() == "*" and marks.get(i - 1) == "github menu" and marks.get(i + 1) == "github menu":
            marks[i] = "github menu"
    return lines, marks


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = note.body.lower()
    return any(w in b for w in ("twitter app", "for windows", "permalink", "filed", "post tags", "leave a", "will not be published",
                                "newsletter", "follow us", "like us", "cookie", "privacy", "terms", "by using", "by continuing",
                                "github.com", "legal", "gdpr", "notify me", "save my name", "post your answer",
                                "more comment", "level ", "logged in", "about", "contact", "faq", "careers", "advertis",
                                "press", "rss")) and bool(changes(note)[1])


def extract(note):
    lines, marks = changes(note)
    if not marks:
        return None, "nothing to drop"
    out, removed = [], False
    for i, l in enumerate(lines):
        if i in marks:
            removed = True
            continue
        if not l.strip() and removed and out and not out[-1].strip():
            continue
        if l.strip():
            removed = False
        out.append(l)
    kinds = sorted(set(marks.values()))
    return Result(note.name, "footers", "+".join(kinds) if len(kinds) <= 3 else f"{len(kinds)} kinds",
                  "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{marks[i]}: {lines[i].strip()[:100]}" for i in sorted(marks)][:40]), None
