"""Mô hình thành thạo theo chủ đề (Tuần 6A, C1) — hàm thuần, tham số trong languages/<code>.yaml → learning.

Công thức (docs/PERSONALIZATION.md có ví dụ tính tay):
  khởi tạo   m0 = prior (0,3) — hoặc prior_missed (0,2) nếu chủ đề bị làm sai trong placement
  cập nhật   m' = m + w·(s − m)     s = điểm lần làm ĐẦU (đúng 1, sai 0, LLM chấm: 0..1), w = trọng số dạng bài
             → s ≥ m thì không giảm, s ≤ m thì không tăng; luôn trong [0, 1] vì là trung bình có trọng số của m và s.
  quên       m(t) = sàn + (m − sàn)·2^(−Δngày / chu_kỳ_bán_rã)  nếu m > sàn; m ≤ sàn thì giữ nguyên (quên không làm TĂNG).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

from app.core.languages import LearningConfig


def clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def initial_mastery(document_id: str, missed_in_placement: set[str], cfg: LearningConfig) -> float:
    return cfg.prior_missed if document_id in missed_in_placement else cfg.prior


def decayed(mastery: float, last_attempt_at: datetime | None, now: datetime, cfg: LearningConfig) -> float:
    if last_attempt_at is None or mastery <= cfg.decay_floor:
        return clamp(mastery)
    days = max(0.0, (now - last_attempt_at).total_seconds() / 86400)
    return clamp(cfg.decay_floor + (mastery - cfg.decay_floor) * 2 ** (-days / cfg.half_life_days))


def update(mastery: float, score: float, exercise_type: str, cfg: LearningConfig) -> float:
    w = cfg.weights.get(exercise_type, min(cfg.weights.values()))
    s = clamp(score)
    return round(clamp(mastery + w * (s - mastery)), 6)


def update_from_chat_analysis(mastery: float, chat_error_weight: float, cfg: LearningConfig) -> float:
    """Tuần 9 (A5): cập nhật nhẹ thành thạo khi người học CHỦ ĐỘNG lưu lỗi từ phân tích chat.

    Trọng số luôn nhỏ hơn trọng số bài tập chấm tự động (bảo đảm bởi min với nửa trọng số nhỏ nhất).
    """
    max_allowed = min(cfg.weights.values()) * 0.5
    w = min(max(0.0, chat_error_weight), max_allowed)
    return round(clamp(mastery + w * (0.0 - mastery)), 6)


def confidence(attempts: int, k: float) -> float:
    """Tuần 15 (C1 — sau đăng ký): độ chắc chắn của con số mastery = attempts / (attempts + k), trong [0, 1).

    Chỉ nói "đã có bao nhiêu bằng chứng", KHÔNG đổi mastery. k đặt tay (languages/<code>_personalization.yaml), chưa hiệu chỉnh."""
    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 0:
        raise ValueError("attempts phải là số nguyên ≥ 0")
    if not isinstance(k, (int, float)) or isinstance(k, bool) or not math.isfinite(k) or k <= 0:
        raise ValueError("k phải là số dương hữu hạn")
    return attempts / (attempts + k)


@dataclass(frozen=True)
class TopicState:
    document_id: str
    level_code: str
    mastery: float  # đã áp dụng quên
    attempts: int


def level_up_suggestion(topics: list[TopicState], current_level: str, level_order: tuple[str, ...], cfg: LearningConfig) -> dict | None:
    """Đề xuất lên cấp kế tiếp khi ≥ min_topics chủ đề của cấp hiện tại có mastery ≥ ngưỡng VÀ mỗi chủ đề đó đã làm
    ≥ min_topic_attempts lần (Tuần 15), và tổng số bài (lần đầu) ở cấp hiện tại ≥ min_attempts.
    CHỈ đề xuất — người học tự xác nhận. Ngưỡng tạm thời, chưa hiệu chỉnh."""
    if current_level not in level_order or current_level == level_order[-1]:
        return None
    at_level = [t for t in topics if t.level_code == current_level]
    # Tuần 15 (C2 — thay đổi hành vi DUY NHẤT của tuần): chủ đề "vững" còn phải có đủ số lần làm, tránh 1-2 bài đúng may mắn.
    strong = [t for t in at_level if t.mastery >= cfg.level_up_threshold and t.attempts >= cfg.level_up_min_topic_attempts]
    attempts = sum(t.attempts for t in at_level)
    if len(strong) >= cfg.level_up_min_topics and attempts >= cfg.level_up_min_attempts:
        return {"from_level": current_level, "to_level": level_order[level_order.index(current_level) + 1],
                "strong_topics": len(strong), "attempts": attempts, "status": "tạm thời, chưa hiệu chỉnh"}
    return None
