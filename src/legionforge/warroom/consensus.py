from __future__ import annotations

from dataclasses import dataclass

from legionforge.models.state import AgentVote, StrategyProposal


@dataclass(slots=True)
class ConsensusOutcome:
    passed: bool
    approvals: int
    rejections: int
    threshold: int


class ConsensusEngine:
    def __init__(self, threshold: int = 4) -> None:
        self.threshold = threshold

    def tally(self, proposal: StrategyProposal) -> ConsensusOutcome:
        approvals = sum(1 for vote in proposal.votes if vote.vote)
        rejections = sum(1 for vote in proposal.votes if not vote.vote)
        return ConsensusOutcome(
            passed=approvals >= self.threshold,
            approvals=approvals,
            rejections=rejections,
            threshold=self.threshold,
        )

    @staticmethod
    def parse_votes(raw_votes: list[dict[str, object]]) -> list[AgentVote]:
        votes: list[AgentVote] = []
        for item in raw_votes:
            votes.append(
                AgentVote(
                    agent_id=str(item.get("agent_id")),
                    vote=bool(item.get("vote")),
                    rationale=str(item.get("rationale", "")),
                )
            )
        return votes
