"""Ghi và duyệt nhãn AI (bảng ai_labels) — sau đăng ký, docs/JEV_BUOC_7_KE_HOACH.md.

- record(): LUÔN tạo `unreviewed`, không nhận tham số trạng thái. Chạy lại script không nhân đôi nhãn; nhãn đã có người
  duyệt thì không bị ghi đè.
- review(): bắt buộc tên người duyệt.
Không commit: người gọi commit. Không module nào phục vụ người học được import file này (test chốt chặn).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_labels import LABEL_KINDS, TARGET_KINDS, AiLabel

DECISIONS = {"approve": "approved", "reject": "rejected_by_human"}


def _uuid(value) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def record(db: Session, *, target_kind: str, target_id, kind: str, value: str, probability: float, model: str) -> AiLabel:
    if target_kind not in TARGET_KINDS or kind not in LABEL_KINDS:
        raise ValueError("invalid target_kind/kind")
    if not value or not model or not 0.0 <= float(probability) <= 1.0:
        raise ValueError("missing value/model or probability outside [0, 1]")
    tid = _uuid(target_id)
    row = db.scalar(select(AiLabel).where(AiLabel.target_kind == target_kind, AiLabel.target_id == tid,
                                          AiLabel.kind == kind, AiLabel.model == model))
    if row is None:
        row = AiLabel(target_kind=target_kind, target_id=tid, kind=kind, value=value[:80], probability=float(probability),
                      model=model, status="unreviewed")
        db.add(row)
    elif row.status == "unreviewed":  # chạy lại: cập nhật gợi ý chưa duyệt; nhãn đã duyệt giữ nguyên
        row.value, row.probability = value[:80], float(probability)
    db.flush()
    return row


def review(db: Session, label_id, *, decision: str, reviewer: str) -> AiLabel:
    if not (reviewer or "").strip():
        raise ValueError("reviewer name is required")
    if decision not in DECISIONS:
        raise ValueError("decision must be approve or reject")
    row = db.get(AiLabel, _uuid(label_id))
    if row is None:
        raise LookupError("no such label")
    row.status, row.reviewer, row.reviewed_at = DECISIONS[decision], reviewer.strip()[:120], datetime.now(timezone.utc)
    db.flush()
    return row


def labels_for(db: Session, target_kind: str, target_ids) -> dict[uuid.UUID, list[AiLabel]]:
    """Nhãn theo đối tượng — CHỈ cho trang duyệt/script, không cho API người học."""
    ids = [_uuid(t) for t in target_ids]
    out: dict[uuid.UUID, list[AiLabel]] = {i: [] for i in ids}
    if ids:
        for row in db.scalars(select(AiLabel).where(AiLabel.target_kind == target_kind, AiLabel.target_id.in_(ids))
                              .order_by(AiLabel.kind, AiLabel.created_at)):
            out[row.target_id].append(row)
    return out


def disagrees(exercise, rows: list[AiLabel]) -> bool | None:
    """Jev có gợi ý BÀI HỌC khác với bài tập đang ghi không. None = chưa có nhãn lesson nào để so.
    Chỉ xét bài học: đo thật 2026-12-20 trên 83 bài approved, Jev khớp bài học 88% nhưng cấp độ chỉ 53% (hay hạ B1 → A2),
    tính cả cấp độ thì cờ bật ở 49% bài đã duyệt đúng — quá nhiễu. Nhãn level vẫn được lưu và hiện để tham khảo.
    Nhãn người duyệt đã bác (rejected_by_human) không tính."""
    current = {"lesson": exercise.document_id}
    checked = [r for r in rows if r.kind in current and r.status != "rejected_by_human"]
    if not checked:
        return None
    return any(r.value != current[r.kind] for r in checked)


def exercise_review_info(db: Session, exercises) -> dict[uuid.UUID, dict]:
    """Nhãn Jev + cờ "Jev không đồng ý" cho trang duyệt (chỉ gọi sau require_admin). Bảng chưa migrate → {}."""
    from app.services.week10 import _table_ready

    exercises = list(exercises)
    if not exercises or not _table_ready(db, "ai_labels"):
        return {}
    labels = labels_for(db, "exercise", [e.exercise_id for e in exercises])
    return {
        e.exercise_id: {
            "jev_labels": [{"kind": r.kind, "value": r.value, "probability": r.probability, "model": r.model, "status": r.status}
                           for r in labels[e.exercise_id]],
            "jev_disagrees": disagrees(e, labels[e.exercise_id]),
        }
        for e in exercises
    }
