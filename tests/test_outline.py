"""outline.py: a file's structure from its highlight tokens (README §outline)."""
from __future__ import annotations

from types import SimpleNamespace as NS

from seendiff import highlight as H
from seendiff import outline as O


def outline(name: str, src: str, types: list[str] | None = None):
    lines = src.rstrip("\n").split("\n")
    types = types or ["ctx"] * len(lines)
    rows = [NS(type=t, text=x) for t, x in zip(types, lines)]
    return O.build(rows, H.highlight_rows(rows, name))


def shape(nodes):
    """(first line, last line, kind, name), 1-based, for readable asserts."""
    return [(n["i"] + 1, n["e"] + 1, n["k"], n["n"]) for n in nodes]


JSX = """\
export default function Page({ user }) {
  const total = useMemo(() => 1, []);
  const onClick = () => save();
  return (
    <Layout title="Home">
      <Header user={user} />
      <main>
        {items.map(i => <Card key={i.id} />)}
      </main>
    </Layout>
  );
}
const Card = ({ title }) => <div>{title}</div>;
"""


def test_jsx_reads_as_the_component_tree():
    assert shape(outline("page.jsx", JSX)) == [
        (1, 12, "def", "Page"),
        (3, 3, "def", "onClick"),        # a function const; `total` is a value
        (5, 10, "tag", "Layout"),
        (6, 6, "tag", "Header"),
        (7, 9, "tag", "main"),           # runs through its closing </main>
        (8, 8, "tag", "Card"),
        (13, 13, "def", "Card"),         # the definition, not the <div> it returns
    ]


def test_nesting_is_by_indent():
    nodes = outline("page.jsx", JSX)
    assert [n["d"] for n in nodes] == [0, 2, 4, 6, 6, 8, 0]


def test_python_classes_and_methods():
    src = """\
class Store:
    def __init__(self):
        self.x = foo.bar()

    @property
    def size(self):
        return len(self.x)

def main():
    print(Store())
"""
    assert shape(outline("a.py", src)) == [
        (1, 7, "def", "Store"), (2, 3, "def", "__init__"),
        (6, 7, "def", "size"), (9, 10, "def", "main")]


def test_go_method_is_named_after_its_receiver():
    src = "func (s *Server) Start() error {\n\treturn nil\n}\n"
    assert shape(outline("a.go", src)) == [(1, 3, "def", "Start")]


def test_markdown_headings_nest_by_level_including_the_last_line():
    src = "# Title\n\ntext\n\n## Install\n\n### From source\n\n## Usage"
    assert shape(outline("doc.md", src)) == [
        (1, 9, "h", "Title"), (5, 8, "h", "Install"),
        (7, 8, "h", "From source"), (9, 9, "h", "Usage")]
    assert [n["d"] for n in outline("doc.md", src)] == [1, 2, 3, 2]


def test_ts_noise_stays_out():
    src = """\
import { type ToolLimit, } from "x";
import {
  type ToolProps,
} from "y";
const TOOL_SLUG = "audit";
type Props = ReturnType<typeof load>;
export async function load(id: string) {
  return fetch(id);
}
"""
    # no import specifier, no ALL_CAPS constant, no `typeof` read as a tag
    assert shape(outline("t.ts", src)) == [
        (6, 6, "def", "Props"), (7, 9, "def", "load")]


def test_css_selectors_and_yaml_keys():
    assert [n["n"] for n in outline("s.css", "body {\n  margin: 0;\n}\n.card {\n}\n")] \
        == ["body", ".card"]
    assert shape(outline("c.yaml", "services:\n  web:\n    image: nginx\n")) == [
        (1, 3, "key", "services"), (2, 3, "key", "web"), (3, 3, "key", "image")]


def test_outline_is_of_the_new_side():
    src = "def old():\n    pass\ndef new():\n    pass\n"
    nodes = outline("a.py", src, ["del", "del", "add", "add"])
    assert [n["n"] for n in nodes] == ["new"]


def test_a_deleted_file_outlines_its_old_side():
    nodes = outline("a.py", "def gone():\n    pass\n", ["del", "del"])
    assert [n["n"] for n in nodes] == ["gone"]


def test_no_tokens_no_outline():
    rows = [NS(type="ctx", text="def f(): pass")]
    assert O.build(rows, None) is None
    assert outline("notes.unknownext", "def f(): pass") is None
