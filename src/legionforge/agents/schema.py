from __future__ import annotations

from pydantic import BaseModel, Field


class OceanProfile(BaseModel):
    openness: int = Field(ge=0, le=100)
    conscientiousness: int = Field(ge=0, le=100)
    extraversion: int = Field(ge=0, le=100)
    agreeableness: int = Field(ge=0, le=100)
    neuroticism: int = Field(ge=0, le=100)


class TemperamentProfile(BaseModel):
    aggression: int = Field(ge=0, le=100)
    patience: int = Field(ge=0, le=100)
    creativity: int = Field(ge=0, le=100)
    paranoia: int = Field(ge=0, le=100)
    pride: int = Field(ge=0, le=100)
    ruthlessness: int = Field(ge=0, le=100)


class AgentModels(BaseModel):
    primary: str
    fallback: str


class LegionAgent(BaseModel):
    id: str
    name: str
    role: str
    mbti: str
    ocean: OceanProfile
    shadow_archetype: str
    temperament: TemperamentProfile
    greene_laws_mastery: list[str]
    oath: str
    models: AgentModels
