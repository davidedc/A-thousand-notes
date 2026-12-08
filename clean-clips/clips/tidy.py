"""tidy: leftovers of web pages in any note.

* Spacer pixels: pictures 1–3 px wide or tall (Evernote kept them as image_1.gif…).
* Site pictures: a small picture (at most 64×64) whose exact bytes are in 3 or more notes: logos,
  share and follow buttons, smileys, an author's avatar; and share icons named after a site
  (tumblr.png…). Only a picture alone on its line (or alone inside a link) is dropped.
* Redirect links: Google's /url?q= and /imgres?imgrefurl=, YouTube's /redirect?q=, Facebook's
  l.php?u=, Tumblr's t.umblr.com/redirect?z= links become the address they lead to (it is in the link
  itself: nothing is fetched).
* A browser's highlight of a quote (round 26): "#:~:text=…" at the end of an address goes ("page#:~:text=some%20words"
  becomes "page"; "page#part:~:text=…" becomes "page#part").
* Tracking parameters: utm_…, fbclid, gclid, igshid, Mailchimp's and others are dropped from links;
  si and feature only from YouTube and Spotify links. A feed's tracking left as text right after a link
  (":+somefeed+(Some+Feed)&utm_content=…", where the link was cut at its "?") goes too.
* "Google Image Result for <picture address>" headings name the page the picture came from, and the
  picture links to the full-size original.
* Website icons: a picture at most 32 px that is a site's icon (named favicon…, or an .ico file
  saved under another name), alone on its line; and the picture of a link card when it is at most
  32 px (the site's icon, not a picture of the page). Other small pictures stay: in manuals and
  maths pages they are the icons or formulas the text talks about.
* Google search links keep only the search (q, and tbm, tbs, start, imgrc when there), without the
  browser's parameters (client=safari, rls, ie, oe, source, ved, biw, bih, sa, ei…).
* A Tumblr dashboard link that wraps a post (/dashboard/iframe?src=…) becomes the post's address.
* A wiki's link to a page that was never written (a "red link": "…?title=Some_page&action=edit&redlink=1", which
  opens the form to write it) becomes its words (round 27).
* Runs of three or more blank lines become one.

The rest of the note is left as it is; a line emptied by a dropped picture goes, with the blank line
that would double up.
"""
import html
import os
import re
from collections import defaultdict
from urllib.parse import parse_qsl, unquote, urlsplit

from .common import ADDRESS, FOOTER_SEP, PICTURE, VAULT, Result, domain, md_url, picture_path, picture_ref, picture_size, sha1

SPACER = 3            # px: a picture this thin is a spacer
SMALL = 64            # px: a site picture is at most this big
SHARED = 3            # notes: a site picture is in at least this many
ICON_NAME = re.compile(r"(facebook|twitter|linkedin|pinterest|reddit|whatsapp|e-?mail|share|print|rss|feed|google-?plus|"
                       r"gplus|tumblr|instagram|stumbleupon|digg|delicious|addthis|sharethis)", re.I)
ALONE = re.compile(r"^\s*(?:\[\s*)?!\[[^\]]*\]\(" + ADDRESS + r"\)(?:\s*\]\([^)\s]+\))?\s*$")
URL = re.compile(r"https?://[^\s<>\"'\])]+")
TRAIL = ".,;:!?"
TRACKING = {"fbclid", "gclid", "dclid", "msclkid", "igshid", "mc_cid", "mc_eid", "_hsenc", "_hsmi", "mkt_tok", "yclid",
            "ref_src", "ref_url", "smid", "CMP", "cmpid", "ncid"}
VIDEO_TRACKING = {"si", "feature"}
VIDEO_HOSTS = re.compile(r"(^|\.)(youtube\.com|youtu\.be|spotify\.com)$")
GOOGLE = re.compile(r"^(www\.)?google\.[a-z.]+$")
IMG_RESULT = "Google Image Result for "

_shared = None


def shared_pictures():
    """sha1 -> number of notes, for small pictures whose bytes are in SHARED or more notes."""
    global _shared
    if _shared is None:
        by = defaultdict(set)
        for f in os.listdir(VAULT):
            if not f.endswith(".md"):
                continue
            for ref in PICTURE.findall((VAULT / f).read_text(encoding="utf-8", errors="replace")):
                rel = picture_path(ref)
                size = rel and picture_size(rel)
                if size and min(size) > SPACER and max(size) <= SMALL:
                    by[sha1(VAULT / rel)].add(f)
        _shared = {k: len(v) for k, v in by.items() if len(v) >= SHARED}
    return _shared


def is_family(note):
    return True


SEARCH_KEEP = {"q", "tbm", "tbs", "start", "imgrc"}
ICON = 32             # px: a site's icon is at most this big
CARD_PICTURE = re.compile(r"^\s*\[\s*!\[[^\]]*\]\(" + ADDRESS + r"\)\s*\]\([^)\s]+\)\s*$")


def tracking(key, host, path=""):
    return (key.startswith("utm_") or key in TRACKING or (key in VIDEO_TRACKING and bool(VIDEO_HOSTS.search(host)))
            or (bool(GOOGLE.match(host)) and path == "/search" and key not in SEARCH_KEEP))


def site_icon(rel):
    """A site's icon: named favicon…, or an .ico file under another name."""
    if "favicon" in os.path.basename(rel).lower():
        return True
    with open(VAULT / rel, "rb") as fh:
        return fh.read(4) == b"\x00\x00\x01\x00"


def blank_runs(lines, changes):
    """Runs of three or more blank lines (outside code blocks) made one."""
    out, in_code, run = [], False, []
    for line in lines + [None]:
        if line is not None and line.lstrip().startswith("```"):
            in_code = not in_code
        if line is not None and not line.strip() and not in_code:
            run.append(line)
            continue
        if len(run) >= 3:
            out.append("")
            if "blank lines: a run of three or more made one" not in changes:
                changes.append("blank lines: a run of three or more made one")
        else:
            out += run
        run = []
        if line is not None:
            out.append(line)
    return out


def target_of(url):
    """Where a redirect link leads, or None."""
    try:
        p = urlsplit(url.replace("&amp;", "&"))
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    q = dict(parse_qsl(p.query, keep_blank_values=True))
    t = None
    if GOOGLE.match(host) and p.path == "/imgres":
        t = q.get("imgrefurl") or q.get("imgurl")
    elif GOOGLE.match(host) and p.path == "/url":
        t = q.get("q") or q.get("url")
    elif re.match(r"^(www\.|m\.)?youtube\.com$", host) and p.path == "/redirect":
        t = q.get("q")
    elif host in ("l.facebook.com", "lm.facebook.com") and p.path == "/l.php":
        t = q.get("u")
    elif re.match(r"^(www\.)?tumblr\.com$", host) and p.path == "/dashboard/iframe":
        t = q.get("src")
    elif host == "t.umblr.com" and p.path == "/redirect":
        t = q.get("z")
    return t if t and re.match(r"https?://", t) else None


def no_highlight(url):
    """The address without a browser's highlight of a quote (Chrome's "#:~:text=…")."""
    i = url.find(":~:")
    if i < 0 or "#" not in url[:i + 1]:
        return url
    return url[:i].rstrip("#")


def fix_url(url):
    url = no_highlight(url)
    t = target_of(url)
    if t:
        return fix_url(md_url(t).replace("<", "%3C").replace(">", "%3E"))
    if "?" not in url:
        return url
    base, _, rest = url.partition("?")
    query, hashmark, frag = rest.partition("#")
    try:
        sp = urlsplit(url)
        host, path = (sp.hostname or "").lower(), sp.path
    except ValueError:
        return url
    sep = "&amp;" if "&amp;" in query else "&"
    parts = query.split(sep)
    keep = [p for p in parts if not tracking(p.split("=", 1)[0], host, path)]
    if len(keep) == len(parts):
        return url
    return base + ("?" + sep.join(keep) if keep else "") + (hashmark + frag)


RED_LINK = re.compile(r"(?<!!)\[((?:[^\[\]\\]|\\.)+)\]\((https?://[^)\s]*\?(?=[^)\s]*\baction=edit\b)(?=[^)\s]*\bredlink=1\b)[^)\s]*)"
                      r"(?:\s+\"[^\"]*\")?\)")


FEED_TAIL = re.compile(r"(?<=\))(?::\+[^\s\[\]]*?)?&utm_[a-z]+=[^\s\[\]]*")   # a feed's tracking cut off its link


def fix_urls(line):
    line = FEED_TAIL.sub("", line)

    def one(m):
        u = no_highlight(m.group(0))                 # first: a highlighted quote may end in "." or ","
        tail = ""
        while u and u[-1] in TRAIL:
            u, tail = u[:-1], u[-1] + tail
        return fix_url(u) + tail
    return URL.sub(one, line)


def words(url):
    """Readable words from the last part of a URL's path, or ''."""
    try:
        last = unquote(urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1])
    except ValueError:
        return ""
    last = re.sub(r"\.(html?|php|aspx?|jpe?g|png|gif|webp|pdf|txt|zip|mov|mp4|swf)$", "", last, flags=re.I)
    toks = [t for t in re.split(r"[-_+.\s]+", last) if t and not re.fullmatch(r"[0-9a-f]{8,}|[a-z]{0,3}\d{5,}", t, re.I)]
    if sum(1 for t in toks if re.search(r"[A-Za-z]{2}", t)) < 2:
        return ""
    s = " ".join(toks)
    return s[0].upper() + s[1:]


def image_result(heading, body_lines):
    """(new heading, picture address) for a Google Image Result note, or (None, None)."""
    img = heading[len(IMG_RESULT):].strip()
    page = None
    for l in body_lines:
        for u in URL.findall(l):
            try:
                p = urlsplit(u.replace("&amp;", "&"))
            except ValueError:
                continue
            if GOOGLE.match((p.hostname or "").lower()) and p.path == "/imgres":
                q = dict(parse_qsl(p.query))
                page = q.get("imgrefurl") or page
                img = q.get("imgurl") or img
    where = domain(page or img)
    if not where:
        return None, None
    w = (page and words(page)) or words(img)
    return (f"{w} · {where}" if w else f"Picture from {where}"), img


def extract(note):
    lines = note.body.split("\n")
    shared = shared_pictures()
    out, dropped, changes, removed_since_text = [], [], [], False
    in_code = False
    heading_note = None
    picture_link = None
    if note.heading.startswith(IMG_RESULT):
        new_heading, picture_link = image_result(note.heading, lines[1:])
        if new_heading:
            heading_note = f"heading: {note.heading[:90]} → {new_heading}"
            lines[0] = f"# {new_heading}"
    n_bare_pictures = sum(1 for l in lines[1:] if PICTURE.fullmatch(l.strip()))
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if in_code or i == 0:
            out.append(line)
            continue
        m = ALONE.match(line)
        rel = m and picture_path(m.group(1))
        if rel and (VAULT / rel).is_file():
            size = picture_size(rel)
            why = None
            if size and min(size) <= SPACER:
                why = f"spacer {os.path.basename(rel)} ({size[0]}×{size[1]})"
            elif size and max(size) <= SMALL and shared.get(sha1(VAULT / rel)):
                why = f"site picture {os.path.basename(rel)} ({size[0]}×{size[1]}, in {shared[sha1(VAULT / rel)]} notes)"
            elif size and max(size) <= 48 and ICON_NAME.search(os.path.basename(rel)):
                why = f"share icon {os.path.basename(rel)} ({size[0]}×{size[1]})"
            elif size and max(size) <= ICON and site_icon(rel):
                why = f"website icon {os.path.basename(rel)} ({size[0]}×{size[1]})"
            elif (size and max(size) <= ICON and CARD_PICTURE.match(line)
                  and next((l.strip() for l in lines[i + 1:] if l.strip()), "").startswith("**[")):
                why = f"website icon on a card {os.path.basename(rel)} ({size[0]}×{size[1]})"
            if why:
                dropped.append(rel)
                changes.append(why)
                removed_since_text = True
                continue
            if picture_link and n_bare_pictures == 1 and PICTURE.fullmatch(line.strip()):
                line = f"[{line.strip()}]({md_url(picture_link)})"
                changes.append(f"picture links to the original: {picture_link[:100]}")
        if not line.strip():
            if removed_since_text and out and not out[-1].strip():
                continue                       # a blank line that would double up where a picture went
        else:
            removed_since_text = False
        if RED_LINK.search(line):
            for m in RED_LINK.finditer(line):
                changes.append(f"link: to a wiki page never written, now its words: {m.group(1)[:80]}")
            line = RED_LINK.sub(lambda m: m.group(1), line)
        if FEED_TAIL.search(line):
            changes.append(f"link: a feed's tracking after it dropped: {FEED_TAIL.search(line).group(0)[:80]}")
        new = fix_urls(line)
        if new != line:
            for a, b in zip(URL.findall(line), URL.findall(new)):
                if a.rstrip(TRAIL) != b.rstrip(TRAIL):
                    changes.append(f"link: {a.rstrip(TRAIL)[:110]} → {b.rstrip(TRAIL)[:110]}")
            if len(URL.findall(line)) != len(URL.findall(new)):
                changes.append("link: rewritten")
            line = new
        out.append(line)
    if heading_note:
        changes.insert(0, heading_note)
    out = blank_runs(out, changes)
    new_body = "\n".join(out)
    if new_body == note.body:
        return None, "nothing to tidy"
    kinds = sorted({c.split(" ", 1)[0].split(":")[0] for c in changes})
    new_text = new_body + (FOOTER_SEP + note.footer if note.footer or FOOTER_SEP in note.text else "")
    kept = [r for r in (picture_path(x) for x in PICTURE.findall(new_body)) if r]
    return Result(note.name, "tidy", "+".join(kinds), new_text, kept_pictures=kept, dropped_pictures=dropped,
                  notes=changes), None


def review_page(items, intro):
    """A light page: what changes in each note, without drawing the notes."""
    from .review import _src
    counts = defaultdict(int)
    shown = {}
    for it in items:
        for c in it["notes"]:
            counts[c.split(" ", 1)[0].split(":")[0]] += 1
    for it in items:
        for rel in it["dropped"]:
            k = sha1(VAULT / rel) if (VAULT / rel).is_file() else rel
            shown.setdefault(k, (rel, 0))
            shown[k] = (shown[k][0], shown[k][1] + 1)
    pics = "".join(f'<figure><img src="{html.escape(_src(picture_ref(rel), VAULT))}"><figcaption>{n}×</figcaption></figure>'
                   for rel, n in sorted(shown.values(), key=lambda x: -x[1]) if (picture_size(rel) or (0, 0))[0] > SPACER
                   and (picture_size(rel) or (0, 0))[1] > SPACER)
    rows = []
    for it in items:
        lis = "".join(f"<li>{html.escape(c)}</li>" for c in it["notes"])
        rows.append(f"<details><summary><b>{html.escape(it['name'])}</b> · {html.escape(it['layout'])} · "
                    f"{len(it['notes'])} changes</summary><ul>{lis}</ul></details>")
    summary = "".join(f"<li>{n} × {html.escape(k)}</li>" for k, n in sorted(counts.items(), key=lambda kv: -kv[1]))
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>Clean clips: tidy</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px;max-width:1100px}}figure{{display:inline-block;margin:4px;"
            f"text-align:center}}figure img{{width:48px;height:48px;object-fit:contain;image-rendering:pixelated;"
            f"border:1px solid #ddd}}figcaption{{font-size:11px;color:#a00}}li{{word-break:break-all}}"
            f"details{{border-bottom:1px solid #eee;padding:3px 0}}</style><h2>Clean clips: tidy</h2>{intro}"
            f"<h3>Changes</h3><ul>{summary}</ul><h3>Site pictures and share icons dropped (spacers are invisible, "
            f"not shown)</h3>{pics}<h3>Each note</h3>{''.join(rows)}")
