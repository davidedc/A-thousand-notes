# notes-to-vault: move Apple Notes into the notes vault

Design agreed on 3 Dec 2026. Built the same day: see README.md to run it, and "As built" at the end.

## Goal

Move every Apple Notes note, except those in the **Keep** folder, into the Markdown vault at
`~/Desktop/notes/notes-vault`, in the vault's existing format, cleaning up as we go. The tool is
deterministic and uses no LLM, so running it costs no tokens. A local model may be added later,
but only for the cases the rules leave uncertain, and only if there turn out to be too many of them.

## Scope

- In: all iCloud notes (4,931 counted on 3 Dec 2026) except folder **Keep** (notes that stay in
  Notes) and **Recently Deleted**.
- Apple Notes is never written to. Imported notes stay where they are in Notes (no "Migrated"
  folder); deleting them is the user's call, later.
- Earlier partial exports exist in `~/Desktop/notes/` (2 Sep 2022 "exporter" export, an AppleScript
  export, a Joplin-oriented export). Use them only to detect duplicates.

## Data source

A one-time snapshot of Notes' data folder (`~/Library/Group Containers/group.com.apple.notes`:
`NoteStore.sqlite` + WAL, media, previews), taken with Notes quit. All work runs on the snapshot.
Decode with an existing open-source reader (e.g. `apple_cloud_notes_parser`), and read any missing
fields from the database ourselves. Fields needed: titles, bodies (checklists, tables), dates,
folders, attachments with their own creation times, Notes' OCR text and image labels, link-card
title/description/thumbnail.

## Vault format (match the existing notes)

Changed on 3 Dec 2026 for FSNotes (it shows the first line as the title, and adds tags to the last
line). The whole vault was moved to this layout too:

```
# Title

<body>

___
Imported from Apple Notes on <date> · created <date> · edited <date> · folder "<folder>"

Suggested tags: minimalism, coolDesign          (no '#', so FSNotes doesn't treat them as tags)
#fromAppleNotes #<folder tag> #<derived tags>   (last line, no newline after it)
```
- File name: hyphenated words, as in the vault (`desolate-weird-landscapes-Google-Search.md`).
- Assets: `assets/<note file name>/image_N.ext`, **one folder per note, never shared between notes**.
  The same image in two notes is two copies. (User ruling, 3 Dec 2026.)
- File dates set to the note's created/edited dates.

## Stages

1. **Extract** from the snapshot.
2. **Split merged notes.** Consecutive share-sheet saves get appended to the previous note. Split on
   attachment creation times far apart (strongest signal), several cards from different sites, or
   unrelated images. Each piece keeps its card, images and typed comment, plus a "split from" line.
   Uncertain cases go to the report, unsplit.
3. **Cards → Markdown card.** Linked thumbnail + bold linked title + domain + stored description as
   a quote. Prefer Notes' stored preview (the only copy for dead pages and deleted tweets). Fill gaps
   with YouTube's public thumbnail and oEmbed data (no API key).
4. **Titles** when missing: card title → first text line → first OCR line → `untitled-<site>-<date>`.
5. **Images.** Original files, HEIC also converted to JPEG. OCR text written under the image (Notes'
   own OCR, else Apple Vision on-device).
6. **Tags.**
   - `#fromAppleNotes` on every note.
   - Folder tag, from a folder → tag table the user reviews first (camelCase, reusing existing
     vault tags where they fit).
   - Derived tags learned from the vault's ~30k tagged notes: per-tag word/domain rules +
     nearest neighbours via Apple's on-device text embeddings. Confident tags go on the tags line;
     weaker ones on the "Suggested tags" line. Process tags (`#fromEvernote`, `#done`, `#notebookInbox`,
     `#needsScreenshotTaken`...) are never derived.
   - `#screenshot`: Screenshot marker in the image metadata, PNG at an exact iPhone/iPad screen size,
     no camera information, status-bar time in OCR of the top strip.
   - `#coolMusic` (the vault's existing music tag; user ruling, 3 Dec 2026): YouTube channels ending
     "VEVO" or "- Topic", "(Official Video)" or "Artist - Song" titles, music.youtube.com / Spotify /
     Apple Music links, Shazam screenshots (OCR finds "Shazam" / "Apple Music"), which also get `#shazam`.
     For Shazam, also write the song and artist with search links.
7. **Duplicates → merged into ONE note** (user ruling, 3 Dec 2026). This covers duplicates within
   Notes (the same link saved in several folders) and duplicates of notes already in the vault. A
   merged vault note keeps its own assets folder. Existing vault notes that get merged into are
   backed up first.
8. **Other cleanup.** Checklists → `- [ ]`/`- [x]`; tables → Markdown tables; PDFs, scans, audio
   and drawings → assets. Dead links get `#deadLink` + a Wayback link if one exists. One index note
   per old Notes folder. Coding-session prompts get `#prompt` + the project tag.
9. **Checks.** Every in-scope note is accounted for, every image link resolves, no empty notes.

## Dry run, then apply

- Output goes to `~/Desktop/notes/notes-vault-preview/` (same layout as the vault; browse it in
  FSNotes as an extra folder), plus a report page: counts, every split before/after, generated
  titles, tags with reasons, music/screenshot detections, duplicates and merges, dead links, failures.
- Same input → same output (byte-identical re-runs), so rules can be tuned and re-run.
- **Apply** copies the preview into the real vault and writes a manifest of every file created or
  changed (with backups of merged vault notes), so the import can be undone.

## As built (3 Dec 2026): where it differs from the plan above

- **Decoder:** our own, about 150 lines (`proto.py`, `tables.py`), instead of apple_cloud_notes_parser.
  All 4,931 bodies rebuild their text exactly, and all 43 tables decode.
- **Derived tags:** TF-IDF similarity in plain Python instead of Apple's text embeddings (no Swift
  helper needed). Thresholds were measured by leave-one-out on 1,318 vault notes: confident tags
  are right 86% of the time.
- **Network work is a separate `fetch` step** (user OK, 3 Dec 2026). It caches everything, so
  `build` stays offline and repeatable. It covers:
  - the link check, with Wayback copies for dead links;
  - thumbnails for cards Notes kept none of;
  - YouTube channel names, used by the music rule.
- **Recordings:** Notes stored transcripts for 2 of the 4. The other 2 are transcribed on this Mac with
  whisper.cpp (large-v3-turbo).
- **Split rules** are in `split.py`. They were measured on the snapshot, and split 102 notes into 239.
- **Music detection:**
  - Channel names (VEVO, "- Topic") are not stored in Notes, so the rule uses "Provided to YouTube
    by" in the description, which marks Topic channels.
  - Shazam: the two lines under the "Shazam" header are read as song and artist, with YouTube and
    Apple Music search links. There is one Shazam screenshot in Notes.
- **Older exports:** the earlier exports in `~/Desktop/notes/` were never imported into the vault
  (26 of 2,708 titles match), so duplicates are only checked against the vault itself.
- **Count gap:** the 7-note gap between the database (4,938) and AppleScript (4,931) is notes
  marked for deletion. The tool skips them too.
- **Scope:** 4,923 notes are in scope: Keep (4) and Recently Deleted (4) are left out.

## Open items

- Tune the split rules and the tag thresholds after the user reads the first report.
- Decide whether a local model is needed for the uncertain cases after seeing the report.
