"""addresses: web addresses that hide where they go, or carry what the page's owner tracks.

- A redirect or affiliate link that carries the real address in itself (Google's "/url?q=…", Facebook's
  "l.php?u=…", shop and ad-network links with "url=…") becomes the real address; so does a sign-in page that
  says where to go after signing in ("…/login?return_to=…", "…/signin?redirect=…"). A line of such links
  that now all lead to the clipped page itself, with a few words at most, was the page's buttons ("Follow",
  "sign up or log in", "Log in to leave a comment"): it goes.
- A share button (Facebook's sharer, "Pin it", Pocket, Flipboard, "Tweet this", Reddit's submit page…) goes,
  and so does its line when nothing else is left on it ("Share this:").
- Tracking parameters go from any address: "utm_…", "fbclid", "gclid", "mc_cid", Medium's
  "source=post_page…", YouTube's "si".

A card's site ("· example.com") follows its new address. Copies kept by archives (web.archive.org,
webcitation.org, archive.today), image searches and translations stay as they are, as do the note's heading,
code, and notes listed in keep-as-is.txt. Nothing is fetched here: every new address is in the old one,
except a Feedburner link's ("feedproxy.google.com/~r/…", a service long gone), which becomes the article it
led to when the Wayback Machine kept the redirect (`fetch feedproxy`).
"""
import json
import re
from urllib.parse import unquote, urlsplit

from .common import WORK, Result, domain, md_url, picture_path
from .furniture import keep_as_is

ADDRESS = re.compile(r"https?://[^\s)\]>\"']+")
UNWRAP = [  # (site, path, the parameters that hold the real address)
    (r"(?:^|\.)google\.[a-z.]+$", r"^/url$", ("url", "q")),
    (r"^(?:l\.|www\.|m\.)?facebook\.com$", r"^/l\.php$", ("u",)),
    (r"^1\.envato\.market$", r"^/", ("u",)),
    (r"^go\.redirectingat\.com$", r"^/", ("url",)),
    (r"^go\.theguardian\.com$", r"^/", ("url",)),
    (r"(?:^|\.)tradedoubler\.com$", r"^/click", ("url",)),
    (r"^click\.linksynergy\.com$", r"^/", ("murl",)),
    (r"^target\.georiot\.com$", r"^/", ("GR_URL",)),
    (r"^cbslnk\.cbsileads\.com$", r"^/redir", ("destUrl",)),
    (r"^public-api\.wordpress\.com$", r"^/bar/", ("redirect_to",)),
    (r"^(?:www\.)?delicious\.com$", r"^/redirect", ("url",)),
    (r"^steamcommunity\.com$", r"^/linkfilter", ("url",)),
    (r"(?:^|\.)amazon\.[a-z.]+$", r"^/gp/r\.html$", ("U",)),
    (r"^reddit\.app\.link$", r"^/", ("$og_redirect",)),
    (r"^t\.umblr\.com$", r"^/redirect", ("z",)),
    (r"^out\.reddit\.com$", r"^/", ("url",)),
    (r"(?:^|\.)youtube\.com$", r"^/redirect$", ("q",)),
    (r"^l\.instagram\.com$", r"^/", ("u",)),
    (r"^getpocket\.com$", r"^/redirect", ("url",)),
    # sign-in pages that say where to go next
    (r"^itch\.io$", r"^/login$", ("return_to",)),
    (r"(?:^|\.)google\.[a-z.]+$", r"^/accounts/(?:Login|Logout|ServiceLogin)|^/(?:ServiceLogin|SignOutOptions|Logout)$", ("continue",)),
    (r"(?:^|\.)amazon\.[a-z.]+$", r"^/ap/signin", ("openid.return_to",)),
    (r"^medium\.com$", r"^/m/(?:signin|global-identity|callback)", ("redirect", "redirectUrl")),
    (r"(?:^|\.)(?:stackoverflow|stackexchange|superuser|serverfault|askubuntu)\.com$", r"^/users/(?:login|signup)", ("returnurl",)),
    (r".", r"/wp-login\.php$", ("redirect_to",)),
    (r"^auth\.voxmedia\.com$", r"^/login", ("return_to",)),
    (r"(?:^|\.)linkedin\.com$", r"^/(?:signup|login|uas/login|authwall)", ("session_redirect", "sessionRedirect")),
]
SHARE = re.compile(r"^https?://(?:www\.)?(?:pinterest\.[a-z.]+/pin/create|getpocket\.com/(?:save|edit)|share\.flipboard\.com/|"
                   r"delicious\.com/(?:save|post)|del\.icio\.us/post|(?:[a-z]+\.)?facebook\.com/(?:sharer|share\.php|dialog/share|dialog/feed)|"
                   r"twitter\.com/(?:intent/tweet|share(?:\?|$))|twitter\.com/home/?\?status=|x\.com/intent/|"
                   r"linkedin\.com/(?:shareArticle|cws/share|sharing/)|reddit\.com/submit|stumbleupon\.com/submit|"
                   r"digg\.com/submit|plus\.google\.com/share|tumblr\.com/(?:share|widgets/share)|"
                   r"news\.ycombinator\.com/submitlink|addthis\.com/bookmark|shareaholic\.com/api/share|"
                   r"api\.whatsapp\.com/send|wa\.me/\?|t\.me/share|mix\.com/add|bufferapp\.com/add|buffer\.com/add)")
ARCHIVE = re.compile(r"^https?://(?:web\.archive\.org|(?:www\.)?webcitation\.org|archive\.(?:today|is|ph|li|vn|fo|md))/")
TRACK = re.compile(r"^(?:utm_[a-z_]+|fbclid|gclid|dclid|mc_cid|mc_eid|_hsenc|_hsmi|igshid|xtor|ref_src)$")
SHARE_WORDS = re.compile(r"(?i)^(?:share(?: this(?: (?:article|story|post|page))?)?(?: on| via| with)?|tweet(?: this)?|pin it|"
                         r"e-?mail|like this|spread the word|bookmark)\W*$")
LINK = re.compile(r"(!?)\[((?:[^\[\]\n]|!?\[[^\[\]\n]*\]\([^)\s]*\))*)\]\(([^)\s]+)\)")


def _param(query, names):
    """The real address in a query: the named parameter's value, decoded. A value written without encoding
    ends at the next "&", as the site that made the link reads it."""
    for p in query.split("&"):
        key, _, value = p.partition("=")
        if key in names and value:
            target = unquote(value).strip().rstrip("\"'>")
            if re.match(r"https?://[^/\s]+\.[^/\s]+", target) and not re.search(r"\s", target):
                return target
    return None


def unwrapped(url):
    for _ in range(3):
        try:
            u = urlsplit(url)
        except ValueError:
            return url
        host = (u.hostname or "").lower()
        rule = next((r for r in UNWRAP if re.search(r[0], host) and re.search(r[1], u.path)), None)
        target = rule and _param(u.query + (("#" + u.fragment) if u.fragment else ""), rule[2])
        if not target:
            return url
        url = target
    return url


def untracked(url):
    try:
        u = urlsplit(url)
    except ValueError:
        return url
    if not u.query:
        return url
    host = (u.hostname or "").lower()
    keep = []
    for p in u.query.split("&"):
        key, _, value = p.partition("=")
        if TRACK.match(key) or (key == "source" and value.startswith("post_page")) or (
                key == "si" and re.search(r"(?:^|\.)(?:youtube\.com|youtu\.be|spotify\.com)$", host)):
            continue
        keep.append(p)
    if len(keep) == len(u.query.split("&")):
        return url
    head = url.split("?", 1)[0]
    frag = ("#" + u.fragment) if u.fragment else ""
    return head + (("?" + "&".join(keep)) if keep else "") + frag


_feeds = None


def feed_article(url):
    """The article a Feedburner link led to, as `fetch feedproxy` read it from the Wayback Machine."""
    global _feeds
    if _feeds is None:
        f = WORK / "fetch" / "feedproxy.json"
        _feeds = json.loads(f.read_text()) if f.exists() else {}
    return (_feeds.get(url) or {}).get("article")


def new_address(url):
    if ARCHIVE.match(url):
        return url
    if re.match(r"https?://feedproxy\.google\.com/~r/", url):
        url = feed_article(url) or url
    return untracked(unwrapped(url))


def fix_line(line):
    """(new line or None to drop it, [what changed])."""
    done = []

    def link(m):
        target = m.group(3)
        if SHARE.match(target):
            done.append(f"share button gone: {target[:80]}")
            return ""
        return m.group(0)

    new = LINK.sub(link, line)
    for u in sorted(set(ADDRESS.findall(new)), key=len, reverse=True):
        if SHARE.match(u):
            new = new.replace(u, "")
            done.append(f"share button gone: {u[:80]}")
            continue
        v = new_address(u)
        if v != u:
            new = new.replace(u, md_url(v) if "](" + u in new else v)
            card = re.match(r"^(\s*\*\*\[.*?\]\(\S+\)\*\*) · ([^\s·]+)", new)
            if card and card.group(2) == domain(u):
                new = new.replace(f"{card.group(1)} · {card.group(2)}", f"{card.group(1)} · {domain(v)}", 1)
            done.append(f"{u[:100]} → {v[:100]}")
    if not done:
        return line, []
    if any(d.startswith("share") for d in done):
        rest = re.sub(r"[\s*\-+•·|,;/]+", " ", new).strip()
        if not rest or SHARE_WORDS.match(rest) or re.fullmatch(r"<\s*>", rest):
            return None, done
    return new, done


def _norm(url):
    return re.sub(r"/+$", "", re.sub(r"^https?://(?:www\.|m\.)?|#.*$", "", untracked(url))).lower()


def changes(note):
    from .sitemenus import source
    lines = note.body.split("\n")
    out, marks, gone_pics, code = [], [], [], False
    own = source(note)
    own = own and _norm(own)
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i == 0 or code or l.startswith(("    ", "\t")) or "http" not in l:
            out.append(l)
            continue
        spans = re.findall(r"`[^`\n]*`", l)
        work = re.sub(r"`[^`\n]*`", "\x00", l)
        new, done = fix_line(work)
        if not done:
            out.append(l)
            continue
        for ref in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", l):
            r = picture_path(ref)
            if r and (new is None or ref not in new):
                gone_pics.append(r)
        targets = re.findall(r"\]\((\S+?)\)", new or "")
        words = re.sub(r"!?\[[^\]]*\]\(\S+?\)|[*\-•·|,.;:/()]", " ", new or "").split()
        if (targets and own and all(_norm(u) == own for u in targets) and len(words) <= 6
                and any(" → " in d and _norm(d.split(" → ", 1)[1]) == own for d in done)):
            new = None                                 # sign-in buttons for the page itself ("Follow", "log in")
            done = done + [f"button for the page itself gone: {l.strip()[:80]}"]
        marks += done
        if new is None:
            continue
        for s in spans:
            new = new.replace("\x00", s, 1)
        out.append(new)
    return out, marks, gone_pics


def is_family(note):
    if note.name in keep_as_is() or "http" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    out, marks, gone_pics = changes(note)
    if not marks:
        return None, "nothing to change"
    text = "\n".join(out)
    if any(m.startswith("share") for m in marks):
        text = re.sub(r"\n{3,}", "\n\n", text)
    n_share = sum(1 for m in marks if m.startswith("share"))
    return Result(note.name, "addresses", f"{len(marks) - n_share} addresses, {n_share} share buttons",
                  text + note.text[len(note.body):], dropped_pictures=gone_pics, notes=marks), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: addresses that hide where they go", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) if " → " in x else (x, "") for x in it["notes"][:12]])
