# Repository development instructions

BEDROCK is the evidence-driven accounting and research path inside LegionForge.
Start with `docs/bedrock/README.md` and `docs/bedrock/REPOSITORY_AUDIT.md`.

## Build and validation

- Python 3.12 or newer. The BEDROCK modules use only the standard library.
- Run `python3 scripts/check_bedrock.py` for the focused accounting, research,
  capture-contract and broker-stub tests. Run `python3 bin/bedrock doctor` for tool availability.
- The legacy application has additional dependencies in `pyproject.toml`; the
  BEDROCK test gate does not certify those application paths.
- Read existing code before reusing it. A module name or a security claim in a
  document is not evidence of a real integration.

## Financial and data invariants

- Use Decimal quantities with explicit instrument IDs. JSON money is a string.
- A ticker is a label, not a durable security identity.
- Keep event time, availability time and ingestion provenance distinct.
- Keep unknown account coverage unknown. Do not invent missing balances or bars.
- Retain immutable source bytes and hashes. Conflicting event IDs fail atomically.
- Separate external contributions from returns and internal transfers.
- Account for fees once. Keep synthetic fixtures separate from statement data.
- Preserve explicit historical-simulation labels. Never claim a validated edge,
  real fill, trained model, or production readiness without the corresponding evidence.

## Changes and operating boundaries

- Use a task branch or an isolated worktree and a reviewable pull request.
- Run tests relevant to the changed invariant; report exact scope and limitations.
- Research agents may propose and test changes. Live broker authority is not
  implemented in BEDROCK and cannot be introduced through a prompt or flag.
- Keep legacy adapter live calls rejected until a real, separately reviewed
  integration replaces the stub. Contract responses must identify simulations.
- Keep credentials, statements, account identifiers and generated captures out of
  Git. Local data goes in the ignored `artifacts/` directory.
- Consult current official vendor documentation before changing CLI commands or APIs.

Next bounded implementation task: `docs/bedrock/NEXT_TASK.md`.
