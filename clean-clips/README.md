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

* `twitter`: Evernote notes whose body ends with the bare URL of a tweet and that hold some of Twitter's page (the login and cookie banners, "Something went wrong", the counts of retweets and likes). The card is made from what X's embed service says about the tweet: its text with links shown in full, its date, the tweet it quotes, a short line for the tweet it replies to, its pictures (a still for a video), and the author's follow-ups that the clip shows. The author's name is the one the clip shows, from when the tweet was saved. When X no longer has the tweet, the card is made from the clip (2016–2020 page layouts) and marked as a dead link; when the clip doesn't show the tweet either (a page that failed to load), the note is left as it is. A heading that says nothing ("Untitled", "Shared content") becomes `<author> on Twitter: “<start of the tweet>”`, as in the cards imported from Apple Notes.

* `notetweet`: the `note-tweet-<n>` notes saved in 2021–2022, which hold a tweet as Twitter's embed widget drew it, a list of its videos, its URL and a screenshot. The screenshot becomes the card's picture; the text comes from X (the widget's copy lost the tweet's line breaks), or from the note's copy when X no longer has the tweet; below it come the tweet's animation (the larger of the two GIFs saved for each video), its photos and its video links. The widget's avatars, icons, buttons and the screenshot's second copy go, and the note gets a `#twitter` tag line.

* `dupes`: notes that are cards of the same tweet (their first card links it), as the two families above left them, merged into one: the one with a heading its owner wrote, else the first saved. It gets the tags of all of them and, under its card, what only another note had (a video link, a picture that looks different, or a fuller copy of the same screenshot), copied into its own folder. The other notes go to `set-aside-N/` with their folders. Notes that only name a tweet as the source of a picture, each with its own tags, are not merged, nor notes another note links.

* `tidy`: any note: spacer pixels, small pictures whose bytes are in 3+ notes (logos, share buttons), redirect links pointed at their target, tracking parameters, "Google Image Result for …" headings named after the page.

* `imdb`, `vimeo`: Evernote clips of an IMDb title page or a Vimeo video become cards (Vimeo's from its oEmbed service, `fetch vimeo`); dead videos are marked #deadLink.

* `furniture`: in Evernote web clips, whole lines that are only a button or notice ("Reply", "Share", "Sign in", "Advertisement"…); headings, labels, prices, "Tags:" and © lines stay.

* `pagedupes`, `carddupes`: the same page clipped twice (same text and pictures), or saved twice as a single card, merged like `dupes` (tags united; pictures carried; for pages, differing lines listed, not carried).

* `consent`: link cards titled after the page Google and YouTube show before their cookie choice ("Before you continue to YouTube", "… to Google Search", "… to Google Maps"). The card, and the heading when it is that title too, take the link's own title: a video's from its card, a search's from its words ("<words> - Google Search"), a Maps link's place or route from its address, a channel's or playlist's name from YouTube (`fetch consent`). A Maps short link is looked up and the card links the full address. A heading the owner wrote stays.

* `described`: notes that are only a picture (or a few) under "# Untitled". A model (Claude Sonnet, run as subagents from a Claude Code session, outside this tool) looked at each note's pictures, scaled to 800 px, and wrote a title and a short description into `describe/descriptions.json`. The title becomes the heading; the description goes under it, marked `*Described by Claude:*`. Its instructions: names only when written in the picture, never from a face; no account or ID numbers.

* `tco`: links through Twitter's shortener (`https://t.co/…`) in a note's body pointed at the page they lead to (`fetch tco`: t.co is sent the code alone and its redirect is read, not followed; another shortener it leads to is asked the same way). Labels stay, as do headings, `pic.twitter.com` links and the labels of links to other notes.

The last step, `rename`, gives notes whose name says nothing (`Untitled-N` notes that now have a heading, `note-tweet-N` tweet cards, `Google-Image-Result-for-…`, `youtube-com-watch…`, `Before-you-continue-to-…`) a name made from their heading, the way notes-to-vault named the vault's notes (the heading's ASCII words joined by `-`, cut at a word boundary within 80 characters, the author's @handle when the name has none, `-2`, `-3`… when a name is taken). Each note's folder is renamed with it and its picture links rewritten; its dates stay. Links to it from other notes (folder lists, "Split from" lines) are pointed at the new name, and a link whose text was the old empty title shows the new heading; those notes keep their dates too.

## Use

Run it from this folder. FSNotes must be quit for `apply` and `undo`.

```
python3 -m clips build [family…]    # dry run: preview, plan and a review page; the vault is only read
python3 -m clips fetch [youtube|twitter|vimeo|consent|tco]   # ask YouTube for missing titles and pictures; ask X for the tweets…
python3 -m clips build [family…]    # again, to use what was fetched
python3 -m clips apply [--yes]      # only checks without --yes
python3 -m clips undo [--yes]       # puts back the notes and files of the last apply
python3 -m clips rename build       # rename-plan.json and review-rename.html; the vault is only read
python3 -m clips rename apply|undo [--yes]   # renamed-N.json and rename-backup-N/
```

Everything goes to `~/Desktop/notes/clean-clips-work/`:

* `preview/`: the notes as they would become; `plan.json`: every change.
* `review-<family>.html`: each note before and after, side by side, with the files it would set aside and the things to look at.
* `fetch/`: what `fetch` got: the answers in a JSON file and the pictures. The build reads them from there, so a build never goes online. `fetch` sends only each video's address, to YouTube's oEmbed service and to `i.ytimg.com`, and each tweet's number, to X's embed service (`cdn.syndication.twimg.com`) and to `pbs.twimg.com` for its pictures; each Vimeo video's number to Vimeo's oEmbed service; a YouTube channel's or playlist's ID or name to YouTube; and a short link's code to its own shortener (t.co, bit.ly…, maps.app.goo.gl), with the redirect read, not followed.
* `backup-N/`, `set-aside-N/`, `applied-N.json`: written by `apply`. The notes it changes are backed up, and the files a note no longer links are moved to `set-aside-N/` (same paths as in the vault), never deleted.

`build` checks every note before it plans a change, and leaves the note alone if a check fails: the footer and the tags are kept; every picture is either kept or set aside; every line of the owner's text is still there; nothing links a missing file.

`apply` writes each note with its own created and modified dates. FSNotes only reads a note again when its modified date changes, and it keeps each note's title, preview, tags and pictures in a cache of the vault, so `apply` (and `undo`) move that cache to `clean-clips-work/fsnotes-cache-N/`. FSNotes builds a new one, which makes its next launch slower.

A card of a video or tweet that YouTube or X says no longer exists gets the line notes-to-vault writes for a dead link, and the `#deadLink` tag.
