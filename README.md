# Asymmetric Business Toolkit

Open-source automation tools from **Asymmetric Ventures** — built to turn founder case studies and Google Doc write-ups into repeatable, executable systems.

## What's Inside

1. **Google Doc -> Substack Pipeline (`asymmetric_substack_pipeline.py` & `doc_to_substack.py`)**
   - Takes a Google Doc URL/ID or exported HTML (`export.html`) and outputs:
     - `blocks.json`: Title, bold subtitle, headings, bold/italic runs, real lists, dividers, and image insertion points in exact Doc order.
     - `post_richtext.html`: Clean rich-text HTML for 1-click paste into Substack.
     - `image_01.png`, `image_02.png`, ...: Extracted inline images in Doc order.
     - `manifest.json`: Word, heading, divider, list, list-item, and image counts to verify the published post against the Doc.
   - Enforces the **Lessons and Takeaways** closing gate (last section after a divider, with each rule formatted as `**Rule in bold**` + evidence with a real number + `Do this:` check).

   ```bash
   python3 asymmetric_substack_pipeline.py --html export.html --out out/post --section "Asymmetric Business" --strict-lessons
   ```

2. **Founder 6-Rule Operating Guardrail (`six_rules_check.py`)**
   - A 1-line-per-rule self-check for **your own operating businesses and projects** (not an investment screener), ensuring you don't repeat classic Web 2 / VC traps:
     1. Defensible valuation multiple vs. headcount/margin structure
     2. Owned vs. rented audience share + direction
     3. Fixed cost as a share of revenue vs. cap
     4. Pre-committed sell rule & owner on non-core assets
     5. Pessimistic cash-that-lands vs. debt service
     6. Who-pays answer per product line

   ```bash
   cp templates/business_rules.template.json my_business_rules.json
   python3 six_rules_check.py --project .
   ```

## Tests
```bash
python3 -m unittest discover -s tests -v
```
