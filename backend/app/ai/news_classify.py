"""Headline classifier (F7, SUG-65): Bangla/English news headlines -> event type, places, commodities.

Used only by the daily news job, never inside a user request. The model's JSON is validated strictly
(extra fields, unknown types, long or odd strings -> the whole batch is rejected and the keyword rules
decide alone). Places and commodities are filtered against our own lists by the caller (news_feed)."""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

PROMPT = (Path(__file__).parent / "prompts" / "news_v1.txt").read_text(encoding="utf-8")
MAX_HEADLINES = 40
MIN_CONFIDENCE = 0.6  # below this an AI-only label is not used

EventType = Literal["flood_waterlogging", "market_fire", "hartal_road_blockade", "disease_outbreak", "price_shock",
                    "policy_change", "factory_closure_layoffs", "market_eviction_relocation", "none"]
# Short plain names only: a sentence or an instruction smuggled into a field fails validation.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40,
                                        pattern=r"^[A-Za-zঀ-৿][A-Za-zঀ-৿ .'-]*$")]


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")
    i: int = Field(ge=0)
    event_type: EventType
    districts: list[Name] = Field(default_factory=list, max_length=5)
    upazilas: list[Name] = Field(default_factory=list, max_length=5)
    commodities: list[Name] = Field(default_factory=list, max_length=5)
    confidence: float = Field(ge=0, le=1)


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Label] = Field(max_length=MAX_HEADLINES)


def parse(raw: dict, n: int) -> list[Label | None]:
    """One label (or None when the model skipped it) per input headline; ValueError if the output does not fit."""
    try:
        batch = Batch.model_validate(raw)
    except ValidationError as exc:
        raise ValueError("schema") from exc
    out: list[Label | None] = [None] * n
    for label in batch.items:
        if label.i >= n or out[label.i] is not None:
            raise ValueError("index")
        out[label.i] = label
    return out
