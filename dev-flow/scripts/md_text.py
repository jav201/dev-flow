"""md_text.py: the inline half of the closed line grammar (no CLI). Standard library only. It imports nothing from this
folder: md_lines.py imports it and re-exports its names, so callers write `md_lines.content` and so on.

  content(text)    a line without its leading spaces, its quote mark `>` and ONE list marker of any kind (`-`, `*`, `+`,
                   `1.`, `1)`): the string the content rule reads
  block(kind, t)   the content rule (J-2, K-1, K-3, K-5) of a text, quote or cont line, and the marker of a field line
  plain(seg, row)  the plain-text rule (J-3) of a line, or of one cell of a row
  inline(kind, t)  block() then plain() for one placed line: the refusal or None
  spans(line)      the contents of the code spans of a Line, paired left to right as plain() pairs them (per cell
                   for a row; an unpaired last backtick opens no span)
  strange(text)    the first character outside the closed alphabet (K-12, K-14, M-7), or None: printable ASCII U+0020
                   to U+007D (so not `~`, which strikes text through) and a closed list of symbols with no look-alike of
                   a letter, `,`, `(`, `.`, `/`, `_`, `-` or `>` (the em dash excepted, a documented limit)
  readings(text)   the two readings of a checked value (M-1): (joined, spaced), `*` and backticks removed or each one
                   a space; in both, underscores at the start or end of a word dropped and runs of spaces collapsed
  lead(line)       the lead token of a Line (M-2): a heading's first title token; the first token of a text, field or
                   quote line after ONE list marker and one task box; a row's first cell; '' for any other line
  visible(token)   a lead token as a reader sees it: no `*`, backtick or word-edge `_`, one leading `(`, `[`, `"` or `'` off
  forbids(rx, t)   O-1: the matches of rx in the first reading of t that holds one; [] (false) when neither does
  needs(rx, t)     O-1: the first match of rx in each reading of t; [] (false) unless BOTH readings hold one
Every rule that looks for a word reads a value through these two (tests/test_word_rules.py holds it).
"""
import re

MARKER_RE = re.compile(r"([-*+]|\d{1,9}[.)])(?= |$)( *)")
PIPE_RE = re.compile(r"(?<!\\)\|")
TASK_RE = re.compile(r"\[[ xX]\] [^:]")
UNDERLINE_RE = re.compile(r"(?:=+|-+) *")
DASH_RULE_RE = re.compile(r"(?:- *){3,}")
STAR_RULE_RE = re.compile(r"(?:\* *){3,}|(?:_ *){3,}")
DELIM_SHAPE_RE = re.compile(r"[-:| ]*-[-:| ]*")
OUTSIDE = ((re.compile(r"<[A-Za-z/!?]"), "'<' before a letter, '/', '!' or '?' reads as a tag, a comment or a link: "
                                         "put it in a code span or add a space after '<'"),
           (re.compile(r"&#?[A-Za-z0-9]+;"), "character reference: write the character itself"),
           (re.compile(r"\\"), "backslash outside a code span: put it in a code span"),
           (re.compile(r"\]\(|\]\["), "a link or an image ('](' or ']['): write plain text"),
           (re.compile(r"~"), "a tilde outside a code span: a renderer may strike the text; write the word or use a code span"))
ALPHABET = frozenset(map(chr, range(0x20, 0x7E))) | frozenset("—…•×→←↑↓≥≤≠≈±°§⚠✓✗✔✖▪●")
EDGE_UNDERSCORE_RE = re.compile(r"(?<![^\W_])_+|_+(?![^\W_])")
TASK_BOX_RE = re.compile(r"\[[ xX]\] ")
BLOCK_START = "a block starts inside a list item, a quote or a continuation: start it at column 0 after a blank line"
DELIM_SHAPE = "a line of dashes, colons and pipes reads as a table's delimiter row: start a table with '|', or reword the line"


def delim_shape(s):
    """Only `-`, `:`, `|` and spaces, with a `-` and a `:` or `|`: a delimiter row to a renderer (K-3)."""
    return bool(DELIM_SHAPE_RE.fullmatch(s)) and (":" in s or "|" in s)


def _lead(text):
    rest = text.lstrip(" ")
    if rest.startswith(">"):
        rest = rest[1:].lstrip(" ")
    return rest, MARKER_RE.match(rest)


def content(text):
    rest, m = _lead(text)
    return rest[m.end():] if m else rest


def block(kind, text):
    """A field's value follows its bold label on the same line, so it is inline text and starts no block
    (`- **Pass threshold:** >= 2` is a threshold); only the field's marker is read."""
    if kind == "cont" and text.lstrip(" ").startswith(">"):
        return BLOCK_START
    rest, m = _lead(text)
    if kind == "quote" and not rest:
        return None
    if kind in ("quote", "cont") and delim_shape(rest):
        return DELIM_SHAPE
    if m and len(m.group(2)) >= 5:
        return "a list marker followed by five or more spaces starts a code block: put one space after the marker"
    if kind == "field":
        return None
    rest = content(text)
    if m and not rest:
        return "a list item with nothing after its marker: write its text or remove the marker"
    if rest.startswith(("#", ">", "```", "~~~", "|")) or MARKER_RE.match(rest) \
            or any(rx.fullmatch(rest) for rx in (UNDERLINE_RE, DASH_RULE_RE, STAR_RULE_RE)):
        return BLOCK_START
    if rest.startswith("[") and not TASK_RE.match(rest):
        return "a line that starts with '[' reads as a link definition: reword the start of the line"
    return None


def plain(seg, row=False):
    if "\t" in seg:
        return "tab: use spaces"
    if "``" in seg:
        return "two or more backticks in a row: a code span is one backtick on each side"
    if seg.count("`") % 2:
        where = "in its cell" if row else "on its line"
        return f"an odd number of backticks: close each code span {where}"
    for part in seg.split("`")[::2]:
        part = part.replace("\\|", "") if row else part
        msg = next((m for rx, m in OUTSIDE if rx.search(part)), None)
        if msg:
            return msg
    return None


def inline(kind, text):
    if kind in ("blank", "fence", "code", "bad"):
        return None
    if kind == "row":
        return next((m for m in (plain(c, True) for c in PIPE_RE.split(text.strip(" "))) if m), None)
    return (block(kind, text) if kind in ("text", "quote", "cont", "field") else None) or plain(text)


def spans(line):
    if line.kind in ("blank", "fence", "code"):
        return []
    segs = PIPE_RE.split(line.text.strip(" ")) if line.role else [line.text]
    parts = [seg.split("`") for seg in segs]
    return [s for p in parts for s in p[:len(p) - 1 + len(p) % 2][1::2]]


def strange(text):
    return next((c for c in text if c not in ALPHABET), None)


def _reading(text, sub):
    return re.sub(" +", " ", EDGE_UNDERSCORE_RE.sub("", text.replace("`", sub).replace("*", sub))).strip(" ")


def readings(text):
    return _reading(text, ""), _reading(text, " ")


def forbids(rx, text):
    return next((ms for ms in (list(rx.finditer(r)) for r in readings(text)) if ms), [])


def needs(rx, text):
    ms = [rx.search(r) for r in readings(text)]
    return ms if all(ms) else []


def runs(lines):
    """The Lines grouped as a reader groups them: the rows of one table together, every other line alone."""
    i = 0
    while i < len(lines):
        j = next((k for k in range(i, len(lines)) if not lines[k].role), len(lines)) if lines[i].role else i + 1
        yield lines[i:j]
        i = j


def lead(line):
    if line.kind == "row":
        return PIPE_RE.split(line.text.strip(" "))[1].strip(" ")
    if line.kind == "heading":
        rest = line.text.lstrip("#").lstrip(" ")
    elif line.kind in ("text", "field", "quote"):
        rest = content(line.text)
        box = TASK_BOX_RE.match(rest)
        rest = rest[box.end():] if box else rest
    else:
        return ""
    return rest.split(" ", 1)[0]


def visible(token):
    t = EDGE_UNDERSCORE_RE.sub("", token.replace("*", "").replace("`", ""))
    return t[1:] if t.startswith(("(", "[", '"', "'")) else t
