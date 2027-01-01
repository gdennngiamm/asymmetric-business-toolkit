#!/usr/bin/env python3
"""
asymmetric_substack_pipeline.py
-------------------------------
End-to-end pipeline taking a Google Doc URL/ID or exported HTML file and
producing the complete Substack post payload:
  - export.html (if fetched from Google Drive)
  - blocks.json (title, subtitle, section, paste-ready blocks, image map)
  - post_richtext.html (ready for rich-text paste into Substack editor)
  - image_01.png, image_02.png, ... (inline images in Doc order)
  - manifest.json (headings, dividers, lists, list_items, images, words + Lessons & Takeaways gate)

Usage:
  python3 scripts/asymmetric_substack_pipeline.py --html export.html --out out/post --section "Asymmetric Business"
  python3 scripts/asymmetric_substack_pipeline.py --doc "https://docs.google.com/document/d/<ID>/edit" --out out/post
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from doc_to_substack import convert_html_to_substack, render_richtext_html


def extract_doc_id(doc_arg: str) -> str:
    m = re.search(r"/document/d/([a-zA-Z0-9_-]+)", doc_arg)
    return m.group(1) if m else doc_arg.strip()


def export_google_doc_html(doc_id: str, dst_html: Path) -> None:
    dst_html.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["gdrive", "readonly", "export", doc_id, "--mime", "text/html", "--output", str(dst_html)]
    subprocess.run(cmd, check=True)


def run_pipeline(
    *,
    html_path: Path | None,
    doc_url_or_id: str | None,
    out_dir: Path,
    section: str,
    strict_lessons: bool,
    dry_run: bool,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if doc_url_or_id:
        doc_id = extract_doc_id(doc_url_or_id)
        html_path = out_dir / "export.html"
        if dry_run:
            print(f"[DRY-RUN] Would export Google Doc {doc_id} -> {html_path}")
            return {}
        export_google_doc_html(doc_id, html_path)

    if not html_path or not html_path.exists():
        raise FileNotFoundError(f"HTML file not found: {html_path}")

    payload = convert_html_to_substack(html_path, out_dir)
    payload["section"] = section
    richtext = render_richtext_html(payload)

    if not dry_run:
        (out_dir / "blocks.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        (out_dir / "manifest.json").write_text(json.dumps(payload["manifest"], indent=2), encoding="utf-8")
        (out_dir / "post_richtext.html").write_text(richtext, encoding="utf-8")

    m = payload["manifest"]
    lt = m["lessons_and_takeaways"]
    print(f"[SUBSTACK PAYLOAD] Section: {section} | Title: {payload['title']}")
    print(
        f"[MANIFEST] {m['headings']} headings, {m['dividers']} dividers, "
        f"{m['lists']} lists, {m['list_items']} list items, {m['images']} images, {m['words']} words"
    )
    print(f"[LESSONS & TAKEAWAYS GATE] valid={lt['valid']} (rules={lt['rule_count']})")
    if not lt["valid"]:
        for iss in lt.get("issues", []):
            print(f"  - {iss}")
        if strict_lessons and section == "Asymmetric Business":
            sys.exit(1)
    return payload


def main():
    ap = argparse.ArgumentParser(description="End-to-end Google Doc -> Substack payload pipeline")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--html", help="Path to exported Google Doc HTML")
    group.add_argument("--doc", help="Google Doc URL or ID")
    ap.add_argument("--out", required=True, help="Output directory for blocks.json, images, manifest.json")
    ap.add_argument("--section", choices=["Asymmetric Business", "Asymmetric Investments"], default="Asymmetric Business")
    ap.add_argument("--strict-lessons", action="store_true", help="Exit 1 if Lessons and Takeaways gate fails")
    ap.add_argument("--dry-run", action="store_true", help="Validate without writing files")
    args = ap.parse_args()

    run_pipeline(
        html_path=Path(args.html) if args.html else None,
        doc_url_or_id=args.doc,
        out_dir=Path(args.out),
        section=args.section,
        strict_lessons=args.strict_lessons,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
