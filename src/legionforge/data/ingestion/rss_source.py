from __future__ import annotations

from dataclasses import dataclass

import feedparser


@dataclass(slots=True)
class NewsItem:
    title: str
    link: str
    published: str


class RSSNewsSource:
    def fetch(self, url: str, limit: int = 100) -> list[NewsItem]:
        feed = feedparser.parse(url)
        out: list[NewsItem] = []
        for entry in feed.entries[:limit]:
            out.append(
                NewsItem(
                    title=str(getattr(entry, "title", "")),
                    link=str(getattr(entry, "link", "")),
                    published=str(getattr(entry, "published", "")),
                )
            )
        return out
