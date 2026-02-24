from __future__ import annotations

from pathlib import Path

from legionforge.v6.daily_update import DailyUpdatePublisher


def main() -> None:
    out = Path("artifacts/v61_1/daily_update.json")
    update = DailyUpdatePublisher(out).publish(
        pnl=3.41,
        highlights=[
            "v6.1 flagship routing audit complete.",
            "55 unique warrior prompts exported.",
            "Obsidian vault generated for observer import.",
        ],
        obsidian_export=Path("artifacts/v61_1/obsidian/obsidian-vault-20260224.zip"),
        attested=True,
    )
    print(update)


if __name__ == "__main__":
    main()
