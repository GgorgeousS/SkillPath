from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class Content(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=150)


class SkillContent(Content):
    code: str = Field(pattern=r"^[a-z][a-z0-9-]{0,49}$")
    description: str = Field(min_length=1, max_length=2000)
    section: Literal["Основы", "Языки и технологии", "Инструменты", "Практики"]
    weight: float = Field(gt=0, le=999, allow_inf_nan=False)
    hours_per_level: int = Field(gt=0, le=10000)
    prerequisites: List[int] = Field(default_factory=list, max_length=500)
    materials: List[int] = Field(default_factory=list, max_length=500)

    @field_validator("prerequisites", "materials")
    @classmethod
    def unique_ids(cls, values):
        if any(value <= 0 for value in values) or len(values) != len(set(values)):
            raise ValueError("Выберите разные записи справочника")
        return values


class RequirementContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill_id: int = Field(gt=0)
    required_level: int = Field(ge=0, le=3)
    mandatory: bool

    @model_validator(mode="after")
    def mandatory_level(self):
        if self.mandatory and not self.required_level:
            raise ValueError("Обязательному навыку нужен уровень выше 0")
        return self


# Название можно менять для отображения. Код связывает позицию с требованиями внутри направления.
class PositionContent(Content):
    code: str = Field(pattern=r"^[a-z][a-z0-9-]{0,49}$")
    requirements: List[RequirementContent] = Field(min_length=1, max_length=500)


class DirectionContent(Content):
    code: str = Field(pattern=r"^[a-z][a-z0-9-]{0,49}$")
    description: str = Field(min_length=1, max_length=4000)
    typical_tasks: str = Field(min_length=1, max_length=4000)
    entry_threshold: int = Field(ge=1, le=3)
    demand: int = Field(ge=1, le=3)
    status: Literal["published", "archived"] = "published"
    skills: List[int] = Field(min_length=1, max_length=500)
    areas: List[int] = Field(min_length=1, max_length=100)
    positions: List[PositionContent] = Field(min_length=3, max_length=20)

    @model_validator(mode="after")
    def complete_requirements(self):
        if len(set(self.skills)) != len(self.skills) or len(set(self.areas)) != len(self.areas):
            raise ValueError("Повторяющиеся навыки или области")
        codes = [position.code for position in self.positions]
        if len(set(codes)) != len(codes) or not {"junior", "middle", "senior"} <= set(codes):
            raise ValueError("У направления должны быть разные позиции, включая Джун, Мидл и Сеньор")
        for position in self.positions:
            ids = [r.skill_id for r in position.requirements]
            if len(set(ids)) != len(ids) or set(ids) != set(self.skills):
                raise ValueError("Требования позиции должны охватывать все навыки направления")
            if not any(r.mandatory for r in position.requirements):
                raise ValueError("У каждой позиции нужен обязательный навык")
        junior = next(p for p in self.positions if p.code == "junior")
        middle = next(p for p in self.positions if p.code == "middle")
        levels = {r.skill_id: r.required_level for r in junior.requirements}
        if any(r.required_level < levels[r.skill_id] for r in middle.requirements):
            raise ValueError("Уровень Мидл должен быть не ниже уровня Джун")
        senior = next(p for p in self.positions if p.code == "senior")
        levels = {r.skill_id: r.required_level for r in middle.requirements}
        if any(r.required_level < levels[r.skill_id] for r in senior.requirements):
            raise ValueError("Уровень Сеньор должен быть не ниже уровня Мидл")
        return self


class AreaContent(Content):
    description: str = Field(min_length=1, max_length=2000)


class MaterialContent(Content):
    type: Literal["article", "course", "video", "documentation"]
    url: HttpUrl
    difficulty: int = Field(ge=1, le=3)
    language: Optional[str] = Field(default=None, min_length=1, max_length=40)
    duration_minutes: Optional[int] = Field(default=None, gt=0, le=2147483647)
    status: Literal["published", "archived"] = "published"
    skills: List[int] = Field(min_length=1, max_length=500)

    @field_validator("skills")
    @classmethod
    def unique_ids(cls, values):
        if any(value <= 0 for value in values) or len(values) != len(set(values)):
            raise ValueError("Выберите разные навыки")
        return values


MODELS = {"direction": DirectionContent, "skill": SkillContent, "area": AreaContent, "material": MaterialContent}


class DraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_type: Literal["direction", "skill", "area", "material"]
    entity_key: str = Field(pattern=r"^(?:[1-9][0-9]*|new:[a-zA-Z0-9-]{1,60})$")
    data: dict
    revision: int = Field(ge=0)
    base_revision: str = Field(min_length=64, max_length=64)


class PublishIn(BaseModel):
    revision: int = Field(gt=0)
    direction_ids: List[int] = Field(max_length=1000)
