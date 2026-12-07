from pydantic import BaseModel
from pydantic import ConfigDict

from tracker.schemas.exercise_schema import ExerciseSchema
from tracker.schemas.set_log_schema import SetLogSchema


class ExerciseListOut(BaseModel):
    results: list[ExerciseSchema]


class SetLogListOut(BaseModel):
    results: list[SetLogSchema]


class ExerciseIn(BaseModel):
    name: str | None = None
    type: str | None = None
    description: str | None = None
    primary_muscle: str | None = None
    equipment: str | None = None


class SessionStatusIn(BaseModel):
    status: str | None = None


class SetLogIn(BaseModel):
    model_config = ConfigDict(strict=True)

    exercise_id: int | None = None
    reps: int | None = None
    weight_kg: float | None = None
    rpe: float | None = None
