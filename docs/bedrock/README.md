# BEDROCK accounting and research

Working code for a balanced statement journal, USD/BTC accounting and a causal
BTC historical replay, inside the existing LegionForge Python package.
Phase one adds reconciled CSV packages, timed journal returns and a capital report.

**Status:** development foundation; live execution unavailable. No broker account
connection, forward-paper service, validated alpha or trained ML model is included.

## Start

Python 3.12+ is sufficient. These commands do not install the legacy ML stack.

```bash
python3 bin/bedrock doctor
python3 scripts/check_bedrock.py
python3 scripts/phase_one_example.py
```

Use [the editor/CLI guide](DEVELOPMENT.md) for Cursor and Grok Build and
[the source audit](REPOSITORY_AUDIT.md) to distinguish existing implementations
from scaffolding. The focused test gate covers the new package and the modified
legacy broker stubs, not the whole legacy application.

Start with [the phase-one guide](PHASE_ONE.md) for the complete package import,
capital-planning and offline HTML flow. Its committed examples are synthetic.

## Import an account journal

```bash
python3 bin/bedrock import-statement --db artifacts/bedrock/example.db --input examples/bedrock/statement.fixture.json
python3 bin/bedrock snapshot --db artifacts/bedrock/example.db --at 2024-01-01T00:00:00Z --marks examples/bedrock/marks.fixture.json
python3 bin/bedrock benchmark --input examples/bedrock/nav.fixture.json
```

These files are synthetic contract examples. They are not user balances or market
observations. A database rejects mixing `contract_fixture` and `statement` imports.
Keep actual statements and their normalized imports under ignored `artifacts/`,
in a separate database. `import-statement` accepts normalized JSON. The phase-one
`import-package` command accepts our explicit CSV interchange contract and requires
opening/activity/closing reconciliation. Native bank/broker CSV mapping still needs
an actual provider export; the fixtures do not establish a Coinbase native schema.

The journal stores original bytes and SHA-256, records availability separately
from event time, and imports each source atomically. Re-importing the same source
or identical event does not double-count positions. Reusing an event ID with
different content rejects the entire import. Corrections are new balanced events;
old rows cannot be updated through the journal.

Every event balances to zero **per instrument**, including a named out-of-scope
counterparty for openings, trades, income or external flows. USD cash uses
`cash:USD`; Bitcoin uses `crypto:bitcoin`. Every instrument ID is supplied by the
importer. Ticker resolution and issuer history are not inferred here.

Internal transfers must stay within declared portfolio scope. External flows
currently support USD deposits and withdrawals. Fees and dividends change NAV
without becoming external contributions. Split events are quantity corrections
supplied by the importer; this is not an automated corporate-action feed or tax ledger.

Coverage is required for **every in-scope account at the valuation timestamp**.
The JSON contract provides exact-time assertions. Reconciled phase-one packages
provide coverage windows, visible only after the complete package was available.
Both depend on the importer's declared inventory and source evidence. Missing or
partial coverage leaves total NAV null and
shows only a clearly named known-positions subtotal. Negative balances remain
negative; they are not clipped into fictitious assets. Available historical facts
can be selected with `--known-at`; the default is the valuation timestamp itself.

Marks require a source, stable instrument ID, event time, availability time and
positive decimal-string USD price. Missing, future and stale marks cannot price a
position. `--max-price-age-seconds` defaults to 300. The CLI hashes the mark input
for auditability. An absent BTC mark leaves BTC NAV null even when USD NAV is known.

## Returns and the BTC shadow

The benchmark command consumes observations with `at`, `nav_usd`, `btc_usd`, and
`external_flow_usd`, all money values as strings. NAV is **after** the flow. Every
flow needs a contemporaneous NAV and BTC observation; a daily aggregate is not an
adequate replacement for intraday flows. The first NAV is opening capital and has
zero external flow. Subsequent contributions issue units at pre-flow NAV per unit.

The report calculates unitized USD return, BTC-relative return and active log
return. A second hypothetical portfolio receives the same USD cash flows at the
same BTC observations. The shadow is frictionless. If withdrawals exhaust it,
its later values are null instead of pretending it can borrow Bitcoin. A zero NAV
ends the unitized series; begin a new series for a later recapitalization.

The standalone benchmark consumes an explicit observation file. Phase one's
`phase-one-report` builds the bridge from posted journal flows and timestamped
marks. It refuses to calculate returns when any flow lacks contemporaneous NAV/BTC
observations. It does not assign intraday flows to an arbitrary daily close.

## Capture actual public market data

```bash
python3 bin/bedrock capture-btc --start 2026-06-01T00:00:00Z --end 2026-09-01T00:00:00Z --directory artifacts/bedrock/btc-2026-06-to-08
python3 bin/bedrock paper-replay --bars artifacts/bedrock/btc-2026-06-to-08/bars.csv --manifest artifacts/bedrock/btc-2026-06-to-08/manifest.json --lookback 20 --cash 10000 --max-allocation 0.5 --fee-bps 10 --slippage-bps 5
```

Capture uses a public Coinbase Exchange **GET** for BTC-USD, not a logged-in
account or the Advanced Trade sandbox. It supports 2–299 closed daily buckets
per request. Start/end must be UTC midnight; end is exclusive. It validates the
window, rejects gaps, preserves the raw response and hashes both raw and normalized
files. Existing capture directories cannot be overwritten. Network failures
return nonzero and never fall back to invented prices.

The provider's historical bars do not establish their original publication times
or revision history. The manifest says availability at bucket close is an
assumption. Historical bars are suitable for checking this pipeline, not proving
a point-in-time investment edge. Check applicable data terms before redistributing
captured data. The command preserves local captures in ignored storage.

## Historical replay

The baseline holds BTC or cash according to the last available close versus a
trailing mean. It uses only observations available **strictly before** the bar's
opening time. A bar closing at that opening boundary cannot drive that fill. This
creates a deliberate extra bar of delay for contiguous daily bars.

Fills use the next eligible opening price plus declared slippage and fees. Size
is bounded by available simulated cash/inventory, eight-decimal BTC precision and
1% of the last available bar's volume. That volume is a liquidity proxy, not an
exchange participation guarantee. The allocation parameter is a rebalance target,
not a continuously enforced exposure limit. The simulated account cannot borrow or
short. Costs are explicit hypothetical inputs, not the user's verified fee tier.

Every result includes data hashes, implementation hash, parameters, per-bar state,
fills, fees and BTC-relative performance. Identical frozen inputs and code produce
identical JSON. Gross BTC buy-and-hold is identified separately from the strategy's
net-of-configured-cost return. All reports explicitly say historical simulation.

This is not a forward-paper runner, live OMS, capacity model, holdout experiment or
model-training system. No risk mandate can be enabled through this CLI. The next
task verifies a native account export against the phase-one reconciliation path.
Genuine forward observations, deterministic risk/OMS and bounded research workers
follow that account-data work.

## Input and storage limits

Decimal inputs allow at most 28 significant digits and 18 decimal places;
calculations use a local 60-digit context. Times are canonical UTC. The schema
requires explicit stable identifiers and rejects JSON numbers for quantities.
SQLite serializes imports with `BEGIN IMMEDIATE`; a snapshot uses one consistent
read transaction. This is a local research store, not a durable multi-region
dispatch database or a tamper-proof security boundary. Back up real local data;
broker settlement, statement completeness, identity mapping and reconciliation
remain separate required inputs.

Official source for the market adapter:
[Coinbase Exchange candle endpoint](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles),
reviewed 2026-09-15.
