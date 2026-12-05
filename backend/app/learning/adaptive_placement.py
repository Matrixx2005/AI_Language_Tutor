"""Tuần 13 – Lượt 2 (D1 — sau đăng ký, chỉ mô phỏng nghiên cứu, KHÔNG thuộc thí nghiệm đóng băng):
Module thuần Placement thích ứng theo thang năng lực Rasch 1 tham số (1PL).

- Độ khó câu hỏi lấy cố định theo mức của câu (mặc định A1: -1.0, A2: 0.0, B1: +1.0), KHÔNG học từ dữ liệu.
- Khởi đầu ở mức giữa A2 (theta = 0.0).
- Sau mỗi câu cập nhật năng lực ước lượng (EAP trên lưới tất định) và sai số chuẩn (SE).
- Chọn câu kế tiếp chưa dùng có độ khó gần năng lực nhất, cân bằng giữa ngữ pháp (grammar) và từ vựng (vocabulary).
- Dừng khi SE < ngưỡng HOẶC đạt tối đa 12 câu.
- Ánh xạ năng lực -> A1 / A2 / B1 bằng ngưỡng cấu hình; báo độ chắc (cao / vừa / thấp) và nhãn giáp ranh ("giáp ranh A1/A2", "giáp ranh A2/B1").
- KHÔNG tạo endpoint hay giao diện trong lượt này.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT

PLACEMENT_V1_PATH = PROJECT_ROOT / "data" / "evaluation" / "placement_v1.json"

_GRID_MIN = -3.5
_GRID_MAX = 3.5
_GRID_STEPS = 701
_THETA_GRID: tuple[float, ...] = tuple(
    round(_GRID_MIN + i * (_GRID_MAX - _GRID_MIN) / (_GRID_STEPS - 1), 4)
    for i in range(_GRID_STEPS)
)


@dataclass(frozen=True)
class AdaptiveQuestion:
    question_id: str
    level_code: str
    category: str
    topic: str
    options: tuple[str, ...]
    correct_answer: str


@dataclass(frozen=True)
class AdaptivePlacementConfig:
    level_difficulties: dict[str, float] = None  # type: ignore[assignment]
    initial_theta: float = 0.0  # mức giữa A2
    discrimination: float = 1.7
    prior_sd: float = 1.35
    min_questions: int = 6
    max_questions: int = 12
    se_threshold: float = 0.46
    cut_a1_a2: float = -0.35
    cut_a2_b1: float = 0.55
    borderline_margin: float = 0.20

    def __post_init__(self) -> None:
        if self.level_difficulties is None:
            object.__setattr__(self, "level_difficulties", {"A1": -1.0, "A2": 0.0, "B1": 1.0})

    def difficulty_of(self, level_code: str) -> float:
        return float(self.level_difficulties.get(level_code, 0.0))


@dataclass(frozen=True)
class AdaptiveStepRecord:
    step: int
    question_id: str
    level_code: str
    category: str
    difficulty: float
    selected: str | None
    is_correct: bool
    theta_after: float
    se_after: float


@dataclass(frozen=True)
class AdaptiveState:
    seed: int
    theta: float
    se: float
    history: tuple[AdaptiveStepRecord, ...]

    @property
    def used_ids(self) -> frozenset[str]:
        return frozenset(r.question_id for r in self.history)

    @property
    def category_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {"grammar": 0, "vocabulary": 0}
        for r in self.history:
            counts[r.category] = counts.get(r.category, 0) + 1
        return counts


@dataclass(frozen=True)
class AdaptiveOutcome:
    level_code: str
    theta: float
    se: float
    questions_asked: int
    correct_count: int
    stop_reason: str  # "se_below_threshold" | "max_questions" | "pool_exhausted"
    confidence_vi: str  # "cao" | "vừa" | "thấp"
    borderline_note: str | None  # ví dụ "giáp ranh A2/B1" hoặc "giáp ranh A1/A2"
    category_counts: dict[str, int]
    history: tuple[AdaptiveStepRecord, ...]

    def to_dict(self) -> dict:
        return {
            "level_code": self.level_code,
            "theta": round(self.theta, 4),
            "se": round(self.se, 4),
            "questions_asked": self.questions_asked,
            "correct_count": self.correct_count,
            "stop_reason": self.stop_reason,
            "confidence_vi": self.confidence_vi,
            "borderline_note": self.borderline_note,
            "category_counts": dict(self.category_counts),
        }


@lru_cache(maxsize=2)
def load_placement_questions(path: Path = PLACEMENT_V1_PATH) -> tuple[AdaptiveQuestion, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = [
        AdaptiveQuestion(
            question_id=str(q["question_id"]),
            level_code=str(q["level_code"]),
            category=str(q["category"]),
            topic=str(q["topic"]),
            options=tuple(str(o) for o in q["options"]),
            correct_answer=str(q["correct_answer"]),
        )
        for q in raw
    ]
    return tuple(items)


def rasch_prob(theta: float, difficulty: float, discrimination: float = 1.7) -> float:
    """Xác suất làm đúng theo mô hình Rasch 1PL: sigma(a * (theta - b))."""
    z = max(-30.0, min(30.0, discrimination * (theta - difficulty)))
    return 1.0 / (1.0 + math.exp(-z))


@lru_cache(maxsize=64)
def _item_log_vec(difficulty: float, discrimination: float, is_correct: bool) -> tuple[float, ...]:
    out: list[float] = []
    for th in _THETA_GRID:
        p = min(1.0 - 1e-12, max(1e-12, rasch_prob(th, difficulty, discrimination)))
        out.append(math.log(p) if is_correct else math.log(1.0 - p))
    return tuple(out)


@lru_cache(maxsize=8)
def _prior_log_vec(initial_theta: float, prior_sd: float) -> tuple[float, ...]:
    inv_two_var = 0.5 / (prior_sd * prior_sd)
    return tuple(-((th - initial_theta) ** 2) * inv_two_var for th in _THETA_GRID)


def _estimate_theta_se(
    responses: Sequence[tuple[float, bool]],
    cfg: AdaptivePlacementConfig,
) -> tuple[float, float]:
    """Ước lượng hậu nghiệm EAP và sai số chuẩn hậu nghiệm (PSD/SE) trên lưới tất định."""
    if not responses:
        return cfg.initial_theta, cfg.prior_sd

    log_weights = list(_prior_log_vec(cfg.initial_theta, cfg.prior_sd))
    for b, ok in responses:
        vec = _item_log_vec(b, cfg.discrimination, ok)
        for i in range(_GRID_STEPS):
            log_weights[i] += vec[i]

    max_lp = max(log_weights)
    weights = [math.exp(lp - max_lp) for lp in log_weights]
    total_w = sum(weights)
    mean_theta = sum(th * w for th, w in zip(_THETA_GRID, weights)) / total_w
    variance = sum(((th - mean_theta) ** 2) * w for th, w in zip(_THETA_GRID, weights)) / total_w
    return round(mean_theta, 6), round(math.sqrt(max(1e-9, variance)), 6)


def _tie_key(seed: int, question_id: str) -> str:
    return hashlib.sha256(f"{seed}:{question_id}".encode("utf-8")).hexdigest()


def start_adaptive_session(*, seed: int = 0, cfg: AdaptivePlacementConfig | None = None) -> AdaptiveState:
    c = cfg or AdaptivePlacementConfig()
    return AdaptiveState(seed=int(seed), theta=c.initial_theta, se=c.prior_sd, history=())


def should_stop(
    state: AdaptiveState,
    pool_size: int,
    *,
    cfg: AdaptivePlacementConfig | None = None,
) -> tuple[bool, str]:
    c = cfg or AdaptivePlacementConfig()
    n = len(state.history)
    if n >= c.max_questions:
        return True, "max_questions"
    if n >= c.min_questions and state.se < c.se_threshold:
        return True, "se_below_threshold"
    if n >= pool_size:
        return True, "pool_exhausted"
    return False, ""


def select_next_question(
    state: AdaptiveState,
    questions: Sequence[AdaptiveQuestion],
    *,
    cfg: AdaptivePlacementConfig | None = None,
) -> AdaptiveQuestion | None:
    """Chọn câu chưa dùng có độ khó gần năng lực hiện tại nhất, cân bằng ngữ pháp / từ vựng."""
    c = cfg or AdaptivePlacementConfig()
    stop, _ = should_stop(state, len(questions), cfg=c)
    if stop:
        return None

    used = state.used_ids
    unused = [q for q in questions if q.question_id not in used]
    if not unused:
        return None

    cat_counts = state.category_counts
    unused.sort(
        key=lambda q: (
            round(abs(c.difficulty_of(q.level_code) - state.theta), 6),
            cat_counts.get(q.category, 0),
            _tie_key(state.seed, q.question_id),
        )
    )
    return unused[0]


def answer_question(
    state: AdaptiveState,
    question: AdaptiveQuestion,
    selected: str | None,
    *,
    cfg: AdaptivePlacementConfig | None = None,
) -> AdaptiveState:
    c = cfg or AdaptivePlacementConfig()
    if question.question_id in state.used_ids:
        raise ValueError(f"Câu hỏi đã được sử dụng trong phiên này: {question.question_id}")

    is_correct = bool(selected is not None and selected == question.correct_answer)
    b = c.difficulty_of(question.level_code)
    prior_responses = [(r.difficulty, r.is_correct) for r in state.history]
    prior_responses.append((b, is_correct))
    new_theta, new_se = _estimate_theta_se(prior_responses, c)

    rec = AdaptiveStepRecord(
        step=len(state.history) + 1,
        question_id=question.question_id,
        level_code=question.level_code,
        category=question.category,
        difficulty=b,
        selected=selected,
        is_correct=is_correct,
        theta_after=new_theta,
        se_after=new_se,
    )
    return AdaptiveState(
        seed=state.seed,
        theta=new_theta,
        se=new_se,
        history=(*state.history, rec),
    )


def map_theta_to_level(
    theta: float,
    se: float,
    *,
    cfg: AdaptivePlacementConfig | None = None,
) -> tuple[str, str, str | None]:
    """Ánh xạ năng lực -> (level_code, độ chắc, ghi chú giáp ranh)."""
    c = cfg or AdaptivePlacementConfig()
    if theta >= c.cut_a2_b1:
        level = "B1"
    elif theta >= c.cut_a1_a2:
        level = "A2"
    else:
        level = "A1"

    dist_a1_a2 = abs(theta - c.cut_a1_a2)
    dist_a2_b1 = abs(theta - c.cut_a2_b1)
    borderline: str | None = None
    if dist_a2_b1 <= c.borderline_margin and dist_a2_b1 <= dist_a1_a2:
        borderline = "giáp ranh A2/B1"
    elif dist_a1_a2 <= c.borderline_margin:
        borderline = "giáp ranh A1/A2"

    min_dist = min(dist_a1_a2, dist_a2_b1)
    if borderline is not None or se > 0.58:
        confidence = "thấp"
    elif se <= c.se_threshold and min_dist >= c.borderline_margin * 1.5:
        confidence = "cao"
    else:
        confidence = "vừa"

    return level, confidence, borderline


def finalize_adaptive_session(
    state: AdaptiveState,
    pool_size: int = 30,
    *,
    cfg: AdaptivePlacementConfig | None = None,
) -> AdaptiveOutcome:
    c = cfg or AdaptivePlacementConfig()
    stopped, reason = should_stop(state, pool_size, cfg=c)
    if not stopped:
        reason = "stopped_early"
    level, confidence, borderline = map_theta_to_level(state.theta, state.se, cfg=c)
    return AdaptiveOutcome(
        level_code=level,
        theta=state.theta,
        se=state.se,
        questions_asked=len(state.history),
        correct_count=sum(1 for r in state.history if r.is_correct),
        stop_reason=reason,
        confidence_vi=confidence,
        borderline_note=borderline,
        category_counts=state.category_counts,
        history=state.history,
    )


def run_adaptive_placement(
    questions: Sequence[AdaptiveQuestion],
    responder: Callable[[AdaptiveQuestion], str | None],
    *,
    seed: int = 0,
    cfg: AdaptivePlacementConfig | None = None,
) -> AdaptiveOutcome:
    """Chạy trọn 1 phiên placement thích ứng thuần với hàm trả lời `responder`."""
    c = cfg or AdaptivePlacementConfig()
    state = start_adaptive_session(seed=seed, cfg=c)
    while True:
        nxt = select_next_question(state, questions, cfg=c)
        if nxt is None:
            break
        choice = responder(nxt)
        state = answer_question(state, nxt, choice, cfg=c)
    return finalize_adaptive_session(state, len(questions), cfg=c)
