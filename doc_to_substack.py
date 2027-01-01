#!/usr/bin/env python3
"""
doc_to_substack.py
------------------
Converts an exported Google Doc HTML file into Substack paste-ready blocks,
extracts inline images as image_01.png, image_02.png, ..., and prints a
verification manifest (headings, dividers, lists, list_items, images, words)
plus Lessons & Takeaways structure validation.

Usage:
  python3 scripts/doc_to_substack.py export.html --img-dir out/ > blocks.json
"""
import argparse
import base64
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


def _clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class GoogleDocHTMLParser(HTMLParser):
    def __init__(self, img_dir: Path):
        super().__init__(convert_charrefs=True)
        self.img_dir = img_dir
        self.in_body = False
        self.in_style_or_script = False
        self.blocks: list[dict] = []
        self.title: str = ""
        self.subtitle: str = ""
        self.images: list[dict] = []
        self._img_counter = 0

        # Current block state
        self._cur_tag: str | None = None
        self._cur_classes: str = ""
        self._cur_runs: list[dict] = []
        self._bold_depth = 0
        self._italic_depth = 0
        self._list_stack: list[dict] = []
        self._in_li = False
        self._li_runs: list[dict] = []
        self._bold_classes: set[str] = set()
        self._italic_classes: set[str] = set()
        self._style_buf: list[str] = []

    def _parse_style_classes(self, css: str):
        for m in re.finditer(r"\.([a-zA-Z0-9_-]+)\s*\{([^}]*)\}", css):
            cls, body = m.group(1), m.group(2)
            if re.search(r"font-weight\s*:\s*(bold|700|800|900)", body, re.I):
                self._bold_classes.add(cls)
            if re.search(r"font-style\s*:\s*italic", body, re.I):
                self._italic_classes.add(cls)

    def _attr_map(self, attrs) -> dict[str, str]:
        return {k.lower(): (v or "") for k, v in attrs}

    def _is_bold_attr(self, amap: dict[str, str]) -> bool:
        style = amap.get("style", "")
        classes = set(amap.get("class", "").split())
        if re.search(r"font-weight\s*:\s*(bold|700|800|900)", style, re.I):
            return True
        return bool(classes & self._bold_classes)

    def _is_italic_attr(self, amap: dict[str, str]) -> bool:
        style = amap.get("style", "")
        classes = set(amap.get("class", "").split())
        if re.search(r"font-style\s*:\s*italic", style, re.I):
            return True
        return bool(classes & self._italic_classes)

    def handle_starttag(self, tag: str, attrs):
        tag = tag.lower()
        amap = self._attr_map(attrs)
        if tag in ("style", "script"):
            self.in_style_or_script = True
            if tag == "style":
                self._style_buf = []
            return
        if tag == "body":
            self.in_body = True
            return
        if not self.in_body and tag not in ("h1", "h2", "h3", "p", "ul", "ol", "li", "hr", "img", "span", "strong", "b", "em", "i"):
            return

        if tag in ("b", "strong") or (tag == "span" and self._is_bold_attr(amap)):
            self._bold_depth += 1
        if tag in ("i", "em") or (tag == "span" and self._is_italic_attr(amap)):
            self._italic_depth += 1

        if tag in ("h1", "h2", "h3", "h4", "p"):
            self._cur_tag = tag
            self._cur_classes = amap.get("class", "")
            self._cur_runs = []
            if self._is_bold_attr(amap):
                self._bold_depth += 1
        elif tag in ("ul", "ol"):
            self._list_stack.append({"type": "list", "ordered": tag == "ol", "items": []})
        elif tag == "li":
            self._in_li = True
            self._li_runs = []
        elif tag == "hr":
            self.blocks.append({"type": "divider"})
        elif tag == "img":
            self._handle_image(amap.get("src", ""), amap.get("alt", ""))

    def handle_endtag(self, tag: str):
        tag = tag.lower()
        if tag in ("style", "script"):
            if tag == "style":
                self._parse_style_classes("".join(self._style_buf))
            self.in_style_or_script = False
            return
        if tag == "body":
            self.in_body = False
            return

        if tag in ("b", "strong"):
            self._bold_depth = max(0, self._bold_depth - 1)
        elif tag in ("i", "em"):
            self._italic_depth = max(0, self._italic_depth - 1)
        elif tag == "span":
            if self._bold_depth > 0:
                self._bold_depth -= 1
            if self._italic_depth > 0:
                self._italic_depth -= 1

        if tag in ("h1", "h2", "h3", "h4", "p") and self._cur_tag == tag:
            self._flush_paragraph(tag)
            self._cur_tag = None
            self._bold_depth = 0
            self._italic_depth = 0
        elif tag == "li" and self._in_li:
            text = _clean_ws("".join(r["text"] for r in self._li_runs))
            if text and self._list_stack:
                self._list_stack[-1]["items"].append({"text": text, "runs": self._li_runs})
            self._in_li = False
            self._li_runs = []
        elif tag in ("ul", "ol") and self._list_stack:
            lst = self._list_stack.pop()
            if lst["items"]:
                self.blocks.append(lst)

    def handle_data(self, data: str):
        if self.in_style_or_script:
            self._style_buf.append(data)
            return
        if not data or not data.strip() and data != " ":
            if "\n" in data and not (self._cur_tag or self._in_li):
                return
        run = {"text": data, "bold": self._bold_depth > 0, "italic": self._italic_depth > 0}
        if self._in_li:
            self._li_runs.append(run)
        elif self._cur_tag:
            self._cur_runs.append(run)

    def _handle_image(self, src: str, alt: str):
        if not src:
            return
        self._img_counter += 1
        fname = f"image_{self._img_counter:02d}.png"
        out_path = self.img_dir / fname
        saved = False
        if src.startswith("data:image/"):
            try:
                _, b64 = src.split(",", 1)
                self.img_dir.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(base64.b64decode(b64))
                saved = True
            except Exception:
                saved = False
        insert_after = max(0, len(self.blocks) - 1)
        img_rec = {
            "filename": fname if saved else src,
            "local_path": str(out_path) if saved else "",
            "source": "inline_base64" if src.startswith("data:image/") else src,
            "alt": alt,
            "insert_after_block_index": insert_after,
        }
        self.images.append(img_rec)
        self.blocks.append({"type": "image", **img_rec})

    def _flush_paragraph(self, tag: str):
        text = _clean_ws("".join(r["text"] for r in self._cur_runs))
        if not text:
            return
        if text in ("---", "***", "___"):
            self.blocks.append({"type": "divider"})
            return

        is_title_cls = "title" in self._cur_classes.lower() and "subtitle" not in self._cur_classes.lower()
        is_all_bold = all(r["bold"] or not r["text"].strip() for r in self._cur_runs)

        if not self.title and (is_title_cls or tag == "h1") and len(self.blocks) == 0:
            self.title = text
            return
        if self.title and not self.subtitle and len(self.blocks) == 0 and (is_all_bold or "subtitle" in self._cur_classes.lower()):
            self.subtitle = text
            return

        if tag in ("h1", "h2", "h3", "h4"):
            level = int(tag[1])
            self.blocks.append({"type": "heading", "level": level, "text": text, "runs": self._cur_runs})
        else:
            self.blocks.append({"type": "paragraph", "text": text, "runs": self._cur_runs})


def validate_lessons_and_takeaways(blocks: list[dict]) -> dict:
    """Enforce Deliverable #4:
    Last section of every Asymmetric Business post must be 'Lessons and Takeaways'
    after a divider, with rules in the shape:
      **Rule in bold** + 1 line of evidence with a real number + 'Do this:' check.
    """
    heading_indices = [i for i, b in enumerate(blocks) if b["type"] == "heading"]
    if not heading_indices:
        return {"valid": False, "reason": "No headings found", "rule_count": 0}

    last_h_idx = heading_indices[-1]
    last_h = blocks[last_h_idx]["text"].strip()
    if "lessons" not in last_h.lower() or "takeaways" not in last_h.lower():
        return {"valid": False, "reason": f"Last heading is '{last_h}', expected 'Lessons and Takeaways'", "rule_count": 0}

    # Check divider immediately before last heading (ignoring image blocks)
    has_divider_before = False
    for j in range(last_h_idx - 1, -1, -1):
        if blocks[j]["type"] == "divider":
            has_divider_before = True
            break
        if blocks[j]["type"] in ("paragraph", "heading", "list"):
            break

    section_blocks = blocks[last_h_idx + 1 :]
    items = []
    for b in section_blocks:
        if b["type"] == "list":
            items.extend(b["items"])
        elif b["type"] == "paragraph":
            items.append({"text": b["text"], "runs": b.get("runs", [])})

    valid_rules = 0
    issues = []
    for idx, it in enumerate(items, 1):
        txt = it["text"]
        runs = it.get("runs", [])
        starts_bold = bool(runs and runs[0].get("bold"))
        has_number = bool(re.search(r"(\d+%|\$\d+|\d+\.\d+|\d{2,})", txt))
        has_do_this = "do this:" in txt.lower()
        if starts_bold and has_number and has_do_this:
            valid_rules += 1
        else:
            missing = []
            if not starts_bold:
                missing.append("bold lead-in")
            if not has_number:
                missing.append("real number")
            if not has_do_this:
                missing.append("'Do this:' check")
            issues.append(f"Item {idx} missing {', '.join(missing)}")

    ok = has_divider_before and valid_rules >= 1 and not issues
    if not has_divider_before:
        issues.insert(0, "Missing divider before Lessons and Takeaways")
    return {
        "valid": ok,
        "has_divider_before": has_divider_before,
        "rule_count": valid_rules,
        "issues": issues,
    }


def render_richtext_html(payload: dict) -> str:
    parts = []
    for b in payload["blocks"]:
        t = b["type"]
        if t == "divider":
            parts.append("<hr>")
        elif t == "heading":
            lvl = min(max(b.get("level", 2), 2), 3)
            parts.append(f"<h{lvl}>{html.escape(b['text'])}</h{lvl}>")
        elif t == "paragraph":
            parts.append(f"<p>{_runs_to_html(b.get('runs', []), b['text'])}</p>")
        elif t == "list":
            tag = "ol" if b.get("ordered") else "ul"
            lis = "".join(f"<li>{_runs_to_html(it.get('runs', []), it['text'])}</li>" for it in b["items"])
            parts.append(f"<{tag}>{lis}</{tag}>")
    return "\n".join(parts)


def _runs_to_html(runs: list[dict], fallback: str) -> str:
    if not runs:
        return html.escape(fallback)
    out = []
    for r in runs:
        s = html.escape(r["text"])
        if r.get("bold") and r.get("italic"):
            s = f"<strong><em>{s}</em></strong>"
        elif r.get("bold"):
            s = f"<strong>{s}</strong>"
        elif r.get("italic"):
            s = f"<em>{s}</em>"
        out.append(s)
    return "".join(out)


def convert_html_to_substack(html_path: Path, img_dir: Path) -> dict:
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    parser = GoogleDocHTMLParser(img_dir)
    parser.feed(raw)
    parser.close()

    headings = sum(1 for b in parser.blocks if b["type"] == "heading")
    dividers = sum(1 for b in parser.blocks if b["type"] == "divider")
    lists = sum(1 for b in parser.blocks if b["type"] == "list")
    list_items = sum(len(b["items"]) for b in parser.blocks if b["type"] == "list")
    images = len(parser.images)

    all_words = []
    if parser.title:
        all_words.extend(parser.title.split())
    if parser.subtitle:
        all_words.extend(parser.subtitle.split())
    for b in parser.blocks:
        if b["type"] in ("heading", "paragraph"):
            all_words.extend(b["text"].split())
        elif b["type"] == "list":
            for it in b["items"]:
                all_words.extend(it["text"].split())

    lessons_check = validate_lessons_and_takeaways(parser.blocks)
    manifest = {
        "headings": headings,
        "dividers": dividers,
        "lists": lists,
        "list_items": list_items,
        "images": images,
        "words": len(all_words),
        "lessons_and_takeaways": lessons_check,
    }
    return {
        "title": parser.title,
        "subtitle": parser.subtitle,
        "blocks": parser.blocks,
        "images": parser.images,
        "manifest": manifest,
    }


def main():
    ap = argparse.ArgumentParser(description="Convert exported Google Doc HTML to Substack blocks + manifest")
    ap.add_argument("html_file", help="Path to exported Google Doc HTML")
    ap.add_argument("--img-dir", default=".", help="Directory to write extracted image_XX.png files")
    args = ap.parse_args()

    payload = convert_html_to_substack(Path(args.html_file), Path(args.img_dir))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
