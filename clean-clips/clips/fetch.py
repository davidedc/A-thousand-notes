"""Ask YouTube for the title, channel and thumbnail of the videos whose card needs them (no picture in
the clip, or no clear title): `python3 -m clips fetch youtube`. Results go to WORK/fetch/youtube.json and
the thumbnails to WORK/fetch/youtube/<id>.jpg; the build reads them from there, so it stays offline.

Only the video's address is sent (YouTube's oEmbed service, then i.ytimg.com for the picture), with a
generic user agent and no cookies. A video already fetched is not asked for again; --retry asks again
for those that failed for a reason other than "not found"."""
import json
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
    for f in sorted(VAULT.iterdir()):
        if f.suffix == ".md":
            note = Note.read(f.stem)
            if youtube.is_family(note):
                youtube.extract(note)                   # fills youtube.WANTS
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
