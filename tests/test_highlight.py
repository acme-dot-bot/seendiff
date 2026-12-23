"""Highlighting: gaps in Pygments' lexers don't show as errors (highlight.py)."""
from __future__ import annotations

import unittest

from seendiff import highlight as H


def tokens(text, filename):
    return H.tokenize_lines(text, H.resolve_lexer(filename), text.count("\n") + 1)


class TestHighlight(unittest.TestCase):
    def test_comments_between_jsx_props(self):
        text = "\n".join([
            "<Form",
            "  // No `successProps`: that's the feedback, > a toast",
            "  toastOnSubmit",
            "  /* spans",
            "     two lines */",
            '  href="https://x.com"',
            "/>",
        ])
        for filename in ("a.tsx", "a.jsx"):
            with self.subTest(filename):
                lines = tokens(text, filename)
                self.assertEqual(
                    lines[1][-1],
                    ("c1", "// No `successProps`: that's the feedback, > a toast"))
                self.assertIn(("na", "toastOnSubmit"), lines[2])
                self.assertEqual(lines[3][-1], ("cm", "/* spans"))
                self.assertEqual(lines[4], [("cm", "     two lines */")])
                self.assertIn(("s", '"https://x.com"'), lines[5])

    def test_unrecognised_characters_are_plain_text(self):
        text = "const a = <b>\u2192 next</b>"
        lines = tokens(text, "a.tsx")
        self.assertIn(("", "\u2192"), lines[0])
        self.assertEqual("".join(t for _, t in lines[0]), text)


if __name__ == "__main__":
    unittest.main()
