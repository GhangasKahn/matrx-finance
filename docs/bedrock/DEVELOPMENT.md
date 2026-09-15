# GitHub, Cursor and Grok Build

GitHub holds the reviewed source. Cursor and Grok Build work from the same checkout
and read the same `AGENTS.md`; Cursor also gets `.cursor/rules/bedrock.mdc`.
The BEDROCK commands need only Python 3.12+, so an editor agent can run meaningful
tests without provisioning the legacy inference infrastructure.

## Check out this implementation

```bash
git clone https://github.com/GhangasKahn/matrx-finance.git
cd matrx-finance
git switch codex/bedrock-phase-one
python3 scripts/check_bedrock.py
python3 scripts/phase_one_example.py
```

For an existing clone, fetch first and preserve any local changes before switching
branches. For another task, create a new branch/worktree from the reviewed baseline.
Open `bedrock.code-workspace` in Cursor. Its Tasks menu includes BEDROCK tests and
tool diagnostics and a synthetic phase-one report. This branch is stacked on the
foundation branch while PR #13 awaits review. If the editor's shell command is installed:

```bash
cursor bedrock.code-workspace
```

## Cursor CLI

The official macOS/Linux/WSL installation command is:

```bash
curl https://cursor.com/install -fsS -o /tmp/cursor-install.sh
bash /tmp/cursor-install.sh
agent --version
```

Review the downloaded installer before running it. Authenticate in Cursor using
the CLI's interactive sign-in. Start a session in the repository and ask it to
read `AGENTS.md`, `docs/bedrock/README.md` and `docs/bedrock/NEXT_TASK.md` before
editing. Some installations retain a `cursor-agent` executable. Confirm that
`agent --version` belongs to Cursor when multiple coding CLIs are installed.

## Grok Build CLI

The official macOS/Linux/WSL installation and authentication path is:

```bash
curl -fsSL https://x.ai/cli/install.sh -o /tmp/grok-install.sh
bash /tmp/grok-install.sh
grok version
grok login
grok inspect
grok
```

Review the downloaded installer before running it. `grok login --device-auth` is
available for headless sign-in. `grok inspect` reports discovered project rules;
check that the root `AGENTS.md` is included. An API-key setup is also documented by
the vendor; supply credentials locally, never through a checked-in file.

Use this first development prompt in either tool:

> Read AGENTS.md and docs/bedrock/NEXT_TASK.md. Run the existing BEDROCK tests,
> implement the native account-export milestone in a task branch, add
> tests for the stated financial invariants, and prepare a pull request with
> reproducible evidence and any remaining limitations.

Each coding tool should have its own worktree when working simultaneously. Merge
reviewed changes through GitHub. A coding session does not grant broker authority
or promote a research result into trading capital.

## Environment status for the initial build

GitHub access was verified for the repository. Git and Python were available in
the build session. Cursor and Grok Build executables were absent, so their
authentication and actual agent runs were not tested in that session. This file
provides a shared handoff, not a claim that a user's desktop applications were
remotely opened. No editor/agent subscription or API usage was purchased.

Official documentation reviewed 2026-09-15:

- [Cursor installation](https://cursor.com/docs/cli/installation)
- [Cursor CLI rules](https://cursor.com/docs/cli/using)
- [Grok Build getting started](https://docs.x.ai/build/overview)
- [Grok Build CLI reference](https://docs.x.ai/build/cli/reference)
- [Grok project instructions](https://docs.x.ai/build/features/project-rules)

Vendor commands can change; verify against those pages when upgrading.
