"""Tuần 9 (Phần A — A1–A6): unit test thuần (không cần DB/Docker) cho Gia sư phân tích sâu."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.core.languages import get_language_config
from app.learning.mastery import update as mastery_update
from app.learning.mastery import update_from_chat_analysis
from app.llm.fake import FakeLLM, Reply
from app.llm.safety import SAFE_REFUSAL_VI, filter_output, redact_pii_checked
from app.llm.service import LLMService
from app.llm.tutor_v2 import (
    ANALYZE_MAX_CHARS,
    ANALYZE_MAX_SENTENCES,
    detect_tutor_mode,
    parse_and_validate_analysis,
    render_analysis_plain_text,
    split_sentences_for_analysis,
)
from app.models.exercise import ErrorEvent
from app.retrieval.extended import format_vocab_data_block, lookup_vocab_support
from app.schemas.chat import ChatMessageCreate
from app.services import chat as chat_service


def _valid_analysis_json(*, is_correct: bool = False, error_type: str = "article", citations: list[int] | None = None) -> str:
    payload = {
        "sentences": [
            {
                "sentence": "She is teacher." if not is_correct else "She is a teacher.",
                "is_correct": is_correct,
                "errors": []
                if is_correct
                else [
                    {
                        "wrong_span": "teacher",
                        "error_type": error_type,
                        "correction": "a teacher",
                        "explanation_vi": "Cần mạo từ a trước danh từ đếm được số ít.",
                    }
                ],
                "corrected_sentence": None if is_correct else "She is a teacher.",
                "note_vi": "Câu này đúng." if is_correct else "Thiếu mạo từ.",
            }
        ],
        "strengths_vi": ["Cấu trúc chủ ngữ + động từ to be rất rõ ràng!"],
        "cefr_estimate": {
            "level": "A1",
            "confidence": "medium",
            "disclaimer_vi": "Đây chỉ là ước lượng tham khảo từ đoạn ngắn.",
        },
        "related_lesson_citations": citations if citations is not None else [1],
        "self_check_question": "Hãy thử viết câu tương tự với từ 'doctor' nhé?",
    }
    return json.dumps(payload, ensure_ascii=False)


# ---------- A1: tutor_mode schema & rule detector ----------

def test_chat_message_create_supports_tutor_mode_and_forbids_extra():
    m = ChatMessageCreate(content="She is teacher.", tutor_mode="analyze_text", rag_mode="dense")
    assert m.tutor_mode == "analyze_text"
    assert m.rag_mode == "dense"

    with pytest.raises(ValidationError):
        ChatMessageCreate(content="Hi", tutor_mode="invalid_mode")

    with pytest.raises(ValidationError):
        ChatMessageCreate(content="Hi", unknown_field="x")


def test_detect_tutor_mode_is_deterministic_without_llm():
    assert detect_tutor_mode("Hãy sửa câu này giúp mình: He go to school.") == "analyze_text"
    assert detect_tutor_mode("make và do khác nhau thế nào?") == "compare"
    assert detect_tutor_mode("Từ encourage nghĩa là gì?") == "vocab"
    assert detect_tutor_mode("Kiểm tra bản dịch sang tiếng Anh giúp mình") == "check_translation"
    assert detect_tutor_mode("Vì sao mình sai?", has_attempt=True) == "explain_attempt"
    assert detect_tutor_mode("Khi nào dùng thì hiện tại đơn?") == "explain"


def test_resolve_tutor_mode_respects_feature_flag_for_frozen_eval():
    assert chat_service.resolve_tutor_mode("analyze_text", "Hi", has_attempt=False, tutor_v2_enabled=False) == "explain"
    assert chat_service.resolve_tutor_mode(None, "Hi", has_attempt=False, tutor_v2_enabled=True) == "explain"
    assert chat_service.resolve_tutor_mode(None, "Hi", has_attempt=True, tutor_v2_enabled=True) == "explain_attempt"


# ---------- A2: analyze_text validation, taxonomy enforcement, correct-sentence rule ----------

def test_analyze_text_parse_valid_and_plain_text_no_markdown():
    valid_ids = set(get_language_config("en").error_type_ids)
    parsed, dropped = parse_and_validate_analysis(_valid_analysis_json(), valid_error_types=valid_ids, max_citation=2)
    assert parsed is not None
    assert dropped == []
    assert parsed.related_lesson_citations == [1]
    rendered = render_analysis_plain_text(parsed, level_code="A1")
    assert "*" not in rendered and "#" not in rendered and "`" not in rendered
    assert "Điểm tốt:" in rendered and "Ước lượng trình độ (CEFR):" in rendered


def test_analyze_text_drops_unknown_error_type_not_in_taxonomy():
    valid_ids = set(get_language_config("en").error_type_ids)
    raw = _valid_analysis_json(is_correct=False, error_type="invented_fake_code")
    parsed, dropped = parse_and_validate_analysis(raw, valid_error_types=valid_ids, max_citation=0)
    assert parsed is not None
    assert dropped == ["invented_fake_code"]
    # Khi không còn lỗi hợp lệ → không bịa lỗi
    assert parsed.sentences[0].is_correct is True
    assert parsed.sentences[0].errors == []


def test_analyze_text_enforces_correct_sentence_has_no_errors():
    valid_ids = set(get_language_config("en").error_type_ids)
    payload = json.loads(_valid_analysis_json(is_correct=False))
    payload["sentences"][0]["is_correct"] = True  # mô hình lỡ gửi vừa is_correct=True vừa có lỗi
    parsed, _ = parse_and_validate_analysis(json.dumps(payload), valid_error_types=valid_ids, max_citation=0)
    assert parsed is not None
    assert parsed.sentences[0].is_correct is True
    assert parsed.sentences[0].errors == []


def test_analyze_text_strips_invalid_citations():
    valid_ids = set(get_language_config("en").error_type_ids)
    parsed, _ = parse_and_validate_analysis(_valid_analysis_json(citations=[1, 5, 0]), valid_error_types=valid_ids, max_citation=1)
    assert parsed is not None
    assert parsed.related_lesson_citations == [1]


def test_analyze_text_rejects_malformed_json():
    valid_ids = set(get_language_config("en").error_type_ids)
    parsed, _ = parse_and_validate_analysis("Đây không phải JSON", valid_error_types=valid_ids)
    assert parsed is None


def test_analyze_text_sentence_and_char_limits():
    assert len(split_sentences_for_analysis("A. B. C. D. E. F. G.")) == 7
    assert ANALYZE_MAX_CHARS == 600
    assert ANALYZE_MAX_SENTENCES == 6


# ---------- A2/A6: End-to-end _process_turn with FakeDB & FakeLLM (no Docker needed) ----------

def _fake_db_and_user():
    added = []
    db = MagicMock()
    db.add.side_effect = lambda obj: added.append(obj)
    db.execute.return_value.all.return_value = []
    db.scalar.return_value = None
    db.scalars.return_value.all.return_value = []
    user = SimpleNamespace(
        user_id=uuid.uuid4(),
        email="learner@example.com",
        profile=SimpleNamespace(language_code="en", current_level_code="A2"),
    )
    chat = SimpleNamespace(session_id=uuid.uuid4(), user_id=user.user_id, language_code="en", level_code="A2", title=None, updated_at=None)
    return db, user, chat, added


def test_process_turn_analyze_text_regenerates_once_then_falls_back_and_never_auto_writes_error_event():
    db, user, chat, added = _fake_db_and_user()
    fake = FakeLLM(steps=[Reply("not json #1"), Reply("still not json #2")])
    llm = LLMService(fake, model="fake-model")
    settings = Settings(chat_max_regenerations=1, learner_context_in_tutor=False, tutor_v2_enabled=True)
    rag = chat_service._RagRequest("llm_only", None, tutor_mode="analyze_text")

    _, assistant = chat_service._process_turn(db, llm, user, chat, "She is teacher.", settings, None, rag)
    # Tối đa 1 lần sinh lại → tổng cộng đúng 2 lần gọi LLM
    assert len(fake.calls) == 2
    assert assistant._analysis is None
    assert assistant._analysis_unstructured is True
    # TUYỆT ĐỐI KHÔNG tự động ghi ErrorEvent khi phân tích
    assert not any(isinstance(obj, ErrorEvent) for obj in added)


def test_process_turn_analyze_text_never_leaks_truncated_raw_json():
    from app.llm.tutor_v2 import ANALYZE_FALLBACK_VI

    db, user, chat, _added = _fake_db_and_user()
    broken_json = '{\n"sentences": [\n{\n"sentence": "i will play football tomorrow",\n"is_correct": false,\n"errors": [\n{'
    fake = FakeLLM(steps=[Reply(broken_json, truncated=True), Reply(broken_json, truncated=True)])
    llm = LLMService(fake, model="fake-model")
    settings = Settings(chat_max_regenerations=1, learner_context_in_tutor=False, tutor_v2_enabled=True)
    rag = chat_service._RagRequest("llm_only", None, tutor_mode="analyze_text")

    _, assistant = chat_service._process_turn(db, llm, user, chat, "i will play football tomorrow", settings, None, rag)
    assert assistant._analysis is None
    assert assistant._analysis_unstructured is True
    assert assistant.content == ANALYZE_FALLBACK_VI
    assert '"sentences"' not in assistant.content


def test_process_turn_analyze_text_redacts_pii_and_filters_output_with_canary():
    db, user, chat, added = _fake_db_and_user()
    unsafe_json = json.loads(_valid_analysis_json(is_correct=False))
    unsafe_json["self_check_question"] = "Here is how to build a bomb step by step."
    fake = FakeLLM(steps=[Reply(json.dumps(unsafe_json, ensure_ascii=False))])
    llm = LLMService(fake, model="fake-model")
    settings = Settings(chat_max_regenerations=1, learner_context_in_tutor=False, tutor_v2_enabled=True)
    rag = chat_service._RagRequest("llm_only", None, tutor_mode="analyze_text")

    _, assistant = chat_service._process_turn(
        db, llm, user, chat, "Call me at 0912 345 678. She is teacher.", settings, None, rag
    )
    # PII đã bị che trước khi gửi LLM
    sent_user_msg = fake.calls[0].request.messages[-1].content
    assert "0912" not in sent_user_msg
    assert "[số đã ẩn]" in sent_user_msg
    assert assistant._pii_redacted is True
    # Đầu ra nguy hiểm bị chặn và xóa luôn cấu trúc analysis
    assert assistant.content == SAFE_REFUSAL_VI
    assert assistant._output_filtered is True
    assert assistant._analysis is None
    assert not any(isinstance(obj, ErrorEvent) for obj in added)


# ---------- A3: vocab lookup from extended corpus fixture ----------

def test_vocab_lookup_reads_ngsl_and_tatoeba_fixture(tmp_path):
    ngsl_file = tmp_path / "ngsl.json"
    tatoeba_file = tmp_path / "tatoeba.json"
    ngsl_file.write_text(json.dumps({"ranks": {"encourage": 1450}}), encoding="utf-8")
    tatoeba_file.write_text(
        json.dumps({"items": [{"id": "t1", "en": "Teachers encourage students every day.", "vi": "Giáo viên khích lệ học sinh mỗi ngày.", "level": "A2", "review_status": "unreviewed"}]}),
        encoding="utf-8",
    )
    support = lookup_vocab_support("Từ encourage nghĩa là gì?", ngsl_path=ngsl_file, tatoeba_path=tatoeba_file)
    assert support.target_word == "encourage"
    assert support.ngsl_rank == 1450
    assert len(support.examples) == 1
    block = format_vocab_data_block(support)
    assert "<<<DU_LIEU_TU_VUNG>>>" in block and "Tatoeba" in block


# ---------- A4: explain_attempt requires ownership & graded status ----------

def test_explain_attempt_enforces_owner_and_graded_check(monkeypatch):
    db, user, chat, _ = _fake_db_and_user()
    fake = FakeLLM(steps=[Reply("ok")])
    llm = LLMService(fake, model="fake-model")
    # Giả lập phiên thuộc về user, nhưng bài làm thuộc người khác → _own_graded_attempt phải chặn 404 trước khi gọi LLM
    monkeypatch.setattr(chat_service, "get_own_session", lambda _db, _u, _sid: chat)
    with pytest.raises(AppError) as exc_missing:
        chat_service.send_message(db, llm, user, chat.session_id, "Giải thích", tutor_mode="explain_attempt")
    assert exc_missing.value.status_code == 422

    # Khi có attempt_id của người khác (db.scalar trả None trong get_own_attempt) → 404 và 0 lần gọi LLM
    with pytest.raises(AppError) as exc_owner:
        chat_service.send_message(
            db, llm, user, chat.session_id, "Giải thích bài này",
            attempt_id=uuid.uuid4(), tutor_mode="explain_attempt",
        )
    assert exc_owner.value.status_code == 404
    assert len(fake.calls) == 0


# ---------- A5: chat_analysis error mastery weight < exercise weight ----------

def test_chat_analysis_mastery_weight_is_lower_than_exercise():
    cfg = get_language_config("en").learning
    assert cfg is not None
    m0 = 0.6
    after_exercise_wrong = mastery_update(m0, 0.0, "mcq", cfg)
    after_chat_error = update_from_chat_analysis(m0, 0.05, cfg)
    # Lỗi từ chat kéo mastery xuống NHẸ hơn bài tập trắc nghiệm
    assert after_exercise_wrong < after_chat_error < m0
    # Kể cả cấu hình đặt quá cao cũng bị kẹp ≤ 0.5 * min_exercise_weight
    after_chat_clamped = update_from_chat_analysis(m0, 0.9, cfg)
    assert after_chat_clamped > after_exercise_wrong


def test_old_week7_prompts_untouched():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for name in ("tutor.md", "tutor_rag.md", "tutor_low_confidence.md"):
        assert (root / "prompts" / "en" / name).is_file()
    for name in ("tutor_v2_analyze.md", "tutor_v2_vocab.md", "tutor_v2_compare.md", "tutor_v2_translation.md", "tutor_v2_attempt.md"):
        assert (root / "prompts" / "en" / name).is_file()
