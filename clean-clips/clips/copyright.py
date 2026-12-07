"""copyright: a site's copyright line at the foot of a clipped page: "© 2015 Example Media, Inc.", "Copyright
2009-2014 example.com. All rights reserved.", or "All rights reserved." on its own. It goes when:

- it is a whole line of under 20 words, outside code and quotes, its links (if any) only to the site's legal
  pages ("Terms", "Privacy");
- it is near the end: under 60 words of the note's own text (outside links) follow it;
- what it names is a company by its legal form ("Inc.", "LLC", "Ltd", "GmbH"…), a web address, nothing ("© 2015",
  "All rights reserved."), or else the site itself (a word of the note's source address, "© Example") or a
  body ("Media", "Group", "Journal", "Games"…) that is not a person.

A person's own notice stays ("© 2014 Jane Doe"), even on their own site: an author's or an artist's notice says
whose the work is. So does a picture's credit: a line under a picture, or one that says "photo", "image",
"courtesy", "via", or names a rights agency ("DACS", "ARS", "ADAGP"); and a line under a "License" heading,
which says who holds a project's licence. Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import Result, domain
from .footers import FOOTER_WORD, LEGAL, LINKED
from .furniture import keep_as_is
from .licences import HEAD as LICENCE_HEAD
from .sitemenus import source

MARK = re.compile(r"(?i)^(?:copyright\b\s*(?:©|\(c\))?|©|\(c\))")
RESERVED = re.compile(r"(?i)\ball rights reserved\b\.?")
LEGAL_FORM = re.compile(r"(?i)\b(?:inc|llc|llp|l\.l\.c|ltd|limited|gmbh|ag|plc|corp|corporation|co|s\.a|pty|b\.v|oy|ab"
                        r"|s\.r\.l)\b\.?")
ORG = re.compile(r"(?i)\b(?:media|group|press|publishing|publications|networks?|studios?|entertainment|holdings|enterprises"
                 r"|magazine|news|journal|review|times|reporter|digital|labs?|software|games|productions|partners"
                 r"|international|community|team|forum|project|club|company|records|books|radio|tv|the)\b")
NOT_PERSON = re.compile(ORG.pattern[:-3] + r"|foundation|trust|association|society|institute|university|museum|gallery"
                        r"|archive|library|school|college|contributors|authors|and)\b", re.I)
CREDIT = re.compile(r"(?i)\b(?:photo|photos|photograph|image|images|picture|pictures|courtesy|via|illustration|artwork"
                    r"|credit|still|stills|poster|estate|dacs|ars|adagp|vg bild-kunst|siae|vegap|prolitteris|bildupphovsrätt)\b")
WEB = re.compile(r"(?i)\b[\w-]+\.(?:com|org|net|io|co|uk|de|it|fr|info|me|tv|edu|gov)\b")
PIC_LINE = re.compile(r"^\s*(?:\[!\[|!\[)")
YEARS = re.compile(r"\b(?:19|20)\d\d\b(?:\s*[-–—/]\s*(?:(?:19|20)\d\d|present|now)\b)?", re.I)


def words_outside_links(line):
    return len(re.sub(r"[#*_>|•·\-]+", " ", LINKED.sub(" ", line)).split())


def named(line):
    """What a copyright line names, with the mark, the years, "All rights reserved" and the legal links taken out."""
    t = LINKED.sub(lambda m: "" if LEGAL.match(m.group(1).strip()) or FOOTER_WORD.match(m.group(1).strip()) else m.group(1),
                   line)
    t = re.sub(r"[*_]", "", t).strip()
    t = MARK.sub("", t)
    t = RESERVED.sub("", YEARS.sub("", t))
    t = re.sub(r"\S+@\S+|\(\s*\)", " ", t)                 # e-mail addresses ("jane@example.com")
    return re.sub(r"\s+", " ", t).strip(" ,;:.-–—|")


def short_name(name):
    """The name alone, up to its first sentence or aside: "Jane Doe" of "Jane Doe. Do not repost."."""
    name = re.sub(r"(?i)^\s*(?:by|of)\b", "", name).strip(" ,;:.-–—|")
    return re.split(r"\.\s|,|\s[|–—(-]\s?|\s\(", name + " ")[0].strip(" .")


def site_words(note):
    src = source(note) or ""
    host = domain(src)
    return {w for w in re.split(r"[.\-]", host) if len(w) >= 3} - {"com", "org", "net", "www", "blog", "blogspot"}


def person_like(name):
    """A name of two to four words, none of them a company's or a body's ("Jane Doe", "jane q doe")."""
    words = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", name)
    return 2 <= len(words) <= 4 and not NOT_PERSON.search(name) and not LEGAL_FORM.search(name) and not WEB.search(name)


def says_site(name, note):
    squashed = re.sub(r"[^a-z0-9]", "", name.lower())
    host = re.sub(r"[^a-z0-9]", "", domain(source(note) or ""))
    return bool(squashed and host and (squashed in host or any(w in squashed for w in site_words(note))))


def is_notice(line):
    s = line.strip()
    t = re.sub(r"[*_]", "", s).strip()
    if not (MARK.match(t) or RESERVED.fullmatch(t) or re.fullmatch(r"(?i)©?\s*all rights reserved\.?", t)):
        return False
    if len(LINKED.sub(lambda m: m.group(1), s).split()) >= 20:
        return False
    for label, _ in re.findall(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]*)\)", s):
        if not (LEGAL.match(label.strip()) or FOOTER_WORD.match(label.strip()) or WEB.search(label)):
            return False                                # a link to something else: not a footer line
    return True


def changes(note):
    lines = note.body.split("\n")
    code, going = False, []
    total_after = [0] * (len(lines) + 1)
    for k in range(len(lines) - 1, -1, -1):
        s = lines[k].strip()
        bare = bool(re.fullmatch(r"https?://\S+", s))
        total_after[k] = total_after[k + 1] + (0 if bare else words_outside_links(lines[k]))
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        s = l.strip()
        if code or i == 0 or not s or s.startswith(">") or not is_notice(s):
            continue
        if total_after[i + 1] >= 60 or CREDIT.search(s):
            continue
        prev = next((lines[k] for k in range(i - 1, 0, -1) if lines[k].strip()), "")
        if PIC_LINE.match(prev):
            continue
        heading = next((lines[k].strip() for k in range(i - 1, 0, -1) if lines[k].startswith("#")), "")
        if LICENCE_HEAD.match(heading):
            continue                                    # who holds a project's licence, not the site's footer
        name = named(s)
        short = short_name(name)
        if short and not (LEGAL_FORM.search(name) or WEB.search(name)):
            if person_like(short) or not (ORG.search(short) or says_site(short, note)):
                continue                                # a person's own notice, or someone else's work
        going.append(i)
    return lines, going


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = note.body.lower()
    return ("©" in b or "copyright" in b or "(c)" in b or "rights reserved" in b) and bool(changes(note)[1])


def extract(note):
    lines, going = changes(note)
    if not going:
        return None, "nothing to drop"
    out = []
    for k, l in enumerate(lines):
        if k in going:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in going:
            continue
        out.append(l)
    return Result(note.name, "copyright", f"{len(going)} line{'s' if len(going) > 1 else ''}",
                  "\n".join(out) + note.text[len(note.body):], notes=[lines[k].strip()[:100] for k in going]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a site's copyright line at the foot of a page", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
