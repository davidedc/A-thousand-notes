"""The slow steps. Their results are cached in WORK/cache, so `build` stays offline and gives the
same output every time until the next fetch.

- Checks every link: link cards, and links in typed text. Each is alive, dead, or unknown.
  - YouTube videos go through YouTube's oEmbed. 404 means removed. It also gives the channel name,
    which the music rule uses.
  - Tweets go through publish.twitter.com's oEmbed.
  - Other pages get a plain GET. Dead means 404 or 410, or a domain that no longer exists.
    Anything else that fails (403, 429, 5xx, timeouts) is "unknown" and never marked dead.
  - Google search pages are not checked.
- For dead links, asks the Wayback Machine for an archived copy.
- Fetches thumbnails for link cards Notes kept none for: YouTube's own, else the page's og:image.
- Transcribes recordings Notes left without a transcript, with whisper.cpp, on this Mac.

Requests carry a browser-like User-Agent and nothing about the user. At most 2 requests per site
run at a time, a quarter of a second apart.
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from . import config, snapshot, urls

CACHE = config.WORK / "cache"
LINKS = CACHE / "links.json"
THUMBS = CACHE / "thumbs"
TRANSCRIPTS = CACHE / "transcripts"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
WHISPER = "/opt/homebrew/bin/whisper-cli"
WHISPER_MODEL = config.WHISPER_MODEL
PER_HOST = 2
HOST_GAP = 0.25
TIMEOUT = 20
SKIP_HOSTS = re.compile(r"(^|\.)google\.[a-z.]+$")

_host_locks = defaultdict(lambda: threading.Semaphore(PER_HOST))
_host_last = defaultdict(float)
_host_mutex = threading.Lock()


def load_links():
    return json.loads(LINKS.read_text()) if LINKS.exists() else {}


def _get(url, limit=400_000, accept="text/html,application/json,*/*"):
    host = urllib.parse.urlsplit(url).hostname or ""
    with _host_locks[host]:
        with _host_mutex:
            wait = _host_last[host] + HOST_GAP - time.monotonic()
            _host_last[host] = max(time.monotonic(), _host_last[host] + HOST_GAP)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept,
                                                   "Accept-Language": "en-GB,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:
            return r.status, r.geturl(), r.headers.get("Content-Type", ""), r.read(limit)


def _classify_error(e):
    if isinstance(e, urllib.error.HTTPError):
        return ("dead" if e.code in (404, 410) else "unknown"), f"HTTP {e.code}"
    reason = getattr(e, "reason", e)
    if isinstance(reason, socket.gaierror):
        if reason.errno == socket.EAI_NONAME:          # the name does not exist (not a lookup hiccup)
            return "dead", "domain no longer exists"
        return "unknown", f"DNS lookup failed ({reason.errno})"
    return "unknown", type(reason).__name__ + (f": {reason}"[:80] if str(reason) else "")


def og_image(page_url, body):
    text = body.decode("utf-8", "replace")
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
                r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)'):
        m = re.search(pat, text, re.I)
        if m:
            return urllib.parse.urljoin(page_url, html.unescape(m.group(1)))
    return None


def check(url, want_image):
    rec = {}
    try:
        yid = urls.youtube_id(url)
        host = urls.domain(url)
        if yid:
            q = urllib.parse.quote(f"https://www.youtube.com/watch?v={yid}", safe="")
            _, _, _, body = _get(f"https://www.youtube.com/oembed?url={q}&format=json")
            d = json.loads(body)
            rec.update(state="alive", title=d.get("title"), channel=d.get("author_name"))
            if want_image:
                rec["image_url"] = f"https://i.ytimg.com/vi/{yid}/hqdefault.jpg"
        elif host in ("twitter.com", "x.com") and "/status" in url:
            q = urllib.parse.quote(url, safe="")
            _, _, _, body = _get(f"https://publish.twitter.com/oembed?url={q}&omit_script=1")
            rec.update(state="alive")
        elif SKIP_HOSTS.search(host or ""):
            rec.update(state="not checked", detail="search page")
        else:
            status, final, ctype, body = _get(url)
            rec.update(state="alive", detail=f"HTTP {status}")
            if final != url:
                rec["final_url"] = final
            if want_image and "html" in ctype:
                img = og_image(final, body)
                if img:
                    rec["image_url"] = img
    except Exception as e:                       # noqa: BLE001: every failure is recorded
        state, detail = _classify_error(e)
        rec.update(state=state, detail=detail)
    if rec.get("state") == "dead":
        try:
            q = urllib.parse.quote(url, safe="")
            _, _, _, body = _get(f"https://archive.org/wayback/available?url={q}")
            snap = json.loads(body).get("archived_snapshots", {}).get("closest") or {}
            if snap.get("available") and snap.get("url"):
                rec["wayback"] = snap["url"].replace("http://", "https://", 1)
        except Exception as e:                   # noqa: BLE001
            rec["wayback_error"] = _classify_error(e)[1]
    if rec.get("image_url"):
        try:
            _, _, ctype, body = _get(rec["image_url"], limit=8_000_000, accept="image/*")
            if body[:3] == b"\xff\xd8\xff":
                ext = "jpeg"
            elif body[:8] == b"\x89PNG\r\n\x1a\n":
                ext = "png"
            elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":
                ext = "webp"
            elif body[:6] in (b"GIF87a", b"GIF89a"):
                ext = "gif"
            else:
                ext = None
            if ext:
                name = hashlib.sha1(url.encode()).hexdigest() + "." + ext
                (THUMBS / name).write_bytes(body)
                rec["thumb"] = name
        except Exception as e:                   # noqa: BLE001
            rec["thumb_error"] = _classify_error(e)[1]
    return rec


def transcribe(notes, log):
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    for n in notes:
        for a in n.attachments.values():
            if a.uti != "com.apple.m4a-audio" or a.transcript or not a.file:
                continue
            out = TRANSCRIPTS / f"{a.ident}.txt"
            if out.exists():
                continue
            if not (os.path.exists(WHISPER) and WHISPER_MODEL.exists()):
                log("whisper.cpp or its model is missing: recordings not transcribed")
                return
            with tempfile.TemporaryDirectory() as tmp:
                wav = os.path.join(tmp, "a.wav")
                subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", a.file, wav],
                               check=True, capture_output=True)
                r = subprocess.run([WHISPER, "-m", str(WHISPER_MODEL), "-l", "auto", "-nt", "-np", "-t", "4", "-f", wav],
                                   check=True, capture_output=True, text=True)
            out.write_text(re.sub(r"\s+", " ", r.stdout).strip() + "\n")
            log(f"transcribed a recording ({len(r.stdout.split())} words)")


def recheck_dead_domains(cache, log):
    """A domain counted as gone is looked up twice more; if it now resolves, its links are re-checked."""
    hosts = sorted({urllib.parse.urlsplit(u).hostname for u, r in cache.items()
                    if r.get("detail") == "domain no longer exists"} - {None})
    back = set()
    for h in hosts:
        for _ in range(2):
            try:
                socket.getaddrinfo(h, 443)
                back.add(h)
                break
            except socket.gaierror:
                time.sleep(0.5)
    if back:
        log(f"{len(back)} domains resolve after all: re-checking their links")
    return [u for u, r in cache.items() if r.get("detail") == "domain no longer exists"
            and urllib.parse.urlsplit(u).hostname in back]


def fetch(retry_unknown=False, log=print):
    CACHE.mkdir(parents=True, exist_ok=True)
    THUMBS.mkdir(exist_ok=True)
    notes = [n for n in snapshot.load() if n.folder.split(" / ")[0] not in config.SKIP_FOLDERS]
    transcribe(notes, log)

    want = {}                                    # url -> wants an image
    for n in notes:
        for a in n.attachments.values():
            if a.uti == "public.url" and a.url:
                want[a.url] = want.get(a.url, False) or not a.previews
        for r in n.body.runs:
            if r.link and r.link.startswith(("http://", "https://")):
                want.setdefault(r.link, False)
    cache = load_links()
    todo = [u for u in sorted(want) if u not in cache or
            (retry_unknown and cache[u].get("state") == "unknown") or
            (want[u] and not cache[u].get("thumb") and cache[u].get("state") == "alive" and "thumb_error" not in cache[u]
             and "image_url" not in cache[u] and retry_unknown)]
    log(f"{len(want)} links, {len(todo)} to check")
    today = dt.date.today().isoformat()
    lock = threading.Lock()
    done = 0

    def one(u):
        nonlocal done
        rec = check(u, want[u])
        rec["checked"] = today
        with lock:
            cache[u] = rec
            done += 1
            if done % 100 == 0:
                LINKS.write_text(json.dumps(cache, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
                log(f"  {done}/{len(todo)}")

    # interleave hosts so the per-host limit doesn't leave workers idle
    by_host = defaultdict(list)
    for u in todo:
        by_host[urls.domain(u)].append(u)
    order = []
    while any(by_host.values()):
        for h in sorted(by_host):
            if by_host[h]:
                order.append(by_host[h].pop(0))
    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(one, order))
    again = recheck_dead_domains(cache, log)
    if again:
        todo = again
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(one, again))
    LINKS.write_text(json.dumps(cache, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    states = defaultdict(int)
    for u in want:
        states[cache.get(u, {}).get("state", "missing")] += 1
    log("links: " + ", ".join(f"{k} {v}" for k, v in sorted(states.items())))
    log(f"thumbnails cached: {sum(1 for u in want if cache.get(u, {}).get('thumb'))}")
