# TRACE — PreSwap Check build & verification

Date: 2026-12-14 (Asia/Jakarta). Track: CoinGecko Long Tail, Consumer Apps.
Deadline: 2026-12-16 06:59 WIB.

## Idea in one line

The consumer moment is not "research a token" — it is the five seconds
between a token being dropped in a chat and a beginner swapping into it.
PreSwap Check fills that pause with a traffic light, three plain reasons,
and the evidence numbers. Deliberately no numeric safety score and never
"safe to buy": both pretend to know more than the data does.

## Real data captured (14 CoinGecko calls total)

Snapshots in `data/examples.json` were captured live on
2026-12-14T03:05:16Z via the CoinGecko Onchain API
(`pro-api.coingecko.com/api/v3`):

- BONK `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263` — token, pools, info
- `trending_pools` + `new_pools` (to find genuine mid / brand-new examples)
- JOB `9Pq7aLAbhDG2tTnS22cm6kuysZVcZpLFE368HWuypump` — info, token, pools
- SOOTS `3y9qiH7HPzuFthAvP3hp971JviGRqaeGchkTvZdRpump` — token, info;
  its single pool record came from the `new_pools` response
- A few `info` probes (JUP, WIF, POPCAT, snowball) while searching for an
  established token that honestly passes every check — none did: top-10
  holder concentration was 40–65% for all of them. That finding became the
  teaching point of the examples instead of being hidden.

Trimming: only the fields the app uses are kept (top 8 pools by reserve,
oldest-pool date preserved); `fetched_at` is stored and shown in the UI.
Demo-mode pool age is computed as of capture time, not view time.

## Example verdicts (engine output, verified)

| Example | Verdict | Why |
|---|---|---|
| BONK (established) | 🟡 Be careful | Top-10 hold 40.4%; FDV $167M ≈ 916× main pool ($182k). Freeze/mint renounced, pool ~3.9y. |
| JOB / DogWifJob (mid) | 🟢 Looks OK | Main pool $158.9k, oldest pool ~2 months, top-10 11.5% across 2,880 holders, authorities renounced, 24h vol $1.14M, FDV 11.6× pool. |
| SOOTS (brand new) | 🔴 High risk | Main pool $1.2k (< $5k hard rule), pool ~1h old at capture, holder/security data not indexed yet. $100 = 8.40% of the pool. |

## Architecture decisions

- **Python stdlib only** (`http.server`): judges run `python3 app.py` with
  zero installs. No key → demo mode on the bundled snapshots; with
  `COINGECKO_API_KEY` → live checks of any mint, key proxied server-side,
  60s per-mint cache.
- **One verdict engine** (`preswap.py`) shared by web app and CLI
  (`check.py`), so rules cannot drift between surfaces.
- **Unknown ≠ pass**: missing holder/authority/volume data downgrades to
  🟡 with an explanation; an unindexed mint gets ⚪ "Too new to check",
  not an error page.
- **Frontend**: single `index.html`, inline CSS/JS, no external assets
  (works offline in demo mode), mobile-first. Token names are HTML-escaped
  before rendering (untrusted input). Share card is a 1200×630 canvas PNG;
  history is `localStorage` with re-check; copy-summary is clipboard text
  formatted for Telegram/X.
- Paste handling extracts the mint from surrounding text/links
  (Jupiter/Solscan/pump.fun style). Dexscreener pair links are *not*
  claimed: they contain a pair address, not the mint.

## Verification (2026-12-14)

Playwright (headless Chromium, 390×844 mobile viewport) against the demo
server — **10/10 PASS, 0 console errors**:

1. 3 example cards render with verdict dots
2. JOB example → "Looks OK", 3 reasons, $100 translator present
3. Copy summary contains verdict + mint (clipboard read back)
4. Share-card PNG downloads (>5 KB, saved as `screenshots/share-card-example.png`)
5. SOOTS example → "High risk"
6. Pasting a full URL containing the BONK mint → extracts mint → "Be careful"
7. History shows 3 entries with re-check buttons
8. Garbage input → friendly error, no crash (client-side validation, no 400)

Also: `python3 check.py --demo` prints all three verdicts;
`python3 -m py_compile` clean; no API key anywhere in the repo
(key is read from `COINGECKO_API_KEY` env only).

Screenshots: `screenshots/01-home.png`, `02-looks-ok.png`,
`03-high-risk.png`, `04-history.png`, `share-card-example.png`.

## Known limits (stated in-product too)

- Cannot see team honesty, hidden sell taxes/honeypot logic beyond
  CoinGecko flags, or price fairness.
- Top-10 concentration may include exchange/pool wallets.
- CoinGecko's `total_reserve_in_usd` can differ from the largest pool's
  reserve (observed on JOB: $85.8k total vs $158.9k main pool); both are
  shown, labelled, and rules use the main pool.
- Liquidity can be pulled after checking. Not financial advice.
