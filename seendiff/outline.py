"""Outline: the structure of a changed file, for the right panel's outline tab.

Language-agnostic by construction. It reads nothing but the Pygments token
classes the file is already highlighted with, which every lexer shares (a
function name is ``nf`` in Python, Go and C alike, a tag is ``nt`` in JSX, HTML
and XML), plus indentation for nesting. No grammar per language, no new
dependency, so it works wherever highlighting works and stays silent where it
doesn't.

A row becomes a node when it is one of:

- a heading (``gh``/``gu``): Markdown, reST. Nested by heading level.
- a definition: a declaration keyword (``def``, ``class``, ``func``, ``fn``…)
  followed by a name, after any modifiers; ``const``/``let``/``var`` only when
  the value is a function or the name is a Component; or a definition-name
  token (``nf``/``nc``) near the start of the line, which covers languages
  that declare without a keyword (Java and C methods).
- an opening tag (``<Name``): JSX, TSX, HTML, Vue, Svelte, XML.
- a key at the start of a line (``nt`` without ``<``): JSON, YAML, CSS.

Nesting comes from indentation, which real code nearly always has: a node
sits inside the nearest node above it that is indented less. Each node also
gets the last row it spans, so the viewer can tell which nodes hold changes.
"""
from __future__ import annotations

TAB = 4
MAX_NODES = 2000

DECL = {"def", "class", "function", "func", "fn", "struct", "interface",
        "enum", "trait", "impl", "type", "module", "namespace", "object",
        "record", "protocol", "extension", "union", "mod", "macro", "sub",
        "proc", "defmodule", "defp", "defn", "component", "service"}
VARS = {"const", "let", "var", "val"}
MODIFIERS = {"export", "default", "async", "public", "private", "protected",
             "static", "abstract", "final", "pub", "override", "virtual",
             "sealed", "partial", "internal", "open", "inline", "extern",
             "unsafe", "declare", "readonly", "data", "suspend", "local"}
# a line that starts like this is a statement, never a definition
NOT_DEF = {"return", "new", "throw", "await", "yield", "if", "else", "elif",
           "for", "while", "case", "raise", "print", "assert", "with", "del"}


def _indent(text: str) -> int:
    n = 0
    for ch in text:
        if ch == " ":
            n += 1
        elif ch == "\t":
            n += TAB
        else:
            break
    return n


def _is_name(cls: str) -> bool:
    return cls.startswith("n") and cls not in ("nt", "na", "nd", "nb", "bp")


def _node(toks: list[tuple[str, str]]) -> tuple[str, str] | None:
    """(kind, name) for one row's tokens, or None."""
    sig = [(c, t.strip()) for c, t in toks if t.strip()]
    if not sig:
        return None
    c0, t0 = sig[0]

    if c0 in ("gh", "gu"):
        name = t0.lstrip("#").strip() or "".join(t for _, t in sig[1:]).strip()
        return ("h", name) if name else None

    # a definition wins over a tag on the same line: `const Card = () => <div>`
    # is Card, not div
    if t0 not in NOT_DEF:
        hit = _definition(sig)
        if hit:
            return hit

    # an opening tag anywhere on the line: "<" right before a tag name, and
    # not right after a name, which makes it a type argument (`Foo<typeof x>`)
    for k, (c, t) in enumerate(sig):
        if c == "nt" and k and sig[k - 1][1].endswith("<") \
                and not sig[k - 1][1].endswith("</") \
                and not (k >= 2 and sig[k - 1][1] == "<"
                         and _is_name(sig[k - 2][0])):
            return ("tag", t)

    if c0 == "nt":                       # JSON/YAML key, CSS selector
        return ("key", t0.strip("\"'"))
    return None


def _definition(sig) -> tuple[str, str] | None:
    words = [t for _, t in sig]
    k = 0
    while k < len(sig) and sig[k][0].startswith("k") and sig[k][1] in MODIFIERS:
        k += 1
    if k < len(sig) and sig[k][0].startswith("k"):
        kw, rest = sig[k][1], sig[k + 1:]
        if rest and rest[0][1] == "(":        # Go's receiver: func (s *T) Name
            depth = 0
            for j, (_, t) in enumerate(rest):
                depth += t.count("(") - t.count(")")
                if depth <= 0:
                    rest = rest[j + 1:]
                    break
        # the defined name: a definition-name token if the lexer marks one,
        # else the first name after the keyword
        name = next((t for c, t in rest if c in ("nf", "nc", "fm")), None) \
            or next((t for c, t in rest[:3] if _is_name(c)), None)
        # `type X,` inside an import list names a type, it doesn't define one
        if [t for _, t in rest][-1:] == [","] and len(rest) == 2:
            return None
        if kw in DECL and name:
            return ("def", name)
        if kw in VARS and name:
            # a function, or a Component; an ALL_CAPS constant is neither
            if _is_function(words[k + 2:]) \
                    or (name[:1].isupper() and not name.isupper()):
                return ("def", name)
            return None
    # keyword-less definitions: a definition-name token early in the line,
    # not reached through a "." (a method call or attribute), except a
    # leading "." (a CSS class selector)
    for j, (c, t) in enumerate(sig[:6]):
        if c in ("nf", "nc", "fm") and not (j > 1 and sig[j - 1][1].endswith(".")):
            return ("def", ("." if j == 1 and sig[0][1] == "." else "") + t)
    return None


def _is_function(tail: list[str]) -> bool:
    """Is the value assigned here a function: `= (a) =>`, `= a =>`,
    `= async …`, `= function`? `= useMemo(() => 1)` is a call, not one."""
    try:
        v = tail[tail.index("=") + 1:]
    except ValueError:
        return False
    if not v:
        return False
    if v[0] in ("function", "async"):
        return True
    if v[0] == "(" or v[0].startswith("("):
        depth = 0
        for j, t in enumerate(v):
            depth += t.count("(") - t.count(")")
            if depth <= 0:
                return any(x.startswith("=>") for x in v[j + 1:j + 3]) or ")=>" in t
        return False
    return len(v) > 1 and v[1].startswith("=>")


# a row that closes what its node opened, at the node's own indent: `}`,
# `</main>`, `);`, Ruby/Lua `end`, shell `fi`
CLOSERS = ("}", ")", "]", "</", "/>", "end", "fi", "done", "esac")


def build(rows, toks) -> list[dict] | None:
    """Outline nodes for a file, or None when it has no tokens to read.

    rows are the display rows (``.type``, ``.text``) and toks their aligned
    token lists, as highlight_rows returns them. Each node is
    ``{"i": row, "e": last row it spans, "d": nesting key, "k": kind,
    "n": name}``; the viewer turns ``d`` into a depth.
    """
    if toks is None:
        return None
    # the outline is of the file as it now stands; a deleted file has only
    # its old side to show
    side = [i for i, r in enumerate(rows) if r.type != "del"] \
        or list(range(len(rows)))
    nodes: list[dict] = []
    for i in side:
        hit = _node(toks[i])
        if not hit:
            continue
        kind, name = hit
        d = (len(rows[i].text) - len(rows[i].text.lstrip("#"))) if kind == "h" \
            else _indent(rows[i].text)
        nodes.append({"i": i, "e": len(rows) - 1, "d": d, "k": kind,
                      "n": name[:80]})
        if len(nodes) >= MAX_NODES:
            break
    # How far each node runs. A heading runs to the next heading of its level
    # or above. Anything else runs while the rows below are indented deeper,
    # through a closing row at its own indent (`}`, `</main>`, `):` before a
    # Python body), and stops at the first other row at its indent or less.
    open_: list[dict] = []
    for nd in (n for n in nodes if n["k"] == "h"):
        while open_ and open_[-1]["d"] >= nd["d"]:
            open_.pop()["e"] = nd["i"] - 1
        open_.append(nd)
    pos = {r: k for k, r in enumerate(side)}
    for nd in (n for n in nodes if n["k"] != "h"):
        end = nd["i"]
        for r in side[pos[nd["i"]] + 1:]:
            t = rows[r].text
            if not t.strip():
                continue
            ind = _indent(t)
            if ind > nd["d"] or (ind == nd["d"] and t.lstrip().startswith(CLOSERS)):
                end = r
                continue
            break
        nd["e"] = end
    return nodes
