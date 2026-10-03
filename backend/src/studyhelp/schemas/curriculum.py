"""Curriculum fixture schema (ARCHITECTURE.md D93): one file per class
under `seed/fixtures/curriculum/`, validated before any DB write."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Treatment = Literal["full_step", "answer_check", "structured_proof", "not_covered"]


class ChapterEntry(BaseModel):
    number: int
    title: str
    treatment: Treatment
    notes: str | None = None


class SkillEntry(BaseModel):
    id: str
    topic: str
    title: str
    chapters: list[int] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)


class EditionEntry(BaseModel):
    id: str
    board: str = "cbse"
    ncert_class: int = Field(ge=5, le=12)
    title: str
    book_codes: list[str]
    first_session: str
    is_current: bool = True
    chapters: list[ChapterEntry]
    skills: list[SkillEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistent(self) -> "EditionEntry":
        numbers = [c.number for c in self.chapters]
        if len(numbers) != len(set(numbers)):
            raise ValueError(f"{self.id}: duplicate chapter numbers")
        for skill in self.skills:
            missing = [n for n in skill.chapters if n not in numbers]
            if missing:
                raise ValueError(f"{self.id}/{skill.id}: unknown chapters {missing}")
            if not skill.id.startswith(f"c{self.ncert_class:02d}."):
                raise ValueError(f"{self.id}/{skill.id}: skill id must be grade-scoped")
        return self

    def chapter_id(self, number: int) -> str:
        return f"{self.id}.ch{number:02d}"
