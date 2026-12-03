# notes-to-vault

Moves Apple Notes into the Markdown vault at `~/Desktop/notes/notes-vault`, following the design
in [DESIGN.md](DESIGN.md). It is plain Python (3.11, Pillow, and macOS's `sips` for HEIC → JPEG).
It uses no LLM. Only `fetch` uses the network: it sends each saved link to its own site (YouTube and
X links to their oEmbed endpoints) and dead ones to the Wayback Machine, with nothing about you. It
never writes to Apple Notes or to the snapshot.

## Run

```sh
cd ~/code/A-thousand-notes/notes-to-vault
python3 -m n2v fetch          # the slow, online part (~20 min first time): checks links, gets missing
                              # thumbnails, transcribes recordings; cached, so later runs only do new links
python3 -m n2v fetch --retry  # also re-checks links whose state was unknown
python3 -m n2v build          # dry run, about 25 s, offline: rebuilds the preview vault and the report
python3 -m n2v apply          # checks only: what apply would do, and whether anything is in the way
python3 -m n2v apply --yes    # copies the preview into the real vault, after backing up changed notes
python3 -m n2v undo           # checks only
python3 -m n2v undo --yes     # removes what the last apply created, restores the backed-up notes
python3 -m n2v retag [--yes]       # vault: move "tags: …" from line 1 to the last line (done 3 Dec 2026)
python3 -m n2v retag-undo [--yes]  # put them back from the backup, except notes edited since
```

## Note layout (FSNotes)

FSNotes shows a note's first line as its title and the next lines as its preview, and adds a tag
dragged onto a note to the last line when that line starts with `#`. So every note is laid out like this:

```
# Title

body …

___
Imported from Apple Notes on … · created … · edited … · folder "…"     (Evernote notes: created: … modified: …)

Suggested tags: minimalism, coolDesign      (imported notes only, no '#': not tags)
#fromAppleNotes #youtube                    (the last line, no newline after it)
```

The whole vault was moved to this layout on 3 Dec 2026 (`retag`: 30,305 notes, file dates kept,
backup in `notes-import-work/retag-backup-1/`). Because the dates were kept, FSNotes' cache of the
vault (old titles) was moved aside so FSNotes reads the notes afresh. Do the same after any
date-preserving bulk change: quit FSNotes and move away its
`~/Library/Containers/co.fluder.FSNotes/Data/Library/Caches/<md5 of the folder path>.cache`.

**Quit FSNotes first.** `build`, and `apply`, `undo`, `retag`, `retag-undo` with `--yes`, refuse to run while FSNotes is open.
FSNotes turns every folder created inside an `assets` folder while it runs into a sidebar folder,
and caches them across restarts ([glushchenko/fsnotes#2058](https://github.com/glushchenko/fsnotes/issues/2058)).
If that has happened: quit FSNotes, delete
`~/Library/Containers/co.fluder.FSNotes/Data/Library/Caches/sidebarTree`, and reopen it. Reopen FSNotes
after the tool finishes: it reads note contents only at launch.

The build writes the preview in `notes-import-work/preview-staging/` and moves it into place in one
rename, and every writing command warns if FSNotes was opened while it ran.

`apply` refuses to run twice (undo first), and refuses a preview that was changed after the build, for example a note edited or
renamed in FSNotes. Don't edit in the preview: the next build replaces it.

## Where things are

| Path | What |
|---|---|
| `~/Desktop/notes/apple-notes-snapshot-2026-12-03/` | the source: a copy of Notes' data folder, taken with Notes quit; read only |
| `~/Desktop/notes/notes-vault-preview/` | dry-run output, laid out like the vault; add it to FSNotes as an extra folder to browse it |
| `~/Desktop/notes/notes-import-work/report.md` | the report: counts, every split, duplicates and merges, made-up titles, tags, detections |
| `~/Desktop/notes/notes-import-work/tags.tsv` | every note's tags, with the reason for each and the scores of derived/suggested tags |
| `~/Desktop/notes/notes-import-work/plan.json` | what apply would create and change |
| `~/Desktop/notes/notes-import-work/cache/` | what fetch got: `links.json` (state of every link, YouTube channel, archived copy), `thumbs/`, `transcripts/` |
| `~/Desktop/notes/notes-import-work/applied-N.json`, `backup-N/` | written by apply, used by undo |
| `folder-tags.md` | the Notes folder → tags table; the build reads it, so edit it and re-run. Not in git (folder names are personal): start from `folder-tags.example.md` |
| `n2v/local_config.py` | this machine's paths, e.g. `WHISPER_MODEL`; not in git |
| `n2v/config.py` | paths, skipped folders, made-up title names, tag thresholds |

The working folder holds a copy of the Notes database and so contains personal data. It lives
next to the notes, not in this project.

## The steps (n2v/)

1. `snapshot.py`: copies the database into the working folder and reads folders, notes, attachments,
   media files, link-card thumbnails and drawings. `proto.py` decodes note bodies; `tables.py` decodes tables.
2. `split.py`: splits notes that several share-sheet saves were appended to. The rules and the
   measurements behind them are in the module's docstring.
3. `render.py`: Markdown in the vault's format:
   - link cards as thumbnail + linked title + domain + quoted description;
   - pictures with the text Notes read in them;
   - HEIC as JPEG plus the original;
   - tables, checklists, lists, headings and code;
   - PDFs, files, recordings and drawings copied into the note's own assets folder;
   - `#word` in typed text made literal unless it is a vault tag.
4. `detect.py`: `#youtube` / `#github` / `#twitter` from links; `#coolMusic` (official-video titles,
   music sites, Topic channels); `#shazam`; `#screenshot` (iPhone/iPad screen sizes).
5. `similar.py` + `build.py`: tags derived from the 10 most similar vault notes, measured on
   the vault itself (see `config.py`); duplicates merged into one note, or into the vault note that
   already has the link; titles; one index note per Notes folder; checks; report.
6. `fetch.py`: link check (alive / dead / unknown), Wayback copies of dead links, thumbnails for
   cards without one, whisper.cpp transcripts for recordings Notes didn't transcribe.
7. `apply.py`: apply and undo, with a manifest and backups.
8. `retag.py`: the one-off move of the vault's tags to the last line, with checks, backup and undo.
   `vault.py` reads both layouts and writes the new one (`compose`).

Same snapshot + same vault + same fetch cache + same code gives byte-identical output, file dates included.
