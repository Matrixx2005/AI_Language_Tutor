"""Tuần 13 (A3): thẻ ngữ cảnh người học — hàm thuần + nối vào chat (FakeLLM, không gọi LLM thật).

Sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm. Taxonomy lỗi chưa duyệt → nhãn lỗi trong thẻ là "gợi ý".
"""
import re
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.languages import get_language_config
from app.learning.context_card import (
    ContextCard,
    ErrorInput,
    MasteryInput,
    SessionHint,
    WeakLesson,
    build_context_card,
    error_weight,
    render_card_text,
    top_error_codes,
)

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))  # để import eval_freeze như test_chat_stage2_prompt

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
CODES = get_language_config("en").error_type_ids
SECRET_NAME = "Nguyễn Văn An"
SECRET_EMAIL = "an.nguyen@example.com"
SECRET_PHONE = "0912345678"
RAW_SENTENCE = "my name is An and I lives in Ha Noi"


def ago(days: float) -> datetime:
    return NOW - timedelta(days=days)


def profile(level="A1", age="adult", **extra):
    return SimpleNamespace(current_level_code=level, age_group=age, **extra)


def full_card(**kw):
    rows = [MasteryInput("gram-en-a1-articles-003", 0.21, "A, an, and the"),
            MasteryInput("gram-en-a1-be-001", 0.35, "Verb to be"),
            MasteryInput("gram-en-a1-plurals-004", 0.10, "Plural nouns"),
            MasteryInput("gram-en-a2-past-simple-006", 0.90, "Past simple")]
    events = [ErrorInput("article", ago(1)), ErrorInput("article", ago(2)), ErrorInput("tense_form", ago(0.5)),
              ErrorInput("preposition", ago(3)), ErrorInput("word_order", ago(10))]
    args = dict(profile=profile(), mastery_rows=rows, error_events=events, review_items=4,
                session_hint=SessionHint("ordering_food", 5, "article"), now=NOW)
    args.update(kw)
    return build_context_card(args.pop("profile"), args.pop("mastery_rows"), args.pop("error_events"),
                              args.pop("review_items"), args.pop("session_hint"), args.pop("now"), valid_error_codes=CODES)


# ---------- hàm thuần ----------

def test_deterministic_same_input_same_output():
    a, b = full_card(), full_card()
    assert a == b
    assert render_card_text(a) == render_card_text(b)
    # thứ tự đầu vào không ảnh hưởng
    rows = [MasteryInput("x-b", 0.2, "B"), MasteryInput("x-a", 0.2, "A")]
    c1 = build_context_card(profile(), rows, [], 0, None, NOW)
    c2 = build_context_card(profile(), list(reversed(rows)), [], 0, None, NOW)
    assert c1 == c2 and [w.document_id for w in c1.weak_lessons] == ["x-a", "x-b"]


def test_card_content():
    card = full_card()
    assert card.level_code == "A1" and card.age_group == "adult"
    assert card.top_errors == ("article", "tense_form", "preposition")
    assert [w.title for w in card.weak_lessons] == ["Plural nouns", "A, an, and the"]  # tối đa 2, thấp nhất trước
    assert card.review_count == 4
    text = render_card_text(card)
    assert "suggestion" in text  # taxonomy chưa duyệt → "gợi ý"
    assert "practiced ordering_food (5 turns)" in text


@pytest.mark.parametrize("max_chars", [600, 300, 200, 120, 80, 10, 1])
def test_render_never_exceeds_max_chars(max_chars):
    long_rows = [MasteryInput(f"doc-{i}", 0.1, "T" * 200) for i in range(5)]
    card = full_card(mastery_rows=long_rows)
    text = render_card_text(card, max_chars=max_chars)
    assert len(text) <= max_chars
    assert text  # không rỗng


def test_render_drops_optional_lines_before_hard_cut():
    text = render_card_text(full_card(), max_chars=230)
    assert len(text) <= 230
    assert text.startswith("Learner card") and "Level: A1" in text
    assert text.endswith("on these points.")  # câu kết giữ nguyên, dòng tùy chọn bị bỏ


def test_no_pii_or_raw_text_in_card():
    prof = profile(display_name=SECRET_NAME, email=SECRET_EMAIL, phone=SECRET_PHONE, learning_goal=RAW_SENTENCE)
    rows = [MasteryInput("gram-en-a1-be-001", 0.1, f"Verb to be {SECRET_EMAIL} {SECRET_PHONE}")]
    events = [ErrorInput(RAW_SENTENCE, ago(1)), ErrorInput(SECRET_EMAIL, ago(1)), ErrorInput(SECRET_NAME, ago(1)),
              ErrorInput("article", ago(1))]
    for hint in (f"{SECRET_NAME} {SECRET_EMAIL} {SECRET_PHONE} {RAW_SENTENCE}",
                 SessionHint(SECRET_NAME, 3, SECRET_EMAIL), SessionHint("greeting", 3, RAW_SENTENCE)):
        card = build_context_card(prof, rows, events, 0, hint, NOW, valid_error_codes=CODES)
        text = render_card_text(card)
        for secret in (SECRET_NAME, "Nguyễn", SECRET_EMAIL, "@", SECRET_PHONE, "0912", RAW_SENTENCE, "lives"):
            assert secret not in text, (secret, text)
        assert card.top_errors == ("article",)


def test_top_errors_order_and_ties():
    events = [ErrorInput("preposition", ago(1)), ErrorInput("article", ago(1)), ErrorInput("article", ago(1)),
              ErrorInput("tense_form", ago(1)), ErrorInput("word_order", ago(1))]
    # article 2 lần > ba mã hòa nhau 1 lần → xếp theo tên mã
    assert top_error_codes(events, NOW, CODES) == ("article", "preposition", "tense_form")


def test_time_decay():
    assert error_weight(NOW, NOW) == 1.0
    assert error_weight(ago(7), NOW) == pytest.approx(0.5)
    assert error_weight(ago(15), NOW) == 0.0  # ngoài cửa sổ 14 ngày
    assert error_weight(NOW + timedelta(days=1), NOW) == 0.0  # tương lai
    # 3 lỗi cũ (13 ngày, tổng ≈ 0,8) thua 1 lỗi hôm nay (1,0): có suy giảm thì mới đúng
    events = [ErrorInput("article", ago(13))] * 3 + [ErrorInput("tense_form", ago(0))]
    assert top_error_codes(events, NOW, CODES)[0] == "tense_form"
    # lỗi ngoài 14 ngày không tính
    assert top_error_codes([ErrorInput("article", ago(20))], NOW, CODES) == ()


def test_new_learner_empty_card_valid():
    card = build_context_card(None, [], [], 0, None, NOW)
    assert card == ContextCard() and card.is_empty
    text = render_card_text(card)
    assert "New learner" in text and len(text) <= 600
    card2 = build_context_card(profile("A2", "teen"), [], [], [], None, NOW)
    assert card2.is_empty and card2.level_code == "A2" and card2.age_group == "teen"


def test_child_age_group_and_invalid_values():
    assert build_context_card(profile("A1", "child"), [], [], 0, None, NOW).age_group == "child"
    weird = build_context_card(profile("hacker", "toddler"), [], [], 0, None, NOW)
    assert weird.level_code == "" and weird.age_group == "adult"
    assert "age group: child" in render_card_text(build_context_card(profile("A1", "child"), [], [], 0, None, NOW))


def test_weak_lessons_only_below_threshold():
    rows = [MasteryInput("a", 0.7, "A"), MasteryInput("b", 0.95, "B")]
    assert build_context_card(profile(), rows, [], 0, None, NOW).weak_lessons == ()
    rows = [MasteryInput("a", 0.59, "A")]
    assert build_context_card(profile(), rows, [], 0, None, NOW).weak_lessons == (WeakLesson("a", "A", 0.59),)


# ---------- cờ cấu hình + đường eval ----------

def test_flag_defaults():
    for name in ("personalized_context", "teacher_free_topic"):
        assert Settings.model_fields[name].default is False, name
    # Giáo viên ảo bật mặc định từ 2026-12-13 (chủ dự án quyết định); đường eval vẫn ép tắt (test dưới).
    assert Settings.model_fields["teacher_enabled"].default is True


def test_eval_path_forces_flags_off(monkeypatch):
    import eval_freeze

    on = get_settings().model_copy(update={"personalized_context": True, "teacher_enabled": True, "teacher_free_topic": True,
                                           "learner_context_in_tutor": True, "tutor_prompt_version": "product_v2"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: on)
    s = eval_freeze.eval_settings()
    assert s.personalized_context is False
    assert s.teacher_enabled is False and s.teacher_free_topic is False
    assert s.learner_context_in_tutor is False and s.tutor_prompt_version == "v1"
    # cờ mới KHÔNG nằm trong manifest (không đổi manifest_sha256)
    for name in ("personalized_context", "teacher_enabled", "teacher_free_topic"):
        assert name not in eval_freeze.SNAPSHOT_KEYS and name not in eval_freeze.EVAL_OVERRIDES


def test_frozen_manifest_files_and_config_unchanged():
    """Hash từng file trong FILES và ảnh chụp cấu hình eval khớp manifest đóng băng (không cần Qdrant)."""
    import json

    import eval_freeze

    frozen = json.loads(eval_freeze.MANIFEST.read_text(encoding="utf-8"))
    files_now = {f: eval_freeze.sha256_file(eval_freeze.ROOT / f) for f in eval_freeze.FILES if (eval_freeze.ROOT / f).exists()}
    assert files_now == frozen["files"]
    snap = eval_freeze.config_snapshot()
    assert {k: snap[k] for k in frozen["config"]} == frozen["config"]


# ---------- nối vào chat (DB test + FakeLLM) ----------

@pytest.fixture
def chat_env(client, db_session):
    from app.api.deps import get_llm
    from app.llm.fake import FakeLLM, Reply
    from app.llm.service import LLMService

    fake = FakeLLM(default=Reply("OK."))
    client.app.dependency_overrides[get_llm] = lambda: LLMService(fake, model="fake-model", max_retries=0, sleep=lambda _: None)
    return fake


def _chat_prompt(client, headers, fake):
    sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
    r = client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers, json={"content": "Hello", "rag_mode": "llm_only"})
    assert r.status_code == 200, r.text
    return fake.calls[-1].request.system_prompt


def test_flag_on_card_replaces_c5_and_flag_off_keeps_c5(client, register_and_login, monkeypatch, chat_env, caplog):
    headers = register_and_login("card-on@example.com")
    for version in ("v1", "product_v2"):
        on = get_settings().model_copy(update={"personalized_context": True, "learner_context_in_tutor": True,
                                               "tutor_prompt_version": version})
        monkeypatch.setattr("app.services.chat.get_settings", lambda s=on: s)
        with caplog.at_level("INFO", logger="app.chat"):
            prompt = _chat_prompt(client, headers, chat_env)
        assert "Learner card" in prompt
        assert "Learner profile (from this app's records" not in prompt  # KHÔNG có khối C5 song song
        assert prompt.count("Level:") == 1
        logs = [r.getMessage() for r in caplog.records if "context_card" in r.getMessage()]
        assert logs and logs[-1].endswith("used=True")
        assert "Learner card" not in " ".join(logs)  # không ghi nội dung thẻ
    off = get_settings().model_copy(update={"personalized_context": False, "learner_context_in_tutor": True})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: off)
    prompt = _chat_prompt(client, headers, chat_env)
    assert "Learner card" not in prompt and "Learner profile (from this app's records" in prompt


def test_flag_on_does_not_call_learner_context_text(client, register_and_login, monkeypatch, chat_env):
    headers = register_and_login("card-noc5@example.com")
    on = get_settings().model_copy(update={"personalized_context": True, "learner_context_in_tutor": True})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: on)

    def boom(*a, **k):
        raise AssertionError("learner_context_text không được gọi khi PERSONALIZED_CONTEXT=true")

    monkeypatch.setattr("app.services.learning.learner_context_text", boom)
    assert "Learner card" in _chat_prompt(client, headers, chat_env)


def test_eval_settings_in_chat_path_has_no_card(client, register_and_login, monkeypatch, chat_env):
    import eval_freeze

    on = get_settings().model_copy(update={"personalized_context": True, "learner_context_in_tutor": True})
    monkeypatch.setattr("app.core.config.get_settings", lambda: on)
    ev = eval_freeze.eval_settings().model_copy(update={"llm_provider": "fake"})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: ev)
    headers = register_and_login("card-eval@example.com")
    prompt = _chat_prompt(client, headers, chat_env)
    assert "Learner card" not in prompt and "Learner profile" not in prompt
    assert not re.search(r"Recurring mistake types", prompt)
