"""imdb: Evernote clips of an IMDb title page (the note ends with the page's bare URL).

Two layouts: the short one (2014–2020: the title, the poster, the page's summary "Directed by … With …
<plot>", the link) and the whole page (2014–2019: the poster, "# Title ( [year](…) )", the runtime and
genres, the rating widget, the plot, then the rest of IMDb's page). Both become a card:

    # <the note's heading>
    [![](assets/<note>/<poster>)](https://www.imdb.com/title/tt…/)
    **[<Title (year)>](https://www.imdb.com/title/tt…/)** · imdb.com · 107 min · Action, Comedy
    > <summary or plot>

The heading stays (it is often the owner's: "DONE download …"), without a trailing " - IMDb". The body
is IMDb's page: in the 74 clips of 2011–2020 no line of it is the owner's (their words are in the
heading), so the note keeps only the card.
"""
import re

from .common import PICTURE, Result, card, picture_path, picture_ref, picture_size

SOURCE = re.compile(r"^<?https?://(?:www\.|m\.)?imdb\.com/title/(tt\d+)/?[^\s>]*>?$")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
SUMMARY = re.compile(r"^(?:Directed by|Created by|With) .{20,}")
TITLE_LINE = re.compile(r"^#{1,3}\s*(\S.*\(\D*\d{4}\D*\))$")      # on the line without its links
YEAR_LINK = re.compile(r"\(\s*\[\d{4}\]\(")                         # the page's own title line links the year
SIDEBAR = re.compile(r"^#+\s*(?:What to Watch|User Lists|People who liked|Connect with|Share this|Take The Quiz|Trivia|"
                     r"Goofs|Connections|Soundtracks|Details|Box Office|Company|Technical|Did You Know|Related|"
                     r"Photos|Videos|Cast|Editors|Contribute|Quotes|Taglines|Crazy Credits|Alternate Versions|Plot Keywords)", re.I)
REVIEWS = re.compile(r"^#*\s*(?:User Reviews|Frequently Asked|Message Boards|Recommendations|Related News)", re.I)
RUNTIME = re.compile(r"^(?:(\d+ min)\s*(?:[-|]\s*)?)?((?:\[[A-Z][a-z-]+(?: [A-Z][a-z]+)?\]\([^)]*genre[^)]*\)\s*\|?\s*)+)")
PAGE_START = re.compile(r"^(?:\[(?:Contact the Filmmakers|See More on IMDb ?Pro|Top \d+|ad feedback)|#{1,3} |\d+ min\b)")
PAGE_LINE = re.compile(r"^(?:\[?https?://(?:www\.|m\.)?imdb\.com/\S*|IMDb)$")


def source(note):
    for l in reversed(note.body_lines()):
        if l.strip():
            m = SOURCE.match(l.strip())
            return m and m.group(1)
    return None


def is_family(note):
    return "#fromEvernote" in note.tags() and bool(source(note))


def plain(s):
    s = LINK.sub(r"\1", s).replace("**", "").strip()
    s = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", s))
    return re.sub(r"\s+", " ", s)


def bare_title(heading):
    h = re.sub(r"\s+-\s+IMDb\s*$", "", heading)
    return re.sub(r"^(?:(?:DONE|done|Done|download|Download|and|watch|to)\s+)+", "", h).strip()


NOT_PLOT = re.compile(r"^(?:User Reviews|Ratings|Reviews|Your rating|Contact the|See More|SPONSORED|IMDb|Toggle|Director|"
                      r"Writer|Star|Creator|Plot Keywords|Taglines|Genres|Certificate|Parents Guide|Edit|Storyline|"
                      r"Did You Know|Trivia|Goofs|Quotes|Details|Box Office|Company|Technical|Related|Share|Add to|"
                      r"Watch|Photos|Videos|Cast|Full Cast|More|Learn more|Top \d+|MOVIEmeter|Dive deep|This video is not intended|What date were you born|Want to share|TV Editor|\d)", re.I)


def extract(note):
    tid = source(note)
    url = f"https://www.imdb.com/title/{tid}/"
    lines = note.body_lines()
    nonblank = [l.strip() for l in lines if l.strip()]
    pics = [picture_path(r) for l in nonblank for r in PICTURE.findall(l) if picture_path(r)]
    title, extras, quote_lines = None, [], []
    k = 0
    titled = [i for i, l in enumerate(nonblank) if TITLE_LINE.match(plain(l))]
    titled = [i for i in titled if YEAR_LINK.search(nonblank[i])] or titled   # "# Title ( [2010](…) )" first
    if titled:
        k = titled[0]
        title = TITLE_LINE.match(plain(nonblank[k])).group(1)
    if not title:                                        # the short layout: the title on a line of its own
        bare = bare_title(note.heading).lower()
        title = next((plain(l) for l in nonblank if re.search(r"\(.*\d{4}.*\)\s*$", plain(l))
                      and not l.startswith("#") and plain(re.sub(r"\s+-\s+IMDb\s*$", "", l)).lower() in bare),
                     None)
        title = title and re.sub(r"\s+-\s+IMDb\s*$", "", title)
    title = title or bare_title(note.heading)
    if not title:
        return None, "no title"
    for l in nonblank:
        r = RUNTIME.match(l)
        if r:
            extras = [r.group(1), ", ".join(re.findall(r"\[([^\]]+)\]\([^)]*genre", r.group(2)))]
            break
    summary = next((plain(l) for l in nonblank if SUMMARY.match(plain(l))), None)
    if summary:
        quote_lines = [summary]
    else:                    # the plot: the first sentence after the title, outside IMDb's sidebar sections
        sidebar = False
        for l in nonblank[k + 1:]:
            p = plain(l)
            if REVIEWS.match(p):
                break
            if l.startswith("#"):
                sidebar = bool(SIDEBAR.match(l))
                continue
            if sidebar:
                continue
            if ("](" not in l and not PICTURE.search(l) and len(p.split()) >= 8 and not l.startswith(("#", "*", "-", "|"))
                    and not NOT_PLOT.match(p) and p.rstrip()[-1:] in ".!?…"):
                quote_lines = [p]
                break
    poster = next((rel for rel in pics if rel.rsplit("/", 1)[-1].startswith("MV5B")), None)
    if not poster:
        poster = next((rel for rel in pics if not rel.lower().endswith((".svg", ".ico"))
                       and (picture_size(rel) or (0, 0))[1] >= 60), None)
    dropped = [rel for rel in pics if rel != poster]
    page_lines = [l for l in nonblank if not SOURCE.match(l)]
    notes_ = [f"{len(page_lines)} lines of IMDb's page reduced to the card"] if len(page_lines) > 6 else []
    if not quote_lines:
        notes_.append("no summary or plot found")
    heading = re.sub(r"\s+-\s+IMDb\s*$", "", note.heading) or title
    out = [f"# {heading}", "", card(title, url, [e for e in extras if e], poster, quote_lines)]
    text = "\n".join(out) + "\n\n___\n" + note.footer_with_tag("#imdb")
    if not note.text.endswith("\n"):
        text = text.rstrip("\n")
    return Result(note.name, "imdb", "whole page" if len(page_lines) > 6 else "short", text,
                  [poster] if poster else [], dropped, [], notes_), None
