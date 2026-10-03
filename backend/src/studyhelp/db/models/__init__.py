"""Import every model so `Base.metadata` is fully populated for Alembic."""

from studyhelp.db.models.buggy_rule import BuggyRuleEntry
from studyhelp.db.models.curriculum import (
    Chapter,
    ChapterTreatment,
    CurriculumEdition,
    Skill,
    SkillChapter,
    SkillPrerequisite,
    StudentSkillMastery,
)
from studyhelp.db.models.event import Event
from studyhelp.db.models.misconception import MisconceptionBankEntry, ReviewStatus
from studyhelp.db.models.novel_error import NovelError
from studyhelp.db.models.problem import ProblemModel
from studyhelp.db.models.session import ExperimentCondition, SessionModel
from studyhelp.db.models.step_type import StepType
from studyhelp.db.models.user import User, UserRole

__all__ = [
    "BuggyRuleEntry",
    "Chapter",
    "ChapterTreatment",
    "CurriculumEdition",
    "Skill",
    "SkillChapter",
    "SkillPrerequisite",
    "StudentSkillMastery",
    "Event",
    "ExperimentCondition",
    "MisconceptionBankEntry",
    "NovelError",
    "ProblemModel",
    "ReviewStatus",
    "SessionModel",
    "StepType",
    "User",
    "UserRole",
]
