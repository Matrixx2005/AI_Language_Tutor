"""Tuần 13 – Lượt 6 (D6): kiểm tra độc lập một lần. Chỉ dùng truy hồi GIẢ: không BGE-M3, không Qdrant, 0 LLM."""
from __future__ import annotations

import importlib
import sys
from datetime import UTC, datetime

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
ic = importlib.import_module("independent_query_check")
rc = importlib.import_module("review_common")

DOCS = [x["document_id"] for x in rc.load_corpus()]


@pytest.fixture(autouse=True)
def no_real_retrieval(monkeypatch):
    def forbid():
        raise AssertionError("test không được chạy truy hồi thật")
    monkeypatch.setattr(ic, "real_search", forbid)


def _results(tmp_path, n=30):
    rows = [{"id": f"tv-{i:02d}", "answers": {"truy_van": f"câu {i}", "bai_dap_an": f"{DOCS[i % 33]} | tiêu đề"}} for i in range(n)]
    path = tmp_path / "r.json"
    rc.write_json(path, {"packs": {ic.ir.OWN: {"rows": rows}}})
    return path


def _perfect(mode, query):
    return [DOCS[int(query.split()[1]) % 33]]


def _must_not_search(mode, query):
    raise AssertionError("đã chạy truy hồi trước khi kiểm nơi ghi")


def _run(tmp_path, **kw):
    out = tmp_path / "out"
    out.mkdir(exist_ok=True)
    kw.setdefault("results_path", None)
    kw["results_path"] = kw["results_path"] or _results(tmp_path)
    return ic.run(**{"confirmed": True, "out_dir": out, "search": _perfect, **kw})


def test_rank_counts_each_lesson_once():
    assert ic.rank_of("b", ["a", "a", "b"]) == 2
    assert ic.rank_of("z", ["a"]) is None


def test_metrics_known_case():
    got = {k: v["mean"] for k, v in ic.metrics([1, 2, 3, 4, None]).items()}
    assert got == {"R@1": 0.2, "R@3": 0.6, "MRR": round((1 + 1 / 2 + 1 / 3 + 1 / 4) / 5, 4)}
    assert ic.metrics([1, 2, None]) == ic.metrics([1, 2, None])  # bootstrap cùng seed
    assert ic.ROUNDS == 2000


def test_refuses_by_default(tmp_path):
    with pytest.raises(ic.CheckRefused, match="MỘT LẦN"):
        _run(tmp_path, confirmed=False)
    assert list((tmp_path / "out").iterdir()) == []


def test_cli_refuses_without_flag(capsys):
    assert ic.main([]) == 2
    assert ic.NOTICE in capsys.readouterr().out


def test_runs_once_then_refuses(tmp_path):
    out = _run(tmp_path, now=datetime(2026, 12, 20, 3, 4, 5, tzinfo=UTC))
    data = rc.read_json(out)
    assert out.name == "independent_check_20261220T030405Z.json"
    assert data["notice"] == ic.NOTICE and data["n_queries"] == 30 and set(data["results"]) == {"bm25", "dense", "hybrid"}
    assert data["results"]["dense"]["metrics"]["R@1"]["mean"] == 1.0
    before = out.read_bytes()
    with pytest.raises(ic.CheckRefused, match="ĐÃ CHẠY RỒI"):
        _run(tmp_path, now=datetime(2026, 12, 21, tzinfo=UTC))
    assert [p.read_bytes() for p in (tmp_path / "out").iterdir()] == [before]


def test_each_mode_uses_its_own_search(tmp_path):
    out = _run(tmp_path, search=lambda mode, q: _perfect(mode, q) if mode == "bm25" else [])
    r = rc.read_json(out)["results"]
    assert [r[m]["metrics"]["MRR"]["mean"] for m in ic.MODES] == [1.0, 0.0, 0.0]


def test_search_failure_leaves_no_result_file(tmp_path):
    def boom(mode, q):
        raise RuntimeError("Qdrant tắt")
    with pytest.raises(RuntimeError):
        _run(tmp_path, search=boom)
    assert list((tmp_path / "out").iterdir()) == []


def test_too_few_queries_is_refused(tmp_path):
    with pytest.raises(ic.CheckRefused, match="cần ≥ 20"):
        _run(tmp_path, results_path=_results(tmp_path, 5))
    with pytest.raises(ic.CheckRefused, match="Mới có 0"):
        _run(tmp_path, results_path=tmp_path / "khong_co.json")


def test_never_writes_into_experiments(tmp_path):
    before = sorted(p.name for p in (rc.ROOT / "experiments").iterdir())
    target = rc.ROOT / "experiments"
    try:
        with pytest.raises(rc.FrozenPathError):
            _run(tmp_path, out_dir=target, search=_must_not_search)  # từ chối TRƯỚC khi chạy truy hồi
        assert sorted(p.name for p in target.iterdir()) == before
    finally:
        for p in target.glob(f"{ic.PREFIX}*.json"):  # chỉ có khi chốt chặn hỏng
            p.unlink()
    import inspect
    assert inspect.signature(ic.run).parameters["out_dir"].default == rc.REVIEW_DIR


def test_not_run_for_real_yet():
    """Trạng thái bàn giao Lượt 6: phép đo một lần CHƯA chạy. Khi người dùng chạy thật, xóa test này."""
    if (rc.REVIEW_DIR / "review_results_v1.json").exists():
        pytest.skip("đã có kết quả duyệt thật")
    assert list(rc.REVIEW_DIR.glob(f"{ic.PREFIX}*.json")) == []
