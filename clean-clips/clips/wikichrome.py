"""wikichrome: a page clipped from a wiki loses its "edit" links and the wiki's menus.

An edit link is a link labelled edit, edit source, editbeta, Modifica, Modifier, Bearbeiten or Editar whose
address opens a wiki's editor (action=edit, veaction=edit or /editor/), with whatever wraps it:

    ## History[ [edit](https://en.wikipedia.org/w/index.php?title=Some_page&action=edit&section=2) ]  ->  ## History
    ## [ [edit](…) ] See also                                                                       ->  ## See also
    **Overview** *[edit](…)*                                                                         ->  **Overview**
    Early life[edit]                                                                                 ->  Early life

A line left holding only "##" (some wikis put the link on a heading of its own) goes. Then the wiki's menus:
"Contents" with nothing listed under it, its "[hide]" / "[show]" switch, and the side menus (Personal tools,
Namespaces, Views, Navigation, Interaction, Tools, Print/export, Languages and the pages they list, the links
to the same article in other languages, "Hidden categories:" and its list). A table of contents that lists the
article's sections stays, and so does every other line.
"""
import re

from .common import Result
from .furniture import keep_as_is

LABEL = r"(?:edit(?:❲\d+❳)?|edit source|editbeta|edit section|modifica(?: wikitesto)?|modifier(?: le code)?|bearbeiten|quelltext bearbeiten|editar(?: código)?)"
EDIT_URL = r"https?://[^)\s]*(?:[?&](?:v?e?action=edit|veaction=edit)|/editor/)[^)\s]*"
ONE = r"\[" + LABEL + r"\]\(" + EDIT_URL + r"\)"
GROUP = re.compile(r"(?i)\s*\*?(?:\[\s*" + ONE + r"(?:\s*\|\s*" + ONE + r")*\s*\]|" + ONE + r"(?:\s*\|\s*" + ONE + r")*)\*?")
BARE = re.compile(r"(?<=\S)\[edit\]\s*$")
SWITCH = re.compile(r"(?i)^\s*\[\s*(?:\[(?:hide|show)\]\([^)]*\)|hide|show)\s*\]\s*$")
MENU_WORDS = re.compile(
    r"(?i)^(?:personal tools|not logged in|talk(?: for this ip address)?|contributions|create account|log in|namespaces|"
    r"article|variants|views|read|edit|view history|more|search|navigation(?: menu)?|navigation main page|main page|"
    r"contents|featured content|current events|random article|random author|random book|donate(?: to wikipedia)?|"
    r"wikipedia store|interaction|contribute|help|learn to edit|about wikipedia|community portal|recent changes|"
    r"contact page|tools|what links here|related changes|upload file|special pages|permanent link|page information|"
    r"wikidata item|cite this page|print/export|create a book|download as pdf|download as epub|printable version|"
    r"languages|edit links|in other projects|wikimedia commons|discussion|scriptorium|community|portals|"
    r"hidden categories:?|categories:?)$")
WIKI = re.compile(r"https?://(?:[\w-]+\.)*(?:wikipedia|wikimedia|wikisource|wikibooks|wikiquote|wiktionary|wikidata|"
                  r"wikiversity|wikinews|wikivoyage|mediawiki|wikimediafoundation)\.org/")
LANG = re.compile(r"https?://(?:www\.)?([a-z-]{2,12})(?:\.m)?\.wiki(?:pedia|source|books|quote)\.org/")
OWN_PAGE = re.compile(r"(?i)/wiki/(?:(?:Category|Special|Help|Wikipedia|Portal|Template|File_talk|Talk|User|Speciale|Aiuto|"
                      r"Categoria|Discussione|Utente|Spezial|Hilfe|Kategorie|Benutzer|Diskussion|Sp%C3%A9cial|Spécial|Aide|"
                      r"Cat%C3%A9gorie|Catégorie|Utilisateur|Discussion|Especial|Ayuda|Categor%C3%ADa|Categoría|Usuario):|"
                      r"(?:Main_Page|Pagina_principale|Hauptseite|Wikip%C3%A9dia:Accueil_principal|Wikipedia:Portada)(?:$|[#?]))")


def plain(line):
    s = re.sub(r"^\s*(?:[*+-]\s+|\d+\.\s+|#{1,6}\s*)", "", line).strip()
    return re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s).strip(" *_")


def menu_line(line, lang):
    """A line of a wiki's side menu: one of its words, or a list item linking only to the wiki's own pages
    (its main page, Special:, Help:, Category: …) or to the article in another language than `lang`."""
    p = plain(line)
    if not p:
        return False
    if MENU_WORDS.match(p):
        return True
    links = re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", line)
    rest = re.sub(r"\[[^\]]*\]\([^)]*\)", "", line).strip(" *-0123456789.")
    other = lambda u: LANG.match(u) and LANG.match(u).group(1) != lang
    return bool(links) and not rest and all(WIKI.match(u) and (other(u) or OWN_PAGE.search(u)
                                                               or re.search(r"index\.php\?|action=", u)) for u in links)


def is_wiki(note):
    from .sitemenus import source
    return bool(WIKI.match(source(note) or ""))


def plan(note):
    lines = note.body.split("\n")
    n = len(lines)
    fence, code = [False] * n, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            fence[i] = True
        elif code:
            fence[i] = True
    drop, repl, edits = set(), {}, 0
    wiki = is_wiki(note)
    for i in range(1, n):
        if fence[i]:
            continue
        l = lines[i]
        new, k = GROUP.subn("", l)
        if wiki:
            new, k2 = BARE.subn("", new)
            k += k2
        if k:
            edits += k
            if re.fullmatch(r"\s*#{1,6}\s*", new) or not new.strip():
                drop.add(i)
            else:
                new = re.sub(r"^(\s*#{1,6})(?=[^\s#])", r"\1 ", new)   # "## [ [edit](…) ]Summary" -> "## Summary"
                repl[i] = new.rstrip() if l == l.rstrip() else new.rstrip() + l[len(l.rstrip()):]
    if not wiki:
        return drop, repl, edits, 0
    menus = 0
    from .sitemenus import source
    lang = (LANG.match(source(note) or "") or [None, None])[1]
    nxt = lambda i: next((j for j in range(i + 1, n) if lines[j].strip() and j not in drop), n)
    for i in range(1, n):                            # "Contents" with nothing listed, and its hide/show switch
        if fence[i]:
            continue
        if SWITCH.match(lines[i]):
            drop.add(i)
            menus += 1
        elif plain(lines[i]).lower() == "contents":
            j = nxt(i)
            while j < n and SWITCH.match(lines[j]):
                j = nxt(j)
            if j >= n or lines[j].lstrip().startswith("#"):
                drop.add(i)
                menus += 1
    run = []                                         # the side menus: four or more menu lines together

    def flush():
        nonlocal menus
        if len(run) >= 4:
            drop.update(run)
            menus += len(run)
        run.clear()
    for i in range(1, n):
        if not lines[i].strip() or i in drop:
            continue
        if not fence[i] and menu_line(lines[i], lang):
            run.append(i)
        else:
            flush()
    flush()
    return drop, repl, edits, menus


def is_family(note):
    if note.name in keep_as_is():
        return False
    drop, repl, _, _ = plan(note)
    return bool(drop or repl)


def extract(note):
    drop, repl, edits, menus = plan(note)
    if not drop and not repl:
        return None, "nothing to change"
    lines = note.body.split("\n")
    out, gap = [], False
    for i, l in enumerate(lines):
        if i in drop:
            gap = True
            continue
        if not l.strip() and gap and out and not out[-1].strip():
            continue                                 # one blank line where a line went, not two
        gap = gap and not l.strip()
        out.append(repl.get(i, l))
    body = "\n".join(out)
    rows = [(lines[i].strip(), repl[i].strip()) for i in sorted(repl)] + [(lines[i].strip(), "") for i in sorted(drop)]
    notes = [f"{edits} edit links gone" if edits else "", f"{menus} menu lines gone" if menus else ""]
    return Result(note.name, "wikichrome", f"{edits} edit links, {menus} menu lines", body + note.text[len(note.body):],
                  notes=[x for x in notes if x] + [f"row: {a}␟{b}" for a, b in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: wiki edit links and menus", intro, items,
                      lambda it: [tuple(x[5:].split("␟", 1)) for x in it["notes"] if x.startswith("row: ")])
