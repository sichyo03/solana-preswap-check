#!/usr/bin/env python3
"""PreSwap Check verdict engine.

One source of truth for the web app (app.py) and the CLI (check.py):
turn CoinGecko Onchain responses (token / pools / info) into a plain-language
traffic-light verdict with three reasons and the evidence numbers behind them.

Deliberate non-features: no numeric "safety score" and never the words
"safe to buy". A green light means "the basic checks we can see line up",
nothing more.
"""
import re
from datetime import datetime, timezone

# Base58 alphabet (no 0, O, I, l). Solana mints are 32-44 chars.
_MINT_RE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")

VERDICTS = {
    "ok": "Looks OK",
    "careful": "Be careful",
    "risk": "High risk",
    "unknown": "Too new to check",
}


def extract_mint(text):
    """Pull a Solana mint address out of whatever the user pasted.

    Accepts a bare mint, or a URL / sentence containing one
    (e.g. a Dexscreener, Jupiter, Solscan or pump.fun link).
    Returns the mint string, or None if nothing plausible is found.
    """
    if not text:
        return None
    text = text.strip()
    candidates = _MINT_RE.findall(text)
    if not candidates:
        return None
    # A bare paste that is exactly one candidate wins immediately.
    if text in candidates:
        return text
    # In a URL the mint is usually the longest base58 run; pool/pair
    # addresses are also 32-44 chars, so prefer a candidate that is
    # not obviously a path segment like "solana" (too short anyway).
    return max(candidates, key=len)


def _f(value):
    """Best-effort float, None when the API gives null / junk."""
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def money(value):
    if value is None:
        return "unknown"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}k"
    if value >= 1:
        return f"${value:,.0f}"
    return f"${value:.4f}"


def age_text(days):
    if days is None:
        return "unknown age"
    if days < 1:
        hours = max(1, round(days * 24))
        return f"about {hours} hour{'s' if hours != 1 else ''} old"
    if days < 30:
        return f"{round(days)} days old"
    if days < 365:
        return f"about {round(days / 30)} months old"
    years = days / 365
    return f"about {years:.1f} years old"


def build_facts(mint, token, pools, info, now=None):
    """Normalize the three CoinGecko payloads into flat facts."""
    now = now or datetime.now(timezone.utc)
    t = ((token or {}).get("data") or {}).get("attributes") or {}
    i = ((info or {}).get("data") or {}).get("attributes") or {}
    pool_rows = []
    for row in (pools or {}).get("data") or []:
        a = row.get("attributes") or {}
        pool_rows.append({
            "name": a.get("name"),
            "address": a.get("address"),
            "reserve_usd": _f(a.get("reserve_in_usd")),
            "created_at": a.get("pool_created_at"),
            "volume_h24": _f((a.get("volume_usd") or {}).get("h24")),
        })
    pool_rows = [p for p in pool_rows if p["reserve_usd"] is not None]
    pool_rows.sort(key=lambda p: p["reserve_usd"], reverse=True)
    main_pool = pool_rows[0] if pool_rows else None

    created = [_parse_time(p["created_at"]) for p in pool_rows]
    created = [c for c in created if c]
    oldest = min(created) if created else None
    pool_age_days = (now - oldest).total_seconds() / 86400 if oldest else None

    holders = i.get("holders") or {}
    dist = holders.get("distribution_percentage") or {}
    fdv = _f(t.get("fdv_usd"))
    main_reserve = main_pool["reserve_usd"] if main_pool else None

    return {
        "mint": mint,
        "name": t.get("name") or i.get("name"),
        "symbol": t.get("symbol") or i.get("symbol"),
        "image_url": t.get("image_url") or i.get("image_url"),
        "price_usd": _f(t.get("price_usd")),
        "fdv_usd": fdv,
        "market_cap_usd": _f(t.get("market_cap_usd")),
        "total_reserve_usd": _f(t.get("total_reserve_in_usd")),
        "volume_h24": _f((t.get("volume_usd") or {}).get("h24")),
        "main_pool": main_pool,
        "pool_count": len(pool_rows),
        "oldest_pool_at": oldest.isoformat() if oldest else None,
        "pool_age_days": pool_age_days,
        # CoinGecko: "no" = authority renounced, an address = still live,
        # null = not indexed yet.
        "mint_authority": i.get("mint_authority"),
        "freeze_authority": i.get("freeze_authority"),
        "holder_count": holders.get("count"),
        "top10_pct": _f(dist.get("top_10")),
        "fdv_to_liquidity": (fdv / main_reserve) if (fdv and main_reserve) else None,
        "buy100_pct_of_pool": (100 / main_reserve * 100) if main_reserve else None,
    }


def evaluate(facts):
    """Apply the published rules. Returns verdict + ordered checks.

    Each check: {level: ok|careful|risk|unknown, title, detail}
    Overall: any risk -> High risk; else any careful/unknown -> Be careful;
    else Looks OK. Unknown data never counts as a pass.
    """
    checks = []

    def add(level, title, detail):
        checks.append({"level": level, "title": title, "detail": detail})

    main = facts["main_pool"]
    reserve = main["reserve_usd"] if main else None

    # 1. Freeze authority — the one hard stop a beginner must understand.
    freeze = facts["freeze_authority"]
    if freeze and freeze != "no":
        add("risk", "Someone can freeze your tokens",
            "The freeze authority is still active. Whoever holds it can stop "
            "your wallet from selling. That alone is a hard no for most people.")
    elif freeze == "no":
        add("ok", "Nobody can freeze your tokens",
            "Freeze authority is renounced — no one can lock your wallet out of selling.")
    else:
        add("unknown", "Freeze authority not indexed yet",
            "CoinGecko has no security data for this token yet. Treat unknown as a warning, not a pass.")

    # 2. Liquidity in the main pool — can you actually get out?
    if reserve is None:
        add("unknown", "No pool data found",
            "We could not find a trading pool with money in it. If you cannot see the exit, do not walk in.")
    elif reserve < 5_000:
        add("risk", "Almost no money in the main pool",
            f"The biggest pool holds only {money(reserve)}. A single seller can crash the price, "
            "and your own sell could move it a lot.")
    elif reserve < 50_000:
        add("careful", "Thin liquidity",
            f"The main pool holds {money(reserve)}. Fine for tiny trades, but prices will jump around "
            "and exiting a bigger position will cost you.")
    else:
        add("ok", "Decent money in the main pool",
            f"The main pool holds {money(reserve)}"
            + (f" across {facts['pool_count']} pools we can see." if facts["pool_count"] > 1 else "."))

    # 3. Top-10 holder concentration.
    top10 = facts["top10_pct"]
    if top10 is None:
        add("unknown", "Holder spread not indexed yet",
            "We cannot see how concentrated ownership is. For a brand-new token, assume a few wallets hold most of it.")
    elif top10 > 50:
        add("risk", "A few wallets hold most of it",
            f"The top 10 wallets hold {top10:.1f}% of supply. If even one of them sells, the price can collapse. "
            "(This can include exchange/pool wallets, but you cannot tell which from here.)")
    elif top10 >= 30:
        add("careful", "Ownership is fairly concentrated",
            f"The top 10 wallets hold {top10:.1f}% of supply. Some of that may be exchange or pool wallets, "
            "but a big holder selling would still hurt.")
    else:
        add("ok", "Ownership looks spread out",
            f"The top 10 wallets hold {top10:.1f}% of supply"
            + (f" across {facts['holder_count']:,} holders." if facts["holder_count"] else "."))

    # 4. Pool age.
    age = facts["pool_age_days"]
    if age is None:
        add("unknown", "Pool age unknown",
            "We cannot tell how long this has been trading.")
    elif age < 7:
        add("careful", "This pool is brand new",
            f"The oldest pool is {age_text(age)}. Most new tokens die within days — "
            "there is no track record to trust yet.")
    else:
        add("ok", "Not a newborn token",
            f"The oldest pool is {age_text(age)}. It has survived at least its first week.")

    # 5. Mint authority.
    mint_auth = facts["mint_authority"]
    if mint_auth and mint_auth != "no":
        add("careful", "More tokens can still be minted",
            "The mint authority is active, so supply can be increased later, diluting holders. "
            "Not automatically a scam — some real projects keep it — but know it is there.")
    elif mint_auth == "no":
        add("ok", "Supply cannot be inflated by the creator",
            "Mint authority is renounced — no new tokens can be created out of thin air.")
    else:
        add("unknown", "Mint authority not indexed yet",
            "We cannot confirm whether more supply can be minted.")

    # 6. FDV vs liquidity — headline size vs real exit money.
    ratio = facts["fdv_to_liquidity"]
    if ratio is not None and ratio > 50:
        add("careful", "Headline value dwarfs the exit money",
            f"Fully-diluted value is {money(facts['fdv_usd'])}, about {ratio:,.0f}x the money in the main pool. "
            "That headline number is mostly paper — only a small slice could actually be sold.")
    elif ratio is not None:
        add("ok", "Headline value is backed by real pool money",
            f"Fully-diluted value {money(facts['fdv_usd'])} is about {ratio:.1f}x the main pool — a sane ratio.")

    # 7. 24h volume — is anyone actually trading it?
    vol = facts["volume_h24"]
    if vol is None:
        add("unknown", "Trading volume not indexed yet",
            "No 24h volume data — consistent with a token that just appeared.")
    elif vol < 1_000:
        add("careful", "Barely anyone is trading it",
            f"Only {money(vol)} changed hands in 24h. Quiet tokens are hard to exit at a fair price.")
    else:
        add("ok", "People are actually trading it",
            f"{money(vol)} traded in the last 24 hours.")

    levels = [c["level"] for c in checks]
    if "risk" in levels:
        verdict = "risk"
    elif "careful" in levels or "unknown" in levels:
        verdict = "careful"
    else:
        verdict = "ok"

    # Three plain reasons: worst first, then the most reassuring.
    order = {"risk": 0, "careful": 1, "unknown": 2, "ok": 3}
    ranked = sorted(checks, key=lambda c: order[c["level"]])
    if verdict == "ok":
        reasons = [c for c in checks if c["level"] == "ok"][:3]
    else:
        reasons = ranked[:3]

    return {"verdict": verdict, "verdict_label": VERDICTS[verdict],
            "checks": checks, "reasons": reasons}


def not_found_result(mint):
    """Graceful answer for a mint CoinGecko has not indexed."""
    checks = [{
        "level": "unknown",
        "title": "CoinGecko has not indexed this token",
        "detail": "That usually means it is minutes old, has almost no liquidity, "
                  "or the address is wrong. All three are reasons for extra caution — "
                  "never rush into a token no data provider can see yet.",
    }]
    return {"verdict": "unknown", "verdict_label": VERDICTS["unknown"],
            "checks": checks, "reasons": checks}


def check_payload(mint, token, pools, info, source, checked_at, now=None):
    """Full API/CLI payload for one mint."""
    facts = build_facts(mint, token, pools, info, now=now)
    if not facts["name"] and not facts["main_pool"]:
        result = not_found_result(mint)
    else:
        result = evaluate(facts)
    return {"mint": mint, "source": source, "checked_at": checked_at,
            "facts": facts, **result}
