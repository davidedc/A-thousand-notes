"""emptylinks: links whose address is empty, "[words]()", or goes nowhere ("[words](#)", "javascript:…",
"about:blank", Safari's "applewebdata://…" for text copied from a page), left where a clipped page had a button
or a link the clipper could not keep. FSNotes shows them
as links that go nowhere. A link to a place on the page ("#section") is not one of them.

- A button ("Vote up", "Reply", "Show context", "❲-❳", "Copied!", "Next") goes, and so does its line when
  nothing but list marks or separators is left on it.
- A menu whose links were lost (four or more list items in a row, each an empty link of up to four words:
  "Shop", "Events", "Press") goes.
- In a clip, a link back to the clipped page itself with an empty "#" (round 24) is a slideshow's or a page's
  control: a line of nothing but such controls, its arrows and numbers ("<", ">", "1", "2"…) or its buttons (as
  above), goes. In a line with anything else on it they stay, as do other words.
- Any other words stay as plain text: "## [3. Write it down.]()" becomes "## 3. Write it down.". A "#word"
  the words start with is escaped ("\\#word"), so FSNotes doesn't take it for a tag.

An empty link written straight after a word or a bracket ("obj[key]()") is code, not a link. The note's
heading, code and quoted code are left alone, and so are notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

NOWHERE = r"\s*(?:#!?/?|javascript:(?:[^()\n]|\([^()\n]*\))*|about:blank|applewebdata://[^()\s]*)?\s*"
EMPTY = re.compile(r"(?<![!\w\])])\[((?:[^\[\]\\\n]|\\.|!?\[[^\[\]\n]*\]\([^)\s]*\))*)\]\(" + NOWHERE + r"\)")
BUTTON = re.compile(r"(?i)^(?:vote ?up|vote ?down|up ?vote|down ?vote|❲\s*[-–+]\s*❳|\[\s*[-–+]\s*\]|show context|context|"
                    r"parent|permalink|reply|replies|add comment|comment|comments|share|e-?mail|mail|print|tweet|save|"
                    r"report|hide|flag|edit|delete|embed|give award|copy|copied!?|show trimmed content|show (?:more|less)|"
                    r"more|less|expand|collapse|load more comments|continue this thread|next|prev|previous|"
                    r"\(\d+ child(?:ren)?\)|back|like|unlike|follow|unfollow|close|×|✕|↓|↑|rewind|play|pause|mute|unmute|"
                    r"full ?screen|add ?this|(?:e-?mail|share|print)\s*\(opens in new window\)|»|\+|[-](?:\s*\w+ it)?|"
                    r"load (?:more|all) comments?(?:\s*\(\d+ repl(?:y|ies)\))?|show bad comments \(\)|inshare|linkedin|"
                    r"disable mathjax|feedback|shop|filter|article navigation|click (?:here )?to (?:enlarge image|open overlay gallery)|"
                    r"write a review|search|explore|manage cookies.*|log ?in|login or register to comment|\^ flag|"
                    r"follow this story|get started|get your free account|❲?show bibtex❳?|journal info|download|)$")
LEFT_OVER = re.compile(r"^\s*(?:#{1,6}\s*|\d{1,3}[.)]\s*)?[\s*\-+•·|,;/]*$")
TO_PAGE = re.compile(r"(?<![!\w\])])\[((?:[^\[\]\\\n]|\\.)*)\]\(<?(https?://[^)\s>]+?#[!/]?)>?\)")
CONTROL = re.compile(r"^(?:\d{1,3}|[<>‹›«»←→◀▶◁▷⟨⟩|/\\·•○●-]+)$")


def page_key(url):
    u = re.sub(r"^https?://(?:www\.)?", "", url.split("#")[0].lower())
    return u.rstrip("/")


def fix_line(line, page=None):
    """(new line or None to drop it, [(label, 'gone' | 'kept')]); page: the clipped page's key, for its controls."""
    done = []

    def to_page(m):
        label = m.group(1).strip()
        if page_key(m.group(2)) == page and (CONTROL.match(label) or BUTTON.match(label)):
            done.append((label, "gone"))
            return ""
        return m.group(0)

    def sub(m):
        label = m.group(1)
        if BUTTON.match(label.strip()):
            done.append((label.strip(), "gone"))
            return ""
        done.append((label.strip(), "kept"))
        return label

    new = EMPTY.sub(sub, line)
    if page:                                         # a page's controls go only with their whole line
        before = len(done)
        trial = TO_PAGE.sub(to_page, new)
        if len(done) > before and LEFT_OVER.match(trial):
            new = trial
        else:
            del done[before:]
    if not done:
        return line, []
    if LEFT_OVER.match(new):
        return None, done
    new = re.sub(r"^(\s*(?:[*-] |\d+\. |#{1,6} )?)#(?=[^\W\d_])", r"\1\\#", new)   # not a tag
    if any(k == "gone" for _, k in done):
        indent = re.match(r"\s*", line).group(0)
        new = indent + re.sub(r"(?<=\S)  +(?=\S)", " ", new.strip())
        new = re.sub(r"\s*[,;|·]$", "", new)          # no separator left at the end where a button went
    return new, done


MENU_ITEM = re.compile(r"^\s*[*-] \[([^\[\]\n]{1,40})\]\(" + NOWHERE + r"\)\s*$")


def dead_menus(lines):
    """Line indexes of runs of four or more list items that are each an empty link of up to four words (blank
    lines between them allowed): a page's menu whose links the clipper lost."""
    out, cur = set(), []
    for i, l in enumerate(lines + [""]):
        if not l.strip() and i < len(lines):
            continue
        m = MENU_ITEM.match(l)
        if m and len(m.group(1).split()) <= 4:
            cur.append(i)
            continue
        if len(cur) >= 4:
            out |= set(cur)
        cur = []
    return out


def changes(note):
    lines = note.body.split("\n")
    src = sitemenus.source(note)
    page = page_key(src) if src else None
    out, marks, code = [], [], False
    menus = dead_menus(lines)
    for i, l in enumerate(lines):
        if i in menus:
            marks.append((l.strip(), None, [(MENU_ITEM.match(l).group(1), "gone")]))
            continue
        if l.lstrip().startswith("```"):
            code = not code
        if i == 0 or code or l.startswith(("    ", "\t")) or "](" not in l:
            out.append(l)
            continue
        spans = re.findall(r"`[^`\n]*`", l)
        work = re.sub(r"`[^`\n]*`", "\x00", l)
        new, done = fix_line(work, page)
        if not done:
            out.append(l)
            continue
        if new is not None:
            for s in spans:
                new = new.replace("\x00", s, 1)
        marks.append((l.strip(), None if new is None else new.strip(), done))
        if new is None:
            if out and not out[-1].strip() and i + 1 < len(lines) and not lines[i + 1].strip():
                continue
            continue
        out.append(new)
    return out, marks


def is_family(note):
    if note.name in keep_as_is() or not re.search(r"\]\((?:\s*\)|#!?/?\)|javascript:|about:blank|applewebdata:|<?https?://[^)\s>]+#[!/]?>?\))", note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    out, marks = changes(note)
    if not marks:
        return None, "nothing to change"
    gone = sum(1 for _, _, d in marks for _, k in d if k == "gone")
    kept = sum(1 for _, _, d in marks for _, k in d if k == "kept")
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text) if gone else text
    return Result(note.name, "emptylinks", f"{gone} buttons gone, {kept} links made text",
                  text + note.text[len(note.body):],
                  notes=[f"{b} → {a if a is not None else '(line gone)'}" for b, a, _ in marks]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: links that go nowhere", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"][:12]])
