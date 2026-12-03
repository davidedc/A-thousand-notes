"""Tags from what a piece contains: site of its links, music, phone screenshots."""
import re

from PIL import Image

from . import urls

SITE_TAGS = {"youtube.com": "#youtube", "youtu.be": "#youtube", "music.youtube.com": "#youtube",
             "github.com": "#github", "twitter.com": "#twitter", "x.com": "#twitter"}
MUSIC_SITES = ("music.youtube.com", "open.spotify.com", "spotify.com", "music.apple.com", "soundcloud.com",
               "bandcamp.com", "shazam.com")
MUSIC_TITLE = re.compile(r"\b(official\s+(music\s+)?video|official\s+audio|lyric\s+video|lyrics|visuali[sz]er|"
                         r"full\s+album|music\s+video)\b", re.I)
TOPIC_SUMMARY = re.compile(r"\bProvided to YouTube by\b")
SHAZAM = re.compile(r"\bshazam\b", re.I)

# Portrait sizes (w, h) of iPhone and iPad screens, in pixels; screenshots come in either orientation.
SCREENS = {(320, 480), (640, 960), (640, 1136), (750, 1334), (1242, 2208), (1125, 2436), (828, 1792),
           (1242, 2688), (1080, 2340), (1170, 2532), (1284, 2778), (1179, 2556), (1290, 2796), (1206, 2622),
           (1320, 2868), (768, 1024), (1536, 2048), (1668, 2224), (1668, 2388), (2048, 2732), (1620, 2160),
           (1640, 2360), (1488, 2266), (1668, 2420), (2064, 2752)}


def image_facts(path):
    """(size, has the 'Screenshot' marker, has camera make) of an image; HEIC can't be read: camera."""
    try:
        with Image.open(path) as im:
            ex = im.getexif()
            uc = ex.get_ifd(0x8769).get(0x9286)
            if isinstance(uc, str):
                uc = uc.encode()
            return tuple(sorted(im.size)), bool(uc and b"Screenshot" in uc), bool(ex.get(0x010F)), im.format
    except Exception:
        return None, False, True, None


def site_tags(cards):
    out = []
    for a in cards:
        t = SITE_TAGS.get(urls.domain(a.url or ""))
        if t and t not in out:
            out.append(t)
    return out


def music(cards, images, ocr_by_image, links=None):
    """Return (tags, reasons). links: fetch's link records (gives YouTube channel names)."""
    tags, why = [], []
    links = links or {}
    for a in cards:
        d = urls.domain(a.url or "")
        channel = (links.get(a.url or "", {}).get("channel") or "")
        if channel.endswith(" - Topic") or "VEVO" in channel:
            why.append(f"YouTube channel: {channel}")
            continue
        if any(d == s or d.endswith("." + s) for s in MUSIC_SITES):
            why.append(f"music link ({d})")
        elif d in ("youtube.com", "youtu.be") and MUSIC_TITLE.search(a.title or ""):
            why.append(f"YouTube title: {MUSIC_TITLE.search(a.title).group(0)}")
        elif d in ("youtube.com", "youtu.be") and TOPIC_SUMMARY.search(a.summary or ""):
            why.append("YouTube 'Provided to YouTube by' (an artist's Topic channel)")
    shazam = any(SHAZAM.search(t) for t in ocr_by_image)
    if why or shazam:
        tags.append("#coolMusic")
    if shazam:
        tags.append("#shazam")
        why.append("Shazam screenshot")
    return tags, why


def screenshots(images):
    """images: list of (attachment, path). Returns (is phone screenshot, mac-like screenshots count)."""
    phone = mac = 0
    for a, path in images:
        size, marker, camera, fmt = image_facts(path)
        if size is None:
            continue
        if size in SCREENS and (marker or (fmt == "PNG" and not camera)):
            phone += 1
        elif marker:
            mac += 1
    return phone, mac


def dead_links(cards, links):
    """Return (tags, reasons) for link cards whose page is gone."""
    why = []
    for a in cards:
        rec = (links or {}).get(a.url or "", {})
        if rec.get("state") == "dead":
            why.append(f"#deadLink: {urls.domain(a.url or '')} {rec.get('detail', '')}"
                       + (" (archived copy found)" if rec.get("wayback") else " (no archived copy)"))
    return (["#deadLink"] if why else []), why
