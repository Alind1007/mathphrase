"""The examples people copy first must be true."""

import re
import unittest
from pathlib import Path

import mathphrase as m

ROOT = Path(__file__).resolve().parent.parent


class DocumentationTests(unittest.TestCase):
    def test_readme_examples(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        checked = 0
        for call, expected in re.findall(r"^(m\.\w+\(.*\))\s+# ('.*')$", text, re.MULTILINE):
            result = eval(call, {"m": m})  # noqa: S307 - our own README
            if "..." in expected:
                self.assertIn("alttext=", result)
            else:
                self.assertEqual(result, eval(expected), call)
            checked += 1
        self.assertGreaterEqual(checked, 6)
        for latex, words in re.findall(r"^\| `(\\sqrt\S+)` \| (the .*) \|$", text, re.MULTILINE):
            self.assertEqual(m.speak(latex), words)
        self.assertIn(m.speak(r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"), text)

    def test_speech_guide_table(self):
        text = (ROOT / "docs" / "SPEECH_GUIDE.md").read_text(encoding="utf-8")
        checked = 0
        for left, right in re.findall(r"^\| (`.*`) \| (.*) \|$", text, re.MULTILINE):
            sources, readings = re.findall(r"`([^`]*)`", left), right.split(" · ")
            if len(sources) != len(readings) or "…" in right:
                continue
            for latex, words in zip(sources, readings, strict=True):
                with self.subTest(latex=latex):
                    self.assertEqual(m.speak(latex), words)
                    checked += 1
        self.assertGreater(checked, 25)

    def test_links_to_files_exist(self):
        for page in [
            ROOT / "README.md",
            ROOT / "CONTRIBUTING.md",
            *ROOT.glob("docs/*.md"),
            ROOT / "js/README.md",
        ]:
            for target in re.findall(
                r"\]\((?!https?:|#)([^)#]+)", page.read_text(encoding="utf-8")
            ):
                with self.subTest(page=page.name, target=target):
                    self.assertTrue((page.parent / target).exists())


if __name__ == "__main__":
    unittest.main()
