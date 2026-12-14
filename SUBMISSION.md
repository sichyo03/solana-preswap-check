# Superteam Earn submission fields — CoinGecko Long Tail, Consumer Apps

Copy each field as-is. Replace the two placeholders (repo URL, demo video)
once they exist.

---

## Project name

PreSwap Check — the 5-second pause before you swap

## Live / demo link

https://github.com/sichyo03/solana-preswap-check (the app runs with zero setup:
`python3 app.py`, then open http://localhost:8787 — demo mode uses real
CoinGecko snapshots bundled in the repo, no API key needed to evaluate).

## GitHub repository

https://github.com/sichyo03/solana-preswap-check

## Description

Someone drops a Solana token in the group chat, the chart is pumping, and a
beginner has about five seconds before FOMO decides for them. PreSwap Check
is the pause: paste the token mint — or any Jupiter/Solscan/pump.fun link
containing it — and get a plain-language traffic light (🟢 Looks OK /
🟡 Be careful / 🔴 High risk), three plain reasons, and the evidence numbers
behind them. No wallet, no signup, no numeric "safety score", and it never
says "safe to buy" — green only means the basic checks we can see line up.

It checks main-pool liquidity and total reserve, pool age, freeze and mint
authority, top-10 holder concentration, 24h volume, and FDV vs liquidity,
plus a "$100 buy = X% of the main pool" translator that makes thin liquidity
visceral. Hard red flags (freeze authority active, main pool under $5k,
top-10 over 50%) and yellow flags (pool under 7 days, mint authority active,
thin liquidity, concentrated holders, FDV over 50× the pool, volume under
$1k, or data not indexed yet — unknown never counts as a pass) follow rules
published inside the app itself, next to an honest "what we don't check"
section. One-tap examples teach the point with real captured data: BONK,
famous since 2022, still lands on 🟡 Be careful (top-10 hold ~40%, FDV ~900×
its main pool); a smaller mid-size token passes every basic check 🟢; a
minutes-old token with ~$1.2k in its pool is 🔴 High risk. Users can copy a
Telegram/X-ready summary, download a 1200×630 PNG share card, and re-check
tokens from their local history. A CLI (`check.py`) shares the exact same
verdict engine. Python standard library only — zero dependencies.

## How CoinGecko API is used

Every check is built from three CoinGecko Onchain endpoints, proxied
server-side so the API key never reaches the browser:
`GET /api/v3/onchain/networks/solana/tokens/{mint}` (price, FDV, total
reserve, 24h volume), `.../tokens/{mint}/pools` (per-pool reserve,
pool_created_at for pool age, main-pool selection), and
`.../tokens/{mint}/info` (mint/freeze authority, holder count and top-10
distribution). The bundled demo snapshots in `data/examples.json` were
captured from these same live endpoints (with timestamps) so judges can run
the full experience with no key; setting `COINGECKO_API_KEY` switches the
same app to live checks of any Solana mint, with a 60-second per-mint cache
to respect rate limits. CoinGecko attribution and a checked-at timestamp
appear on every result and share card.

## How Solana is used

PreSwap Check is Solana-native end to end: it takes Solana mint addresses
(extracted automatically from pasted links), reads Solana DEX pools and
SPL-token authorities (mint/freeze) via CoinGecko's Solana onchain data, and
is designed for the exact Solana consumer flow — a token shared in a chat,
checked in five seconds, then swapped (or not) on Jupiter. It deliberately
requires no wallet connection: the check happens before any signature is
requested, which is when beginners actually need it.

## Anything else

This is our fourth, distinct CoinGecko Long Tail entry and the only
consumer-facing one: our AI Agents entry is a developer/agent due-diligence
tool, Trading is a screener with a paper decision ledger, and Analytics is a
pool-survival study. PreSwap Check shares no code or concept with them — it
is built for a non-technical user on a phone, in the five seconds before a
swap, with plain language instead of scores. Verification: Playwright
mobile-viewport run, 10/10 checks pass, 0 console errors (examples render
correct verdicts, URL paste extracts the mint, copy summary and PNG share
card work, history re-check works, garbage input fails gracefully);
screenshots and a full build trace (TRACE.md) are in the repo. Demo video:
TODO paste X post link here.
