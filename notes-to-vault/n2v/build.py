"""Dry run: build the import into the preview vault, with a report. Never writes to Apple Notes'
data, the snapshot or the real vault."""
import ctypes
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
from urllib.parse import unquote
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from . import config, detect, folder_tags, render, similar, snapshot, split, urls, vault

TZ = ZoneInfo(config.LOCAL_TZ)
MARKER = ".notes-to-vault-preview"
TWEETISH = re.compile(r"( on (Twitter|X|Threads)|on Threads)$")
_libc = ctypes.CDLL(None)


# ---------------------------------------------------------------- helpers

def when(t):
    return t.astimezone(TZ).strftime("%Y-%m-%d %H:%M")


def day(t):
    return t.astimezone(TZ).strftime("%Y-%m-%d")


def slug(title, limit=80):
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    words = re.findall(r"[A-Za-z0-9]+", s)
    out = ""
    for w in words:
        nxt = (out + "-" + w) if out else w
        if len(nxt) > limit:
            break
        out = nxt
    return out


def clean_title(t, limit=150):
    t = re.sub(r"\s+", " ", t or "").strip()
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0] + "…"
    return t


def is_process(tag):
    return tag in config.PROCESS_TAGS or tag.startswith(config.PROCESS_TAG_PREFIXES)


def clone(src, dst):
    """Copy-on-write copy (APFS clonefile): instant and takes no space; falls back to a copy."""
    if os.path.exists(dst):
        os.remove(dst)
    if _libc.clonefile(os.fsencode(src), os.fsencode(dst), 0) != 0:
        shutil.copyfile(src, dst)


def set_times(path, created, modified):
    # an mtime earlier than the birth time moves the birth time back on APFS
    c, m = created.timestamp(), modified.timestamp()
    os.utime(path, (c, c))
    os.utime(path, (m, m))


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def folder_tags_for(path, table):
    if path in table:
        return table[path]
    out, parts = [], path.split(" / ")
    for k in range(1, len(parts) + 1):
        for t in table.get(" / ".join(parts[:k]), []):
            if t not in out:
                out.append(t)
    return out


class Probe(render.AssetNamer):
    """Namer used for the first, information-only render."""
    def __init__(self):
        super().__init__("probe")


# ---------------------------------------------------------------- pieces

@dataclass
class Item:
    piece: split.Piece
    info: render.Rendered
    title: str = ""
    title_source: str = ""
    created: object = None
    modified: object = None
    folder_tags: list = field(default_factory=list)
    detect_tags: list = field(default_factory=list)
    detect_why: list = field(default_factory=list)
    derived: list = field(default_factory=list)          # (tag, score, share)
    suggested: list = field(default_factory=list)
    key: str | None = None
    target: str = ""                                    # file name (no .md) this piece ends up in
    merged_into_vault: bool = False
    siblings: list = field(default_factory=list)


def piece_times(p):
    n = p.note
    times = [n.attachments[r.attachment_id].created for r in p.runs
             if r.attachment_id in n.attachments and n.attachments[r.attachment_id].created]
    created = n.created if p.number == 1 else (min(times) if times else n.created)
    modified = n.modified if p.number == p.count else (max(times) if times else created)
    if modified < created:
        modified = created
    return created, modified


def choose_title(item):
    p, info, n = item.piece, item.info, item.piece.note
    same_as_card = bool(info.cards) and render.norm(n.title) == render.norm(info.cards[0].title or "")
    if p.number == 1 and n.title not in config.DEFAULT_TITLES and not same_as_card:
        return clean_title(n.title), "Notes title"
    if info.cards:
        a = info.cards[0]
        t = (a.title or "").strip() or (render.link_record(a.url).get("title") or "").strip()
        if t:
            if TWEETISH.search(t) and (a.summary or "").strip():
                return clean_title(t + ": " + a.summary.strip(), 120), "link title + post text"
            return clean_title(t), "link title"
    for line in info.typed_lines:
        if render.norm(line) and render.norm(line) not in {render.norm(x) for x in config.DEFAULT_TITLES}:
            return clean_title(line), "first line"
    for line in info.ocr:
        if len(line.split()) >= 2 and len(re.findall(r"[A-Za-z]", line)) >= 8:
            return clean_title(line), "text in the picture"
    if info.cards:
        return f"untitled-{urls.domain(info.cards[0].url or '') or 'link'}-{day(item.created)}", "fallback"
    if info.images:
        kind = "Screenshot" if "#screenshot" in item.detect_tags else "Photo"
        return f"{kind} {when(item.created)}", "fallback"
    return f"Note {when(item.created)}", "fallback"


def piece_terms(item):
    info = item.info
    text = " ".join(info.typed_lines + [(a.title or "") + " " + (a.summary or "") for a in info.cards] + info.ocr[:60])
    doms = sorted({urls.domain(a.url or "") for a in info.cards} - {""})
    return similar.terms(item.title, text, doms)


def primary_key(item):
    info = item.info
    if info.cards:
        return "link:" + (urls.key(info.cards[0].url) or info.cards[0].url or "")
    typed = [l for l in info.typed_lines if render.norm(l) != render.norm(item.piece.note.title)]
    if info.images and not typed:
        return "images:" + ",".join(sha1(src) for _, src in info.images)
    text = render.norm(" ".join(info.typed_lines))
    if len(text) >= 30 and not info.images and not info.other_atts:
        return "text:" + hashlib.sha1(text.encode()).hexdigest()
    return None


# ---------------------------------------------------------------- build

def load_fetched():
    """What `python3 -m n2v fetch` cached; the build itself never uses the network."""
    cache = config.WORK / "cache"
    links = cache / "links.json"
    render.NET.links = json.loads(links.read_text()) if links.exists() else {}
    render.NET.thumbs = cache / "thumbs"
    render.NET.transcripts = cache / "transcripts"


def build():
    load_fetched()
    notes = snapshot.load()
    table = folder_tags.load()
    vnotes = vault.load()
    vault_names = {v.name.lower() for v in vnotes}
    tag_counts = Counter(t for v in vnotes for t in v.tags)
    keep_tags = set(tag_counts)

    vdocs = [similar.terms(v.title, v.text, sorted({l.split("/")[0].split(":")[0] for l in v.links})) for v in vnotes]
    index = similar.Index(vdocs)
    vtags = [[t for t in v.tags if not is_process(t) and tag_counts[t] >= config.MIN_TAG_NOTES] for v in vnotes]
    by_link = defaultdict(list)
    for i, v in enumerate(vnotes):
        for k in v.links:
            by_link[k].append(i)

    in_scope = [n for n in notes if n.folder.split(" / ")[0] not in config.SKIP_FOLDERS]
    in_scope.sort(key=lambda n: (n.created, n.pk))
    skipped = Counter(n.folder for n in notes if n.folder.split(" / ")[0] in config.SKIP_FOLDERS)

    # 1. pieces, probed
    items = []
    for n in in_scope:
        pieces = split.split(n)
        group = []
        for p in pieces:
            info = render.render(p.runs, n.attachments, Probe(), keep_tags)
            it = Item(p, info)
            it.created, it.modified = piece_times(p)
            group.append(it)
        for it in group:
            it.siblings = [g for g in group if g is not it]
        items.extend(group)

    # 2. tags and titles
    stats = Counter()
    escaped = Counter()
    for it in items:
        it.folder_tags = folder_tags_for(it.piece.note.folder, table)
        site = detect.site_tags(it.info.cards)
        music, why = detect.music(it.info.cards, it.info.images,
                                  [" ".join(render.ocr_lines(a.ocr)) for a, _ in it.info.images], render.NET.links)
        dead, dead_why = detect.dead_links(it.info.cards, render.NET.links)
        phone, _mac = detect.screenshots(it.info.images)
        it.detect_tags = site + music + (["#screenshot"] if phone else []) + dead
        it.detect_why = ([f"{t}: link to {t[1:]}" for t in site] + why +
                         ([f"#screenshot: {phone} picture(s) at a phone/tablet screen size"] if phone else []) + dead_why)
        it.title, it.title_source = choose_title(it)
        stats["link cards without a stored thumbnail"] += sum(1 for a in it.info.cards if not a.previews)
        stats["  of which fetched from the web"] += sum(1 for a in it.info.cards
                                                         if not a.previews and render.link_record(a.url).get("thumb"))
        stats["attachments that could not be found"] += len(it.info.missing)
        escaped.update(it.info.escaped)
    for it in items:
        have = set(it.folder_tags + it.detect_tags)
        nb = index.nearest(piece_terms(it), config.NEIGHBOURS)
        total = sum(s for _, s in nb) or 1.0
        score = defaultdict(float)
        for j, s in nb:
            for t in vtags[j]:
                score[t] += s
        ranked = sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))
        for t, s in ranked:
            share = s / total
            if t in have:
                continue
            if s >= config.CONFIDENT_MIN_SCORE and share >= config.CONFIDENT_MIN_SHARE and len(it.derived) < config.MAX_DERIVED:
                it.derived.append((t, round(s, 2), round(share, 2)))
            elif s >= config.SUGGEST_MIN_SCORE and share >= config.SUGGEST_MIN_SHARE and len(it.suggested) < config.MAX_SUGGESTED:
                it.suggested.append((t, round(s, 2), round(share, 2)))

    # 3. duplicates: group by key; a group whose link is a vault note's own link joins that note
    groups = defaultdict(list)
    for it in items:
        it.key = primary_key(it)
        groups[it.key or f"solo:{id(it)}"].append(it)
    vault_merge = {}
    vault_maybe = []
    for k, g in groups.items():
        if not k.startswith("link:"):
            continue
        cands = by_link.get(k[5:], [])
        good = []
        for i in cands:
            v = vnotes[i]
            tn, gn = render.norm(v.title), render.norm(g[0].title)
            if len(v.links) <= 3 or tn == gn or (min(len(tn), len(gn)) >= 12 and (tn in gn or gn in tn)):
                good.append(i)
        if good:
            best = sorted(good, key=lambda i: (len(vnotes[i].links), vnotes[i].name))[0]
            vault_merge[k] = vnotes[best].name
        elif cands:
            vault_maybe.append((g[0], [vnotes[i].name for i in sorted(cands)[:3]]))

    # 4. names
    taken = set(vault_names)
    targets = {}            # group key -> name
    order = sorted(groups, key=lambda k: (groups[k][0].created, groups[k][0].piece.note.pk, groups[k][0].piece.number))
    for k in order:
        g = groups[k]
        if k in vault_merge:
            targets[k] = vault_merge[k]
            for it in g:
                it.merged_into_vault = True
        else:
            base = slug(g[0].title) or f"note-{day(g[0].created)}"
            name, n = base, 2
            while name.lower() in taken:
                name, n = f"{base}-{n}", n + 1
            taken.add(name.lower())
            targets[k] = name
        for it in g:
            it.target = targets[k]

    # 5. write. Into a staging folder in WORK, which FSNotes never watches; the finished preview
    # replaces the old one in one rename at the end, so a running FSNotes would see one folder event,
    # not one per asset folder (glushchenko/fsnotes#2058)
    if config.PREVIEW.exists() and not (config.PREVIEW / MARKER).exists():
        raise SystemExit(f"{config.PREVIEW} exists and is not a preview this tool made: not touching it")
    out = config.WORK / "preview-staging"
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    (out / MARKER).write_text("made by notes-to-vault; safe to delete\n")
    stamp = dt.datetime.fromisoformat(config.SNAPSHOT_DATE).replace(tzinfo=TZ)
    set_times(out / MARKER, stamp, stamp)
    plan = {"new_notes": [], "changed_vault_notes": [], "assets": []}
    jpeg_cache = config.WORK / "jpeg-cache"
    jpeg_cache.mkdir(exist_ok=True)

    def write_assets(assets, created, modified):
        for af in assets:
            dst = out / af.rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if af.convert == "jpeg":
                cached = jpeg_cache / (sha1(af.src) + ".jpeg")
                if not cached.exists():
                    subprocess.run(["sips", "-s", "format", "jpeg", af.src, "--out", str(cached)],
                                   check=True, capture_output=True)
                clone(cached, dst)
            else:
                clone(af.src, dst)
            set_times(dst, created, modified)
            plan["assets"].append(af.rel)
            stats["asset files"] += 1

    def provenance(it, merged_line=False):
        n = it.piece.note
        parts = [f"Imported from Apple Notes on {config.SNAPSHOT_DATE}" if not merged_line
                 else f"Also saved in Apple Notes (imported {config.SNAPSHOT_DATE})",
                 f"created {when(it.created)}", f"edited {when(it.modified)}", f'folder "{n.folder}"']
        line = " · ".join(parts)
        if it.piece.count > 1:
            others = ", ".join(f"[{s.title}]({s.target}.md)" for s in it.siblings)
            line += (f"\nSplit from the Notes note \"{n.title or 'New Note'}\" ({it.piece.number} of "
                     f"{it.piece.count}; {it.piece.reason or 'the first save'}; the others: {others})")
        if it.piece.dropped:
            line += f"\nThe same link was saved {len(it.piece.dropped) + 1} times in a row: kept once."
        return line

    def body_for(it, namer, skip_key=None):
        runs = it.piece.runs
        if skip_key:
            runs = [r for r in runs if not (r.attachment_id in it.piece.note.attachments and
                                            it.piece.note.attachments[r.attachment_id].uti == "public.url" and
                                            "link:" + (urls.key(it.piece.note.attachments[r.attachment_id].url) or "") == skip_key)]
        # the first typed line is left out only when the title repeats it in full
        drop = [it.title] + sorted(config.DEFAULT_TITLES - {""}) + [a.title for a in it.info.cards[:1] if a.title]
        return render.render(runs, it.piece.note.attachments, namer, keep_tags, drop_first_line=drop)

    into_vault = defaultdict(list)          # vault note -> [(group key, piece)], several links may lead to one note
    for k in order:
        if k in vault_merge:
            into_vault[vault_merge[k]] += [(k, it) for it in groups[k]]
    done_vault = set()
    for k in order:
        g = groups[k]
        name = targets[k]
        if k in vault_merge:
            if name in done_vault:
                continue
            done_vault.add(name)
            pairs = into_vault[name]
            g = [it for _, it in pairs]
            src = config.VAULT / f"{name}.md"
            _, _, _, _, raw = vault.read_note(src)
            existing_dir = config.VAULT / "assets" / name
            existing = sorted(os.listdir(existing_dir)) if existing_dir.is_dir() else []
            namer = render.AssetNamer(name, existing)
            parsed = vault.parse_note(raw)
            tags = list(parsed.tags)
            for it in g:
                for t in [config.IMPORT_TAG] + it.folder_tags + it.detect_tags:
                    if t not in tags:
                        tags.append(t)
            text = "\n".join(parsed.lines).rstrip()
            for gk, it in pairs:
                r = body_for(it, namer, skip_key=gk)
                write_assets(r.assets, it.created, it.modified)
                text += "\n\n___\n" + provenance(it, merged_line=True)
                if r.body.strip():
                    text += "\n\n" + r.body
            text = vault.compose(text.split("\n"), tags)
            # the vault note's own pictures, copied so the preview shows the whole note
            if existing_dir.is_dir():
                (out / "assets" / name).mkdir(parents=True, exist_ok=True)
                for f in existing:
                    if os.path.isfile(existing_dir / f):
                        clone(existing_dir / f, out / "assets" / name / f)
            dst = out / f"{name}.md"
            dst.write_text(text, encoding="utf-8")
            st = os.stat(src)
            os.utime(dst, (st.st_mtime, st.st_mtime))
            plan["changed_vault_notes"].append({"name": name, "sha1_before": sha1(src),
                                                "new_assets": [a for a in plan["assets"] if a.startswith(f"assets/{name}/")
                                                               and a.split("/")[-1] not in existing]})
            stats["vault notes merged into"] += 1
            stats["pieces merged into vault notes"] += len(g)
            continue

        base = g[0]
        namer = render.AssetNamer(name)
        r = body_for(base, namer)
        write_assets(r.assets, base.created, base.modified)
        tags = [config.IMPORT_TAG]
        for it in g:
            for t in it.folder_tags + it.detect_tags + [d[0] for d in it.derived]:
                if t not in tags:
                    tags.append(t)
        sugg = []
        for it in g:
            for t, _, _ in it.suggested:
                if t not in tags and t not in sugg:
                    sugg.append(t)
        # FSNotes layout: title first (FSNotes shows the first line as the title and the next lines
        # as the preview), where-it-came-from at the end, then suggested tags, then the tags
        text = f"# {base.title}" + (f"\n\n{r.body}" if r.body.strip() else "")
        created, modified = base.created, base.modified
        for it in g[1:]:
            r2 = body_for(it, namer, skip_key=k if k.startswith("link:") else None)
            text += "\n\n___\n" + provenance(it, merged_line=True).replace(
                f"Also saved in Apple Notes (imported {config.SNAPSHOT_DATE})", "Also saved in Apple Notes")
            # a copy with the same pictures or text adds only its provenance line, so none of its files
            if r2.body.strip() and not k.startswith(("images:", "text:")):
                write_assets(r2.assets, it.created, it.modified)
                text += "\n\n" + r2.body
            modified = max(modified, it.modified)
            stats["duplicates merged within Notes"] += 1
        text = text.rstrip() + "\n\n___\n" + provenance(base)
        text = vault.compose(text.split("\n"), tags, sugg)
        dst = out / f"{name}.md"
        dst.write_text(text, encoding="utf-8")
        set_times(dst, created, modified)
        plan["new_notes"].append(name)
        stats["new notes"] += 1

    # 6. one index note per Notes folder
    by_folder = defaultdict(list)
    for it in items:
        by_folder[it.piece.note.folder].append(it)
    for folder in sorted(by_folder):
        its = sorted(by_folder[folder], key=lambda i: (i.created, i.piece.note.pk, i.piece.number))
        base = "Apple-Notes-folder-" + (slug(folder) or "untitled")
        name, n = base, 2
        while name.lower() in taken:
            name, n = f"{base}-{n}", n + 1
        taken.add(name.lower())
        seen, lines = set(), []
        for it in its:
            if it.target in seen:
                continue
            seen.add(it.target)
            lines.append(f"- [{it.title}]({it.target}.md) · {day(it.created)}")
        tags = [config.IMPORT_TAG] + folder_tags_for(folder, table)
        text = vault.compose(
            [f"# Apple Notes folder \"{folder}\"", ""] + lines +
            ["", "___", f"Imported from Apple Notes on {config.SNAPSHOT_DATE} · {len(its)} notes from this folder, oldest first"],
            tags)
        dst = out / f"{name}.md"
        dst.write_text(text, encoding="utf-8")
        set_times(dst, its[0].created, its[-1].modified)
        plan["new_notes"].append(name)
        stats["folder index notes"] += 1

    # 7. checks
    problems = []
    md_files = sorted(p for p in os.listdir(out) if p.endswith(".md"))
    assets_by_note = defaultdict(list)
    for rel in plan["assets"]:
        assets_by_note[rel.split("/")[1]].append(rel)
    for f in md_files:
        text = (out / f).read_text(encoding="utf-8")
        for ref in re.findall(r"\]\((assets/[^)\s]+)\)", text):
            ref = unquote(ref)
            if not (out / ref).is_file():
                if (config.VAULT / ref).parent.is_dir() and not (config.VAULT / ref).exists():
                    stats["picture links already broken in the vault notes merged into"] += 1
                else:
                    problems.append(f"{f}: missing {ref}")
        linked = {unquote(r) for r in re.findall(r"\]\((assets/[^)\s]+)\)", text)}
        for rel in assets_by_note.get(f[:-3], ()):
            if rel not in linked:
                problems.append(f"{f}: {rel} is copied but not linked")
        if not text.startswith("# ") and f[:-3] not in {c["name"] for c in plan["changed_vault_notes"]}:
            problems.append(f"{f}: does not start with its title")
        p = vault.parse_note(text)
        if p.layout != "end":
            problems.append(f"{f}: tags not on the last line")
    accounted = sum(1 for it in items if it.target)
    if accounted != len(items):
        problems.append(f"{len(items) - accounted} pieces have no note")

    write_report(items, groups, targets, vault_merge, vault_maybe, stats, problems, skipped, in_scope, md_files, escaped)
    # fingerprints of what apply will copy, so apply can refuse a preview edited since (e.g. in FSNotes)
    plan["fingerprints"] = {}
    for name in plan["new_notes"] + [c["name"] for c in plan["changed_vault_notes"]]:
        plan["fingerprints"][f"{name}.md"] = sha1(out / f"{name}.md")
    for rel in plan["assets"]:
        plan["fingerprints"][rel] = os.path.getsize(out / rel)
    plan_path = config.WORK / "plan.json"
    plan_path.write_text(json.dumps(plan, indent=1, sort_keys=True) + "\n")
    old = config.WORK / "preview-old"
    if old.exists():
        shutil.rmtree(old)
    if config.PREVIEW.exists():
        os.rename(config.PREVIEW, old)
    os.rename(out, config.PREVIEW)
    if old.exists():
        shutil.rmtree(old)
    return stats, problems


# ---------------------------------------------------------------- report

def link_summary():
    if not render.NET.links:
        return "not yet: run `python3 -m n2v fetch`"
    c = Counter(r.get("state", "?") for r in render.NET.links.values())
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + f" (checked {max(r.get('checked', '') for r in render.NET.links.values())})"


def md_link(name, title):
    t = title.replace("]", "\\]").replace("|", "\\|")
    return f"[{t}](../notes-vault-preview/{name}.md)"


def write_report(items, groups, targets, vault_merge, vault_maybe, stats, problems, skipped, in_scope, md_files, escaped):
    L = []
    add = L.append
    add(f"# Apple Notes import: dry-run report (snapshot {config.SNAPSHOT_DATE})\n")
    add("Made by notes-to-vault. Nothing in Apple Notes or the vault was changed. "
        "The notes are in `~/Desktop/notes/notes-vault-preview/`; every note's tags with reasons are in `tags.tsv` next to this report.\n")
    add("## Counts\n")
    split_notes = {it.piece.note.pk for it in items if it.piece.count > 1}
    rows = [("Notes in scope", len(in_scope)),
            ("Skipped folders", ", ".join(f"{k} ({v})" for k, v in sorted(skipped.items()))),
            ("Notes split", f"{len(split_notes)} → {sum(1 for it in items if it.piece.count > 1)} pieces"),
            ("Pieces (in-scope notes after splitting)", len(items)),
            ("New notes written", stats["new notes"]),
            ("Duplicates merged within Notes", stats["duplicates merged within Notes"]),
            ("Pieces merged into existing vault notes", f"{stats['pieces merged into vault notes']} into {stats['vault notes merged into']} notes"),
            ("Folder index notes", stats["folder index notes"]),
            ("Asset files", stats["asset files"]),
            ("Link cards Notes kept no thumbnail for", stats["link cards without a stored thumbnail"]),
            ("… of which got one from the web (fetch)", stats["  of which fetched from the web"]),
            ("Attachments that could not be found", stats["attachments that could not be found"]),
            ("Picture links already broken in vault notes merged into", stats["picture links already broken in the vault notes merged into"]),
            ("Links checked (fetch)", link_summary()),
            ("Files in the preview", len(md_files)),
            ("Problems found by the checks", len(problems))]
    add("| | |\n|---|---|")
    for k, v in rows:
        add(f"| {k} | {v} |")
    add("")
    if problems:
        add("## Problems\n")
        for p in problems[:200]:
            add(f"- {p}")
        add("")

    add("## Splits\n")
    add("Each line: the Notes note, then the notes it became and why each new piece starts where it does.\n")
    seen = set()
    for it in items:
        n = it.piece.note
        if it.piece.count < 2 or n.pk in seen:
            continue
        seen.add(n.pk)
        parts = [i for i in items if i.piece.note.pk == n.pk]
        add(f"- **{n.title or 'New Note'}** ({n.folder}, {day(n.created)})")
        for p in parts:
            add(f"    - {p.piece.number}. {md_link(p.target, p.title)}" + (f" — {p.piece.reason}" if p.piece.reason else ""))
    add("")

    add("## Duplicates\n")
    add("### Merged into an existing vault note\n")
    for k in sorted(vault_merge, key=lambda k: vault_merge[k]):
        g = groups[k]
        add(f"- {md_link(vault_merge[k], vault_merge[k])} ← " + "; ".join(f"\"{it.title}\" ({it.piece.note.folder}, {day(it.created)})" for it in g))
    add("\n### Merged within Notes (the same link, pictures or text saved more than once)\n")
    for k in sorted(groups, key=lambda k: targets[k]):
        g = groups[k]
        if len(g) > 1 and k not in vault_merge:
            add(f"- {md_link(targets[k], g[0].title)} ← {len(g)} saves: " + "; ".join(f"{it.piece.note.folder} {day(it.created)}" for it in g))
    add("\n### Same link as a vault note, not merged (the vault note is a long page that only mentions it)\n")
    for it, names in vault_maybe:
        add(f"- {md_link(it.target, it.title)} — link also in: " + ", ".join(names))
    add("")

    add("## Titles made up\n")
    src = Counter(it.title_source for it in items)
    add(", ".join(f"{k}: {v}" for k, v in src.most_common()) + "\n")
    for it in items:
        if it.title_source not in ("Notes title",):
            add(f"- {md_link(it.target, it.title)} — {it.title_source} (Notes title: \"{it.piece.note.title or '—'}\")")
    add("")

    add("## Tags\n")
    tc, dc, sc = Counter(), Counter(), Counter()
    for it in items:
        tc.update(it.folder_tags)
        tc.update(it.detect_tags)
        dc.update(t for t, _, _ in it.derived)
        sc.update(t for t, _, _ in it.suggested)
    add("| Tag | From folders/detection | Derived (on the tags line) | Suggested (no #) |\n|---|---:|---:|---:|")
    for t in sorted(set(tc) | set(dc) | set(sc), key=lambda t: (-(tc[t] + dc[t] + sc[t]), t)):
        add(f"| {t} | {tc[t] or ''} | {dc[t] or ''} | {sc[t] or ''} |")
    add("")

    add("## Dead links\n")
    add("A link is dead when its page answers 404/410, its domain no longer exists, or YouTube/X says the "
        "video/post is gone. Other failures (403, 429, timeouts) count as unknown and are never marked dead. "
        "Notes whose link card is dead get `#deadLink`, and an archived copy is linked when the Wayback Machine has one.\n")
    for it in items:
        dw = [w for w in it.detect_why if w.startswith("#deadLink")]
        if dw:
            add(f"- {md_link(it.target, it.title)} — " + "; ".join(w[len('#deadLink: '):] for w in dw))
    add("")

    add("## Hashtags in typed text made literal\n")
    add("A `#word` in a note's text becomes an FSNotes tag, so each was written as `\\#word` (it still shows as #word). "
        "Hashtags that are already vault tags were left as tags.\n")
    add(", ".join(f"`{t}` ({n})" for t, n in sorted(escaped.items(), key=lambda kv: (-kv[1], kv[0]))) + "\n")

    add("## Music, Shazam and screenshots\n")
    for it in items:
        why = [w for w in it.detect_why if not w.startswith(("#youtube", "#github", "#twitter"))]
        if why:
            add(f"- {md_link(it.target, it.title)} — " + "; ".join(why))
    add("")

    with open(config.WORK / "report.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    with open(config.WORK / "tags.tsv", "w", encoding="utf-8") as fh:
        fh.write("note\ttitle\tNotes folder\tfolder tags\tdetected\twhy detected\tderived (score, share)\tsuggested (score, share)\n")
        for it in items:
            fh.write("\t".join([it.target, it.title.replace("\t", " "), it.piece.note.folder, " ".join(it.folder_tags),
                                " ".join(it.detect_tags), "; ".join(it.detect_why),
                                " ".join(f"{t}({s},{sh})" for t, s, sh in it.derived),
                                " ".join(f"{t}({s},{sh})" for t, s, sh in it.suggested)]) + "\n")


if __name__ == "__main__":
    s, p = build()
    print(dict(sorted(s.items())), "problems:", len(p))
