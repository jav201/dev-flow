"""handback_lines.py: the line reading of a hand-back file for handback_check.py (no CLI). Standard library only.

classify(lines) gives one (kind, item) per line. Kinds: strict (a line `Not run: <item>` at column 0), title (`## Not run`, `5. NOT RUN`,
`**Not run:**`), attempt (a line that reads as `not run` with `:`, `(`, a dash, or a qualifier of no `.` or `:` and a colon, after a
lead of spaces, quote, heading, list, number and task markers; item = what a version must carry), part (a line under a Not run
title, an empty strict line or an attempt whose rest is empty or `None.`, up to a boundary) and plain. A part ends at a heading, a bold label, a Not
run title, or a higher number at column 0 when its opening line started with a number; a strict line, a title and an attempt
never end it. Every word rule goes through md_lines.forbids (both markup readings).
"""
import re

import md_lines

NOT_RUN = "Not run: "
LEAD = r"(?: *(?:[>#+*-]|[0-9]{1,9}[.)]|\[[ xX]\]))* *"
CUT = r"(?: *(?:[>#]|(?:[-+*]|[0-9]{1,9}[.)]|\[[ xX]\])(?= |$)))* *"
TITLE_RE = re.compile("^" + LEAD + r"not[ _-]*run:?$", re.I)
ATTEMPT_RE = re.compile("^" + LEAD + r"not[ _-]*run(?!\w)(?: *[*_]*(?:[:\u2014\u2013-] *[*_]*|(?=\())(?P<item>.*)"
                        r"|(?P<qual>[^.:]*:)(?P<qitem>.*))$", re.I)
LINE_RE = re.compile("^" + CUT + "(?P<item>.*)$")
BREAK = ("", "None.")


def words(text):
    return " ".join(text.split())


def flat(line):
    """-> the line with each tab and no-break space turned into a space."""
    return line.replace("\t", " ").replace("\u00a0", " ")


def numbered(line):
    """-> the number a line starts with when `.` or `)` and a space, a tab, U+00A0 or the end follow (1 to 9 digits), else None."""
    n = len(line) - len(line.lstrip("0123456789"))
    return int(line[:n]) if 0 < n < 10 and line[n:n + 2] in (".", ")") + tuple(f"{c}{w}" for c in ".)" for w in " \t\u00a0") else None


def bold_label(line):
    """-> True for one bold span (no `*` in it) followed by colons only whose text plus those colons, end spaces trimmed, one final colon
    removed and end spaces trimmed again, holds a letter or a digit and ends with no `:`, `.`, `!` or `?`."""
    bare = flat(line).strip(" ")
    body = bare.rstrip(":")
    if not (body.startswith("**") and body.endswith("**") and len(body) > 4) or "*" in body[2:-2]:
        return False
    text = (body[2:-2] + bare[len(body):]).strip(" ")
    if text.endswith(":"):
        text = text[:-1].rstrip(" ")
    return any(c.isalnum() for c in text) and not text.endswith((":", ".", "!", "?"))


def ends_part(line, start):
    """-> True when the line closes a Not run part: a heading, a bold label, or a higher number at column 0."""
    higher = start is not None and (numbered(line) or 0) > start
    return flat(line).strip(" ").startswith("#") or bold_label(line) or higher


def attempt_item(match):
    """-> (the item a version must carry, the rest after the separator or the qualifier's colon) of an ATTEMPT_RE match."""
    if match.group("item") is not None:
        rest = words(match.group("item"))
        return rest, rest
    rest = words(match.group("qitem"))
    return (words(match.group("qual") + match.group("qitem")) if rest else ""), rest


def classify(lines):
    """-> [(kind, item)] per line, as the module text says."""
    out, part, start = [], False, None
    for line in lines:
        text = flat(line)
        attempt = None if line.startswith(NOT_RUN) else md_lines.forbids(ATTEMPT_RE, text)
        if line.startswith(NOT_RUN):
            out.append(("strict", words(line[len(NOT_RUN):])))
            if not out[-1][1]:
                part, start = True, None
        elif md_lines.forbids(TITLE_RE, text):
            out.append(("title", ""))
            part, start = True, numbered(line)
        elif attempt:
            item, rest = attempt_item(attempt[0])
            out.append(("attempt", item))
            if rest in BREAK:
                part, start = True, numbered(line)
        else:
            part = part and not ends_part(line, start)
            shown = part and text.strip(" ")
            out.append(("part", words(md_lines.forbids(LINE_RE, text)[0].group("item"))) if shown else ("plain", ""))
    return out
