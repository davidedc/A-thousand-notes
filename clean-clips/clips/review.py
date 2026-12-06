"""The review page: each changed note before and after, with what was dropped."""
import html
import re
from urllib.parse import quote as urlquote

from .common import ADDRESS, VAULT

IMG = re.compile(r"!\[([^\]]*)\]\(" + ADDRESS + r"\)")
LNK = re.compile(r"\[([^\]]*)\]\(" + ADDRESS + r"\)")


_ADDED = {}       # vault-relative path of a file not yet in the vault -> where it is now


def _src(ref, vault):
    if re.match(r"[a-z]+://", ref):
        return ref
    from urllib.parse import unquote
    if unquote(ref) in _ADDED:
        return "file://" + urlquote(_ADDED[unquote(ref)])
    return "file://" + urlquote(str(vault)) + "/" + ref


def _inline(text, vault):
    out, pos = [], 0
    for m in re.finditer(r"\[!\[[^\]]*\]\(" + ADDRESS + r"\)\]\(" + ADDRESS + r"\)|!\[[^\]]*\]\(" + ADDRESS + r"\)|\[([^\]]*)\]\(" + ADDRESS + r"\)", text):
        out.append(html.escape(text[pos:m.start()]))
        if m.group(1):
            out.append(f'<a href="{html.escape(m.group(2))}"><img src="{html.escape(_src(m.group(1), vault))}"></a>')
        elif m.group(3):
            out.append(f'<img src="{html.escape(_src(m.group(3), vault))}">')
        else:
            out.append(f'<a href="{html.escape(m.group(5))}">{html.escape(m.group(4))}</a>')
        pos = m.end()
    out.append(html.escape(text[pos:]))
    s = "".join(out)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def render(md, vault=VAULT):
    """Just enough Markdown for a note: headings, pictures, links, quotes, lists, paragraphs."""
    out = []
    for line in md.split("\n"):
        s = line.rstrip()
        if not s.strip():
            out.append('<div class="gap"></div>')
            continue
        h = re.match(r"^(#{1,6}) (.*)$", s)
        if h:
            n = min(len(h.group(1)) + 1, 6)
            out.append(f"<h{n}>{_inline(h.group(2), vault)}</h{n}>")
        elif s.startswith(">"):
            out.append(f"<blockquote>{_inline(s[1:].lstrip(), vault)}</blockquote>")
        elif s == "___":
            out.append("<hr>")
        else:
            out.append(f"<div>{_inline(s, vault)}</div>")
    return "\n".join(out)


CSS = """
body{font:14px -apple-system,Helvetica,sans-serif;margin:0;background:#f4f4f2;color:#222}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ccc;padding:8px 16px;z-index:2}
h1.page{font-size:18px;margin:0 0 4px}
.note{background:#fff;margin:14px 16px;border:1px solid #ddd;border-radius:6px}
.note>h2{font-size:14px;margin:0;padding:8px 12px;background:#eee;border-bottom:1px solid #ddd;display:flex;gap:12px}
.note>h2 .lay{color:#777;font-weight:normal}
.flags{padding:6px 12px;background:#fff7d6;border-bottom:1px solid #eed;font-size:13px}
.flags li{margin:2px 0}
.cols{display:grid;grid-template-columns:1fr 1fr}
.col{padding:8px 12px;overflow:auto;max-height:560px;font-size:13px;line-height:1.35}
.col.before{border-right:1px solid #ddd;background:#fafafa}
.col h2,.col h3,.col h4{margin:4px 0;font-size:15px}
.col img{max-width:100%;max-height:220px;vertical-align:top}
.col blockquote{margin:0;padding-left:8px;border-left:3px solid #ccc;color:#444}
.gap{height:6px}
.dropped{padding:6px 12px;border-top:1px solid #ddd;font-size:12px;color:#666}
.dropped img{height:44px;margin:2px;border:1px solid #ccc}
.label{font-size:11px;text-transform:uppercase;color:#999;letter-spacing:.05em}
nav a{margin-right:10px}
"""


def page(title, intro, items, vault=VAULT):
    """items: dicts with name, family, layout, before, after, dropped (vault-relative), notes."""
    parts = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
             f"<style>{CSS}</style></head><body><header><h1 class='page'>{html.escape(title)}</h1>{intro}</header>"]
    for it in items:
        _ADDED.update(it.get("added", {}))
        flags = "".join(f"<li>{html.escape(n)}</li>" for n in it["notes"])
        dropped = "".join(f'<img title="{html.escape(d)}" src="{html.escape(_src(urlquote(d), vault))}">'
                          for d in it["dropped"] if not d.endswith((".html", ".htm")))
        others = [d for d in it["dropped"] if d.endswith((".html", ".htm"))]
        parts.append(
            f"<section class='note' id='{html.escape(it['name'])}'><h2><span>{html.escape(it['name'])}.md</span>"
            f"<span class='lay'>{html.escape(it['family'])} · {html.escape(it['layout'])}</span></h2>"
            + (f"<ul class='flags'>{flags}</ul>" if flags else "")
            + f"<div class='cols'><div class='col before'><div class='label'>before</div>{render(it['before'], vault)}</div>"
            f"<div class='col'><div class='label'>after</div>{render(it['after'], vault)}</div></div>"
            + (f"<div class='dropped'><span class='label'>set aside ({len(it['dropped'])})</span> {dropped}"
               + (f" and {len(others)} saved page frames (.html)" if others else "") + "</div>" if it["dropped"] else "")
            + "</section>")
    parts.append("</body></html>")
    return "\n".join(parts)


def headings_page(title, intro, items):
    """A light page for a family that changes only headings: each note's heading before and after."""
    def first(t):
        return next((l[2:] for l in t.split("\n") if l.startswith("# ")), t.split("\n", 1)[0])
    rows = "".join(f"<tr><td>{html.escape(first(it['before']))}</td><td>{html.escape(first(it['after']))}</td>"
                   f"<td><small>{html.escape(it['name'])}</small></td></tr>" for it in items)
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>{html.escape(title)}</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}td{{vertical-align:top;border-bottom:1px solid #eee;"
            f"padding:4px 8px;max-width:560px}}small{{color:#888}}</style><h2>{html.escape(title)}</h2>{intro}"
            f"<table><tr><th>Heading before</th><th>After</th><th>Note</th></tr>{rows}</table>")


def lines_page(title, intro, items, rows_of):
    """A light page for a family that changes a few lines in many notes: for each note, rows_of(item) gives
    (before, after) pairs of lines ("" after for a line dropped)."""
    out = []
    for it in items:
        rows = rows_of(it)
        if not rows:
            continue
        cells = "".join(f"<tr><td>{html.escape(a)}</td><td>{html.escape(b) if b else '<i>(dropped)</i>'}</td></tr>"
                        for a, b in rows)
        out.append(f"<h3>{html.escape(it['name'])} <small>{html.escape(it['layout'])}</small></h3><table>{cells}</table>")
    return (f"<!DOCTYPE html><meta charset='utf-8'><title>{html.escape(title)}</title><style>"
            f"body{{font:14px -apple-system,sans-serif;margin:20px}}h3{{font-size:14px;margin:18px 0 4px}}small{{color:#888;"
            f"font-weight:normal}}td{{vertical-align:top;border-bottom:1px solid #eee;padding:3px 8px;max-width:620px;"
            f"word-break:break-all;font-size:13px}}</style><h2>{html.escape(title)}</h2>{intro}{''.join(out)}")
