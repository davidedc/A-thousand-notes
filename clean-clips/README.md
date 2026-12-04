# clean-clips

Evernote's web clipper saved whole pages: a clipped YouTube video came with the site's menus, the "Up next" list and its thumbnails, the comments, and buttons such as "Subscribe". This tool turns such notes into the link card that notes-to-vault writes for a link saved in Apple Notes:

```
# Me at the zoo

[![](assets/<note>/hqdefault.jpg)](https://www.youtube.com/watch?v=jNQXAC9IVRw)
**[Me at the zoo](https://www.youtube.com/watch?v=jNQXAC9IVRw)** · youtube.com · jawed · Apr 23, 2005
> The first video on YouTube. …

___
created: 2015-03-01 10:00:00 modified: 2015-03-01 10:00:00

#fromEvernote #youtube
```

The footer and the tags stay as they were, with a tag for the site added. What the note's owner added to a clip stays too: pictures that aren't the page's own (screenshots, frame grabs) and any text the rules don't recognise as part of the page, word for word and in its place, above or below the card. A note that holds nothing but the card's facts is left as it is.

## Families

* `youtube`: Evernote notes whose body ends with the bare URL of a YouTube video (Evernote's source line). The rules work on any of the page layouts of 2011–2020 (desktop or mobile, full page or Evernote's simplified clip): they find the title, channel, date and description, keep the video's own picture, and drop the rest.

## Use

Run it from this folder. FSNotes must be quit for `apply` and `undo`.

```
python3 -m clips build [family…]    # dry run: preview, plan and a review page; the vault is only read
python3 -m clips fetch youtube      # optional: ask YouTube for missing titles, channels and pictures
python3 -m clips build youtube      # again, to use what was fetched
python3 -m clips apply [--yes]      # only checks without --yes
python3 -m clips undo [--yes]       # puts back the notes and files of the last apply
```

Everything goes to `~/Desktop/notes/clean-clips-work/`:

* `preview/`: the notes as they would become; `plan.json`: every change.
* `review-<family>.html`: each note before and after, side by side, with the files it would set aside and the things to look at.
* `fetch/`: what `fetch` got: the answers in a JSON file and the pictures. The build reads them from there, so a build never goes online. `fetch` sends only each video's address, to YouTube's oEmbed service and to `i.ytimg.com`.
* `backup-N/`, `set-aside-N/`, `applied-N.json`: written by `apply`. The notes it changes are backed up, and the files a note no longer links are moved to `set-aside-N/` (same paths as in the vault), never deleted.

`build` checks every note before it plans a change, and leaves the note alone if a check fails: the footer and the tags are kept; every picture is either kept or set aside; every line of the owner's text is still there; nothing links a missing file.

`apply` writes each note with its own created and modified dates. FSNotes only reads a note again when its modified date changes, and it keeps each note's title, preview, tags and pictures in a cache of the vault, so `apply` (and `undo`) move that cache to `clean-clips-work/fsnotes-cache-N/`. FSNotes builds a new one, which makes its next launch slower.

A card of a video that YouTube says no longer exists gets the line notes-to-vault writes for a dead link, and the `#deadLink` tag.
