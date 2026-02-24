from __future__ import annotations

from pathlib import Path

import typer

from legionforge.orchestrator.neo import NeoOrchestrator
from legionforge.orchestrator.v6_daily_cycle import V6DailyCycle
from legionforge.orchestrator.v61_daily_cycle import V61DailyCycle

app = typer.Typer(help="LegionForge CLI")


@app.command()
def run_directive(objective: str, symbol: str = "SPY") -> None:
    neo = NeoOrchestrator(Path.cwd())
    result = neo.execute_directive(objective, {"symbol": symbol})
    typer.echo(result)


@app.command()
def run_v6_daily_cycle() -> None:
    cycle = V6DailyCycle(Path.cwd())
    result = cycle.run()
    typer.echo(
        {
            "cycle_id": result.cycle_id,
            "obsidian_zip": str(result.obsidian_zip),
            "daily_update": str(result.update_path),
        }
    )


@app.command()
def run_v61_daily_cycle() -> None:
    cycle = V61DailyCycle(Path.cwd())
    result = cycle.run()
    typer.echo(
        {
            "cycle_id": result.cycle_id,
            "obsidian_zip": str(result.obsidian_zip_path),
            "daily_update": str(result.daily_update_path),
            "prompt_dir": str(result.prompt_dir),
        }
    )


if __name__ == "__main__":
    app()
