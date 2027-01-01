#!/usr/bin/env python3
"""Unit tests for asymmetric-business-toolkit."""
import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from doc_to_substack import convert_html_to_substack, render_richtext_html
from six_rules_check import check_rule_1, check_rule_2, check_rule_3, check_rule_4, check_rule_5, check_rule_6

PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
HTML = f"""<!DOCTYPE html><html><head><style>.b{{font-weight:700;}}</style></head><body>
<p class="title"><span>Test Post</span></p>
<p><span class="b">Subtitle here</span></p>
<h2>Section</h2><p>Body text.</p>
<img src="data:image/png;base64,{PNG_B64}" alt="img">
<hr><h2>Lessons and Takeaways</h2>
<ul><li><span class="b">Cap fixed cost.</span> Costs hit 40% of $10M. Do this: check fixed cost monthly.</li></ul>
</body></html>"""


class TestToolkit(unittest.TestCase):
    def test_pipeline_and_lessons(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "export.html").write_text(HTML, encoding="utf-8")
            out = convert_html_to_substack(p / "export.html", p)
            self.assertEqual(out["title"], "Test Post")
            self.assertEqual(out["manifest"]["images"], 1)
            self.assertTrue(out["manifest"]["lessons_and_takeaways"]["valid"])
            self.assertIn("<hr>", render_richtext_html(out))

    def test_six_rules_template(self):
        cfg = json.loads((ROOT / "templates" / "business_rules.template.json").read_text())
        for fn in (check_rule_1, check_rule_2, check_rule_3, check_rule_4, check_rule_5, check_rule_6):
            ok, line = fn(cfg)
            self.assertTrue(ok, line)


if __name__ == "__main__":
    unittest.main()
