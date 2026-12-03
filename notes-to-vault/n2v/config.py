"""Paths and tunable constants. Everything the tool depends on is pinned here, so a re-run with
the same snapshot and vault gives byte-identical output (no clock reads anywhere)."""
from pathlib import Path

HOME = Path.home()
NOTES_DIR = HOME / "Desktop" / "notes"
SNAPSHOT = NOTES_DIR / "apple-notes-snapshot-2026-12-03"   # copy of group.com.apple.notes, Notes quit
SNAPSHOT_DATE = "2026-12-03"                                 # shown in each note's provenance line
VAULT = NOTES_DIR / "notes-vault"                            # the real vault: read only, until "apply"
PREVIEW = NOTES_DIR / "notes-vault-preview"                  # dry-run output, same layout as the vault
WORK = NOTES_DIR / "notes-import-work"                       # database working copy, report, manifests
PROJECT = Path(__file__).resolve().parent.parent
FOLDER_TAGS = PROJECT / "folder-tags.md"

SKIP_FOLDERS = {"Keep", "Recently Deleted"}
IMPORT_TAG = "#fromAppleNotes"

# Titles Notes gives a note when you don't: treated as "no title".
DEFAULT_TITLES = {"New Note", "Saved Photo", "Saved Photos", "Untitled", ""}

# Two attachments added this many seconds apart or more came from separate saves.
SPLIT_GAP_SECONDS = 60

# Vault tags that describe where or how a note was captured, not what it is about:
# never derived for imported notes.
PROCESS_TAGS = {
    "#fromEvernote", "#notebookInbox", "#done", "#needsScreenshotTaken", "#starredItemsFromGoogleReader",
    "#linkFixedManually", "#checkItOut", "#downloads", "#athome", "#inTheOffice", "#atDesktop",
    "#inLunchBreak", "#weekendToDo", "#nextStep", "#todo", "#bookmark", "#reference",
}
PROCESS_TAG_PREFIXES = ("#notebook", "#duration", "#energy", "#from")

# Derived tags: the 10 most similar vault notes vote, weighted by similarity. "share" = the
# similarity carried by neighbours with the tag / the similarity of all 10. Tuned 3 Dec 2026 by
# leave-one-out on 1,318 vault notes: confident tags were right 86% of the time (a floor: vault
# notes miss tags they deserve), suggested ones far less often, hence no '#' on them.
NEIGHBOURS = 10
CONFIDENT_MIN_SCORE = 0.5     # summed similarity of neighbours carrying the tag
CONFIDENT_MIN_SHARE = 0.7
SUGGEST_MIN_SCORE = 0.3
SUGGEST_MIN_SHARE = 0.35
MAX_DERIVED = 3
MAX_SUGGESTED = 4
MIN_TAG_NOTES = 5             # only tags used on at least this many vault notes are derived

LOCAL_TZ = "Europe/London"    # dates in notes are written in this zone, whatever the machine's

# whisper.cpp model that fetch uses for recordings Notes left without a transcript
WHISPER_MODEL = HOME / "models" / "ggml-large-v3-turbo.bin"

# Machine-specific values (paths), kept out of git: put them in n2v/local_config.py
try:
    from .local_config import *  # noqa: F401,F403
except ImportError:
    pass
