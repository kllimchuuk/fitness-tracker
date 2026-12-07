from abc import ABC
from abc import abstractmethod
from typing import Sequence

from authentication.models import User
from tracker.models import Exercise


class ExerciseRepository(ABC):
    @abstractmethod
    def get_visible(self, user: User) -> Sequence[Exercise]:
        raise NotImplementedError()

    @abstractmethod
    def get_visible_by_name(self, user: User, name: str) -> Sequence[Exercise]:
        raise NotImplementedError()

    @abstractmethod
    def get_visible_by_type(self, user: User, exercise_type: str) -> Sequence[Exercise]:
        raise NotImplementedError()

    @abstractmethod
    def get_visible_by_name_and_type(self, user: User, name: str, exercise_type: str) -> Sequence[Exercise]:
        raise NotImplementedError()


class ExerciseRepositoryImpl(ExerciseRepository):
    def get_visible(self, user: User) -> Sequence[Exercise]:
        return Exercise.objects.visible_to(user)

    def get_visible_by_name(self, user: User, name: str) -> Sequence[Exercise]:
        return Exercise.objects.visible_to(user).filter(name__icontains=name)

    def get_visible_by_type(self, user: User, exercise_type: str) -> Sequence[Exercise]:
        return Exercise.objects.visible_to(user).filter(type=exercise_type)

    def get_visible_by_name_and_type(self, user: User, name: str, exercise_type: str) -> Sequence[Exercise]:
        return Exercise.objects.visible_to(user).filter(name__icontains=name, type=exercise_type)


def get_exercise_repository() -> ExerciseRepository:
    return ExerciseRepositoryImpl()
