"""Dry run: work out every change, write the changed notes to WORK/preview/, the plan to
WORK/plan.json, and a review page per family to WORK/review-<family>.html. The vault is only read."""
import json
import os
import re
import shutil
from collections import Counter

from . import (addresscard, addresses, amazon, anchormarks, ampersands, autolinks, bookmarkcard, boldheadings, bullets, consent, copyright, deadlinks, described, dupes, firstline, footers, fullheading, furniture, googlesearch, headinglink,
               emptyheadings, emptylinks, emptyrows, excerptcard, mastodon, mobilelinks, pagechrome, stackexchange, footnotes, headingtwice, htmlfix, imdb, leftovers, licences, linkcard, notetweet, oldfiles, reader, retitle, review, related, repeats, rules, series, shortlinks,
               quoteedges, signatures, sitemenus, sitename, tags, tco, tidy, twice, tweetheading, twitter, urlheading, vimeo, youtube, ytcard, ytheading,
               reddit, wikichrome, postnav, searchtitle, githubchrome, listnumbers, lonedots, paraheadings, entities,
               taglinks, commentstubs, invisibles, proxylinks, boldruns, pagebits, garbled, copyrights,
               textbullets, selflinks, iconglyphs, googleextras, avatars, emptyheads, evernotelinks, picturetwice, sourceurls, picturenames)
from .common import FOOTER_SEP, LINK, PICTURE, TAG_LINE, VAULT, WORK, Note, picture_path, picture_ref, sha1

FAMILIES = {"youtube": youtube, "twitter": twitter, "notetweet": notetweet, "tidy": tidy, "imdb": imdb, "vimeo": vimeo, "furniture": furniture,
            "consent": consent, "signatures": signatures, "reader": reader, "described": described,
            "urlheading": urlheading, "ytheading": ytheading, "htmlfix": htmlfix, "tco": tco, "shortlinks": shortlinks,
            "deadlinks": deadlinks, "firstline": firstline, "sitename": sitename, "headingtwice": headingtwice,
            "linkcard": linkcard, "tags": tags, "googlesearch": googlesearch, "fullheading": fullheading,
            "ytcard": ytcard, "headinglink": headinglink, "rules": rules, "oldfiles": oldfiles, "footers": footers,
            "tweetheading": tweetheading, "retitle": retitle, "ampersands": ampersands, "leftovers": leftovers,
            "sitemenus": sitemenus, "addresscard": addresscard, "emptylinks": emptylinks, "addresses": addresses,
            "related": related, "copyright": copyright, "licences": licences, "bullets": bullets,
            "twice": twice, "footnotes": footnotes, "anchormarks": anchormarks, "emptyheadings": emptyheadings,
            "repeats": repeats, "excerptcard": excerptcard, "mobilelinks": mobilelinks, "stackexchange": stackexchange,
            "mastodon": mastodon, "pagechrome": pagechrome, "boldheadings": boldheadings, "emptyrows": emptyrows,
            "bookmarkcard": bookmarkcard, "amazon": amazon, "autolinks": autolinks, "quoteedges": quoteedges,
            "reddit": reddit, "wikichrome": wikichrome, "postnav": postnav, "searchtitle": searchtitle,
            "githubchrome": githubchrome, "listnumbers": listnumbers, "lonedots": lonedots,
            "paraheadings": paraheadings, "entities": entities, "taglinks": taglinks, "commentstubs": commentstubs,
            "invisibles": invisibles, "proxylinks": proxylinks, "boldruns": boldruns, "pagebits": pagebits,
            "garbled": garbled, "copyrights": copyrights, "textbullets": textbullets, "selflinks": selflinks,
            "iconglyphs": iconglyphs, "googleextras": googleextras, "avatars": avatars, "emptyheads": emptyheads,
            "evernotelinks": evernotelinks, "picturetwice": picturetwice,
            "sourceurls": sourceurls, "picturenames": picturenames}
# A build runs the families named, in the order named; a note one family changed is handed to the next as it
# left it, so one note can be cleaned by several (its plan entry says "reader+deadlinks"). Dupes families
# go first: a note they merge or set aside is not handed on.


def check(note, r, known=()):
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
    if not {r.retagged.get(t, t) for t in note.tags()} <= set(new_footer.split()):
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
        if rel and not (VAULT / rel).is_file() and rel not in added and rel not in known:
            problems.append(f"links a missing file: {rel}")
    for t in r.dropped_text:                         # your text: must be in the new note, word for word
        if t not in new:
            problems.append(f"text lost: {t[:60]}")
    return problems


DUPES = ("dupes", "pagedupes", "carddupes", "exactdupes", "series", "bookmarkdupes", "copydupes")


def linkers_of(notes, name):
    """The notes that link note `name` by its file name."""
    rx = re.compile(r"\]\(" + re.escape(name) + r"\.md\)")
    return [n for n, note in notes.items() if n != name and rx.search(note.text)]


def build_dupes(notes, plan, linked_by, stats, log, fam="dupes"):
    items = []
    prev = WORK / "preview"
    grouping = {"pagedupes": dupes.page_groups, "carddupes": dupes.card_groups,
                "exactdupes": dupes.exact_groups, "bookmarkdupes": dupes.bookmark_groups,
                "copydupes": dupes.copy_groups}.get(fam, dupes.groups)
    planned = series.build_plan(notes, log) if fam == "series" else dupes.build_plan(notes, log, grouping)
    for base, new, added, removed, flags, group in planned:
        if base in plan["notes"] or any(n in plan["notes"] for n in removed):
            continue                                 # a note another family of this build changes
        out = prev / f"{base}.md"
        out.write_text(new, encoding="utf-8")
        plan["notes"][base] = {"family": fam, "layout": f"{len(group)} notes", "sha1_before": sha1(VAULT / f"{base}.md"),
                               "sha1_after": sha1(out), "set_aside": [], "notes": flags,
                               "add": [{"src": src, "rel": rel, "sha1": sha1(src)} for src, rel in added],
                               **({"rename": True} if fam == "series" else {})}
        aside = []
        for n in removed:
            files = sorted(f"assets/{n}/{f}" for f in os.listdir(VAULT / "assets" / n)) if (VAULT / "assets" / n).is_dir() else []
            files = [f for f in files if (VAULT / f).is_file() and not (linked_by.get(f, set()) - {n})]
            plan["notes"][n] = {"family": fam, "layout": f"merged into {base}", "remove": True,
                                "sha1_before": sha1(VAULT / f"{n}.md"), "sha1_after": None, "set_aside": files,
                                "notes": [], "add": []}
            aside += files
        for linker in sorted({l for n in removed for l in linkers_of(notes, n)} - set(group)):
            earlier = plan["notes"].get(linker)
            if earlier and earlier["layout"] != "links pointed at the note kept":
                continue                             # a note another step of this build changes or sets aside
            out_l = prev / f"{linker}.md"
            start = out_l.read_text(encoding="utf-8") if earlier else notes[linker].text    # an index linking
            text = start                                                                     # several groups
            for n in removed:
                text = re.sub(r"\]\(" + re.escape(n) + r"\.md\)", f"]({base}.md)", text)
            if text == start:
                continue
            out_l.write_text(text, encoding="utf-8")
            said = f"links to {', '.join(removed)} → {base}"
            plan["notes"][linker] = {"family": fam, "layout": "links pointed at the note kept",
                                     "sha1_before": sha1(VAULT / f"{linker}.md"), "sha1_after": sha1(out_l),
                                     "set_aside": [], "notes": (earlier["notes"] if earlier else []) + [said], "add": []}
            items = [i for i in items if i["name"] != linker]
            items.append({"name": linker, "family": fam, "layout": "links pointed at the note kept",
                          "before": notes[linker].text, "after": text, "dropped": [], "notes": [], "added": {}})
            if not earlier:
                stats[f"{fam}: linking notes relinked"] += 1
        before = notes[base].text + "".join(f"\n\n---\n\n**Merged in, then set aside: {n}.md**\n\n{notes[n].text}"
                                            for n in removed)
        items.append({"name": base, "family": fam, "layout": f"{len(group)} notes", "before": before,
                      "after": new, "dropped": aside, "notes": flags, "added": {rel: src for src, rel in added}})
        stats[f"{fam}: groups merged"] += 1
        stats[f"{fam}: notes merged away"] += len(removed)
        stats[f"{fam}: files set aside"] += len(aside)
    what = {"series": "pictures saved one by one under the same heading",
            "pagedupes": "clips of the same page with the same text and pictures",
            "exactdupes": "the same note twice (same heading, same text)",
            "bookmarkdupes": "the same page bookmarked more than once",
            "carddupes": "a single card of the same page"}.get(fam, "cards of the same tweet")
    intro = (f"<p>{len(items)} groups of notes that are {what}; each is merged into the note "
             f"on the left, and the others are set aside with their files (moved out of the vault on apply, "
             f"not deleted). Nothing in the vault has changed yet.</p>")
    title = {"series": "Clean clips: picture series made galleries", "pagedupes": "Clean clips: pages clipped twice", "carddupes": "Clean clips: the same link saved twice",
             "exactdupes": "Clean clips: the same note twice",
             "bookmarkdupes": "Clean clips: the same bookmark saved again"}.get(
        fam, "Clean clips: duplicate tweets")
    (WORK / f"review-{fam}.html").write_text(review.page(title, intro, items), encoding="utf-8")


EMPTY_HEADING = re.compile(r"^(?:untitled(?: note| quick note)?(?: \d+)?|new note|note(?: \d{4}-\d\d-\d\d \d\d:\d\d)?)$", re.I)


def build_empty(notes, plan, linked_by, stats, log):
    """empty: notes with nothing in them, under a heading that says nothing ("Untitled", "New Note", "Note", an
    Apple Notes date such as "Note 2020-01-31 09:15"), are
    set aside like a merged duplicate (moved out of the vault on apply, not deleted). One that another note
    links is left."""
    items = []
    for name, note in notes.items():
        if name in plan["notes"] or not EMPTY_HEADING.match(note.heading.strip()):
            continue
        if any(l.strip() for l in note.body_lines()):
            continue
        if linkers_of(notes, name):
            stats["empty: left as it is (another note links it)"] += 1
            continue
        d = VAULT / "assets" / name
        files = sorted(f"assets/{name}/{f}" for f in os.listdir(d)) if d.is_dir() else []
        plan["notes"][name] = {"family": "empty", "layout": "set aside: nothing in it", "remove": True,
                               "sha1_before": sha1(VAULT / f"{name}.md"), "sha1_after": None, "set_aside": files,
                               "notes": [], "add": []}
        items.append({"name": name, "family": "empty", "layout": "set aside: nothing in it", "before": note.text,
                      "after": "(set aside)", "dropped": files, "notes": [], "added": {}})
        stats["empty: notes set aside"] += 1
    intro = (f"<p>{len(items)} notes with nothing in them under a heading that says nothing; each is set aside "
             f"(moved out of the vault on apply, not deleted). Nothing in the vault has changed yet.</p>")
    (WORK / "review-empty.html").write_text(review.page("Clean clips: empty notes", intro, items), encoding="utf-8")


DEAD_LINE = re.compile(r"^(?:\*\*\[(?:[^\]\\]|\\.)*\]\(https?://[^)\s]+\)\*\*.*|\*This link no longer works .*\*|<?https?://\S+>?)$")


def build_deadcards(notes, plan, linked_by, stats, log):
    """deadcards: tweet bookmarks whose tweet is gone and that hold nothing else: a note tagged #deadLink whose
    text is only its card, labelled with no more than "<author> on Twitter", and the line saying the link no
    longer works, with no picture and no line of its own owner's. Each is set aside like a merged duplicate
    (moved out of the vault on apply, not deleted). A dead video's card stays (its title can be looked for
    elsewhere), and so does one another note links, or that keep-as-is.txt lists."""
    from .furniture import keep_as_is
    targets = set()
    for note in notes.values():
        targets.update(re.findall(r"\]\(([^()\s]+)\.md\)", note.text))
    items = []
    for name, note in notes.items():
        if name in plan["notes"] or "#deadLink" not in note.footer or name in keep_as_is():
            continue
        lines = [l.strip() for l in note.body_lines() if l.strip()]
        if not lines or len(lines) > 2 or not all(DEAD_LINE.match(l) for l in lines) or PICTURE.search(note.body):
            continue
        if not any(re.match(r"^\*\*\[[^\]]+ on (?:Twitter|X)\]\(https?://(?:mobile\.|www\.)?(?:twitter|x)\.com/", l) for l in lines):
            continue                                 # not a tweet card that says only who wrote it
        if name in targets:
            stats["deadcards: left as it is (another note links it)"] += 1
            continue
        d = VAULT / "assets" / name
        files = sorted(f"assets/{name}/{f}" for f in os.listdir(d)) if d.is_dir() else []
        plan["notes"][name] = {"family": "deadcards", "layout": "set aside: only a dead link", "remove": True,
                               "sha1_before": sha1(VAULT / f"{name}.md"), "sha1_after": None, "set_aside": files,
                               "notes": [], "add": []}
        items.append({"name": name, "family": "deadcards", "layout": "set aside: only a dead link", "before": note.text,
                      "after": "(set aside)", "dropped": files, "notes": [], "added": {}})
        stats["deadcards: notes set aside"] += 1
    intro = (f"<p>{len(items)} tweet bookmarks whose tweet X no longer has and that hold nothing else; each is set "
             f"aside (moved out of the vault on apply, not deleted). Nothing in "
             f"the vault has changed yet.</p>")
    (WORK / "review-deadcards.html").write_text(review.page("Clean clips: dead bookmarks", intro, items), encoding="utf-8")


def build(families=None, log=print):
    families = families or list(FAMILIES)
    prev = WORK / "preview"
    if prev.exists():
        shutil.rmtree(prev)
    prev.mkdir(parents=True)
    plan = {"vault": str(VAULT), "notes": {}}
    stats = Counter()
    merged = set()                                   # notes a merge of this build keeps or sets aside
    current = {}                                     # name -> the note as an earlier family of this build left it
    from .rename import pending
    held = pending()                                 # waiting for the new name a rename plan gives them
    notes = {f[:-3]: Note.read(f[:-3]) for f in sorted(os.listdir(VAULT)) if f.endswith(".md")}
    linked_by = {}                                   # vault-relative file -> notes linking it
    for name, note in notes.items():
        for ref in PICTURE.findall(note.text) + [u for _, u in LINK.findall(note.text)]:
            rel = picture_path(ref)
            if rel and rel.startswith("assets/"):
                linked_by.setdefault(rel, set()).add(name)
    for name in held:                                # their links still count above
        notes.pop(name, None)
    if held:
        stats["held back: a rename plan not yet applied renames or relinks them"] = len(held)
    for fam in families:
        if fam in ("empty", "deadcards"):
            (build_empty if fam == "empty" else build_deadcards)(notes, plan, linked_by, stats, log)
            merged |= set(plan["notes"])
            continue
        if fam in DUPES:
            build_dupes(notes, plan, linked_by, stats, log, fam)
            merged |= set(plan["notes"])
            continue
        mod = FAMILIES[fam]
        items = []
        for name, orig in notes.items():
            f = f"{name}.md"
            if name in merged:
                continue
            note = current.get(name, orig)               # a later family works on what an earlier one left
            if not mod.is_family(note):
                continue
            r, why = mod.extract(note)
            if r is None:
                if not why.startswith("nothing to"):
                    stats[f"{fam}: left as it is ({why})"] += 1
                continue
            earlier = plan["notes"].get(name)
            problems = check(note, r, {a["rel"] for a in earlier["add"]} if earlier else ())
            if problems:
                stats[f"{fam}: left as it is (failed a check)"] += 1
                log(f"  {name}: " + "; ".join(problems[:3]))
                continue
            stats[f"{fam}: changed ({r.layout})"] += 1
            # set aside only this note's own files that no note links any more
            dropped = sorted({d for d in r.dropped_pictures
                              if d.startswith(f"assets/{name}/") and (VAULT / d).is_file()
                              and d not in r.kept_pictures and picture_ref(d) not in r.new_text
                              and not (linked_by.get(d, set()) - {name})})
            out = prev / f
            out.write_text(r.new_text, encoding="utf-8")
            entry = {"family": fam, "layout": r.layout, "sha1_before": sha1(VAULT / f),
                     "sha1_after": sha1(out), "set_aside": dropped, "notes": r.notes,
                     "add": [{"src": src, "rel": rel, "sha1": sha1(src)} for src, rel in r.added]}
            if earlier:
                entry.update(family=f"{earlier['family']}+{fam}", layout=f"{earlier['layout']}; {r.layout}",
                             set_aside=sorted(set(earlier["set_aside"]) | set(dropped)),
                             notes=earlier["notes"] + r.notes, add=earlier["add"] + entry["add"])
            if r.rename or (earlier and earlier.get("rename")):
                entry["rename"] = True
            plan["notes"][name] = entry
            current[name] = Note.parse(name, r.new_text)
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
