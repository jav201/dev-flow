"""md_lines.py: the closed line grammar both readers of dev-flow records share (no CLI). Standard library only.

Every line of a file gets exactly one kind; a line no rule places is refused: kind `bad` and one finding (line number,
message). The grammar is CommonMark plus pipe tables, cut down so that what a check reads is what a reader sees.
Kinds: blank · cont (indented, under a field, cont, text or quote line) · fence (three backticks at column 0, an
optional language name; three backticks alone close it) · code · heading (`#` to `######`, spaces, a title) · row
(role head, delim or data) · quote (`>`) · rule (3+ `*` or `_`, or 3+ `-` after a blank line) · field (`- **Label:**
value`, one colon inside or after the bold; one without a bullet starts a paragraph) · text · bad.
Refused, among others: an indented line that continues nothing, a list item indented less than the item above it or
under a line without a list marker,
`~~~` and other fence forms, a setext underline, a line of only `=` or of one or two `-`, a line of dashes, colons and
pipes, a table without its delimiter row or with a row of another cell count, a table or a quote not followed by a
blank line, a list marker followed by 5+ spaces, a block or a rule that starts inside a list item, a quote or a
continuation, a line that starts with `[` (a link definition).
Plain text only (md_text.py; every kind but blank, fence and code): no tab, a code span is one backtick on each side on one line
(in one cell for a row), and outside a code span no tag or comment (`<` before a letter, `/`, `!`, `?`), no character
reference, no backslash (`\\|` in a row is a pipe), no link or image, no `~`.
md_text.py holds the inline half; md_lines re-exports content, spans, strange, readings, lead, visible, forbids, needs
(see there) so callers use one name.
Characters (every line): one trailing CR is dropped; a character of category C* (tab excepted), M*, Zl, Zp or a space
other than U+0020 and U+00A0 is a finding, first one per line, and is removed before the line is placed.
"""
import re
import unicodedata

from md_text import (DASH_RULE_RE, DELIM_SHAPE, EDGE_UNDERSCORE_RE, MARKER_RE, PIPE_RE, STAR_RULE_RE,  # noqa: F401
                     block, content, delim_shape, forbids, inline, lead, needs, plain, readings, runs, spans, strange, visible)

FENCE_OPEN_RE = re.compile(r"```[A-Za-z0-9_+-]*")
FENCE_CLOSE_RE = re.compile(r"``` *")
HEADING_RE = re.compile(r"#{1,6} +\S")
DELIM_RE = re.compile(r"\|( *:?-+:? *\|)+ *")
VISIBLE_RE = re.compile(r"\S")
SHORT_RE = re.compile(r"(?:=+|-{1,2}) *")
FIELD_RE = re.compile(r"(?:[-*+] +)?\*\*([^*:]+)(?::\*\*|\*\*:)(?!:) *(.*)")
UNDER_FIELD = "text directly under a field: indent it to continue the field"
PLACEHOLDER_RE = re.compile(r"(?:tbd|todo|n/a|na|none|pending|to\s+be|fill\s+in)(?![A-Za-z0-9])", re.I)
PAREN_RE = re.compile(r"\([^)]*\)")
NOT_RUN_RE = re.compile(r"(?:tbd|todo|pending|to\s+be|fill\s+in)(?![A-Za-z0-9])", re.I)


class Line:
    __slots__ = ("n", "kind", "text", "role")

    def __init__(self, n, kind, text, role=""):
        self.n, self.kind, self.text, self.role = n, kind, text, role

    def __repr__(self):
        return f"Line({self.n}, {self.kind!r}, {self.text!r}, {self.role!r})"


class _State:
    def __init__(self, texts):
        self.texts = texts
        self.prev = None
        self.fence = None
        self.table = None
        self.pos = 0
        self.col = 0
        self.marked = False
        self.bare = False

    def placed(self, kind, text):
        """The shape of the line above; the nearest line that is not a continuation: its content column, a bare field?"""
        self.prev = kind
        if kind != "cont":
            m = MARKER_RE.match(text)
            self.marked = bool(m) and kind in ("text", "field")
            self.col = m.end() if self.marked else 0
            self.bare = kind == "field" and not m


def cells(text):
    """The cells of a table row, trimmed of spaces (only), `\\|` read as a pipe."""
    s = text.strip(" ")[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip(" ").replace("\\|", "|") for c in PIPE_RE.split(s)]


def clean(s):
    """A value without markup: backticks, `*`, and underscores that start or end a word (`_Where_`, not `a_b`)."""
    return EDGE_UNDERSCORE_RE.sub("", s.replace("`", "").replace("*", ""))


def label(s):
    """A field label or a column header as a key: no markup, no parenthesis, lower case, single spaces, no final colon."""
    return " ".join(PAREN_RE.sub(" ", clean(s).lower()).split()).rstrip(":").strip()


def placeholder(text, record=False):
    """'is empty' / 'is a placeholder' / None, after leading symbols are stripped. record=True is the `Not run` list of
    a validation record, where `none` and `n/a` are answers, not placeholders."""
    word = re.sub(r"^[\W_]+", "", text)
    if not word:
        return "is empty"
    return "is a placeholder" if (NOT_RUN_RE if record else PLACEHOLDER_RE).match(word) else None


def invisible(c):
    cat = unicodedata.category(c)
    if cat[0] in "CM" or cat in ("Zl", "Zp"):
        return c != "\t"
    return cat == "Zs" and c not in "  "


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        raw = f.read().split("\n")
    if raw[-1] == "":
        raw.pop()
    texts, finds = [], []
    for n, text in enumerate(raw, 1):
        text = text[:-1] if text.endswith("\r") else text
        bad = [c for c in text if invisible(c)]
        if bad:
            finds.append((n, f"character U+{ord(bad[0]):04X} (invisible or combining): remove it"))
        texts.append("".join(c for c in text if not invisible(c)))
    return texts, finds


def _bad(msg, role=""):
    return "bad", role, msg


def _in_fence(st, text):
    if FENCE_CLOSE_RE.fullmatch(text):
        st.fence = None
        return "fence", "", None
    if text.lstrip(" ").startswith("```"):
        return _bad("a fence line inside a fence: close the fence with three backticks alone at column 0")
    return "code", "", None


def _fence_open(st, i, text):
    if FENCE_OPEN_RE.fullmatch(text):
        st.fence = i + 1
        return "fence", "", None
    return _bad("fence form: three backticks at column 0, nothing else")


def _head(st, i, text, k):
    if st.prev not in (None, "blank", "heading"):
        return _bad("a table starts after a blank line or a heading: put a blank line before it", "head")
    nxt = st.texts[i + 1] if i + 1 < len(st.texts) else ""
    if not (DELIM_RE.fullmatch(nxt) and len(cells(nxt)) == k):
        return _bad(f"a table needs its delimiter row: put '|---|' with {k} cell(s) under the header", "head")
    return "row", "head", None


def _row(st, i, text):
    k = len(cells(text))
    if st.table is None:
        st.table, st.pos = k, 0
        return _head(st, i, text, k)
    st.pos += 1
    if st.pos == 1 and DELIM_RE.fullmatch(text):
        return "row", "delim", None
    if k != st.table:
        return _bad(f"row has {k} cells, header has {st.table}: a renderer hides or pads the difference, "
                    f"give it {st.table}", "data")
    return "row", "data", None


def _indented(st, text):
    if st.prev not in ("field", "cont", "text", "quote"):
        return _bad("indented line that continues nothing: remove the indent or the blank line above it")
    rest = text.lstrip(" ")
    if MARKER_RE.match(rest) and not st.marked:
        return _bad("a list item under a paragraph starts a new list: give the line above a bullet or remove the marker")
    if MARKER_RE.match(rest) and len(text) - len(rest) < st.col:
        return _bad(f"a list item indented less than the item above it is a new item: indent it by {st.col} spaces or more")
    return "cont", "", None


def _field(st, text):
    if MARKER_RE.match(text) or st.prev in (None, "blank", "heading", "rule") or (st.prev in ("field", "cont") and st.bare):
        return "field", "", None
    return _bad(UNDER_FIELD)


def _text(st, text):
    if st.prev in ("field", "cont") and not MARKER_RE.match(text):
        return _bad(UNDER_FIELD)
    return "text", "", None


def _shape(st, i, text):
    """One dispatch: the kind, role and refusal of one line. The last branch is reached only by a line no rule placed."""
    if st.fence is not None:
        return _in_fence(st, text)
    if st.table is not None and not text.startswith("|"):
        st.table = None
        if text.strip(" "):
            return _bad("a table ends with a blank line: put one before this line")
    if not text.strip(" "):
        return "blank", "", None
    if st.prev == "quote" and text[0] not in "> ":
        return _bad("a block quote ends with a blank line: put one before this line")
    if text[0] == " ":
        return _indented(st, text)
    if text.startswith(("```", "~~~")):
        return _fence_open(st, i, text)
    if text.startswith("#"):
        return ("heading", "", None) if HEADING_RE.match(text) else _bad("heading form: '#' to '######', spaces, a title")
    if text.startswith("|"):
        return _row(st, i, text)
    if text.startswith(">"):
        return "quote", "", None
    if SHORT_RE.fullmatch(text):
        return _bad("a line of only '=' or '-' : remove it or write a rule '---' after a blank line")
    if STAR_RULE_RE.fullmatch(text) or DASH_RULE_RE.fullmatch(text) and st.prev in (None, "blank"):
        return "rule", "", None
    if DASH_RULE_RE.fullmatch(text):
        return _bad("underline directly under text: that is a heading by underline, put a blank line above it")
    if delim_shape(text):
        return _bad(DELIM_SHAPE)
    if FIELD_RE.match(text):
        return _field(st, text)
    if VISIBLE_RE.match(text):
        return _text(st, text)
    return _bad("a line that starts with a tab or a no-break space: start it with a visible character")


def load(path):
    """-> (lines, finds): a Line per line of the file (n, kind, text, role) and the findings (n, message) in line
    order. Raises OSError or UnicodeDecodeError."""
    texts, finds = _read(path)
    st, lines = _State(texts), []
    for i, text in enumerate(texts):
        kind, role, msg = _shape(st, i, text)
        st.placed(kind, text)
        msg = msg or inline(kind, text)
        if msg:
            finds.append((i + 1, msg))
            kind = "bad"
        lines.append(Line(i + 1, kind, text, role))
    if st.fence is not None:
        lines[st.fence - 1].kind = "bad"
        finds.append((st.fence, "fence is never closed: add a line of three backticks"))
    finds.sort(key=lambda f: f[0])
    return lines, finds


def tables(lines):
    """The tables of a file as lists of Lines (head, delim, data rows), as a reader groups them."""
    out, cur = [], None
    for line in lines:
        if line.role == "head":
            cur = [line]
            out.append(cur)
        elif line.role and cur is not None:
            cur.append(line)
        else:
            cur = None
    return out
