"""Notes that are cards of the same tweet, merged into one.

A note is a card of a tweet when its first card (`**[title](url)**`) links the tweet: the notes made
by the twitter and notetweet families, and the link cards imported from Apple Notes. Notes that only
name a tweet as their source (a picture saved from it, with its own tags) are not merged.

The kept note is the one with a heading its owner wrote, else the one saved first. It gets the tags
of all of them, and, under its card, what only another note had: its own heading, text (a video
link), pictures that look different from the kept ones, or a look-alike whose file is much larger (a
screenshot whose pictures had loaded), copied into the kept note's folder. The other notes are then
set aside with their folders (moved out of the vault, not deleted).
"""
import os
import re
from collections import defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import quote

from PIL import Image

from .common import PICTURE, TAG_LINE, VAULT, WORK, Note, picture_path, picture_ref, sha1

CARD = re.compile(r"^\*\*\[.*?\]\((https?://[^)]+)\)\*\*", re.M)
TWEET = re.compile(r"^https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/\w+/status(?:es)?/(\d+)")
DATES = re.compile(r"^created: (\S+ \S+) modified: (\S+ \S+)$", re.M)
APPLE = re.compile(r"^Imported from Apple Notes on \S+ · created (\S+ \S+) · edited (\S+ \S+)", re.M)
AUTO_HEADING = re.compile(r"(?: on Twitter\b| / Twitter\b|^Twitter / |^Tweet from @|^Untitled$|^Shared content$|^Tweet$)")


def tweet_of(note):
    m = CARD.search(note.text)
    t = m and TWEET.match(m.group(1))
    return t.group(1) if t else None


def origin(note):
    if note.name.startswith("note-tweet-"):
        return "note-tweet"
    tags = note.text.rstrip().rsplit("\n", 1)[-1]
    return "Evernote" if "#fromEvernote" in tags else "Apple Notes" if "#fromAppleNotes" in tags else "vault"


def dates(note):
    m = DATES.search(note.text) or APPLE.search(note.text)
    if not m:
        return None, None
    return m.group(1)[:16], m.group(2)[:16]


def own_heading(note):
    return note.heading and not AUTO_HEADING.search(note.heading)


def pictures(text):
    return [r for r in (picture_path(x) for x in PICTURE.findall(text)) if r]


def look(rel):
    """(a small grey thumbnail of the picture's first frame, whether it moves): to tell the same image at
    another size."""
    try:
        with Image.open(VAULT / rel) as im:
            moves = getattr(im, "n_frames", 1) > 1
            im.seek(0)
            return list(im.convert("L").resize((16, 16)).getdata()), moves
    except Exception:
        return None


def same_look(new, kept):
    """The same image, unless the new one is an animation of what is kept as a still."""
    return (new and kept and sum(abs(x - y) for x, y in zip(new[0], kept[0])) / 256 < 10
            and not (new[1] and not kept[1]))


def split_tags(text):
    """(text without its tag line, [tags])."""
    body, _, last = text.rstrip("\n").rpartition("\n")
    if TAG_LINE.match(last):
        return body.rstrip("\n"), last.split()
    return text.rstrip("\n"), []


def card_lines(note):
    """The lines of a card note that are its card: heading, card picture and title, quote, dead-link line."""
    out = set()
    for l in note.body.split("\n"):
        s = l.strip()
        if (s.startswith(("# ", "**[", "[![", "> ", "*This link no longer works")) or s == ">"
                or PICTURE.fullmatch(s or "x")):
            out.add(s)
    return out


def groups(notes):
    by = defaultdict(list)
    for name, note in notes.items():
        tid = tweet_of(note)
        if tid:
            by[tid].append(name)
    return {t: sorted(v) for t, v in by.items() if len(v) > 1}


def card_groups(notes):
    """Notes that are a single card of the same page (not a tweet): the same link saved twice."""
    by = defaultdict(list)
    for name, note in notes.items():
        cards = CARD.findall(note.text)
        if len(cards) == 1 and not tweet_of(note):
            by[re.sub(r"^https?://(www\.|m\.)?", "", cards[0]).rstrip("/").lower()].append(name)
    return {u: sorted(v) for u, v in by.items() if len(v) > 1}


def bookmark_groups(notes):
    """Short notes that are the same page bookmarked more than once: at most three lines under the heading, and
    one address among them (a card's, or the source line's), the same in each. A site's front page or a
    dashboard is not one page, and notes holding different pictures (not the same picture at another size)
    are pictures saved one by one, not bookmarks: neither is merged. Lines one note has and another lacks are carried into the note kept. A note
    merged away that other notes link (an Apple Notes folder's index) has those links pointed at the note kept."""
    by = defaultdict(list)
    for name, note in notes.items():
        body = [l.strip() for l in note.body.split("\n")[1:] if l.strip()]
        links = set(re.findall(r"https?://[^\s)\]>]+", "\n".join(body)))
        if body and len(body) <= 3 and len(links) == 1 and not tweet_of(note):
            u = re.sub(r"^https?://(?:www\.|m\.)?", "", next(iter(links))).rstrip("/").lower()
            by[u].append(name)
    out = {}
    for u, names in by.items():
        path = re.sub(r"^[^/]+", "", u).strip("/")
        if len(names) < 2 or not path or re.fullmatch(r"(?:dashboard|home|index\.\w+|blog|news)", path):
            continue
        sets = []
        for n in names:
            note = notes[n]
            card_pic = re.search(r"^\[!\[[^\]]*\]\(([^)\s]+)\)\]\(", note.text, re.M)
            pics = [look(r) for r in pictures(note.text)
                    if (VAULT / r).is_file() and not (card_pic and picture_path(card_pic.group(1)) == r)]
            if pics:
                sets.append(pics)
        alike = all(len(a) == len(sets[0]) and all(any(same_look(x, y) for y in sets[0]) for x in a) for a in sets[1:])
        if alike and not different_notes([notes[n] for n in names], u):
            out[u] = sorted(names)
    return out


TASK = re.compile(r"(?i)^(?:done|todo|to do|check|send|add|download|read|look|watch|try|buy|get|make|ask|email|write|"
                  r"fix|remember|post|share|print|install|order|call|extract|convert|save|find|study|review|follow|"
                  r"consider|investigate|use|implement|port|translate|compare|contact|reply|answer|learn|test)\b")


def copy_groups(notes):
    """A short note whose page another note holds in full: the same address (a page, not a site's front page nor a
    Google search), every word of the short one in the full one (three at most aside), no picture in the short
    one, and the full one more than twice as long. The full note is kept (it comes first). A short note headed as
    a task of yours ("DONE add …", "check this out …", "send …") is not one: it says what to do with the page."""
    from urllib.parse import urlsplit
    from . import sitemenus

    def words(n):
        t = re.sub(r"!\[[^\]]*\]\([^)]*\)|\]\([^)]*\)|https?://\S+", " ", "\n".join(n.body.split("\n")[1:]))
        return set(re.findall(r"[a-zA-Z]{3,}", t.lower()))
    by = defaultdict(list)
    for name, note in notes.items():
        src = sitemenus.source(note)
        if not src:
            continue
        u = urlsplit(src)
        host = (u.hostname or "").lower()
        if not (u.path.strip("/") or u.query) or re.match(r"^(?:www\.)?google\.", host):
            continue
        by[(host.removeprefix("www.") + u.path.rstrip("/") + ("?" + u.query if u.query else "")).lower()].append(name)
    out = {}
    for key, names in by.items():
        if len(names) < 2:
            continue
        ws = {n: words(notes[n]) for n in names}
        full = max(sorted(names), key=lambda n: len(ws[n]))
        short = [n for n in sorted(names) if n != full and len(ws[n] - ws[full]) <= 3 and not PICTURE.search(notes[n].body)
                 and len(ws[full]) > 2 * max(1, len(ws[n])) and not TASK.match(notes[n].heading.strip())]
        if short:
            out[key] = [full] + short
    return out


def different_notes(ns, address):
    """Whether notes citing the same page are different notes: two headings written by hand that say different
    things (two ideas from one article, a task about the page beside a clip of it), not the page's title twice
    with a word changed, nor its address."""
    squash = lambda h: re.sub(r"[\W_]+", "", h).lower()
    where = squash(address)
    hands = [squash(n.heading) for n in ns if own_heading(n)]
    hands = [h for h in hands if h and not (where[:40] in h or h in where)]
    for i, a in enumerate(hands):
        for b in hands[i + 1:]:
            if a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.8:
                continue
            return True
    return False


def exact_groups(notes):
    """Notes with the same heading and the same text (blank lines aside, and each note's own picture folder in
    its pictures' addresses), whose pictures have the same bytes: the same note saved twice. A note
    merged away that other notes link (an Apple Notes folder's index lists its notes) has those links
    pointed at the note kept."""
    by = defaultdict(list)
    for name, note in notes.items():
        own = f"assets/{quote(name)}/"
        lines = [l.strip().replace(own, "assets/…/").replace(f"assets/{name}/", "assets/…/")
                 for l in note.body.split("\n")[1:] if l.strip()]
        if note.heading and lines:
            pics = tuple(sha1(VAULT / rel) if (VAULT / rel).is_file() else rel for rel in pictures(note.text)) \
                if "assets/…/" in "\n".join(lines) else ()
            by[(note.heading, "\n".join(lines), pics)].append(name)
    return {k[0] + " / " + str(i): sorted(v) for i, (k, v) in enumerate(sorted(by.items())) if len(v) > 1}


SOURCE_LINE = re.compile(r"^<?(https?://\S+?)>?$")


def page_source(note):
    """The address an Evernote clip was made from (its last line), without scheme, www. and trailing /."""
    if "#fromEvernote" not in split_tags(note.text)[1]:
        return None
    lines = [l.strip() for l in note.body.split("\n") if l.strip()]
    m = lines and SOURCE_LINE.match(lines[-1])
    return m and re.sub(r"^https?://(www\.)?", "", m.group(1)).rstrip("/").lower()


def page_core(note):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)|\s+", " ", note.body.split("\n", 1)[-1]).strip()
    pics = set()
    for rel in pictures(note.text):
        if (VAULT / rel).is_file():
            pics.add(sha1(VAULT / rel))
    return t, pics


def page_groups(notes):
    """Clips of the same page with the same text and pictures: the same page clipped twice."""
    from difflib import SequenceMatcher
    by = defaultdict(list)
    for name, note in notes.items():
        src = page_source(note)
        if src and not tweet_of(note):
            by[src].append(name)
    out = {}
    for src, names in by.items():
        if len(names) < 2:
            continue
        cores = {n: page_core(notes[n]) for n in names}
        first = cores[names[0]]
        if len(first[0]) <= 60:
            continue
        if all(SequenceMatcher(None, first[0][:3000], cores[n][0][:3000]).quick_ratio() > 0.95
               and (first[1] == cores[n][1] or (first[1] and len(first[1] & cores[n][1]) / len(first[1] | cores[n][1]) > 0.8))
               for n in names[1:]):
            out[src] = sorted(names)
    return out


def merge(names, notes, linked, pages=False, cards=False, relink=False, keep_first=False):
    """(base name, new text, added [(src, rel)], removed names, flags) for one group, or (None, reason).
    With relink, a note other notes link may be merged away: build points their links at the kept note."""
    for n in names:
        if linked.get(n) and not (relink and not (linked[n] & set(names))):
            return None, f"{n} is linked from {sorted(linked[n])[0]}"
    ns = [notes[n] for n in names]
    done = re.compile(r"^(?:DONE|done|Done)\b")
    ranked = sorted(ns, key=lambda n: (cards and not done.match(n.heading), not own_heading(n), dates(n)[0] or "9999", n.name))
    if keep_first:                                       # the grouping chose the note to keep
        ranked = [notes[names[0]]] + [n for n in ranked if n.name != names[0]]
    base, others = ranked[0], ranked[1:]
    flags = []
    if not pages and not cards and not keep_first and sum(1 for n in ns if own_heading(n)) > 1:
        flags.append("more than one heading written by hand: the others are kept as lines under the card")
    text, tags = split_tags(base.text)
    for n in others:
        for t in split_tags(n.text)[1]:
            if t not in tags:
                tags.append(t)
    have = [(look(r), VAULT / r) for r in pictures(base.text) if (VAULT / r).is_file()]
    base_lines = {l.strip() for l in base.text.split("\n")}
    added, extra = [], []
    for n in others:
        squash = lambda h: re.sub(r"[\W_]+", "", re.sub(r"\s+-\s+IMDb$|^(?:DONE|done|Done)\b:?", "", h)).lower()
        card_title = re.search(r"^\*\*\[(.*?)\]\(", base.text, re.M)
        if (own_heading(n) and n.heading != base.heading and not pages
                and not (keep_first and (squash(n.heading) in squash(base.heading) or squash(base.heading) in squash(n.heading)))
                and not (cards and (squash(n.heading) in squash(base.heading)
                                    or (card_title and squash(n.heading) == squash(card_title.group(1)))))):
            extra.append(n.heading)
        mine = card_lines(n)
        body = n.body.split("\n")[1:]
        own_text = [l for l in body if l.strip() and l.strip() not in mine and l.strip() not in base_lines
                    and not PICTURE.search(l)]
        if own_text and keep_first:                       # the full copy has its words: only new links are carried
            linking = [l for l in own_text if any(u not in base.text for u in re.findall(r"https?://[^\s)\]>]+", l))]
            if linking:
                base_lines.update(l.strip() for l in linking)
                extra.append("\n".join(linking))
                flags.append(f"link carried from {n.name}: {linking[0].strip()[:80]}")
            own_text = [l for l in own_text if l not in linking]
        if own_text and (pages or keep_first):           # the page as it was that day: listed, not carried
            for l in own_text[:5]:
                flags.append(f"only in {n.name} (set aside, not carried): {l.strip()[:90]}")
        elif own_text:
            base_lines.update(l.strip() for l in own_text)       # carried once, even if two notes have it
            extra.append("\n".join(own_text))
            flags.append(f"text carried from {n.name}: {own_text[0].strip()[:80]}")
        card_pic = re.search(r"^\[!\[[^\]]*\]\(([^)\s]+)\)\]\(", n.text, re.M)
        for rel in pictures(n.text):
            if not (VAULT / rel).is_file():
                continue
            if cards and card_pic and picture_path(card_pic.group(1)) == rel:
                continue                                  # the other copy's card picture
            lk = look(rel)
            match = next((path for h, path in have if same_look(lk, h)), None)
            fuller = match and os.path.getsize(VAULT / rel) > 1.25 * os.path.getsize(match)
            if match and not fuller:
                continue                                  # the same picture, or the same screenshot taken again
            have.append((lk, VAULT / rel))
            if fuller:
                flags.append(f"a fuller copy of a kept picture (a screenshot whose pictures had loaded): {os.path.basename(rel)}")
            dst = f"assets/{base.name}/{os.path.basename(rel)}"
            k = 2
            while (VAULT / dst).exists() or dst in [d for _, d in added]:
                stem, ext = os.path.splitext(os.path.basename(rel))
                dst, k = f"assets/{base.name}/{stem}-{k}{ext}", k + 1
            added.append((str(VAULT / rel), dst))
            extra.append(f"![]({picture_ref(dst)})")
            flags.append(f"picture carried from {n.name}: {os.path.basename(rel)}")
    body, footer = text.rsplit("\n___\n", 1)                 # the card, and the dates
    new = (body.rstrip("\n") + "".join(f"\n\n{x}" for x in extra) + "\n\n___\n" + footer.strip("\n")
           + "\n\n" + " ".join(tags) + "\n")
    if not base.text.endswith("\n"):
        new = new.rstrip("\n")
    return (base.name, new, added, [n.name for n in others], flags), None


def check(notes, base, new, added, group):
    """What must hold for a merged note."""
    problems = []
    old_body, old_dates = split_tags(notes[base].text)[0].rsplit("\n___\n", 1)
    new_body, new_dates = split_tags(new)[0].rsplit("\n___\n", 1)
    if not new_body.startswith(old_body.rstrip("\n")) or new_dates.strip() != old_dates.strip():
        problems.append("the kept note's text or dates changed")
    new_tags = set(split_tags(new)[1])
    for n in group:
        if not set(split_tags(notes[n].text)[1]) <= new_tags:
            problems.append(f"a tag of {n} was lost")
    dsts = {d for _, d in added}
    for src, dst in added:
        if (VAULT / dst).exists() or not os.path.isfile(src):
            problems.append(f"cannot copy {src} to {dst}")
    for rel in pictures(new):
        if not (VAULT / rel).is_file() and rel not in dsts:
            problems.append(f"links a missing file: {rel}")
    return problems


def build_plan(notes, log=print, grouping=groups):
    """[(base, new text, added, removed, flags, group)] for every group of notes that can be merged."""
    linked = defaultdict(set)                       # note name -> notes that link it by file name
    names = set(notes)
    for name, note in notes.items():
        for target in re.findall(r"\]\(([^)\s]+?)\.(?:md|markdown)\)", note.text):
            t = os.path.basename(target)
            if t in names and t != name:
                linked[t].add(name)
    out, skipped = [], []
    for tid, g in sorted(grouping(notes).items()):
        r, why = merge(g, notes, linked, pages=grouping in (page_groups, exact_groups), cards=grouping is card_groups,
                       relink=grouping in (exact_groups, bookmark_groups, copy_groups), keep_first=grouping is copy_groups)
        if r is None:
            skipped.append((g, why))
            continue
        problems = check(notes, r[0], r[1], r[2], g)
        if problems:
            skipped.append((g, "; ".join(problems[:2])))
            continue
        out.append(r + (g,))
    for g, why in skipped:
        log(f"  left as they are: {', '.join(g)}: {why}")
    return out
