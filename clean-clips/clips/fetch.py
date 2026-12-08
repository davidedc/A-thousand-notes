"""Ask YouTube for the title, channel and thumbnail of the videos whose card needs them (no picture in
the clip, or no clear title): `python3 -m clips fetch youtube`. Results go to WORK/fetch/youtube.json and
the thumbnails to WORK/fetch/youtube/<id>.jpg; the build reads them from there, so it stays offline.

Only the video's address is sent (YouTube's oEmbed service, then i.ytimg.com for the picture), with a
generic user agent and no cookies. A video already fetched is not asked for again; --retry asks again
for those that failed for a reason other than "not found"."""
import html
import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import quote

from . import youtube
from .common import VAULT, WORK, Note

UA = {"User-Agent": "Mozilla/5.0 (Macintosh) clean-clips"}
TODAY = time.strftime("%Y-%m-%d")


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def fetch_youtube(retry=False, log=print):
    from . import headinglink, ytcard, ytheading
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if youtube.is_family(note):
                youtube.extract(note)                   # fills youtube.WANTS
            elif ytheading.is_family(note):
                youtube.WANTS.add(ytheading.video(note))
            elif ytcard.is_family(note):
                youtube.WANTS.update(ytcard.wanted(note))
            elif headinglink.is_family(note):
                for _, _, u in headinglink.addresses(note.heading):
                    m = re.search(r"(?:youtube\.com/watch\?(?:\S*?&)?v=|youtu\.be/)([\w-]{11})", u)
                    if m:
                        youtube.WANTS.add(m.group(1))
    out = WORK / "fetch" / "youtube"
    out.mkdir(parents=True, exist_ok=True)
    path = youtube.FETCHED_FILE
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [v for v in sorted(youtube.WANTS)
            if v not in done or (retry and done[v].get("status") not in (200, 404))]
    log(f"{len(youtube.WANTS)} videos want a fetch; {len(todo)} not fetched yet")
    for i, vid in enumerate(todo, 1):
        rec = {"checked": TODAY}
        watch = f"https://www.youtube.com/watch?v={vid}"
        try:
            status, body = _get(f"https://www.youtube.com/oembed?format=json&url={quote(watch, safe='')}")
            d = json.loads(body)
            rec.update(status=status, title=d.get("title"), author_name=d.get("author_name"))
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
        except Exception as e:                           # network trouble: try again with --retry
            rec["status"] = f"error: {type(e).__name__}"
        if rec.get("status") in (200, 401, 403):         # 401/403: the video exists but can't be embedded
            for size in ("maxresdefault", "hqdefault"):
                try:
                    status, img = _get(f"https://i.ytimg.com/vi/{vid}/{size}.jpg")
                except urllib.error.HTTPError:
                    continue
                except Exception:
                    break
                if status == 200 and len(img) > 2000:   # a missing video gets a tiny grey placeholder
                    (out / f"{vid}.jpg").write_bytes(img)
                    rec["thumb"] = f"fetch/youtube/{vid}.jpg"
                    break
        done[vid] = rec
        path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {vid}: {rec['status']}{' + picture' if rec.get('thumb') else ''}")
        time.sleep(0.4)
    return done


def fetch_twitter(retry=False, log=print):
    """X's embed service (cdn.syndication.twimg.com) for every tweet a clip needs, then the tweets'
    pictures from pbs.twimg.com (the "large" size; a still for a video), except for note-tweet notes,
    which have them. Answers go to WORK/fetch/twitter.json, pictures to WORK/fetch/twitter/."""
    from . import notetweet, twitter
    want, with_pictures = [], set()
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if twitter.is_family(note):
                ids = twitter.ids_to_fetch(note)
                want += ids
                with_pictures.update(ids)
            elif notetweet.is_family(note):            # these notes have the pictures: only the text is asked
                want += notetweet.ids_to_fetch(note)
    out = WORK / "fetch" / "twitter"
    out.mkdir(parents=True, exist_ok=True)
    path = twitter.FETCHED_FILE
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = list(dict.fromkeys(t for t in want if t not in done
                              or (retry and done[t].get("status") not in (200, 404)
                                  and not (done[t].get("status") == "gone" and "typename" in done[t]))))
    log(f"{len(set(want))} tweets wanted; {len(todo)} not fetched yet")
    for i, tid in enumerate(todo, 1):
        rec = {"checked": TODAY}
        try:
            status, body = _get(f"https://cdn.syndication.twimg.com/tweet-result?id={tid}&token=a&lang=en")
            d = json.loads(body)
            if d.get("__typename") == "TweetWithVisibilityResults" and "tweet" in d:
                d = d["tweet"]
            if "user" not in d:
                rec.update(status="gone", typename=d.get("__typename"))
            else:
                rec.update(status=status, tweet=d)
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
        except Exception as e:
            rec["status"] = f"error: {type(e).__name__}"
        n_pics = 0
        if rec.get("status") == 200 and tid in with_pictures:
            for t in (rec["tweet"], rec["tweet"].get("quoted_tweet") or {}):
                for m in t.get("mediaDetails", []):
                    url = m["media_url_https"]
                    name = url.rsplit("/", 1)[-1]
                    if m.get("type") == "photo":
                        url += "?name=large"
                    else:
                        name = "still-" + name
                    dst = out / name
                    if not dst.exists():
                        try:
                            st, img = _get(url)
                            if st == 200 and img:
                                dst.write_bytes(img)
                        except Exception:
                            pass
                    if dst.exists():
                        m["_file"] = f"fetch/twitter/{name}"
                        n_pics += 1
        done[tid] = rec
        if i % 20 == 0 or i == len(todo):
            path.write_text(json.dumps(done, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {tid}: {rec['status']}{f' + {n_pics} pictures' if n_pics else ''}")
        time.sleep(0.35)
    path.write_text(json.dumps(done, ensure_ascii=False, sort_keys=True) + "\n")
    return done


def fetch_vimeo(retry=False, log=print):
    """Vimeo's oEmbed service for every video a clip links, then its thumbnail from i.vimeocdn.com. Only the
    video's number is sent. Answers go to WORK/fetch/vimeo.json, thumbnails to WORK/fetch/vimeo/<id>.jpg."""
    from . import headinglink, vimeo
    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if vimeo.is_family(note):
                want.append(vimeo.source(note))
            elif headinglink.is_family(note):
                want += [m.group(1) for _, _, u in headinglink.addresses(note.heading) if (m := re.search(r"vimeo\.com/(\d+)", u))]
    out = WORK / "fetch" / "vimeo"
    out.mkdir(parents=True, exist_ok=True)
    path = vimeo.FETCHED_FILE
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [v for v in dict.fromkeys(want) if v not in done or (retry and done[v].get("status") not in (200, 404))]
    log(f"{len(set(want))} videos; {len(todo)} not fetched yet")
    for i, vid in enumerate(todo, 1):
        rec = {"checked": TODAY}
        try:
            status, body = _get("https://vimeo.com/api/oembed.json?width=1280&url="
                                + quote(f"https://vimeo.com/{vid}", safe=""))
            d = json.loads(body)
            rec.update(status=status, **{k: d.get(k) for k in ("title", "author_name", "upload_date", "duration",
                                                                 "description", "thumbnail_url")})
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
        except Exception as e:
            rec["status"] = f"error: {type(e).__name__}"
        if rec.get("thumbnail_url"):
            try:
                st, img = _get(rec["thumbnail_url"])
                if st == 200 and len(img) > 2000:
                    (out / f"{vid}.jpg").write_bytes(img)
                    rec["thumb"] = f"fetch/vimeo/{vid}.jpg"
            except Exception:
                pass
        done[vid] = rec
        path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {vid}: {rec['status']}{' + picture' if rec.get('thumb') else ''}")
        time.sleep(0.5)
    return done


def fetch_consent(retry=False, log=print):
    """For the cards titled "Before you continue to …" (consent.py): the name of a YouTube channel or playlist,
    from its feed (channel/playlist ID) or its page (a /c/ or @ name, with a "reject all" consent cookie),
    and where a Google Maps short link leads (its code; the redirect is read, not followed). Answers go to
    WORK/fetch/consent.json, keyed by the card's link."""
    import html
    import re
    from urllib.parse import parse_qs, urlsplit
    from . import consent, urlheading

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if consent.is_family(note):
                u = consent.wants(consent.card_of(note)[1])
                if u:
                    want.append(u)
            elif urlheading.is_family(note):
                u = urlheading.full_url(note)
                if u and consent.YT_NAMED.match(u):
                    want.append(u)
    path = consent.FETCHED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [u for u in dict.fromkeys(want) if u not in done or (retry and done[u].get("status") not in (200, 301, 302, 404))]
    log(f"{len(set(want))} links to look up; {len(todo)} not yet")
    for i, url in enumerate(todo, 1):
        rec = {"checked": TODAY}
        try:
            if consent.SHORT.match(url):
                short = url.split("?")[0]
                try:
                    urllib.request.build_opener(NoRedirect).open(urllib.request.Request(short, headers=UA), timeout=20)
                    rec["status"] = 200
                except urllib.error.HTTPError as e:
                    rec["status"] = e.code
                    if e.code in (301, 302, 303, 307, 308):
                        rec["url"] = e.headers.get("Location")
            else:
                m = consent.YT_NAMED.match(url)
                pl = parse_qs(urlsplit(url).query).get("list")
                if m.group(4) or pl:
                    feed = (f"channel_id={m.group(4)}" if m.group(4) else f"playlist_id={pl[0]}")
                    status, body = _get(f"https://www.youtube.com/feeds/videos.xml?{feed}")
                    t = re.search(r"<title>(.*?)</title>", body.decode("utf-8", "replace"), re.S)
                else:
                    req = urllib.request.Request(url.split("?")[0], headers={**UA, "Cookie": "SOCS=CAI", "Accept-Language": "en"})
                    with urllib.request.urlopen(req, timeout=20) as r:
                        status, body = r.status, r.read()
                    t = re.search(r'<meta property="og:title" content="([^"]*)"', body.decode("utf-8", "replace"))
                rec.update(status=status, title=t and html.unescape(t.group(1)).strip())
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
        except Exception as e:
            rec["status"] = f"error: {type(e).__name__}"
        done[url] = rec
        path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {rec['status']} {rec.get('title') or rec.get('url') or ''}"[:160])
        time.sleep(0.5)
    return done


def fetch_tco(retry=False, log=print):
    """Where each t.co link in a note's body leads (tco.py): t.co is sent the code alone and its redirect is
    read, not followed; a redirect to another shortener is asked of that one the same way, up to four steps.
    Answers go to WORK/fetch/tco.json, keyed by the t.co code: the first address that is not a shortener."""
    from urllib.parse import urlsplit
    from . import tco

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)

    def where(url):
        try:
            opener.open(urllib.request.Request(url, headers={"User-Agent": "clean-clips"}), timeout=20)
            return 200, None
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.code in (301, 302, 303, 307, 308) else None
            return e.code, loc

    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if "t.co/" in note.body:
                want += tco.codes(note)
    path = tco.FETCHED_FILE
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [c for c in dict.fromkeys(want) if c not in done or (retry and not done[c].get("url"))]
    log(f"{len(set(want))} t.co codes; {len(todo)} not asked yet")
    for i, code in enumerate(todo, 1):
        rec = {"checked": TODAY, "chain": []}
        url = f"https://t.co/{code}"
        try:
            for _ in range(4):
                status, loc = where(url)
                rec["chain"].append([url, status])
                if not loc:
                    break
                url = loc if "://" in loc else f"https://{urlsplit(url).hostname}{loc}"
                host = re.sub(r"^www\.", "", (urlsplit(url).hostname or "").lower())
                if host not in tco.SHORTENERS or (host == "goo.gl" and urlsplit(url).path.startswith("/maps")):
                    rec["url"] = url
                    break
                time.sleep(0.3)
        except Exception as e:
            rec["chain"].append([url, f"error: {type(e).__name__}"])
        rec["status"] = rec["chain"][-1][1]
        done[code] = rec
        if i % 20 == 0 or i == len(todo):
            path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {code}: {rec.get('url') or rec['status']}"[:150])
        time.sleep(0.35)
    path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    return done


def fetch_shortlinks(retry=False, log=print):
    """Where each goo.gl/bit.ly/… link in a note's body leads (shortlinks.py), asked as fetch_tco asks t.co.
    Answers go to WORK/fetch/shortlinks.json, keyed by host/code."""
    from . import shortlinks as tco
    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if tco.is_family(note):
                want += tco.codes(note)
    return _resolve(want, log, retry)


def fetch_amazon(retry=False, log=print):
    """Where each amzn.to link in a note's body leads (amazon.py; not in Open Culture's articles, whose Amazon
    links go): only the code is sent, and the redirect is read, not followed. Answers go to
    WORK/fetch/shortlinks.json, keyed by amzn.to/code, with the other short links'."""
    from . import amazon
    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            want += amazon.codes(Note.read(f.stem))
    return _resolve(want, log, retry)


def _resolve(want, log, retry=False):
    """Ask each shortener where its codes lead, as fetch_tco asks t.co: up to four redirects, read and not
    followed, until an address not on a shortener. lnkd.in answers with a warning page instead, whose one link
    outside LinkedIn is the address."""
    from urllib.parse import urlsplit
    from . import shortlinks as tco

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)

    def where(url):
        try:
            r = opener.open(urllib.request.Request(url, headers={"User-Agent": "clean-clips"}), timeout=20)
            if (urlsplit(url).hostname or "") == "lnkd.in":         # LinkedIn shows a warning page naming the link
                body = r.read(200000).decode("utf-8", "replace")
                out = {h for h in re.findall(r'href="(https?://[^"]+)"', body)
                       if not re.search(r"(?:^|\.)(?:linkedin\.com|licdn\.com)$", urlsplit(h).hostname or "")}
                if len(out) == 1:
                    return 200, html.unescape(out.pop())
            return 200, None
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.code in (301, 302, 303, 307, 308) else None
            return e.code, loc

    path = tco.FETCHED_FILE
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [c for c in dict.fromkeys(want) if c not in done or (retry and not done[c].get("url"))]
    log(f"{len(set(want))} short links; {len(todo)} not asked yet")
    for i, code in enumerate(todo, 1):
        rec = {"checked": TODAY, "chain": []}
        url = f"https://{code}"
        try:
            for _ in range(4):
                status, loc = where(url)
                rec["chain"].append([url, status])
                if not loc:
                    break
                url = loc if "://" in loc else f"https://{urlsplit(url).hostname}{loc}"
                host = re.sub(r"^www\.", "", (urlsplit(url).hostname or "").lower())
                if host not in tco.SHORTENERS or (host == "goo.gl" and urlsplit(url).path.startswith("/maps")):
                    rec["url"] = url
                    break
                time.sleep(0.3)
        except Exception as e:
            rec["chain"].append([url, f"error: {type(e).__name__}"])
        rec["status"] = rec["chain"][-1][1]
        done[code] = rec
        if i % 20 == 0 or i == len(todo):
            path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        log(f"  {i}/{len(todo)} {code}: {rec.get('url') or rec['status']}"[:150])
        time.sleep(0.35)
    path.write_text(json.dumps(done, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    return done


def fetch_wayback(retry=False, log=print):
    """For each dead address in the notes (deadlinks.py), the Wayback Machine's copy closest to the note's
    created date, from its availability API (archive.org/wayback/available: the address and the date are
    all that is sent). For a feed redirect, the copy's redirect is then read (not followed) for the article's
    address. Answers go to WORK/fetch/wayback.json, keyed by address; six at a time, slower when it asks."""
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    from . import deadlinks, reader

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    path = WORK / "fetch" / "wayback.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    want = {}
    for f in sorted(VAULT.iterdir()):
        if f.suffix != ".md":
            continue
        note = Note.read(f.stem)
        if not deadlinks.is_family(note):
            continue
        if reader.is_family(note):                    # the item's lines as the reader family leaves them
            r, _ = reader.extract(note)
            note = Note.parse(note.name, r.new_text) if r else note
        for u in deadlinks.wanted(note):
            want.setdefault(u, deadlinks.created(note))
    todo = [u for u in want if u not in have or (retry and have[u].get("status") not in (200,))]
    log(f"{len(want)} dead addresses; {len(todo)} not asked yet")

    def get(url, tries=5):
        for k in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and k < tries - 1:
                    time.sleep(10 * (k + 1))
                    continue
                return e.code, b""
            except Exception:
                if k < tries - 1:
                    time.sleep(5 * (k + 1))
                    continue
                return None, b""

    def ask(u):
        q = urllib.parse.urlencode({"url": u, "timestamp": want[u] or "2010"})
        status, data = get(f"https://archive.org/wayback/available?{q}")
        rec = {"status": status, "date": want[u]}
        try:
            c = json.loads(data).get("archived_snapshots", {}).get("closest") if data else None
        except ValueError:
            c = None
        if c and c.get("available") and str(c.get("status", "200"))[:1] in "23":
            rec["snapshot"] = re.sub(r"^http://", "https://", c["url"])
            rec["capture_status"] = c.get("status")
            if deadlinks.redirector(u) and str(c.get("status"))[:1] == "3":
                m = re.match(r"^https://web\.archive\.org/web/(\d+)/(.*)$", rec["snapshot"])
                if m:
                    try:
                        opener.open(urllib.request.Request(f"https://web.archive.org/web/{m.group(1)}id_/{m.group(2)}",
                                                           headers=UA), timeout=60)
                    except urllib.error.HTTPError as e:
                        loc = e.headers.get("Location", "")
                        loc = re.sub(r"^(?:https?://web\.archive\.org)?/web/\d+(?:id_)?/", "", loc)
                        if loc.startswith("http") and not deadlinks.redirector(loc):
                            rec["article"] = loc
                    except Exception:
                        pass
        return u, rec

    done = 0
    with ThreadPoolExecutor(6) as pool:
        for u, rec in pool.map(ask, todo):
            have[u] = rec
            done += 1
            if done % 100 == 0:
                path.write_text(json.dumps(have, indent=1) + "\n")
                log(f"  {done}/{len(todo)}")
    path.write_text(json.dumps(have, indent=1) + "\n")
    n = sum(1 for u in want if have.get(u, {}).get("snapshot"))
    log(f"wayback: {n} of {len(want)} addresses have a copy; {sum(1 for u in want if have.get(u, {}).get('article'))} redirects resolved")


def fetch_tweetwayback(retry=False, log=print):
    """For each tweet card headed only "<author> on Twitter" whose text X does not give (tweetheading.py), the
    Wayback Machine's copy of the tweet's page closest to the note's created date, from its availability API,
    and the tweet's text from that copy's description. Only the tweet's address and the date are sent; never
    one with your own user name. Answers go to WORK/fetch/tweetwayback.json, keyed by the tweet's number."""
    import html as html_
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    from . import deadlinks, tweetheading

    path = WORK / "fetch" / "tweetwayback.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    want = {}
    for f in sorted(VAULT.iterdir()):
        if f.suffix != ".md":
            continue
        note = Note.read(f.stem)
        if not tweetheading.is_family(note):
            continue
        w = tweetheading.wanted(note)
        if w and not deadlinks.PRIVATE.search(w[1]):
            m = re.search(r"created: (\d{4})-(\d\d)-(\d\d)", note.footer)
            want[w[0]] = (w[1], "".join(m.groups()) if m else "2015")
    todo = [t for t in want if t not in have or (retry and not have[t].get("text"))]
    log(f"{len(want)} tweets without text; {len(todo)} not asked yet")

    def get(url, tries=4):
        for k in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and k < tries - 1:
                    time.sleep(10 * (k + 1))
                    continue
                return e.code, b""
            except Exception:
                if k < tries - 1:
                    time.sleep(5 * (k + 1))
                    continue
                return None, b""

    def ask(tid):
        url, date = want[tid]
        status, data = get("https://archive.org/wayback/available?" + urllib.parse.urlencode({"url": url, "timestamp": date}))
        rec = {"status": status, "date": date}
        try:
            c = json.loads(data).get("archived_snapshots", {}).get("closest") if data else None
        except ValueError:
            c = None
        if c and c.get("available") and str(c.get("status", "200")) == "200":
            ts = c["timestamp"]
            rec["snapshot"] = re.sub(r"^http://", "https://", c["url"])
            rec["snapshot_date"] = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
            st, page = get(f"https://web.archive.org/web/{ts}id_/{url}")
            page = page.decode("utf-8", "replace")
            title = re.search(r"(?is)<title>(.*?)</title>", page)
            og = (re.search(r'<meta\s+(?:property|name)="og:description"\s+content="([^"]*)"', page)
                  or re.search(r'content="([^"]*)"\s+(?:property|name)="og:description"', page))
            if og and title and re.search(r" on (?:Twitter|X)", html_.unescape(title.group(1))):
                t = html_.unescape(og.group(1)).strip()
                if t.startswith("“") and t.endswith("”"):
                    rec["text"] = t[1:-1].strip()
        return tid, rec

    done = 0
    with ThreadPoolExecutor(4) as pool:
        for tid, rec in pool.map(ask, todo):
            have[tid] = rec
            done += 1
            if done % 50 == 0:
                path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n")
                log(f"  {done}/{len(todo)}")
    path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n")
    log(f"tweetwayback: {sum(1 for t in want if have.get(t, {}).get('text'))} of {len(want)} tweets have their text from a copy")


def _page_title(page):
    """A page's og:title, else its <title>, with its entities read."""
    import html as html_
    og = (re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', page, re.I)
          or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:title', page, re.I))
    t = re.search(r"(?is)<title[^>]*>(.*?)</title>", page)
    title = (og.group(1) if og else t.group(1) if t else "")
    return re.sub(r"\s+", " ", html_.unescape(html_.unescape(title))).strip()[:300]


def _decoded(raw, ctype=""):
    cs = re.search(r"charset=([\w-]+)", ctype) or re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000], re.I)
    enc = (cs.group(1).decode() if isinstance(cs.group(1), bytes) else cs.group(1)) if cs else "utf-8"
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def fetch_pagetitles(retry=False, log=print):
    """The title of each page whose address stands alone on a line in a note's text (addresscard.py), or is an
    old bookmark's (bookmarkcard.py): the page
    is asked of its own site, with the address alone, and only its first 300 kB is read, for its og:title or
    <title>. Addresses addresscard.askable refuses (keys, tokens, files, your own user name…) are never sent.
    Answers go to WORK/fetch/pagetitles.json, keyed by address."""
    import html as html_
    import time
    import urllib.error
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    from . import addresscard, bookmarkcard
    from .furniture import keep_as_is

    path = WORK / "fetch" / "pagetitles.json"
    have = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    want = []
    for f in sorted(VAULT.iterdir()):
        if f.suffix != ".md" or f.stem in keep_as_is():
            continue
        note = Note.read(f.stem)
        for _, u in addresscard.bare_lines(note):
            if not addresscard.search_label(u) and addresscard.askable(u):
                want.append(u)
        if bookmarkcard.wanted(note):
            want.append(bookmarkcard.wanted(note))
    want = list(dict.fromkeys(want))
    todo = [u for u in want if u not in have or (retry and not have[u].get("title"))]
    log(f"{len(want)} addresses; {len(todo)} not asked yet")

    def ask(u):
        rec = {"checked": time.strftime("%Y-%m-%d")}
        try:
            req = urllib.request.Request(u, headers={**UA, "Accept": "text/html,*/*;q=0.5"})
            with urllib.request.urlopen(req, timeout=25) as r:
                rec["status"] = r.status
                rec["final"] = r.geturl()
                ctype = r.headers.get("Content-Type", "")
                if "html" not in ctype.lower():
                    rec["type"] = ctype[:60]
                    return u, rec
                raw = r.read(300_000)
                cs = re.search(r"charset=([\w-]+)", ctype) or re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4000], re.I)
                enc = (cs.group(1).decode() if isinstance(cs.group(1), bytes) else cs.group(1)) if cs else "utf-8"
                try:
                    page = raw.decode(enc, "replace")
                except LookupError:
                    page = raw.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
            return u, rec
        except Exception as e:
            rec["status"] = None
            rec["error"] = type(e).__name__
            return u, rec
        rec["title"] = _page_title(page)
        return u, rec

    done = 0
    with ThreadPoolExecutor(6) as pool:
        for u, rec in pool.map(ask, todo):
            have[u] = rec
            done += 1
            if done % 50 == 0:
                path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                log(f"  {done}/{len(todo)}")
    path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"pagetitles: {sum(1 for u in want if have.get(u, {}).get('title'))} of {len(want)} pages gave a title")


def fetch_waybacktitles(retry=False, log=print):
    """For each old bookmark's page (bookmarkcard.py), the title of the Wayback Machine's copy closest to the
    note's created date: its availability API is given the address and the date, then the copy itself is read
    (its first 300 kB, as saved: web.archive.org/web/<when>id_/<address>). Addresses addresscard.askable
    refuses are never sent. Answers go to WORK/fetch/waybacktitles.json, keyed by address."""
    import urllib.parse
    from concurrent.futures import ThreadPoolExecutor
    from . import bookmarkcard, deadlinks

    path = WORK / "fetch" / "waybacktitles.json"
    have = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    want = {}
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            u = bookmarkcard.wanted(note)
            if u:
                want.setdefault(u, deadlinks.created(note))
    todo = [u for u in want if u not in have or (retry and not have[u].get("title"))]
    log(f"{len(want)} bookmarks; {len(todo)} not asked yet")

    def get(url, tries=4):
        for k in range(tries):
            try:
                req = urllib.request.Request(url, headers={**UA, "Accept": "text/html,*/*;q=0.5"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.status, r.read(300_000), r.headers.get("Content-Type", "")
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and k < tries - 1:
                    time.sleep(10 * (k + 1))
                    continue
                return e.code, b"", ""
            except Exception:
                if k < tries - 1:
                    time.sleep(5 * (k + 1))
                    continue
                return None, b"", ""

    def ask(u):
        rec = {"checked": TODAY}
        q = urllib.parse.urlencode({"url": u, "timestamp": want[u] or "2008"})
        status, data, _ = get(f"https://archive.org/wayback/available?{q}")
        rec["status"] = status
        try:
            c = json.loads(data).get("archived_snapshots", {}).get("closest") if data else None
        except ValueError:
            c = None
        if not (c and c.get("available") and str(c.get("status", "200")) == "200"):
            return u, rec
        m = re.match(r"^https?://web\.archive\.org/web/(\d+)/(.*)$", c["url"])
        if not m:
            return u, rec
        rec["when"] = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:8]}"
        rec["snapshot"] = f"https://web.archive.org/web/{m.group(1)}/{m.group(2)}"
        status, raw, ctype = get(f"https://web.archive.org/web/{m.group(1)}id_/{m.group(2)}")
        rec["copy_status"] = status
        if status == 200 and raw and ("html" in ctype.lower() or b"<title" in raw[:20000].lower()):
            rec["title"] = _page_title(_decoded(raw, ctype))
        return u, rec

    done = 0
    with ThreadPoolExecutor(4) as pool:
        for u, rec in pool.map(ask, todo):
            have[u] = rec
            done += 1
            if done % 25 == 0:
                path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                log(f"  {done}/{len(todo)}")
    path.write_text(json.dumps(have, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"waybacktitles: {sum(1 for u in want if have.get(u, {}).get('title'))} of {len(want)} copies gave a title")


def fetch_feedproxy(retry=False, log=print):
    """Where each Feedburner link in the notes (feedproxy.google.com/~r/…, a service long gone) led: the
    Wayback Machine's capture index is asked for captures of the link (matching on the item's id, so http and
    https copies count), and a capture of the redirect is read, not followed, for the article's address. The
    links alone are sent, to web.archive.org, one at a time and slowly, as the index asks. Answers go to
    WORK/fetch/feedproxy.json, keyed by link.

    A link whose redirect was never captured is found two other ways, when it ends with the article's own last
    part ("…/~3/<id>/some-post.html"): the note's own address, when it ends the same way; else the index's
    captures of the article's address on the feed's site, built from the patterns in WORK/fetch/feedsites.json
    (feed name → its sites' addresses, written by hand, "example.org/{y}/{m}/{slug}"), for the month the note
    was saved and those around it; a pattern with "{d}" (a day, or a part not known) asks for the captures
    under what comes before it that end the same way. Only those addresses are sent. A link that ends with
    its id alone stays as it is."""
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    from .deadlinks import PRIVATE

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    path = WORK / "fetch" / "feedproxy.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    want, notes_of = set(), {}
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            for m in re.finditer(r"https?://feedproxy\.google\.com/~r/[^\s)\]>*\"']+", f.read_text(encoding="utf-8", errors="replace")):
                if not PRIVATE.search(m.group(0)):
                    want.add(m.group(0))
                    notes_of.setdefault(m.group(0), []).append(f.stem)
    todo = [u for u in sorted(want) if u not in have or have[u].get("error") or (retry and not have[u].get("article"))]
    log(f"{len(want)} Feedburner links; {len(todo)} to ask")

    def get(url):
        for k in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
                    return r.read(), None
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503, 504) and k < 3:
                    time.sleep(20 * (k + 1))
                    continue
                return None, f"HTTP {e.code}"
            except Exception as e:
                if k < 3:
                    time.sleep(10 * (k + 1))
                    continue
                return None, type(e).__name__
        return None, "gave up"

    for n, u in enumerate(todo, 1):
        m = re.match(r"https?://(feedproxy\.google\.com/~r/[^/]+(?:/[^/~]+)?/~3/[^/]+/)", u)
        key = m.group(1) if m else re.sub(r"^https?://", "", u)
        q = urllib.parse.urlencode({"url": key, "matchType": "prefix", "output": "json", "limit": "20"})
        data, err = get(f"https://web.archive.org/cdx/search/cdx?{q}")
        rec = {"checked": time.strftime("%Y-%m-%d")}
        if err:
            rec["error"] = err
        else:
            rows = json.loads(data or b"[]")[1:]
            rec["captures"] = len(rows)
            for row in sorted(rows, key=lambda r: (str(r[4])[:1] != "3", r[1])):
                if str(row[4])[:1] != "3":
                    continue
                try:
                    opener.open(urllib.request.Request(f"https://web.archive.org/web/{row[1]}id_/{row[2]}", headers=UA), timeout=45)
                except urllib.error.HTTPError as e:
                    loc = re.sub(r"^(?:https?://web\.archive\.org)?/web/\d+(?:id_)?/", "", e.headers.get("Location", ""))
                    if loc.startswith("http") and "feedproxy.google.com" not in loc and "feeds.feedburner" not in loc:
                        rec["article"] = loc
                        rec["capture"] = row[1]
                        break
                except Exception:
                    pass
                time.sleep(2)
        have[u] = rec
        path.write_text(json.dumps(have, indent=1) + "\n")
        log(f"  {n}/{len(todo)} {'→ ' + rec['article'][:70] if rec.get('article') else rec.get('error') or str(rec.get('captures')) + ' captures'}")
        time.sleep(3)
    from urllib.parse import urlsplit
    from .sitemenus import source
    sites_file = WORK / "fetch" / "feedsites.json"
    sites = json.loads(sites_file.read_text()) if sites_file.exists() else {}

    def months(name):
        """The note's created month and those around it, most likely first: a post is saved after it appears."""
        m = re.search(r"created:? (\d{4})-(\d{2})", Note.read(name).text)
        if not m:
            return []
        y, mo = int(m.group(1)), int(m.group(2)) - 1
        return [(str(y + (mo + k) // 12), f"{(mo + k) % 12 + 1:02d}") for k in (0, -1, -2, 1, -3)]

    last = lambda url: re.sub(r"\.[a-z]{2,5}$", "", urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].lower())
    for u in sorted(want):
        rec = have.setdefault(u, {})
        m = re.match(r"https?://feedproxy\.google\.com/~r/(.+?)/~3/[^/]+/([^?#]+?)/?(?:[?#].*)?$", u)
        if rec.get("article") or not m:
            continue
        feed, slug = m.group(1), m.group(2)
        for name in notes_of.get(u, []):
            src = source(Note.read(name)) or ""
            if src and "feedproxy" not in src and last(src) == last(slug):
                rec.update(article=src, how="the note's own address")
                break
        templates = sites.get(feed, [])
        if rec.get("article") or not templates or (rec.get("slug_asked") and not retry):
            continue
        asked = set()
        for t in templates:
            for y, mo in (months(notes_of[u][0]) if "{y}" in t else [("", "")]):
                url = t.format(y=y, m=mo, slug=slug, d="\x00")
                if url in asked:
                    continue
                asked.add(url)
                params = [("url", url.split("\x00")[0]), ("output", "json"), ("limit", "50"),
                          ("fl", "original,timestamp,statuscode"), ("filter", "!statuscode:[45]..")]
                if "\x00" in url:                     # a day or a part not known: the captures under the
                    params += [("matchType", "prefix"), ("collapse", "urlkey"),        # month, by last part
                               ("filter", "original:.*/" + re.escape(slug) + "/?")]
                data, err = get(f"https://web.archive.org/cdx/search/cdx?{urllib.parse.urlencode(params)}")
                rec["slug_asked"] = time.strftime("%Y-%m-%d")
                time.sleep(2)
                if err:
                    rec["slug_error"] = err
                    continue
                rows = [r for r in json.loads(data or b"[]")[1:] if last(r[0]) == last(slug) and "?" not in r[0]]
                if rows:
                    best = min(rows, key=lambda r: (len(r[0]), r[1]))
                    rec.update(article=re.sub(r"^(https?://[^/:]+):(?:80|443)(?=/)", r"\1", best[0]), capture=best[1],
                               how="the Wayback Machine's copy of the article on its site")
                    break
            if rec.get("article"):
                break
        path.write_text(json.dumps(have, indent=1) + "\n")
        log(f"  {u[29:90]} → {rec.get('article', 'not found')[:80]} ({rec.get('how', '')})")
    path.write_text(json.dumps(have, indent=1) + "\n")
    log(f"feedproxy: {sum(1 for u in want if have.get(u, {}).get('article'))} of {len(want)} links resolved")
