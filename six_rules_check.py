#!/usr/bin/env python3
"""
six_rules_check.py
------------------
Standing 6-rule check across projects in gdennngiamm/video_making.
Reports exactly ONE line per rule for each project with business_rules.json:
  1. Defensible multiple & implied headcount
  2. Owned vs rented traffic with direction
  3. Fixed cost as a share of revenue against the cap
  4. Sell condition on each non-core asset
  5. Pessimistic case on any funding model
  6. Who-pays answer per product line

Usage:
  python3 scripts/six_rules_check.py --project projects/buzzfeed_4min_jules
  python3 scripts/six_rules_check.py --all
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def check_rule_1(cfg: dict) -> tuple[bool, str]:
    r = cfg["rule_1_valuation_vs_cost"]
    rev = float(r["revenue_usd_m"])
    margin = float(r["ebitda_margin_pct"])
    mult = float(r["defensible_ev_rev_multiple"])
    round_val = float(r["round_valuation_usd_m"])
    actual_hc = int(r["actual_headcount"])
    rev_per_head_target = float(r.get("target_rev_per_head_usd_k", 300.0))
    implied_hc = max(1, round((rev * 1000.0) / rev_per_head_target))
    defensible_ev = round(rev * mult, 1)
    ok = round_val <= defensible_ev * 1.15 and actual_hc <= implied_hc * 1.15
    status = "PASS" if ok else "FAIL"
    return ok, (
        f"{status} | Rule 1: Defensible {mult:.1f}x EV/Rev on {margin:.0f}% margin = ${defensible_ev}M "
        f"(round ${round_val}M); implied headcount {implied_hc} vs actual {actual_hc}"
    )


def check_rule_2(cfg: dict) -> tuple[bool, str]:
    r = cfg["rule_2_owned_vs_rented"]
    owned = float(r["owned_traffic_pct"])
    rented = float(r["rented_traffic_pct"])
    floor = float(r["owned_floor_pct"])
    prev_owned = float(r.get("prev_owned_pct", owned))
    direction = "UP" if owned > prev_owned + 0.5 else ("DOWN" if owned < prev_owned - 0.5 else "FLAT")
    ok = owned >= floor and direction != "DOWN"
    status = "PASS" if ok else "FAIL"
    return ok, (
        f"{status} | Rule 2: Owned {owned:.0f}% vs Rented {rented:.0f}% "
        f"(floor {floor:.0f}%, direction {direction})"
    )


def check_rule_3(cfg: dict) -> tuple[bool, str]:
    r = cfg["rule_3_fixed_cost_cap"]
    rev = float(r["annual_revenue_usd_m"])
    fixed = float(r["fixed_cost_usd_m"])
    cap = float(r["fixed_cost_cap_pct"])
    share = (fixed / rev * 100.0) if rev > 0 else 100.0
    ok = share <= cap
    gate = "OPEN" if ok else "LOCKED (rent capacity)"
    status = "PASS" if ok else "FAIL"
    return ok, (
        f"{status} | Rule 3: Fixed cost {share:.1f}% of revenue vs {cap:.0f}% cap (hire gate: {gate})"
    )


def check_rule_4(cfg: dict) -> tuple[bool, str]:
    assets = cfg.get("rule_4_non_core_assets", [])
    if not assets:
        return True, "PASS | Rule 4: 0 non-core assets held"
    valid_all = all(a.get("sell_condition") and a.get("decision_owner") for a in assets)
    summaries = "; ".join(
        f"{a['name']}: sell if {a.get('sell_condition', 'MISSING')} (owner: {a.get('decision_owner', 'MISSING')})"
        for a in assets
    )
    status = "PASS" if valid_all else "FAIL"
    return valid_all, f"{status} | Rule 4: {len(assets)} non-core asset(s) — {summaries}"


def check_rule_5(cfg: dict) -> tuple[bool, str]:
    r = cfg["rule_5_cash_that_lands"]
    headline = float(r["headline_deal_usd_m"])
    pess_pct = float(r["pessimistic_redemption_pct"])
    net_cash = float(r["pessimistic_net_cash_usd_m"])
    debt_svc = float(r["annual_debt_service_usd_m"])
    min_runway_cash = float(r.get("min_survival_cash_usd_m", debt_svc * 1.5))
    survives = net_cash >= min_runway_cash
    status = "PASS" if survives else "FAIL"
    return survives, (
        f"{status} | Rule 5: Pessimistic {pess_pct:.0f}% redemption on ${headline:.1f}M headline -> "
        f"${net_cash:.1f}M net cash, ${debt_svc:.1f}M/yr debt service (survives: {'YES' if survives else 'NO'})"
    )


def check_rule_6(cfg: dict) -> tuple[bool, str]:
    lines = cfg.get("rule_6_product_lines", [])
    if not lines:
        return False, "FAIL | Rule 6: No product lines defined"
    bad = []
    parts = []
    for pl in lines:
        name = pl["name"]
        payer = pl.get("who_pays", "").strip()
        self_sustaining = bool(pl.get("self_sustaining", False))
        if not payer or not self_sustaining:
            bad.append(name)
        tag = "SELF-SUSTAINING" if self_sustaining else "COST-CENTRE-WITH-EXPIRY"
        parts.append(f"{name} -> {payer or 'UNSPECIFIED'} [{tag}]")
    ok = len(bad) == 0
    status = "PASS" if ok else "FAIL"
    return ok, f"{status} | Rule 6: " + "; ".join(parts)


def run_checks(rules_path: Path) -> bool:
    cfg = json.loads(rules_path.read_text(encoding="utf-8"))
    print(f"=== {cfg.get('company', rules_path.parent.name)} ({rules_path.relative_to(REPO)}) ===")
    checks = [check_rule_1, check_rule_2, check_rule_3, check_rule_4, check_rule_5, check_rule_6]
    all_ok = True
    for fn in checks:
        ok, line = fn(cfg)
        print(line)
        all_ok = all_ok and ok
    return all_ok


def main():
    ap = argparse.ArgumentParser(description="Run 6 standing Asymmetric Business rules on projects")
    ap.add_argument("--project", help="Project directory containing business_rules.json")
    ap.add_argument("--all", action="store_true", help="Scan all projects/*/business_rules.json")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any rule fails")
    args = ap.parse_args()

    targets: list[Path] = []
    if args.project:
        targets.append((REPO / args.project / "business_rules.json").resolve())
    elif args.all:
        targets.extend(sorted((REPO / "projects").glob("*/business_rules.json")))
    else:
        ap.error("Specify --project or --all")

    overall = True
    for t in targets:
        if not t.exists():
            print(f"[SKIP] {t} not found")
            continue
        overall = run_checks(t) and overall

    if args.strict and not overall:
        sys.exit(1)


if __name__ == "__main__":
    main()
