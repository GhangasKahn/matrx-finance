# Synthetic phase-one example

Every account, transaction, price and policy value here is invented for testing.
These files contain no user holdings or strategy recommendations.

Run from the repository root:

```bash
python3 scripts/phase_one_example.py
```

Open `artifacts/bedrock/phase-one-example/report.html`. The matching JSON retains
full calculation precision. [The format guide](../../../docs/bedrock/PHASE_ONE.md)
documents the package, observations and planning policy.

The fixture has a checking account, a crypto account and a $100 card liability.
A $300 internal transfer takes a day to arrive, a BTC purchase includes its fee in
net cash, and pending activity stays outside the posted journal.

| Check | Expected synthetic result |
| --- | --- |
| Opening portfolio NAV | $900 |
| External contribution | $200 |
| Ending portfolio NAV | $1,121 |
| USD time-weighted return | `21 / 1100`, about 1.91% |
| Free settled cash after holds | $930 |
| Reserve / bills / research commitments | $600 / $200 / $30 |
| Proposed new capital after the $80 cap | $80 |
| Core / tactical allocation proposal | $60 / $20 |
| Expected income counted as funding | $0 |

The $5,000 expected deposit is pending, and the policy's $5,000 income forecast is
excluded from funding. The example has no account connection or execution path.
