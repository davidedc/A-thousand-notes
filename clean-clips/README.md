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

* `signatures`: lines a mail program or app added when a note was mailed or shared in ("Pardon any typos, sent from my mobile.", "Sent with Reeder", "Sent from my iPhone", Feedbin's `https://feedbin.com/`), each on a line of its own, with a `--` right before one. A Feedbin note that holds an article takes the article's title as its heading.

* `reader`: the Google Reader starred items (exported to Evernote in 2013). The `URL:`/`URL 2:` lines and the `- - - -` rule become a card line under the heading, linking the article (`URL 2`, when the first goes through a feed's redirector); the heading loses the export's item number. Items starred from ffffound and Zootool, both shut down, link the page the picture or link came from (their "via" line), and that line goes.

* `exactdupes`: the same note twice (same heading, same text), merged like `dupes`.

* `described`: notes that are only a picture (or a few) under a heading that says nothing: "# Untitled", a file name ("IMG_0249", "Screen Shot 2013-01-15 at 10.30.00") or "Feedbin". A model (Claude Sonnet, run as subagents from a Claude Code session, outside this tool) looked at each note's pictures, scaled to 800 px, and wrote a title and a short description into `describe/descriptions.json`. The title becomes the heading; the description goes under it, marked `*Described by Claude:*`. Its instructions: names only when written in the picture, never from a face; no account or ID numbers. A Feedbin picture's file name is its source address in hex: the note says "Saved from <that address>". Google Reader items that are a picture titled by its file name ("123jpg", "tumblr_…_500gif (GIF Image 500300 pixels)") or by "Photo" or "Tumblr" are described too; the model also saw the old title and the page's address, which often name the maker or the project, and the item's card line takes the new title. Their answers record the note's pictures, so an answer applies only to the note it was written for.

* `urlheading`: notes headed with a bare web address (old Evernote bookmarks). The heading becomes the owner's description ("> …"), else the words after the address, else the words in the address with the site, else, for a front page, the site; a YouTube channel's name comes from YouTube (`fetch consent`). A first line that is just the link becomes a card.

* `ytheading`: notes headed with a YouTube video's address: the heading becomes the video's title (`fetch youtube`); a note with only the link becomes a card with the video's picture.

* `htmlfix`: HTML entities left in the text (`&amp;`, `&nbsp;`, `&#8217;`…) become their characters, outside code and addresses (`&lt;` and `&gt;` stay; a note about entities keeps them all); pictures held in the text as base64 data are written out to the note's folder.

* `furniture` also has rules for two sites: GitHub's menus and notices, and Wikipedia's ("From Wikipedia, the free encyclopedia", "Open main menu", a lone "edit"…).

* `tco`: links through Twitter's shortener (`https://t.co/…`) in a note's body pointed at the page they lead to (`fetch tco`: t.co is sent the code alone and its redirect is read, not followed; another shortener it leads to is asked the same way). Labels stay, as do headings, `pic.twitter.com` links and the labels of links to other notes.

* `shortlinks`: the same for goo.gl, bit.ly, j.mp, tinyurl.com, ow.ly, is.gd and buff.ly links (`fetch shortlinks`).

* `deadlinks`: links to services that have shut down (ffffound, Zootool, Delicious, wonderfl, jsdo.it, FriendFeed, Google+, Google Video, Yahoo! Pipes, GeoCities, Posterous, Vine, …) point at the Wayback Machine's copy closest to the note's created date (`fetch wayback`); a feed redirector's link points at the article it led to. Share buttons (Digg, del.icio.us, StumbleUpon, Reddit, Facebook, Twitter…) and Delicious's "Bookmark this on Delicious - Saved by …" lines go.
* `sitename`: headings ending with the site's name, as browsers title a page ("… - YouTube", "… on Flickr - Photo Sharing!", "… - Wikipedia, the free encyclopedia", "… | Pinterest", "… – Medium", "… - Stack Overflow"…) lose it, and so does the label of the note's card when it repeated the heading; a notification count ("(270) …") and YouTube's "▶" go too. Tweet cards keep their "… on Twitter: …" form.
* `firstline`: notes with text under a heading that says nothing ("Untitled", "Note", "Screenshot", "IMG_0249", a number) take their heading from their first line that says more (Markdown removed, a bare address as its words and site, cut within 80 characters); a line that is only a file name, a picture's address, a mail signature or an e-mail address is passed over.
* `headingtwice`: Evernote notes whose heading comes again on the next line, as a second heading or as plain text: the repeat goes.
* `linkcard`: notes that are a heading and a single link become a card, labelled with the link's text, else the heading without its " · site".
* `googlesearch`: clips of a Google search page, most of them Google Images. Google's tabs, filters, menus, footer and icons go, as do the links to the Google pages Evernote saved beside each thumbnail (`image_N.html`, linked by `file://` addresses in the vault's old folder; the files are set aside). The note gets a card for the search (its words from the heading). A result's title and its site line become one line; a thumbnail linked to Google's image viewer links the page the picture is on; a link through Google's AMP viewer links the page itself. Clips that are already only a card are left alone.
* `tags`: tags renamed as `tag-merges.txt` in the work folder says (`old -> new`, one a line), in the footer's tag line.
* `empty`: empty notes headed "Untitled", "Untitled Note", "New note", "Note" or an Apple Notes date ("Note 2020-01-31 09:15") that no other note links are set aside.
* `fullheading`: headings cut short when they were saved ("A long article title about some…") take the whole title back from the note itself: its card's label, a link's words, or one of its first lines that starts with the same words. A card's title over 160 characters is cut at a word again; an owner's line is taken only up to 110. Posts quoted in their heading ("… on Twitter: “…”") are cut by design and stay.
* `series`: picture notes saved one by one under the same heading on the same day (3 or more, holding only pictures, their description and the address they came from) become one gallery: the first saved keeps its dates and gathers every note's description and pictures in the order they were saved, copied into its own folder, the address once, and the tags of all of them; the others are set aside like merged duplicates. A file that is byte for byte one already in the gallery is not carried twice; notes another note links stay.
* `ytcard`: a bare YouTube address on a line of its own in a note's text becomes a card with the video's title, channel and picture (`fetch youtube`); a video YouTube has no title for stays as it is.
* `headinglink`: one-line notes whose heading holds a web address ("check this out https://example.com/some-page"). The address goes to a card under the heading (a video's title from YouTube or Vimeo, a search's words, else the words in the address); in the heading an address that ends the sentence goes, unless the words before it need it ("works with …", "print this …"), where it stays as its short form ("example.com/some-page") or the video's title in quotes. A heading that was only an address takes the card's label.
* `rules`: a horizontal rule twice in a row (with only blank lines between) becomes one, and a rule that ends a note's text goes. Dashes right under a line of text (a heading's underline) and what is left of a table stay.
* `oldfiles`: lines that only link copies of a page Evernote saved beside a clip, as `file://` addresses in the vault's old folder (`[image_3.html](file:///…/notes-vault/assets/<note>/image_3.html)`), go, and the .html files are set aside. A `file://` address in a note's text (a path in a code example) stays.
* `footers`: lines a site, an app or a menu left in any note, each rule specific enough to hold anywhere: "Download the official Twitter app here", "Sent from Mail for Windows 10", a blog post's "Permalink | Comment On This Post" and "Filed under:" / "Post tags:" with only links after them, a comment form's "Leave a Reply" and "Your email address will not be published", a newsletter's sign-up line, a site's "Follow us on …", a line of nothing but legal links ("Terms of Use | Privacy Policy | About"), a cookie or consent notice, and in a clip of a GitHub page, GitHub's menus (3 or more lines). A quoted line (`> …`) and a © line stay.
* `tweetheading`: tweet cards headed only "<author> on Twitter" take the start of the tweet's text in the heading, `<author> on Twitter: “…”`. When X no longer has the tweet, the text comes from the Wayback Machine's copy of its page closest to the note's date (`fetch tweetwayback`), and goes under the card as a quote with that copy's date. A tweet of only pictures, or one with no copy, stays.
* `retitle`: headings written by hand for notes whose heading says nothing and no rule can title (a page's tagline such as "Build software better, together" on a GitHub search, an app's label such as "Link from Twitter"), from `retitle/headings.json` in the work folder (`{"note": {"from": "<heading now>", "to": "<new heading>", "drop": [<lines to drop>]}}`); an entry applies only while the heading is still `from`, and a card whose label repeats the old heading takes the new one.
* `ampersands`: web addresses written with `&amp;` where they mean `&` (a clipped page kept its HTML escaping), in a link's address or a bare address, become `&`, so an editor that opens the link as written sends the right address. Text and code stay; on an indented line, which may be code, only `[text](…)` links change.
* `leftovers`: small remains of a page in any note, outside code: empty list items (a line of only `*` or `-`, not a `-` that may underline a heading), `[]` ending a heading (a wiki's "[edit]" link), Google Reader's "Sent to you by <name> via Google Reader:" and "Things you can do from here:" with its links, and a "Read more" or "Continue reading" line whose link the note already has, or that has no link left. A "Read more" that is the note's only link to the rest of the article stays.
* `deadcards`: tweet bookmarks whose tweet is gone and that hold nothing else (only a card labelled "<author> on Twitter" and the line saying the link no longer works; no picture, no archived copy, no line of the owner's) are set aside. A dead video's card stays, since its title can be looked for elsewhere, and so does one another note links.

Later rules in families above: `twitter` also takes Evernote tweet clips under "Untitled" that show only the tweet, or "Something went wrong" as a `#` line; `reader` also takes items in the Reader layout without the Reader tag; `exactdupes` also merges a note that other notes link (an Apple Notes folder's index), pointing those links at the note kept; `furniture` also reads Reader items and Evernote notes holding 10 or more links, drops comment forms, Zootool's footer line and Open Culture's appeal and "Related Content" lists, more of GitHub's footer, and keeps links to a Hacker News or Reddit discussion; `tidy` also drops website icons (favicons, and a link card's picture at most 32 px), trims Google search links to the search, unwraps Tumblr dashboard links to the post, and makes runs of three or more blank lines one; `htmlfix` also reads back text decoded the wrong way when clipped ("â€™" → "’"). Later still: `described` and `firstline` also take notes headed "Untitled Note", "Untitled Quick Note", "Screen clip", "Mailed in note" or with an Apple Notes date ("Photo 2021-05-04 10:15"), whose text read from the picture stays, and dwitter addresses, titled "Dweet <number>: …"; `described` also describes notes that are only pictures under a heading their owner wrote, which keeps the heading and gets only the description under it; `htmlfix` also removes invisible zero-width characters (U+200B, U+FEFF, U+2060, U+180E) outside code. Round 8: `sitename` also knows more sites (news, magazines, Google's developer pages, MDN, Internet Archive, Google Books and Groups, itch.io…) and a section before the site ("Technology | Some Paper"), and drops Flickr's "All sizes"; `htmlfix` also reads back arrows, Japanese and Chinese characters, a closing quotation mark that lost its last byte ("â€" before a space) and a no-break space that lost its second ("andÂ more"), never inside inline code nor in a note about mojibake; `tidy` also unwraps Tumblr's `t.umblr.com/redirect` links and drops a feed's tracking left as text after a link; `described` also covers more file-name headings, more owner's headings and every picture of a series `series` merges, and skips a note that has its description already. Round 9: `described` also titles tweet cards of only pictures (the heading becomes `<author> on Twitter: <title>`, and the card keeps its label); `empty` also takes empty notes headed "Note" or an Apple Notes date. A note listed in `keep-as-is.txt` in the work folder (one name a line) is left alone by `furniture`, `footers`, `leftovers` and `deadcards`.

A build runs the families named, in that order, and hands each the notes as the earlier ones left them, so one note can be cleaned by several (`reader+deadlinks`). Families that give a note a heading worth a name (reader, described, urlheading, ytheading, a Feedbin article, fullheading, headinglink, a series' gallery, tweetheading, retitle) mark it in the plan; `rename build`, run after that plan is applied, renames them.

The last step, `rename`, gives notes whose name says nothing (`Untitled-N` notes that now have a heading, `note-tweet-N` tweet cards, `Google-Image-Result-for-…`, `youtube-com-watch…`, `Before-you-continue-to-…`) a name made from their heading, the way notes-to-vault named the vault's notes (the heading's ASCII words joined by `-`, cut at a word boundary within 80 characters, the author's @handle when the name has none, `-2`, `-3`… when a name is taken). Each note's folder is renamed with it and its picture links rewritten; its dates stay. Links to it from other notes (folder lists, "Split from" lines) are pointed at the new name, and a link whose text was the old empty title shows the new heading; those notes keep their dates too.

## Use

Run it from this folder. FSNotes must be quit for `apply` and `undo`.

```
python3 -m clips build [family…]    # dry run: preview, plan and a review page; the vault is only read
python3 -m clips fetch [youtube|twitter|vimeo|consent|tco|shortlinks|wayback|tweetwayback]   # ask YouTube for missing titles and pictures; ask X for the tweets…
python3 -m clips build [family…]    # again, to use what was fetched
python3 -m clips apply [--yes]      # only checks without --yes
python3 -m clips undo [--yes]       # puts back the notes and files of the last apply
python3 -m clips rename build       # rename-plan.json and review-rename.html; the vault is only read
python3 -m clips rename apply|undo [--yes]   # renamed-N.json and rename-backup-N/
```

Everything goes to `~/Desktop/notes/clean-clips-work/`:

* `preview/`: the notes as they would become; `plan.json`: every change.
* `review-<family>.html`: each note before and after, side by side, with the files it would set aside and the things to look at.
* `fetch/`: what `fetch` got: the answers in a JSON file and the pictures. The build reads them from there, so a build never goes online. `fetch` sends only each video's address, to YouTube's oEmbed service and to `i.ytimg.com`, and each tweet's number, to X's embed service (`cdn.syndication.twimg.com`) and to `pbs.twimg.com` for its pictures; each Vimeo video's number to Vimeo's oEmbed service; a YouTube channel's or playlist's ID or name to YouTube; a short link's code to its own shortener (t.co, bit.ly…, maps.app.goo.gl), with the redirect read, not followed; a dead service's address, with the note's created date, to the Wayback Machine's availability service (`archive.org/wayback/available`); and a dead tweet's address, with the note's created date, to the same service and then to its copy of the tweet's page (`web.archive.org`), never one with your own user name or a Google Reader address.
* `backup-N/`, `set-aside-N/`, `applied-N.json`: written by `apply`. The notes it changes are backed up, and the files a note no longer links are moved to `set-aside-N/` (same paths as in the vault), never deleted.

`build` checks every note before it plans a change, and leaves the note alone if a check fails: the footer and the tags are kept; every picture is either kept or set aside; every line of the owner's text is still there; nothing links a missing file.

`apply` writes each note with its own created and modified dates. FSNotes only reads a note again when its modified date changes, and it keeps each note's title, preview, tags and pictures in a cache of the vault, so `apply` (and `undo`) move that cache to `clean-clips-work/fsnotes-cache-N/`. FSNotes builds a new one, which makes its next launch slower.

A card of a video or tweet that YouTube or X says no longer exists gets the line notes-to-vault writes for a dead link, and the `#deadLink` tag.
