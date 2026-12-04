"""Dry run: work out every change, write the changed notes to WORK/preview/, the plan to
WORK/plan.json, and a review page per family to WORK/review-<family>.html. The vault is only read."""
import json
import os
import shutil
from collections import Counter

from . import dupes, notetweet, review, tidy, twitter, youtube
from .common import FOOTER_SEP, LINK, PICTURE, TAG_LINE, VAULT, WORK, Note, picture_path, picture_ref, sha1

FAMILIES = {"youtube": youtube, "twitter": twitter, "notetweet": notetweet, "tidy": tidy}


def check(note, r):
    """What must hold for any cleaned note; a note that fails is left as it is."""
    problems = []
    old_footer = note.footer.rstrip("\n")
    new = r.new_text
    if FOOTER_SEP not in new:
        return ["no footer"]
    new_body, new_footer = new.rsplit(FOOTER_SEP, 1)
    old_dates, new_dates = old_footer.rsplit("\n", 1)[0], new_footer.rstrip("\n").rsplit("\n", 1)[0]
    if TAG_LINE.match(old_footer.rsplit("\n", 1)[-1]) and old_dates != new_dates:
        problems.append("footer changed")
    if not TAG_LINE.match(old_footer.rsplit("\n", 1)[-1]) and not new_footer.startswith(old_footer):
        problems.append("footer changed")
    if not set(note.tags()) <= set(new_footer.split()):
        problems.append("a tag was lost")
    for ref in PICTURE.findall(note.text):
        rel = picture_path(ref)
        if rel and picture_ref(rel) not in new and ref not in new and rel not in r.dropped_pictures:
            problems.append(f"picture neither kept nor dropped: {rel}")
    added = {rel for _, rel in r.added}
    for src, rel in r.added:
        if (VAULT / rel).exists():
            problems.append(f"would overwrite {rel}")
        if not os.path.isfile(src):
            problems.append(f"fetched file missing: {src}")
    for ref in PICTURE.findall(new):
        rel = picture_path(ref)
        if rel and not (VAULT / rel).is_file() and rel not in added:
            problems.append(f"links a missing file: {rel}")
    for t in r.dropped_text:                         # your text: must be in the new note, word for word
        if t not in new:
            problems.append(f"text lost: {t[:60]}")
    return problems


def build_dupes(notes, plan, linked_by, stats, log):
    items = []
    prev = WORK / "preview"
    for base, new, added, removed, flags, group in dupes.build_plan(notes, log):
        out = prev / f"{base}.md"
        out.write_text(new, encoding="utf-8")
        plan["notes"][base] = {"family": "dupes", "layout": f"{len(group)} notes", "sha1_before": sha1(VAULT / f"{base}.md"),
                               "sha1_after": sha1(out), "set_aside": [], "notes": flags,
                               "add": [{"src": src, "rel": rel, "sha1": sha1(src)} for src, rel in added]}
        aside = []
        for n in removed:
            files = sorted(f"assets/{n}/{f}" for f in os.listdir(VAULT / "assets" / n)) if (VAULT / "assets" / n).is_dir() else []
            files = [f for f in files if (VAULT / f).is_file() and not (linked_by.get(f, set()) - {n})]
            plan["notes"][n] = {"family": "dupes", "layout": f"merged into {base}", "remove": True,
                                "sha1_before": sha1(VAULT / f"{n}.md"), "sha1_after": None, "set_aside": files,
                                "notes": [], "add": []}
            aside += files
        before = notes[base].text + "".join(f"\n\n---\n\n**Merged in, then set aside: {n}.md**\n\n{notes[n].text}"
                                            for n in removed)
        items.append({"name": base, "family": "dupes", "layout": f"{len(group)} notes", "before": before,
                      "after": new, "dropped": aside, "notes": flags, "added": {rel: src for src, rel in added}})
        stats["dupes: groups merged"] += 1
        stats["dupes: notes merged away"] += len(removed)
        stats["dupes: files set aside"] += len(aside)
    intro = (f"<p>{len(items)} groups of notes that are cards of the same tweet; each is merged into the note "
             f"on the left, and the others are set aside with their files (moved out of the vault on apply, "
             f"not deleted). Nothing in the vault has changed yet.</p>")
    (WORK / "review-dupes.html").write_text(review.page("Clean clips: duplicate tweets", intro, items), encoding="utf-8")


def build(families=None, log=print):
    families = families or list(FAMILIES)
    prev = WORK / "preview"
    if prev.exists():
        shutil.rmtree(prev)
    prev.mkdir(parents=True)
    plan = {"vault": str(VAULT), "notes": {}}
    stats = Counter()
    claimed = set()
    notes = {f[:-3]: Note.read(f[:-3]) for f in sorted(os.listdir(VAULT)) if f.endswith(".md")}
    linked_by = {}                                   # vault-relative file -> notes linking it
    for name, note in notes.items():
        for ref in PICTURE.findall(note.text) + [u for _, u in LINK.findall(note.text)]:
            rel = picture_path(ref)
            if rel and rel.startswith("assets/"):
                linked_by.setdefault(rel, set()).add(name)
    for fam in families:
        if fam == "dupes":
            build_dupes(notes, plan, linked_by, stats, log)
            continue
        mod = FAMILIES[fam]
        items = []
        for name, note in notes.items():
            f = f"{name}.md"
            if name in claimed:
                continue
            if not mod.is_family(note):
                continue
            r, why = mod.extract(note)
            if r is None:
                if why != "nothing to tidy":
                    stats[f"{fam}: left as it is ({why})"] += 1
                continue
            problems = check(note, r)
            if problems:
                stats[f"{fam}: left as it is (failed a check)"] += 1
                log(f"  {name}: " + "; ".join(problems[:3]))
                continue
            claimed.add(name)
            stats[f"{fam}: changed ({r.layout})"] += 1
            # set aside only this note's own files that no note links any more
            dropped = sorted({d for d in r.dropped_pictures
                              if d.startswith(f"assets/{name}/") and (VAULT / d).is_file()
                              and d not in r.kept_pictures and picture_ref(d) not in r.new_text
                              and not (linked_by.get(d, set()) - {name})})
            out = prev / f
            out.write_text(r.new_text, encoding="utf-8")
            plan["notes"][name] = {"family": fam, "layout": r.layout, "sha1_before": sha1(VAULT / f),
                                   "sha1_after": sha1(out), "set_aside": dropped, "notes": r.notes,
                                   "add": [{"src": src, "rel": rel, "sha1": sha1(src)} for src, rel in r.added]}
            items.append({"name": name, "family": fam, "layout": r.layout, "before": note.text,
                          "after": r.new_text, "dropped": dropped, "notes": r.notes,
                          "added": {rel: src for src, rel in r.added}})
        n_files = sum(len(i["dropped"]) for i in items)
        intro = (f"<p>{len(items)} notes change; {n_files} files they no longer link are set aside "
                 f"(moved out of the vault on apply, not deleted). Yellow lines: things to look at. "
                 f"Nothing in the vault has changed yet.</p>")
        flagged = [i for i in items if i["notes"]]
        items = flagged + [i for i in items if not i["notes"]]
        page = mod.review_page(items, intro) if hasattr(mod, "review_page") else review.page(f"Clean clips: {fam}", intro, items)
        (WORK / f"review-{fam}.html").write_text(page, encoding="utf-8")
        stats[f"{fam}: files set aside"] = n_files
    (WORK / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return stats
