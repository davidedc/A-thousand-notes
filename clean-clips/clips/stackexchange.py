"""stackexchange: clips of a question on Stack Overflow or another Stack Exchange site (Super User, Server Fault,
Ask Ubuntu, Mathematics, MathOverflow…), whose source is the question's address. The question, the answers, the
comments and the tags stay; the page's buttons and menus go:

- the vote buttons and counts ("up vote 7 down vote accepted", "[up vote](…)", "[favorite](…) **4**", the
  score on a line of its own over a post, "12 +100", a comment's score "* 2");
- the post's buttons: "[share](…) | [improve this answer](…)", "cite", "follow", "flag", "Copy link CC BY-SA 4.0",
  "Share a link to this answer";
- the sort tabs ("[active](…) [oldest](…) [votes](…)", "order by votes"), "[Ask Question](…)", and the
  question's "Asked 2 years ago", "Active …", "Viewed 1,234 times";
- the site's menus over the question (communities, "Products", "Teams", sign-up buttons), when everything
  before the question's own heading is such short lines;
- the answer form and the lists at the end ("## Your Answer", "Sign up using Google", "Post as a guest",
  "Not the answer you're looking for? Browse other questions tagged …", "Linked", "Related", "Hot Network
  Questions", the Stack Exchange network's site list), when every line from there to the source is short.

Each post's signature (the "edited" link, "asked" or "answered" with the date, the user's picture, their name
and reputation, an editor's own card) becomes one line: "*answered by Jane Doe, 14 Feb 2013*". The user
pictures go with it. A date without a year ("Jun 3 at 9:15") takes the year of the note's created date.
Code, and notes listed in keep-as-is.txt, are left alone.
"""
import re

from .common import PICTURE, Result, picture_path, picture_size
from .furniture import keep_as_is

SITES = r"(?:[\w-]+\.)?(?:stackoverflow\.com|stackexchange\.com|superuser\.com|serverfault\.com|askubuntu\.com|mathoverflow\.net)"
QUESTION = re.compile(r"https?://" + SITES + r"/(?:questions|q)/\d+")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE = r"(?:%s) \d{1,2}(?:,? '?\d{2,4})?(?: at \d{1,2}:\d\d)?" % "|".join(MONTHS)
L = r"\[[^\]]*\]\([^)]*\)"                     # a link
SIG = re.compile(r"^(asked|answered)(?:\s+\[?(" + DATE + r")(?:\]\([^)]*\))?)?\s*$")
RELATIVE = r"(?:yesterday|today|\d+ (?:years?|months?|weeks?|days?|hours?|mins?|minutes?|secs?|seconds?) ago)"
DATE_LINE = re.compile(r"^(?:\[)?(" + DATE + "|" + RELATIVE + r")(?:\]\([^)]*\))?\s*$")
EDITED = re.compile(r"^(?:\[edited(?: " + DATE + r")?\]\([^)]*\)|edited (?:" + DATE + r"|\[" + DATE + r"\]\([^)]*\)))(?:\s*" + L + r")?\s*$")
USER = re.compile(r"^\[([^\]]+)\]\((?:https?://" + SITES + r")?/users/-?\d+[^)]*\)(.*)$")
REP = re.compile(r"^(?:[\w .'-]{1,40}\s+)?[\d.,]+k?(?:\s*(?:●\s*)?\d*\s*(?:gold|silver|bronze)\s+badges?)*\s*(?:●\s*\d+)*\s*$"
                 r"|^(?:[\w .'-]{1,40}\s+)?[\d.,]+k?\d*(?:\s*●\s*[\d.,]+)*\s*$|^\d*(?:\s*●?\s*\d*\s*(?:gold|silver|bronze) badges?)+\s*$")
WIKI = re.compile(r"^(?:community wiki|\[\d+ revs?(?:, \d+ users? \d+%)?\]\([^)]*\))\s*$")
SHARE_TOKEN = re.compile(r"❲(?:fb|tw|g\+?)❳|\[(?:share|link|cite|edit|follow|flag|improve this (?:answer|question)|close|delete|reopen)\]\([^)]*\)"
                         r"|\b(?:share|cite|edit|follow|flag|improve this (?:answer|question))\b|Copy link|\[?CC BY-SA \d\.\d\]?(?:\([^)]*\))?"
                         r"|Follow this (?:answer|question) to receive notifications|Share a link to this (?:answer|question)|[|]", re.I)
VOTE_WORD = re.compile(r"\[(?:up|down) ?vote\]\([^)]*\)|\b(?:up|down) ?vote\b|\[favorite\]\([^)]*\)|\baccepted\b|^favorite$", re.I)
VOTE_TOKEN = re.compile(VOTE_WORD.pattern + r"|\bfavorite\b|\*\*-?\d+\*\*|(?<!\S)[+-]?\d+(?!\S)", re.I)
WIDGETS = [re.compile(p) for p in (
    r"^-?\d+ \+\d+\s*$",
    r"^feedback\s*$",
    r"^\*?\[" + RELATIVE + r"\]\([^)]*lastactivity[^)]*\)\*?\s*$",
    r"^(?:\d+\. |\* )?\[[^\]]*\]\(https?://(?:careers\.stackoverflow\.com|stackoverflow\.com/jobs)[^)]*\)\s*$",
    r"^\*\*(?:" + RELATIVE + r"|[\d,.]+k? times)\*\*\s*$|^(?:viewed|active)\s*$",
    r"^\[active\]\([^)]*\)\s*\[oldest\]\([^)]*\)\s*\[votes\]\([^)]*\)\s*$|^(?:active\s*oldest\s*votes|order by votes)\s*$",
    r"^\[Ask Question\]\([^)]*\)\s*$",
    r"^Asked \d+ (?:years?|months?|days?|hours?)(?:, \d+ \w+)? ago\s*$",
    r"^(?:Active|Modified)\s+(?:\[[^\]]*\]\([^)]*\)|\d+ \w+(?:, \d+ \w+)? ago|today|yesterday)\s*$",
    r"^Viewed [\d,.]+k? times\s*$",
    r"^## Not the answer you're looking for\?\s*Browse other questions tagged .*$",
)]
TAIL_START = re.compile(r"^(?:#{1,6} (?:Your Answer|Linked|Related|\[?Hot Network Questions\]?(?:\([^)]*\))?|\[Stack Exchange Network\]\([^)]*\))"
                        r"|## Not the answer you're looking for|Thanks for contributing an answer to|The Overflow Blog|Featured on Meta"
                        r"|\[Question feed\]\([^)]*\)|# Subscribe to RSS)\s*", re.I)
NUMBER = re.compile(r"^[+-]?\d{1,5}\s*$")


def words(s):
    return len(re.sub(r"\]\([^)]*\)", "]", s).split())


def source(note):
    lines = [l.strip() for l in note.body.split("\n") if l.strip()]
    if lines and QUESTION.match(lines[-1]) and re.fullmatch(r"\S+", lines[-1]):
        return lines[-1]
    for l in lines[1:6]:
        m = re.match(r"^(?:\*\*|#{1,6} )\[[^\]]*\]\((\S+?)\)", l)
        if m and QUESTION.match(m.group(1)):
            return m.group(1)
    return None


def is_share(s):
    return bool(re.search(r"[A-Za-z]", s)) and bool(SHARE_TOKEN.search(s)) and not SHARE_TOKEN.sub("", s).strip(" ·")


def is_rep(s):
    return bool(REP.match(re.sub(r"\s*\[edited\]\([^)]*\)\s*$", "", s)))


def is_vote(s):
    return bool(VOTE_WORD.search(s)) and not VOTE_TOKEN.sub("", s).strip()


def is_widget(s):
    return is_share(s) or is_vote(s) or any(w.match(s) for w in WIDGETS)


def nice_date(d, year):
    m = re.match(r"(\w{3}) (\d{1,2})(?:,? '?(\d{2,4}))?", d)
    if not m:
        return d
    y = m.group(3)
    if y and len(y) == 2:
        y = "20" + y if int(y) < 70 else "19" + y
    return f"{int(m.group(2))} {m.group(1)} {y or year}" if (y or year) else f"{int(m.group(2))} {m.group(1)}"


def small_picture(rel, note):
    if not rel or not rel.startswith(f"assets/{note.name}/"):
        return False
    size = picture_size(rel)
    return bool(size) and max(size) <= 128


def plan(note):
    """(lines, set of line numbers to drop, {line number: new text}, notes, pictures dropped)."""
    lines = note.body.split("\n")
    m = re.search(r"created: (\d{4})-(\d\d)", note.footer)
    year = m.group(1) if m else None
    code, outside = False, []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if not code and i and not l.startswith(("    ", "\t")) and l.strip():
            outside.append(i)
    drop, new, notes_, pics = set(), {}, [], []
    src = source(note)
    last = max((i for i in outside if lines[i].strip() == src), default=None)
    pos = {i: k for k, i in enumerate(outside)}

    def nxt(i, step=1):
        k = pos[i] + step
        return outside[k] if 0 <= k < len(outside) else None

    # the site's menus over the question's own heading
    title = next((i for i in outside if re.match(r"^#{1,6} \[[^\]]*\]\((\S+?)\)", lines[i].strip())
                  and QUESTION.match(re.match(r"^#{1,6} \[[^\]]*\]\((\S+?)\)", lines[i].strip()).group(1))), None)
    if title is not None:
        head = [i for i in outside if i < title and not PICTURE.search(lines[i])]     # a picture there stays
        if head and all(words(lines[i]) <= 20 for i in head):
            drop.update(head)
    # signatures
    sigs = [i for i in outside if SIG.match(lines[i].strip())]
    for i in sigs:
        kind, date = SIG.match(lines[i].strip()).groups()
        block = [i]
        j = nxt(i)
        if not date and j is not None and DATE_LINE.match(lines[j].strip()):
            date = DATE_LINE.match(lines[j].strip()).group(1)
            block.append(j)
            j = nxt(j)
        who = None
        while j is not None and j != last:
            s = lines[j].strip()
            pm = PICTURE.fullmatch(s)
            if pm and small_picture(picture_path(pm.group(1)), note):
                pics.append(picture_path(pm.group(1)))
            elif USER.match(s) and (who is None):
                who = USER.match(s).group(1).strip()
                rest = USER.match(s).group(2).strip()
                if rest and not is_rep(rest) and not is_rep(rest.replace(who, "", 1).strip()):
                    break
            elif who is not None and (is_rep(s) or s == "♦"):
                pass
            elif EDITED.match(s) or WIKI.match(s):           # an editor's card after the author's
                pass
            elif DATE_LINE.match(s) and "/revisions" in s:      # the date of an "[edited]" link just above
                pass
            elif USER.match(s) and who is not None and block and EDITED.match(lines[block[-1]].strip()):
                pass
            else:
                break
            block.append(j)
            j = nxt(j)
        # going up: the "edited" link and the editor's card (picture, name, reputation) over the signature
        k, run, run_pics = nxt(i, -1), [], []
        while k is not None and k not in drop:
            t = lines[k].strip()
            pm = PICTURE.fullmatch(t)
            if EDITED.match(t) or WIKI.match(t) or t == "♦" or USER.match(t) or is_rep(t):
                run.append(k)
            elif pm and small_picture(picture_path(pm.group(1)), note):
                run.append(k)
                run_pics.append(picture_path(pm.group(1)))
            else:
                break
            k = nxt(k, -1)
        if any(EDITED.match(lines[r].strip()) or WIKI.match(lines[r].strip()) for r in run):
            block += run
            pics += run_pics
        drop.update(block)
        if date and re.fullmatch(RELATIVE, date):
            date = None                                   # "yesterday": as the page was saved, not when it was asked
        if not who and not date:                          # a bare "asked" over the question's statistics
            notes_.append(" / ".join(lines[b].strip()[:60] for b in sorted(block)) + " → ")
            continue
        line = f"*{kind}" + (f" by {who}" if who else "") + ((", " if who else " ") + nice_date(date, year) if date else "") + "*"
        new[i] = line
        drop.discard(i)
        notes_.append(" / ".join(lines[b].strip()[:60] for b in sorted(block)) + " → " + line)
    # buttons, counts and statistics
    for i in outside:
        s = lines[i].strip()
        if i in drop or i in new or i == last:
            continue
        if is_widget(s):
            drop.add(i)
    # a score on a line of its own, next to the buttons, a heading or a signature; a comment's score
    for i in outside:
        s = lines[i].strip()
        if i in drop or i in new or i == last or not (NUMBER.match(s) or re.fullmatch(r"\* \d{1,4}", s)):
            continue
        p, n = nxt(i, -1), nxt(i)
        prev = lines[p].strip() if p is not None else ""
        after = lines[n].strip() if n is not None else ""
        if s.startswith("* "):
            if after.startswith("* ") and re.search(r"–\s*\[", after):
                drop.add(i)
            continue
        if (p is None or p in drop or p in new or p == title or re.match(r"^#{1,6} (?:\d+ Answers?|\[)", prev)
                or SIG.match(prev) or is_widget(prev) or (n is not None and is_widget(after))):
            drop.add(i)
    # the answer form and the lists at the end
    end = last if last is not None else (outside[-1] + 1 if outside else 0)
    after_sig = max([i for i in new] + [0])
    for i in outside:
        if i <= after_sig or i >= end:
            continue
        if TAIL_START.match(lines[i].strip()):
            span = [k for k in outside if i <= k < end]
            if all(words(lines[k]) <= 30 for k in span):
                for k in span:
                    pm = PICTURE.fullmatch(lines[k].strip())
                    if pm and not small_picture(picture_path(pm.group(1)), note):
                        continue                              # a picture stays unless it is a small logo
                    if pm:
                        pics.append(picture_path(pm.group(1)))
                    drop.add(k)
            break
    for i in list(new):
        if i in drop:
            del new[i]
    return lines, drop, new, notes_, pics


def is_family(note):
    if note.name in keep_as_is() or not source(note):
        return False
    _, drop, new, _, _ = plan(note)
    return bool(drop or new)


def extract(note):
    lines, drop, new, notes_, pics = plan(note)
    if not drop and not new:
        return None, "nothing to change"
    out = []
    for k, l in enumerate(lines):
        if k in drop:
            continue
        if k in new:
            l = new[k]
        if not l.strip() and out and not out[-1].strip():
            if k - 1 in drop or (k + 1 < len(lines) and k + 1 in drop):
                continue
        out.append(l)
    body = "\n".join(out)
    gone = [lines[k].strip() for k in sorted(drop) if lines[k].strip() and not any(lines[k].strip() in n for n in notes_)]
    still = {picture_path(r) for r in PICTURE.findall(body)}
    dropped = sorted({p for p in pics if p not in still})
    n_sig = len(new)
    return Result(note.name, "stackexchange", f"{n_sig} signature{'s' if n_sig != 1 else ''}, {len(drop)} lines",
                  body + note.text[len(note.body):], dropped_pictures=dropped,
                  notes=notes_ + [g + " → " for g in gone][:80]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Stack Exchange buttons and signatures", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
