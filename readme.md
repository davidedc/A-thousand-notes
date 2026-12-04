### Background

In Q4 2020 Evernote released version 10 of their client. To my dismay, this version wasn't sufficiently performant with as many notes as I had (Evernote probably decided to target a faster-growing segment of users with fewer notes). Also the client came with limitations on how many notes one could export at one time.

Luckily, Evernote still supported a legacy client, from which I could bulk-export all 28k notes. Using Bear on OSX, I could then import the Evernote export, and export all the notes in markdown.



### December 2026 update

* **The notes are now read and edited in [FSNotes](https://github.com/glushchenko/fsnotes).** FSNotes shows a note's first line as its title, and adds a tag dragged onto a note to its last line. So every note is now laid out like this (until 3 Dec 2026 the tags were on the first line, as `tags: #a #b`):

  ```
  # Title

  body …

  ___
  created: 2017-01-31 11:27:14 modified: 2017-01-31 11:27:27

  #tag1 #tag2
  ```

* **About 4,900 Apple Notes notes were imported** with [notes-to-vault](notes-to-vault/), which also moved the whole vault's tags to the last line (its `retag` command). It has its own [readme](notes-to-vault/README.md).
* **Web pages clipped by Evernote are being turned into link cards** with [clean-clips](clean-clips/): the page's menus, buttons, comments and suggested videos go, the title, channel, description and picture stay, laid out like the link cards of the notes imported from Apple Notes. YouTube clips are done (218 notes); Twitter is next.
* **The scripts run on Python 3.** They were ported from Python 2, and the shell scripts now call `python3`. Some need `pip3 install python-slugify python-dateutil`. Every script parses under Python 3, and the read-only checks below were run on the vault (35k notes). The scripts that rename notes, rewrite links or download pages were ported but not run again.
* **The scripts that read a note's title, tags or footer follow the new layout:** `wrap-in-tag-line-and-footer.py` (and `-all-`), `slugify-notes.py`, `find_titles_ending_with_number.py` and `set-update-date-FROM-note.py`.
* **`move-tags-to-top.py` is gone**, because it would move the tags back to the first line. It's in the git history.
* **`checkMentionsOfAssetsPostAssetsDirectoryMove.py`** checks that every folder in `assets/` is linked by the note with the same name, and that every file in it is linked. It only reports, unless you pass `-f`. It now also recognises pictures with alt text and plain links, and it finds a folder's note directly, so a run over 35k notes takes minutes instead of hours.
* **`relink-tweet-screenshots.py`** is new. The tweet notes made by `download/download-tweet` had lost the link to their screenshot (`note-tweet-…-screenshot.png`). It puts the picture back at the end of each note's body, keeping the files' dates, with a backup. It was run once, on 1,478 notes.
* **`link-unlinked-assets.py`** is new. It links every file in `assets/<note>/` that its note doesn't link, using FSNotes' own attachment form `![](assets/<note>/<file>)` for documents as well as pictures. Most of these files had an old link that pointed to the vault's previous location (`file:///…/notes-vault/assets/<note>/`); it fixes those links where they are, and adds the others at the end of the note. Dry run by default; it keeps the files' dates and makes a backup. It was run once: 100 links fixed and 1 added, in 77 notes. After it, `checkMentionsOfAssetsPostAssetsDirectoryMove.py` should find no unlinked files.
* **`cleanup-after-fsnotes.py`** is new: run it after deleting, restoring or adding notes in FSNotes (with FSNotes quit). FSNotes 7.6.2 doesn't keep the vault's one-folder-per-note layout: deleting a note moves its pictures into the Trash's `i/` and `files/` without updating the note's links, and leaves its `assets/<note>/` folder behind; restoring it puts the files in the vault's `i/` and `files/`; it sometimes copies a picture instead of moving it; new notes are `.markdown` files. The script gathers a deleted note's files next to it in the Trash (so Empty Trash and a restore work), moves restored or pasted files back into `assets/<note>/`, sets aside identical copies, renames `.markdown` to `.md`, and reports notes that link to a deleted note. It only reports unless you pass `--yes`. The docstring has the details.


### Scripts at a glance

* Checks, which only read unless you pass `-f`:
  * `checkMentionsOfAssetsPostAssetsDirectoryMove.py`
  * `find_titles_ending_with_number.py`
  * `allMarkdownLinks.py`
  * `wrap-all-in-tag-line-and-footer.py`, which lists the notes missing the footer
  * `printTags.sh`
  * the one-line `find …` recipes in the `.txt` files
* Fixing links: `relink-tweet-screenshots.py` and `link-unlinked-assets.py` (dry run unless you pass `--yes --backup <dir>`).
* After using FSNotes: `cleanup-after-fsnotes.py <vault> [--yes]`.
* Turning clipped web pages into link cards: `clean-clips/` (`python3 -m clips build|fetch|apply|undo`), see its [readme](clean-clips/README.md).
* Renaming and moving notes together with their `assets/<note-name>/` folder and the links to it:
  * `slugify-notes.py`
  * `change-note-name-asset-dir-name-and-assets-links.py`
  * `mv-note.sh`
  * `find-suitable-unused-slugified-name.py`
* Dates: `set-update-date-FROM-note.py` sets each file's created and modified dates from the note's footer.
* Making notes: everything in `download/` (tweets, YouTube, Google Images), and `create-one-note-from-each-image-in-folder.py`. They depend on outside sites and haven't been re-tested since 2021.
* The 2021 one-off clean-up after the Bear export, kept for reference:
  * `sanitizeFiles.py`
  * `point-attachment-links-to-assets-directory.py`
  * `checkEachAssetDirectoryForOneNoteOnly*.py`
  * `checkMentionsOfAssetsBeforeAssetsDirectoryMove.py`
  * `change-all-notes-path.py`
  * the Bear import workflow



### Migration cleanup scripts

The resulting markdown (+ assets) notes have some problems:

* notes with the same title have their assets in the same directory
* note file names contain all kind of automation-unfriendly special characters (emojis, ideographic etc.)
* some assets are linked using html instead of markdown

these scripts help in resolving these problems.



### Workflow scripts

A "plain" markdown solution makes it possible  to automate many workflows - this repo contains (or will contain) scripts for these workflows.

For example:

* finding keywords and extracting text "around" their occurrences
* NLP workflows e.g. automatic summarisation, automatic duplicates finding, automatic tagging
* finding spelling mistakes across all notes
* finding deletable content across all notes (e.g. social media sharing headers, chumbox links etc.)
* scripts to (bulk) change/restore the creation/update date/time of the notes