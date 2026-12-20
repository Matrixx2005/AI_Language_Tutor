"""Import mọi model ở đây để Base.metadata đầy đủ (Alembic autogenerate dùng file này)."""
from app.models.ai_labels import AiLabel
from app.models.chat import ChatMessageRow, ChatSession
from app.models.exam import ExamAttempt, ExamPaper, ExamQuestion
from app.models.exercise import ErrorEvent, Exercise, ExerciseAttempt
from app.models.feedback import Feedback
from app.models.invite import InviteCodeUsage
from app.models.learning import LlmUsage, ReviewItem, TopicMastery
from app.models.learner_profile import LearnerProfile
from app.models.placement import PlacementResult, Question
from app.models.selection_event import SelectionEvent
from app.models.teacher import TeacherSession, TeacherTurn
from app.models.user import User
from app.models.week10 import (
    DailyPlanCompletion,
    DailyPlanSnapshot,
    DictationAttempt,
    DictationFlag,
    StoryPackAttempt,
    VocabProgress,
    VocabQuiz,
    VocabUserWord,
)

__all__ = [
    "AiLabel", "ChatMessageRow", "ChatSession", "DailyPlanCompletion", "DailyPlanSnapshot", "DictationAttempt", "DictationFlag",
    "ErrorEvent", "ExamAttempt", "ExamPaper", "ExamQuestion", "Exercise", "ExerciseAttempt", "Feedback", "InviteCodeUsage", "LlmUsage",
    "ReviewItem", "SelectionEvent", "StoryPackAttempt", "TopicMastery", "LearnerProfile", "PlacementResult",
    "Question", "TeacherSession", "TeacherTurn", "User", "VocabProgress", "VocabQuiz", "VocabUserWord",
]
