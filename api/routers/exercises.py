from django.http import HttpRequest
from ninja import Router
from ninja import Status

from api.auth import django_auth
from api.schemas import ExerciseIn
from api.schemas import ExerciseListOut
from tracker.schemas.exercise_schema import ExerciseSchema
from tracker.service import exercise as exercise_service

router = Router(tags=["exercises"], auth=django_auth)


@router.get("", response=ExerciseListOut)
def list_exercises(request: HttpRequest, search: str = "", type: str = "") -> dict:
    return {"results": exercise_service.list_exercises(request.user, search, type)}


@router.post("", response={201: ExerciseSchema})
def create_exercise(request: HttpRequest, payload: ExerciseIn) -> Status:
    return Status(201, exercise_service.create_exercise(payload.model_dump(exclude_none=True), request.user))


@router.get("/{exercise_id}", response=ExerciseSchema)
def get_exercise(request: HttpRequest, exercise_id: int) -> ExerciseSchema:
    return exercise_service.get_exercise_by_id(exercise_id, request.user)


@router.put("/{exercise_id}", response=ExerciseSchema)
def replace_exercise(request: HttpRequest, exercise_id: int, payload: ExerciseIn) -> ExerciseSchema:
    return exercise_service.update_exercise(exercise_id, payload.model_dump(exclude_none=True), request.user, full=True)


@router.patch("/{exercise_id}", response=ExerciseSchema)
def update_exercise(request: HttpRequest, exercise_id: int, payload: ExerciseIn) -> ExerciseSchema:
    return exercise_service.update_exercise(exercise_id, payload.model_dump(exclude_none=True), request.user)


@router.delete("/{exercise_id}", response={204: None})
def delete_exercise(request: HttpRequest, exercise_id: int) -> Status:
    exercise_service.delete_exercise(exercise_id, request.user)
    return Status(204, None)


@router.post("/{exercise_id}/archive", response=ExerciseSchema)
def archive_exercise(request: HttpRequest, exercise_id: int) -> ExerciseSchema:
    return exercise_service.archive_exercise(exercise_id, request.user)


@router.post("/{exercise_id}/unarchive", response=ExerciseSchema)
def unarchive_exercise(request: HttpRequest, exercise_id: int) -> ExerciseSchema:
    return exercise_service.unarchive_exercise(exercise_id, request.user)
