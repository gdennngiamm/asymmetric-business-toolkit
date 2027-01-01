---
name: asymmetric-business-toolkit
description: Convert Google Docs/HTML to Substack with Lessons & Takeaways enforced, and run the 6-rule founder operating guardrail on your own projects. Open-source repo at https://github.com/gdennngiamm/asymmetric-business-toolkit.
---
# Asymmetric Business Toolkit (`startup_lego` skill)

Use this skill from `gdennngiamm/asymmetric-business-toolkit` whenever publishing an Asymmetric Business post or running the 6-rule operating check on a project.

## 1. Doc -> Substack Payload
```bash
python3 asymmetric_substack_pipeline.py --html export.html --out out/post --section "Asymmetric Business" --strict-lessons
```

## 2. Founder 6-Rule Operating Check
```bash
python3 six_rules_check.py --project <project_dir>
```
