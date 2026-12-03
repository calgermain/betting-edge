# Betting Edge — Edge Terminal

Sports betting research dashboard hosted as a static GitHub Pages frontend.

## Current architecture
- Frontend: `index.html` (HTML/CSS/vanilla JavaScript)
- Backend URL configured in frontend: `https://betting-edge-api.onrender.com`
- Frontend expects `/api/v1/events`, `/api/v1/odds`, `/api/v1/events/{id}/props`, and `/api/v1/research/game`.
- The backend source/deployment has **not** been verified in this repository.

## Run locally
Serve the repository folder with any static file server, or open `index.html` in a browser. API requests require the external backend to be running and configured for CORS.

## What works in the frontend
- Sport, date, event and sportsbook selection
- Standard odds and on-demand player-prop requests
- News/injury/weather research request and display
- Market-implied probabilities and illustrative parlay combinations
- Bankroll and risk allocation controls

## Important limitations
- No independent probability model, backtesting or calibrated edge estimate has been verified.
- The parlay builder multiplies individual sportsbook-implied probabilities as an **independence-only illustration**. It does not model correlation, remove vig, or fetch an actual same-game-parlay quote.
- Market availability and freshness depend on the external API.
- Risk preferences, betting style and free-text preferences are not yet connected to a recommendation engine.
- Research status indicates available evidence, **not** predictive confidence.
- The interface has not been validated end-to-end against the deployed backend in this change.

## Next development steps
1. Confirm where the Render backend source lives and validate API endpoints, CORS, errors and rate limits.
2. Add browser-based smoke tests for date selection, odds caching, risk allocation and empty/error states.
3. Add historical data ingestion, model evaluation and calibration for one sport (suggested: NFL).
4. Only display a betting edge after validating independent probabilities; obtain actual sportsbook quotes for parlays.

Keep API keys and other secrets on the backend, never in GitHub Pages JavaScript.


### Alternate markets and distribution research

Use **Load alternate props** to request a single alternate stat (or all supported
alternate stats) for the selected NFL/NBA game. Standard quotes are preserved.
The existing event-odds endpoint accepts the documented `_alternate` keys.
The server caches identical prop requests for 120 seconds (process-local, bounded);
each returned market can consume credits. Research uses the cached nflverse and
hoopR season files, not paid historical odds.

Distribution research uses a discrete empirical distribution: 60% weight on the
latest five observations and 40% on the full season. It reports P10/P25/median/P75/P90,
observed over/under/push rates for the season and last 5/10, and weighted threshold
frequencies. These are not calibrated next-game probabilities. Missing usage
fields remain absent. Usage context and opponent allowances are descriptive only.

Parlay research processes up to 40 distinct candidate thresholds per request.
It keeps one leg per resolved player and screens pairwise shared-game hit correlation
when at least six non-push observations exist; correlations are shrunk toward zero,
and materially negative pairs are skipped. Missing/constant samples are unknown,
not independent. No combined win probability, sportsbook availability or payout
quote is produced. Injury/lineup adjustment, calibrated forecasts, point-in-time
historical replay and live bookmaker testing are outside this implementation.
