"""Read the reviewed folder → tags table from folder-tags.md."""
import re

from . import config


def load():
    if not config.FOLDER_TAGS.exists():
        raise SystemExit(f"{config.FOLDER_TAGS.name} is missing: copy folder-tags.example.md to it and fill it in")
    table = {}
    for line in config.FOLDER_TAGS.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("Notes folder", "Detection") or set(cells[0]) <= {"-", ":"}:
            continue
        tags = re.findall(r"#[A-Za-z][\w/-]*", cells[2])
        table[cells[0]] = tags
    return table
