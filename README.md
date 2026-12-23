<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="design/logo-readme-blanc.png">
    <img src="design/logo-readme.png" alt="Milan Capital" width="420">
  </picture>
</p>

<p align="center"><b>A small options desk that trades on its own, every weekday, on a paper account.</b><br>
Three strategies trade. A team of AI agents reads, checks and reports.<br>
The agents can slow the desk down. They can never speed it up.</p>

---

I'm Nathan. I want to trade equity derivatives for a living, so I designed the
desk I wanted to learn on, and I let it run. It lives on a server in Nuremberg,
trades an Interactive Brokers **paper** account (about $1.05M of fictitious
money), and reports to me on my phone.

This page shows what it actually does, what it has made and lost so far, and
everything that broke along the way. It is a personal project: no outside
money, no real money, nothing here is advice.

## Friday, 6 November 2026

The day after the worst session for tech stocks since April 2025. This is the
desk's own log, New York time, translated from French (it talks to me in my
language):

```text
08:31  Research Analyst   Severity 4 + alert: AI rout (Nasdaq −5.5%), VIX 28.18, curve inverted,
                          VIX9D 32.66; jobs report at 8:30. Desk empty.
09:48  Prop Trader        Buy APP (5% of NAV), short EXPE (5% of NAV, conviction 2),
                          4 candidates rejected, 3 positions kept.
09:49  Risk Manager       EXPE blocked: the Prop Trader itself admits low conviction. The catalyst
                          is mixed (annual guidance raised, Q4 below consensus) and the payoff is
                          only 1.4R for $4,053 of risk (0.39% of NAV), more than on APP, in a
                          market at VIX 28.
09:49  Prop Trader        APP: bought 145 at 357.5, stop 337.5, target 395 (risk $2,900).
10:31  Volatility Trader  Opening the 2026-12-04 butterfly (28 days): 645/743/840, credit 28.21
                          at mid, max loss $7,038, book stress −$4,877.
10:31  Risk Manager       Simulated butterfly 2026-12-04 already approved on 2026-11-03:
                          no new review.
12:30  Prop Trader        Midday: 4 positions, day P&L +$5,329.
16:10  Prop Trader        APP: target filled at 395, +$5,436 (+1.87R).
16:32  Middle Office      Seller in simulation. Severity-4 alert (VIX 28). Prop +$6,180
                          (APP +1.87R, EXPE blocked). Seller opening simulated despite the alert.
16:51  Audit              Alerts justified, but the seller opened in simulation despite the
                          alert. Validated lessons already broken (LMT, ledger, truncated
                          post-mortem).
17:18  Audit              Weekly review: failed — response truncated (max_tokens).
```

Three things happened that day that I didn't touch:

- The **Risk Manager** let the stronger trade through and blocked the weaker
  one. The stronger one hit its target before the close.
- The **Audit** found a real bug the same evening. In simulation, one approval
  covers a whole expiry (to save API calls), and that shortcut skipped the
  alert check. In live mode every opening gets a full review, alert included,
  but a simulation that behaves differently from live is a simulation that
  lies. I fixed it on 3 December: the alert is now checked at every session,
  even when an earlier approval is kept, and a test replays that Friday.
- The **weekly review** failed, and failed again every Friday after that. The
  model spent ~18,000 of its 20,000 tokens thinking and had nothing left to
  write with. I found and fixed it on 3 December
  ([`660844c`](https://github.com/nathanflrs/Milan-Capital/commit/660844c)).

## How it is organised

Three strategies, called pods, share the account. Each has its own risk
budget, its own ledger and its own scorecard.

| Pod | What it does | Who decides | Status |
|---|---|---|---|
| **Volatility seller** | Sells one iron butterfly a week on XSP (mini S&P 500 index options), ~30 days to expiry, wings at 2.5× the expected move, closed at 7 days. Hedges its market exposure with MES futures at 10:30 and 15:30. | Code. The Risk Manager reviewed every opening. | **Stopped on 23 December 2026**: failed its test on real option prices |
| **Volatility buyer** | Buys a straddle the afternoon before a large company reports, but only when the options price less than 85% of the move the stock usually makes on earnings. Sells next morning, whatever happens. | Code only | Live on paper |
| **Prop trader** | Long or short S&P 500 stocks that just reacted hard to earnings. | Code shortlists, Claude picks, the Risk Manager reviews, code sizes the trade and sends it with a stop at the broker. | Live on paper |

Around them, the team. Five roles use Claude, two are plain code:

| Role | Does | Can |
|---|---|---|
| Research Analyst | Morning briefing, reads the news every 30 minutes | Put the desk on alert, which blocks the seller's openings for the day |
| Risk Manager | Reviews anything that adds risk | Approve or block. Nothing else |
| Middle Office | Reconciles every ledger with the broker (code), writes the evening report | Freeze a pod when the books don't match |
| Audit | Post-mortem on any day something happened, weekly review on Friday | Propose lessons. I decide |
| Prop Trader | One call a day at 9:45 on a file the code prepared | Propose trades. Code checks and executes them |
| Volatility Trader, Execution Trader | The seller's rules and its hedging | Code, tested |

The rules that make this safe enough to leave alone:

- **No agent places an order.** The code checks every limit, sizes every trade
  and puts the stop at the broker on entry.
- **The team is off the critical path.** If the AI is down, nothing new is
  opened, but closes, stops and hedges never wait for it.
- **Account limits beat everything:** −8% from the peak halves every size,
  −15% stops all openings, at most 2% can be lost on any position, and the
  seller stops selling if a −20% S&P crash in one day would cost the book more
  than 10%.
- **The AI has a budget, in code:** $20 a month, $2 a day
  ([`src/equipe/socle.py`](src/equipe/socle.py)). Over the cap, every call is
  refused, and a refused call counts as a "no".

Everything the team says lands in a live feed, the trading floor
([`salle/`](salle/), React + TypeScript), and on my phone when I need to act.

## Before writing the code, I tested the idea

The seller exists because a test said yes, and it is sized the way it is
because another test said no. Each protocol was written down before its
measurement:

| Question | Data | Result | So I… |
|---|---|---|---|
| Does selling S&P 500 puts pay better than holding the index? | CBOE PUT index, 2007-2026 | Sharpe 0.56 vs 0.66. **Fails.** | did not build a put seller |
| Is there a variance premium once market direction is removed? | VIX vs realised volatility, 1990-2026, 1 vol point of costs | Sharpe 0.86 vs 0.58, alpha +1.6%/yr [+0.3; +2.9], worst drawdown −12.3% (2008). **Passes all four criteria.** | built the seller |
| Should it trade bigger when the premium looks fat? | Same | Slope of gain on premium: CI [−0.11; +0.42], contains zero. **Fails all three criteria.** | kept a fixed size |

The lesson I kept from the last one: the premium looks largest exactly when
it is most dangerous. Details in [`docs/desk/`](docs/desk/).

## What it has made and lost so far

### Prop trader: six trades, and I don't trust two of them

| Dates | Trade | Booked | Can I trust the fill? |
|---|---|---|---|
| 23 → 26 Oct | LMT long | +$4,831 (+2.47R) | Estimated. The $621 target was crossed (LMT traded up to $636.56), but the gateway was frozen that day and I never saw the fill. |
| 3 → 11 Nov | CBOE long | +$3,487 (+1.63R) | Doubtful. Sold at $372.00. The day's high was $371.21. |
| 4 → 9 Nov | SYY short | −$1,502 (−1.02R) | Yes. Stopped out. |
| 5 → 12 Nov | FIS short | −$472 (−0.08R) | Yes. |
| 6 Nov | APP long | +$5,436 (+1.87R) | Yes. Target $395, high $398. |
| 11 → 16 Nov | FERG long | +$7,672 (+1.60R) | **No.** "Sold" at $285 on three days when FERG never traded above $267.17. The paper simulator handed me money that didn't exist. |

Booked: **+$19,452**. Without the two fills I don't believe: **+$8,293 on
four trades**, which proves nothing either way. The code also records what the
plain rule would have done without Claude: of the 40 candidates it put in
front of Claude, Claude picked 13. Whether that judgement adds anything to the
free rule is what the checkpoint will measure. If it doesn't, the pod goes
code-only.

### Volatility buyer: two trades, two losses

| Trade | Options priced | Usual earnings move | Actual move | Result |
|---|---|---|---|---|
| MSFT, 28 → 29 Oct | 4.9% | 7.0% | 1.0% | paid 26.30, sold 11.35: −$1,495 |
| MRVL, 1 → 2 Dec | 9.6% | 13.3% | 3.6% | paid 14.60, sold 10.73 (3 lots): −$1,160 |

Twice the options looked cheap, and twice the stock moved even less. Two
trades say nothing yet, so the rule stays exactly as written.

### Volatility seller: stopped before its first real trade

Replayed on real option prices, 407 weeks from 2019 to 2026, it loses $17 a
week per contract after costs (95% interval: −$70 to +$35). Sharpe −0.22,
against 0.72 for the S&P 500. The rule written beforehand said stop, so it
stopped ([test and results, in French](docs/desk/iron_butterfly_exact.md)).

In simulation, the Risk Manager reviewed each proposal. On 11 November it
said no:

```text
Blocked: the implied vol sold (14.47%) is 7.33 points below 21-day realised vol (21.8%),
and equal to 63-day (14.52%): no variance premium.
```

Every block was scored at expiry: would the butterfly have made or lost
money?

### The AI team

- **Cost:** $16.12 for the last ten days of October, $19.17 for November,
  against the $20 cap.
- **Lessons:** the Audit proposed 31. I validated 29 and rejected 2, both on
  day one, when it caught my own documents and my code disagreeing. Those I
  fixed at the source instead.

## Things that broke

**The gateway said it was alive. It wasn't.** Twice, IB Gateway sat on a
login error with its port still open. The watchdog only checked the port.
That is how the LMT exit went missing. The watchdog now asks the API a real
question ([`deploy/ibgateway_api_ok.py`](deploy/ibgateway_api_ok.py)), and
restarts the gateway after two failures in a row.

**Version 1 sold a stock it didn't own.** The old strategy runner read the
volatility buyer's MSFT option legs as MSFT shares, decided the position was
unwanted, and "sold" one share short. It now ignores anything that isn't a
stock ([`src/broker/portfolio.py`](src/broker/portfolio.py)).

**Christmas broke the seller.** The seller only sells Friday expiries 25 to
35 days out. From 24 November to 3 December, the only Fridays in that window
were Christmas and New Year's Day, when the market is closed and nothing
expires. The option chain came back empty, and the session crashed with
`KeyError: 'spot'` instead of saying "no trade this week". It now says that.

**The AI ran out of credit for two weeks.** From 18 November to 3 December,
every Claude call failed. The design held: the prop trader opened nothing, the
seller got no approval so it opened nothing, and the code-only straddle buyer
kept trading. Stops sat at the broker the whole time.

## Version 1: the arena (June → October 2026)

Before the desk there was the arena. Ten strategy agents (quality, momentum,
mean reversion, trend, macro regime, pairs, insider buying, news sentiment…)
voted on a short list of US large caps, and a risk layer turned the votes into
orders. It ran unattended on the server from August.

It found nothing, and proving that properly was the work:

| Hypothesis | Result |
|---|---|
| Cross-sectional momentum, long-only | No measurable edge, retired |
| Cross-sectional momentum, both legs, S&P 500 | +0.42% / +0.53% over 20 days, CI crosses zero |
| Mean reversion out of sample (2010-2019) | Does not reproduce |
| Market-regime conditioning | Refuted: the market changed, not the strategy mix |
| Accruals anomaly (Sloan 1996), point-in-time | Rejected on its own pre-registered criterion |

Three things from that period that I'd tell anyone:

- **I retracted two of my own results.** Twenty-day returns measured every
  day overlap by 19 days, so my confidence intervals counted the same
  information twenty times. 1,364 "observations" were worth 69 independent
  ones. The fix is a circular block bootstrap
  ([`src/analysis/agent_edge.py`](src/analysis/agent_edge.py)). The first
  version of the fix was itself wrong. Both the claims and the corrections are
  still in the history.
- **Ten opinions were one opinion.** Replayed over 13 live sessions, agents
  that spoke agreed 96% of the time, and 98.4% of all proposals were buys. Ten
  philosophies on a handful of mega caps in a bull market is one view, repeated.
- **A backtest can't tell you what a broker will refuse.** My first live
  order came back `Error 201: Customer Ineligible`. Under EU PRIIPs rules I
  can't buy US ETFs. That is why the desk trades XSP index options and MES
  futures today, and not SPY.

The arena is frozen under the tag
[`v1-arene`](https://github.com/nathanflrs/Milan-Capital/tree/v1-arene), and
every verdict is dated in [`docs/verdicts_agents.md`](docs/verdicts_agents.md),
including the reasoning that turned out wrong. It still runs in observation
mode and places no orders.

## What's next

- **January 2027:** the seller goes live on paper. Three months of
  observation, judged against the backtest.
- **April 2027:** the checkpoint, with a written verdict on each pod, each
  agent and each block. The options are to size up, fix, or stop. Leverage is
  decided there and nowhere else.

## Repository

```text
src/
  options/      volatility seller: chain collector, Greeks, butterflies, risk, execution, ledger, session
  acheteur/     volatility buyer: straddles before earnings
  prop/         prop trader: shortlist, Claude's call, checks, orders, ledger
  equipe/       the AI team: shared base (budget cap, caching, structured memos), one module per role
  events/ notify/ dashboard/   live feed, phone notifications, the trading floor's API
  agents/ arena/ analysis/ backtest/ data/ regime/ risk/ execution/ broker/   version 1
salle/          the trading floor (React + TypeScript)
docs/           charter, protocols written before each test, dated verdicts (in French)
deploy/         server setup: IB Gateway, watchdog, systemd timers
scripts/        research scripts, which never place orders
tests/          1,258 tests
```

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in your own credentials
python -m pytest tests/ -q
```

Nothing trades unless several locks are open at once: `ReadOnlyApi=no` on the
gateway, `EXECUTION_ENABLED=true`, and the pod's own switch (`DESK_ENABLED`,
`PROP_ENABLED`, `ACHETEUR_ENABLED`). Closing any one stops it.

Python 3.12 · pandas · statsmodels · ib_insync · Anthropic API · FastAPI ·
React · systemd

## What I'm not claiming

- **No edge has been shown.** Version 1: zero surviving results. Version 2:
  six prop trades, two straddles, no real trade from the seller. It's far too
  early to say anything.
- **Paper fills are not real fills.** See FERG.
- **An AI's judgement can't be backtested.** The models already know how
  history turned out, up to their training cutoff. They can only be measured
  going forward, one trade at a time, which is what the scorecards do.
- **I didn't write most of the code by hand.** It was written with AI coding
  tools under my direction. The ideas, the rules, the tests and the calls are
  mine.

The internal documentation in [`docs/`](docs/) is in French. Start with the
[charter](docs/charte.md).
