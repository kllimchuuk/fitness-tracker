from abc import ABC
from abc import abstractmethod

from django.utils import timezone

from tracker.models import WorkoutPlan
from tracker.models import WorkoutSession
from tracker.repository.session import WorkoutSessionRepository
from tracker.repository.session import get_session_repository
from tracker.service.exceptions import ServiceError


class WorkoutSessionService(ABC):
    @abstractmethod
    def start_session(self, user_id: int, plan_id: int) -> WorkoutSession:
        raise NotImplementedError()

    @abstractmethod
    def finish_session(self, session_id: int, user_id: int) -> WorkoutSession:
        raise NotImplementedError()

    @abstractmethod
    def change_status(self, session_id: int, user_id: int, status: str | None) -> WorkoutSession:
        raise NotImplementedError()

    @abstractmethod
    def delete_session(self, session_id: int, user_id: int) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, session_id: int, user_id: int) -> WorkoutSession:
        raise NotImplementedError()

    @abstractmethod
    def get_all_by_user(self, user_id: int) -> list[WorkoutSession]:
        raise NotImplementedError()


class WorkoutSessionServiceImpl(WorkoutSessionService):
    def __init__(self, repo: WorkoutSessionRepository):
        self.repo = repo

    def start_session(self, user_id: int, plan_id: int) -> WorkoutSession:
        active_session = self.repo.get_active_by_user(user_id)
        if active_session:
            raise ServiceError("You already have an active session.", code=400)

        try:
            plan = WorkoutPlan.objects.get(id=plan_id, creator_id=user_id)
        except WorkoutPlan.DoesNotExist:
            raise ServiceError(f"Workout plan {plan_id} not found.", code=404)

        return self.repo.create(
            user_id=user_id,
            plan=plan,
            start_time=timezone.now(),
            status=WorkoutSession.Status.ACTIVE,
            duration_minutes=0,
        )

    def finish_session(self, session_id: int, user_id: int) -> WorkoutSession:
        session = self.repo.get_by_id_and_user(session_id, user_id)
        if not session:
            raise ServiceError("Session not found.", code=404)

        if session.status != WorkoutSession.Status.ACTIVE:
            raise ServiceError("Only active sessions can be completed.", code=400)

        end_time = timezone.now()
        duration = int((end_time - session.start_time).total_seconds() // 60)

        return self.repo.update(
            session,
            status=WorkoutSession.Status.COMPLETED,
            duration_minutes=duration,
        )

    def change_status(self, session_id: int, user_id: int, status: str | None) -> WorkoutSession:
        if not status:
            raise ServiceError("Missing 'status' field", code=400)
        if status != WorkoutSession.Status.COMPLETED:
            raise ServiceError("Only 'completed' status is supported.", code=400)
        return self.finish_session(session_id, user_id)

    def delete_session(self, session_id: int, user_id: int) -> None:
        session = self.repo.get_by_id_and_user(session_id, user_id)
        if not session:
            raise ServiceError("Session not found.", code=404)

        return self.repo.delete(session)

    def get_by_id(self, session_id: int, user_id: int) -> WorkoutSession:
        session = self.repo.get_by_id_and_user(session_id, user_id)
        if not session:
            raise ServiceError("Session not found.", code=404)
        return session

    def get_all_by_user(self, user_id: int) -> list[WorkoutSession]:
        return self.repo.get_all_by_user(user_id)


def get_session_service() -> WorkoutSessionService:
    repo = get_session_repository()
    return WorkoutSessionServiceImpl(repo)
