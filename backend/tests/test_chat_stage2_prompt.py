"""Giai đoạn 2 (sau đăng ký – thay đổi sản phẩm, không thuộc thí nghiệm):
Test offline (0 LLM) cho cờ TUTOR_PROMPT_VERSION, chọn prompt theo age_group,
và khẳng định đường eval luận văn luôn dùng prompt gốc đóng băng (v1).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from unittest import mock

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.retrieval.types import RetrievedDoc
from app.services.chat import _system_prompt, select_tutor_prompt_name

ROOT = Path(__file__).resolve().parents[2]


def _sample_doc() -> RetrievedDoc:
    return RetrievedDoc(
        document_id="doc-present-simple",
        title="Thì hiện tại đơn",
        level="A1",
        text="Thì hiện tại đơn dùng cho thói quen và sự thật hiển nhiên. Cấu trúc: S + V(s/es).",
        rank=1,
        score=0.92,
    )


def test_default_tutor_prompt_version_is_v1(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("TUTOR_PROMPT_VERSION", raising=False)
    s = Settings(_env_file=None)
    assert s.tutor_prompt_version == "v1"


def test_invalid_tutor_prompt_version_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, tutor_prompt_version="invalid_v99")


@pytest.mark.parametrize(
    ("prompt_version", "age_group", "has_rag", "is_eval", "expected"),
    [
        ("v1", "adult", False, False, "tutor"),
        ("v1", "adult", True, False, "tutor_rag"),
        ("v1", "child", False, False, "tutor"),
        ("v1", "child", True, False, "tutor_rag"),
        ("product_v2", "adult", False, False, "tutor_product_v2"),
        ("product_v2", "adult", True, False, "tutor_product_v2"),
        ("product_v2", "teen", False, False, "tutor_product_v2"),
        ("product_v2", "child", False, False, "tutor_child_product_v2"),
        ("product_v2", "child", True, False, "tutor_child_product_v2"),
        # Eval LUÔN dùng prompt gốc đóng băng, bất kể product_v2 hay child
        ("product_v2", "adult", False, True, "tutor"),
        ("product_v2", "adult", True, True, "tutor_rag"),
        ("product_v2", "child", False, True, "tutor"),
        ("product_v2", "child", True, True, "tutor_rag"),
    ],
)
def test_select_tutor_prompt_name(
    prompt_version: str,
    age_group: str,
    has_rag: bool,
    is_eval: bool,
    expected: str,
):
    assert (
        select_tutor_prompt_name(
            prompt_version=prompt_version,
            age_group=age_group,
            has_rag_docs=has_rag,
            is_eval=is_eval,
        )
        == expected
    )


def test_eval_settings_always_forces_v1_even_when_env_uses_product_v2():
    sys.path.insert(0, str(ROOT / "scripts"))
    import eval_freeze  # noqa: E402

    prod_settings = Settings(_env_file=None, tutor_prompt_version="product_v2")
    with mock.patch("app.core.config.get_settings", return_value=prod_settings):
        eval_s = eval_freeze.eval_settings()
    assert eval_s.tutor_prompt_version == "v1"

    # Prompt sinh ra khi dùng eval_settings() khớp hệt bản gốc v1 (không dính product_v2)
    prompt_eval = _system_prompt("en", "A2", None, prompt_version=eval_s.tutor_prompt_version)
    prompt_orig = _system_prompt("en", "A2", None, prompt_version="v1")
    assert prompt_eval == prompt_orig
    assert "Core principle — focused, adaptive answers" not in prompt_eval


def test_product_v2_and_child_prompts_render_cleanly_without_placeholders():
    doc = _sample_doc()
    for age_group, expected_marker in [
        ("adult", "Core principle — focused, adaptive answers"),
        ("child", "Core principle — short, easy, focused answers for kids"),
    ]:
        # Không RAG
        p_no_rag = _system_prompt("en", "A1", None, prompt_version="product_v2", age_group=age_group)
        assert expected_marker in p_no_rag
        assert "PLAIN TEXT ONLY" in p_no_rag
        assert not re.search(r"\{\{[^}]+\}\}", p_no_rag)
        assert "\n<<<TAI_LIEU>>>\n" not in p_no_rag

        # Có RAG
        p_rag = _system_prompt("en", "A1", [doc], prompt_version="product_v2", age_group=age_group)
        assert expected_marker in p_rag
        assert not re.search(r"\{\{[^}]+\}\}", p_rag)
        assert "\n<<<TAI_LIEU>>>\n" in p_rag
        assert "\n<<<HET_TAI_LIEU>>>" in p_rag
        assert "Thì hiện tại đơn" in p_rag

    # Bản child phải giới hạn tối đa 3 mục
    p_child = _system_prompt("en", "A1", None, prompt_version="product_v2", age_group="child")
    assert "NEVER write more than 3 sections" in p_child


def test_frozen_prompt_files_unchanged_against_manifest():
    manifest_path = ROOT / "experiments" / "eval_freeze_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for rel in ("prompts/en/tutor.md", "prompts/en/tutor_rag.md", "prompts/en/tutor_low_confidence.md"):
        actual = hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        assert actual == manifest["files"][rel], f"Prompt đóng băng bị thay đổi: {rel}"
