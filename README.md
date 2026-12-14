# PreSwap Check — the 5-second pause before you swap

Someone drops a Solana token in the group chat. The chart is pumping, the
chat is shouting, and you have about five seconds before FOMO makes the
decision for you. **PreSwap Check** is the pause: paste the token mint (or
any Jupiter / Solscan / pump.fun link containing it) and get a
plain-language traffic light — 🟢 **Looks OK**, 🟡 **Be careful**, or
🔴 **High risk** — with three plain reasons and the evidence numbers behind
them. No wallet, no signup, no numeric "safety score", and it never says
"safe to buy".

Built for the CoinGecko "Long Tail" hackathon, **Consumer Apps** track.
Python standard library only — zero dependencies to install.

![Home](screenshots/01-home.png)

## Run it (30 seconds, no key needed)

```bash
python3 app.py
# open http://localhost:8787
```

With no API key the app runs in **demo mode**: three real tokens captured
from the live CoinGecko Onchain API (BONK, JOB, SOOTS — see
`data/examples.json`, with capture timestamps) work end-to-end, so the full
experience can be judged with zero setup. The UI says clearly when it is
showing a snapshot instead of live data.

## Run it live (any Solana mint)

```bash
COINGECKO_API_KEY=your_key python3 app.py
# demo-plan key instead of Pro? add COINGECKO_API_HOST=api.coingecko.com
```

The key stays on the server; the browser only talks to `/api/check`.
Responses are cached for 60 seconds per mint to be kind to rate limits.

## CLI

```bash
python3 check.py --demo                 # all three bundled examples
python3 check.py --demo <mint>          # one example
COINGECKO_API_KEY=... python3 check.py <mint-or-url>
python3 check.py --json --demo          # machine-readable
```

The web app and CLI share one verdict engine (`preswap.py`) — the rules
cannot drift between surfaces.

## What it checks

| Check | Source (CoinGecko Onchain) |
|---|---|
| Main-pool liquidity + total reserve | `GET /onchain/networks/solana/tokens/{mint}` and `.../pools` |
| Pool age (oldest pool) | `.../pools` → `pool_created_at` |
| Freeze authority, mint authority | `.../info` |
| Top-10 holder concentration, holder count | `.../info` → `holders.distribution_percentage` |
| 24h volume, FDV vs liquidity | token endpoint |
| "$100 buy = X% of the main pool" translator | derived from main-pool reserve |

### Verdict rules (published in the app too)

- 🔴 **High risk** if any: freeze authority active · main pool < $5,000 ·
  top-10 holders > 50%.
- 🟡 **Be careful** if any: oldest pool < 7 days · mint authority active ·
  main pool $5,000–$50,000 · top-10 holders 30–50% · FDV > 50× main pool ·
  24h volume < $1,000 · **or anything needed is not indexed yet** (unknown
  never counts as a pass).
- 🟢 **Looks OK** only when every check passes. It means "the basic checks
  we can see line up" — never "safe to buy".
- A mint CoinGecko has not indexed gets a graceful ⚪ **Too new to check**
  with an explanation, not an error page.

The three bundled examples were chosen because they teach the point:
**BONK** (famous since 2022) still lands on 🟡 — top-10 wallets hold ~40%
and its FDV is ~900× the main pool. **JOB** (DogWifJob, far less famous)
passes every basic check 🟢. **SOOTS**, captured minutes after launch with
~$1.2k in its only pool, is 🔴. Fame is not a pass; the checks are the checks.

## Features

- Paste a mint **or a whole link** — the address is extracted for you.
- One-tap examples (established / mid-size / brand-new).
- Three plain reasons first; full check list and evidence grid below.
- "$100 buy = X% of the main pool" translator with a visual bar.
- Copy a ready-to-paste summary for Telegram / X.
- Download a 1200×630 PNG share card (canvas, no server needed).
- Recent checks in `localStorage` with one-tap re-check.
- "How we decided / what we don't check" expander — rules and blind spots
  stated in the product, not buried in docs.
- Mobile-first, dark, single HTML file, no external assets.
- CoinGecko attribution + checked-at timestamp on every result.

## Honest limits

- It cannot see team honesty, hidden sell taxes/honeypot logic beyond
  CoinGecko's flags, or whether the price is a good deal.
- Top-10 concentration can include exchange/pool wallets — the app says so
  wherever the number appears.
- Liquidity can be pulled after you check. This is a pause, not a guarantee.
- Not financial advice.

## Files

```
app.py              stdlib HTTP server + CoinGecko proxy (key stays server-side)
preswap.py          verdict engine (single source of truth)
check.py            CLI
index.html          the whole frontend (inline CSS/JS, canvas share card)
data/examples.json  real CoinGecko snapshots for offline demo
screenshots/        Playwright captures
TRACE.md            build/verification trace
SUBMISSION.md       Superteam Earn form fields
```

## License

MIT — see `LICENSE`. Token data by [CoinGecko](https://www.coingecko.com).
