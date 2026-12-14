#!/usr/bin/env python3
"""PreSwap Check from the terminal.

    python3 check.py <mint-or-url>          # live (needs COINGECKO_API_KEY)
    python3 check.py --demo                 # all bundled examples, no key
    python3 check.py --demo <mint>          # one bundled example
    python3 check.py --json <mint>          # machine-readable

Same verdict engine as the web app (preswap.py) — one source of truth.
"""
import json
import os
import sys
from datetime import datetime

from preswap import age_text, check_payload, extract_mint, money

ROOT = os.path.dirname(os.path.abspath(__file__))
ICONS = {"ok": "🟢", "careful": "🟡", "risk": "🔴", "unknown": "⚪"}


def load_examples():
    with open(os.path.join(ROOT, "data", "examples.json")) as fh:
        return json.load(fh)["examples"]


def demo_payload(example):
    fetched = datetime.fromisoformat(example["fetched_at"].replace("Z", "+00:00"))
    return check_payload(example["mint"], example["token"], example["pools"],
                         example["info"], source="demo-snapshot",
                         checked_at=example["fetched_at"], now=fetched)


def live_payload(mint):
    sys.path.insert(0, ROOT)
    import app  # reuses the server's CoinGecko proxy + key handling
    if not app.API_KEY:
        raise SystemExit("No COINGECKO_API_KEY set. Run with --demo, or:\n"
                         "  COINGECKO_API_KEY=... python3 check.py <mint>")
    return app.live_payload(mint)


def render(payload):
    facts = payload["facts"]
    name = facts.get("name") or "Unknown token"
    symbol = facts.get("symbol") or "?"
    lines = [
        f"{ICONS[payload['verdict']]} {payload['verdict_label']} — {name} ({symbol})",
        f"   mint: {payload['mint']}",
        f"   checked: {payload['checked_at']}  source: {payload['source']}",
        "",
        "Why:",
    ]
    for reason in payload["reasons"]:
        lines.append(f"  {ICONS[reason['level']]} {reason['title']}")
        lines.append(f"     {reason['detail']}")
    if facts.get("main_pool"):
        main = facts["main_pool"]
        lines += [
            "",
            "Evidence:",
            f"  main pool: {main['name']} holding {money(main['reserve_usd'])}"
            f"  (total reserve {money(facts.get('total_reserve_usd'))})",
            f"  oldest pool: {age_text(facts.get('pool_age_days'))}",
            f"  top-10 holders: "
            + (f"{facts['top10_pct']:.1f}%" if facts.get("top10_pct") is not None else "not indexed"),
            f"  mint authority: {facts.get('mint_authority') or 'not indexed'}"
            f"   freeze authority: {facts.get('freeze_authority') or 'not indexed'}",
            f"  24h volume: {money(facts.get('volume_h24'))}   FDV: {money(facts.get('fdv_usd'))}",
        ]
        if facts.get("buy100_pct_of_pool") is not None:
            lines.append(f"  a $100 buy is {facts['buy100_pct_of_pool']:.2f}% of the main pool")
    lines += ["", "Not financial advice. Green means the basic checks line up — never 'safe to buy'."]
    return "\n".join(lines)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    demo = "--demo" in argv
    as_json = "--json" in argv

    if demo and not args:
        payloads = [demo_payload(e) for e in load_examples()]
    elif demo:
        mint = extract_mint(args[0])
        match = [e for e in load_examples() if e["mint"] == mint]
        if not match:
            raise SystemExit("That mint is not one of the bundled demo examples. "
                             "Drop --demo and set COINGECKO_API_KEY for a live check.")
        payloads = [demo_payload(match[0])]
    elif args:
        mint = extract_mint(args[0])
        if not mint:
            raise SystemExit("That does not look like a Solana mint address or a link containing one.")
        payloads = [live_payload(mint)]
    else:
        print(__doc__)
        return 2

    if as_json:
        print(json.dumps(payloads if len(payloads) > 1 else payloads[0], indent=2))
    else:
        print("\n\n".join(render(p) for p in payloads))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
