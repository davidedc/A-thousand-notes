"""Decode a Notes table (com.apple.notes.table) from its mergeable data (ZMERGEABLEDATA1).

The table is a CRDT: an ICTable map whose crRows / crColumns are ordered sets of UUIDs and whose
cellColumns is a dictionary column -> (dictionary row -> cell text). Indices into the key, type and
UUID lists are 0-based. Field numbers follow apple_cloud_notes_parser's notestore.proto.
"""
from .proto import decompress, fields, first


def _all(b, num):
    return [v for f, _, v in fields(b) if f == num]


def _objid(b):
    """ObjectID { 2: unsigned int, 4: string, 6: object index }"""
    out = {}
    for f, _, v in fields(b):
        out[f] = v
    return out


def decode_table(data):
    """Return a list of rows (lists of cell strings), or None if the data isn't a table."""
    raw = decompress(data)
    d = first(first(raw, 2), 3)
    entries = _all(d, 3)
    keys = [v.decode() for v in _all(d, 4)]
    types = [v.decode() for v in _all(d, 5)]
    uuids = _all(d, 6)

    def uuid_of(entry):
        m = first(entry, 13)
        me = first(m, 3)
        return uuids[_objid(first(me, 2)).get(2, 0)]

    def ref(objid_bytes):
        return entries[_objid(objid_bytes).get(6, 0)]

    root = None
    for e in entries:
        m = first(e, 13)
        if m is not None and types[first(m, 1) or 0] == "com.apple.notes.ICTable":
            root = m
            break
    if root is None:
        return None
    parts = {}
    for me in _all(root, 3):
        name = keys[first(me, 1) or 0]
        if name in ("cellColumns", "crRows", "crColumns", "crTableColumnDirection"):
            parts[name] = ref(first(me, 2))

    def order(entry):
        ordered = first(entry, 16)
        ordering = first(ordered, 1)
        index = {}
        for i, att in enumerate(_all(first(ordering, 1), 2)):
            index[first(att, 2)] = i
        contents = first(ordering, 2)
        for el in _all(contents or b"", 1):
            k = uuid_of(ref(first(el, 1)))
            v = uuid_of(ref(first(el, 2)))
            if k in index:
                index[v] = index[k]
        return index, len(_all(first(ordering, 1), 2))

    rows, nrows = order(parts["crRows"])
    cols, ncols = order(parts["crColumns"])
    grid = [["" for _ in range(ncols)] for _ in range(nrows)]
    for col in _all(first(parts["cellColumns"], 6), 1):
        c = uuid_of(ref(first(col, 1)))
        coldict = ref(first(col, 2))
        for row in _all(first(coldict, 6), 1):
            r = uuid_of(ref(first(row, 1)))
            cell = ref(first(row, 2))
            note = first(cell, 10)
            text = first(note, 2) if note is not None else None
            if r in rows and c in cols and text is not None:
                grid[rows[r]][cols[c]] = text.decode("utf-8")
    direction = parts.get("crTableColumnDirection")
    if direction is not None:
        reg = first(direction, 1)
        if reg is not None and first(reg, 2) is not None and b"RightToLeft" in ref(first(reg, 2)):
            grid = [list(reversed(r)) for r in grid]
    return grid
