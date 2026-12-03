"""Canonical keys for links, so the same page saved twice (http/https, www, m., tracking
parameters, youtu.be vs youtube.com, twitter.com vs x.com) is recognised as one."""
import re
from urllib.parse import urlsplit, parse_qsl, urlencode

DROP_PARAMS = re.compile(r"^(utm_.*|fbclid|gclid|igshid|si|feature|ref|ref_src|ref_url|s|t|context|pp|ab_channel|app)$")


def domain(url):
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:
        return ""
    return re.sub(r"^(www\d?|m|mobile)\.", "", host.lower())


def youtube_id(url):
    try:
        u = urlsplit(url)
    except ValueError:
        return None
    host = domain(url)
    if host == "youtu.be":
        return u.path.strip("/").split("/")[0] or None
    if host.endswith("youtube.com") or host == "youtube-nocookie.com":
        q = dict(parse_qsl(u.query))
        if "v" in q:
            return q["v"]
        m = re.match(r"^/(shorts|embed|live|v)/([^/?#]+)", u.path)
        if m:
            return m.group(2)
    return None


def key(url):
    """A canonical string for 'the same page'."""
    if not url:
        return None
    url = url.strip()
    yid = youtube_id(url)
    if yid:
        return "youtube:" + yid
    try:
        u = urlsplit(url)
    except ValueError:
        return url
    host = domain(url)
    if host in ("twitter.com", "x.com", "mobile.twitter.com"):
        m = re.search(r"/status(?:es)?/(\d+)", u.path)
        if m:
            return "x:" + m.group(1)
        host = "x.com"
    if host in ("threads.net", "threads.com"):
        host = "threads.com"
    q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not DROP_PARAMS.match(k)]
    path = u.path.rstrip("/") or ""
    return f"{host}{path}" + (f"?{urlencode(sorted(q))}" if q else "")


URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
