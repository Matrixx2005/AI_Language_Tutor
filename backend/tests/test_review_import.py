"""Tuần 13 – Lượt 6 (D5): nhập kết quả duyệt, kappa, nạp bộ vàng. Dữ liệu duyệt ở đây là GIẢ (chỉ trong test). 0 LLM; chỉ DB test."""
from __future__ import annotations

import importlib
import sys

import pytest
from sqlalchemy import func, select

from app.core.config import PROJECT_ROOT, get_settings
from app.models.exercise import Exercise

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
ir = importlib.import_module("import_review")
lg = importlib.import_module("load_gold_exercises")
ex = importlib.import_module("export_review_packs")
rx = importlib.import_module("review_xlsx")
rc = importlib.import_module("review_common")

WHO = {"nguoi_duyet": "Người thử A", "ngay_duyet": "2026-12-20"}
KEEP = {"tieng_viet_tu_nhien": "Có", "dap_an_dung_duy_nhat": "Có", "cap_do_dung": "Giữ", "bai_ngu_phap_dung": "Giữ",
        "phu_hop_tre_em": "Có", "quyet_dinh": "Giữ", **WHO}
DRAFT = rc.read_json(ex.EXERCISES)["items"]
SECOND = [r["id"] for r in ex.build_packs()[ir.GOLD2].rows]
NOT_SECOND = [x["exercise_key"] for x in DRAFT if x["exercise_key"] not in SECOND]
MAIN = {lg.MAIN_DB, get_settings().postgres_db}


def _fill(tmp_path, name, base, changes=None, *, edit=None, columns=None):
    """Tạo phiếu đã điền: mọi dòng = base, dòng có id trong changes được ghi đè."""
    pack = ex.build_packs()[name]
    for r in pack.rows:
        r.update({**base, **(changes or {}).get(r["id"], {})})
    if edit:
        edit(pack)
    if columns:
        pack.columns = columns(pack.columns)
    rx.write_pack(pack, tmp_path / name)
    return tmp_path / name


def _gold1(tmp_path, changes=None, **kw):
    return _fill(tmp_path, ir.GOLD1, KEEP, changes, **kw)


def _gold2(tmp_path, changes=None):
    return _fill(tmp_path, ir.GOLD2, {**KEEP, "nguoi_duyet": "Người thử B"}, changes)


def _errors(paths, out):
    with pytest.raises(ir.ReviewError) as e:
        ir.import_files(paths, out)
    assert not out.exists(), "có lỗi mà vẫn ghi kết quả"
    return "\n".join(e.value.errors)


# ---------- nhập ----------


def test_complete_file_is_imported_with_hash_reviewer_and_date(tmp_path):
    out = tmp_path / "r.json"
    results, fresh = ir.import_files([_gold1(tmp_path)], out)
    p = rc.read_json(out)["packs"][ir.GOLD1]
    assert fresh == [ir.GOLD1] and len(p["rows"]) == 150 and len(p["xlsx_sha256"]) == 64 and p["imported_at"]
    assert {(r["reviewer"], r["date"], r["decision"]) for r in p["rows"]} == {("Người thử A", "2026-12-20", "Giữ")}
    assert results["summary"]["gold_status"] == {"gold": 110, "waiting_second": 40}


@pytest.mark.parametrize("field", ["nguoi_duyet", "ngay_duyet", "quyet_dinh", "phu_hop_tre_em"])
def test_missing_required_answer_stops(tmp_path, field):
    assert f"thiếu {field}" in _errors([_gold1(tmp_path, {DRAFT[0]["exercise_key"]: {field: ""}})], tmp_path / "r.json")


@pytest.mark.parametrize("field, value, msg", [
    ("quyet_dinh", "OK", "ngoài danh sách"), ("ngay_duyet", "hôm qua", "không đọc được"), ("bai_ngu_phap_dung", "gram-la", "ngoài danh sách"),
    ("phu_hop_tre_em", "Không", "chọn Giữ nhưng"), ("dap_an_dung_duy_nhat", "Không", "chọn Giữ nhưng"), ("quyet_dinh", "Sửa", "ban_sua trống"),
    ("de_bai", "đã bị sửa", "cột nguồn bị sửa")])
def test_bad_values_stop(tmp_path, field, value, msg):
    assert msg in _errors([_gold1(tmp_path, {DRAFT[0]["exercise_key"]: {field: value}})], tmp_path / "r.json")


def test_missing_column_deleted_unknown_and_duplicate_rows_stop(tmp_path):
    out = tmp_path / "r.json"
    assert "thiếu cột ngay_duyet" in _errors([_gold1(tmp_path, columns=lambda cs: [c for c in cs if c.name != "ngay_duyet"])], out)
    assert "dòng bị xóa" in _errors([_gold1(tmp_path, edit=lambda p: p.rows.pop(3))], out)
    assert "id lạ: la" in _errors([_gold1(tmp_path, edit=lambda p: p.rows.append({**p.rows[0], "id": "la"}))], out)
    assert "id trùng" in _errors([_gold1(tmp_path, edit=lambda p: p.rows.append(dict(p.rows[0])))], out)
    assert "chưa điền dòng" in _errors([_fill(tmp_path, ir.GOLD1, {})], out)


def test_changed_source_hash_stops(tmp_path):
    def tamper(p):
        p.info = [(k, "0" * 64 if k.startswith("sha256 nguồn") else v) for k, v in p.info]
    assert "nguồn đã đổi" in _errors([_gold1(tmp_path, edit=tamper)], tmp_path / "r.json")


def test_one_bad_file_blocks_the_good_one_and_keeps_old_results(tmp_path):
    out = tmp_path / "r.json"
    good, bad = _gold1(tmp_path), _gold2(tmp_path, {SECOND[0]: {"ngay_duyet": ""}})
    _errors([good, bad], out)
    ir.import_files([good], out)
    before = out.read_bytes()
    with pytest.raises(ir.ReviewError):
        ir.import_files([bad], out)
    assert out.read_bytes() == before


def test_importing_twice_changes_nothing_and_new_version_replaces(tmp_path):
    out = tmp_path / "r.json"
    ir.import_files([_gold1(tmp_path)], out)
    before = out.read_bytes()
    _, fresh = ir.import_files([tmp_path / ir.GOLD1], out)
    assert fresh == [] and out.read_bytes() == before
    ir.import_files([_gold1(tmp_path, {DRAFT[0]["exercise_key"]: {"quyet_dinh": "Bỏ"}})], out)
    p = rc.read_json(out)["packs"][ir.GOLD1]
    assert len(p["rows"]) == 150 and len(p["replaced_sha256"]) == 1


def test_second_reviewer_must_be_a_different_person(tmp_path):
    second = _fill(tmp_path, ir.GOLD2, {**KEEP, "nguoi_duyet": "người thử a"})
    assert "phải KHÁC" in _errors([_gold1(tmp_path), second], tmp_path / "r.json")


@pytest.mark.parametrize("text, iso", [("2026-12-20", "2026-12-20"), ("20/12/2026", "2026-12-20"), ("46376", "2026-12-20"),
                                       ("46376.5", "2026-12-20"), ("32/12/2026", None), ("", None)])
def test_dates_including_excel_serials(text, iso):
    assert ir.parse_date(text) == iso


# ---------- kappa ----------


def _pairs(keep_keep, keep_drop, drop_keep, drop_drop):
    spec = [("Giữ", "Giữ", keep_keep), ("Giữ", "Bỏ", keep_drop), ("Sửa", "Giữ", drop_keep), ("Bỏ", "Sửa", drop_drop)]
    return [(f"{a}{b}{i}", a, b) for a, b, n in spec for i in range(n)]


def test_kappa_known_values():
    assert ir.agreement(_pairs(20, 0, 0, 20))["kappa"] == 1.0
    assert ir.agreement(_pairs(10, 10, 10, 10))["kappa"] == 0.0
    assert ir.agreement(_pairs(0, 20, 20, 0))["kappa"] == -1.0
    # Ví dụ kinh điển: po = 0,7; pe = 0,5 → kappa = 0,4
    got = ir.agreement(_pairs(20, 5, 10, 15))
    assert got["kappa"] == 0.4 and got["raw_agreement"] == 0.7 and len(got["disagreements"]) == 15
    assert got["matrix"] == {"Giữ/Giữ": 20, "Giữ/Bỏ": 5, "Sửa/Giữ": 10, "Bỏ/Sửa": 15}


def test_kappa_undefined_when_everything_is_one_label():
    assert ir.agreement(_pairs(40, 0, 0, 0))["kappa"] is None
    assert ir.agreement([])["kappa"] is None


# ---------- đạt vàng ----------


def _status(tmp_path, ch1=None, ch2=None):
    out = tmp_path / "r.json"
    ir.import_files([_gold1(tmp_path, ch1), _gold2(tmp_path, ch2)], out)
    return ir.gold_status(rc.read_json(out), DRAFT, set(SECOND)), rc.read_json(out)


def test_disagreement_is_dispute_and_not_gold(tmp_path):
    a, b, c, d = SECOND[:4]
    status, results = _status(tmp_path, {a: {"quyet_dinh": "Bỏ"}, c: {"quyet_dinh": "Bỏ"}, NOT_SECOND[0]: {"quyet_dinh": "Bỏ"}},
                              {b: {"quyet_dinh": "Bỏ"}, c: {"quyet_dinh": "Bỏ"}})
    assert [status[k]["status"] for k in (a, b, c, d, NOT_SECOND[0])] == ["dispute", "dispute", "dropped", "gold", "dropped"]
    assert results["summary"]["agreement"]["disagreements"] == [x for x in SECOND if x in (a, b)]
    assert results["summary"]["gold_status"] == {"gold": 146, "dispute": 2, "dropped": 2}


def _first_of(ex_type):
    return next(x for x in DRAFT if x["exercise_type"] == ex_type and x["exercise_key"] in NOT_SECOND)


def test_edits_are_applied_and_revalidated(tmp_path):
    cloze, tr, ro = _first_of("cloze"), _first_of("translate_vi_en"), _first_of("reorder")
    status, _ = _status(tmp_path, {
        cloze["exercise_key"]: {"quyet_dinh": "Sửa", "ban_sua": "a | an", "cap_do_dung": "Đổi sang A2"},
        tr["exercise_key"]: {"quyet_dinh": "Sửa", "ban_sua": f"{tr['answer_key']['reference']} | I'm a good cook."},
        ro["exercise_key"]: {"quyet_dinh": "Sửa", "ban_sua": "two words"}})
    got = status[cloze["exercise_key"]]
    assert got["status"] == "gold" and got["edited"] and got["item"]["answer_key"]["accepted"] == ["a", "an"] and got["item"]["level_code"] == "A2"
    key = status[tr["exercise_key"]]["item"]["answer_key"]
    assert key["reference"] == tr["answer_key"]["reference"] and "I'm a good cook." in key["accepted"]
    assert status[ro["exercise_key"]]["status"] == "edit_rejected" and status[ro["exercise_key"]]["reasons"]
    assert cloze["level_code"] == "A1" and "I'm a good cook." not in tr["answer_key"]["accepted"]  # bản nháp không bị sửa


@pytest.mark.parametrize("ex_type, edit", [("translate_vi_en", "I'm a good cook."), ("cloze", "zzz"), ("reorder", None)])
def test_edit_that_drops_the_tatoeba_sentence_is_rejected(tmp_path, ex_type, edit):
    x = _first_of(ex_type)
    edit = edit or " ".join(reversed(x["answer_key"]["accepted"][0].rstrip(".?!").split()))  # đúng bộ từ, khác câu gốc
    status, _ = _status(tmp_path, {x["exercise_key"]: {"quyet_dinh": "Sửa", "ban_sua": edit}})
    got = status[x["exercise_key"]]
    assert got["status"] == "edit_rejected" and "source_sentence_changed" in got["reasons"]


# ---------- chốt bài bất đồng ----------


def _disputed(tmp_path, **over):
    """SECOND[0]: người 1 Bỏ; SECOND[1]: người 2 Bỏ. Trả (đường dẫn kết quả, đường dẫn phán quyết)."""
    out, a, b = tmp_path / "r.json", *SECOND[:2]
    ir.import_files([_gold1(tmp_path, {a: {"quyet_dinh": "Bỏ"}}), _gold2(tmp_path, {a: {"cap_do_dung": "Đổi sang B1"}, b: {"quyet_dinh": "Bỏ"}})], out)
    adj = {"decided_by": "Người thử C", "date": "2026-12-21",
           "xlsx_sha256": {n: p["xlsx_sha256"] for n, p in rc.read_json(out)["packs"].items()},
           "items": {a: {"follow": 2, "reason": "ổn"}, b: {"follow": 2, "reason": "câu gượng"}}, **over}
    path = tmp_path / "adj.json"
    rc.write_json(path, adj)
    return out, path


def test_adjudication_follows_the_chosen_reviewer_and_keeps_kappa(tmp_path):
    out, path = _disputed(tmp_path)
    before = rc.read_json(out)
    results = ir.adjudicate(path, out)
    status = ir.gold_status(rc.read_json(out), DRAFT, set(SECOND))
    a, b = (status[k] for k in SECOND[:2])
    assert (a["status"], a["item"]["level_code"], a["reviewer"], b["status"]) == ("gold", "B1", "Người thử B", "dropped")
    assert results["summary"]["agreement"] == before["summary"]["agreement"] and rc.read_json(out)["packs"] == before["packs"]
    assert "dispute" not in results["summary"]["gold_status"]


def test_adjudication_expires_when_a_review_file_changes(tmp_path):
    out, path = _disputed(tmp_path)
    ir.adjudicate(path, out)
    ir.import_files([_gold2(tmp_path, {SECOND[1]: {"quyet_dinh": "Bỏ"}, SECOND[2]: {"cap_do_dung": "Đổi sang B1"}})], out)
    status = ir.gold_status(rc.read_json(out), DRAFT, set(SECOND))
    assert [status[k]["status"] for k in SECOND[:2]] == ["dispute", "dispute"]


@pytest.mark.parametrize("over, msg", [
    ({"decided_by": ""}, "thiếu người chốt"), ({"date": "hôm qua"}, "thiếu người chốt"), ({"xlsx_sha256": {}}, "sha256 khác"),
    ({"items": {SECOND[2]: {"follow": 1, "reason": "x"}}}, "không phải bài bất đồng"),
    ({"items": {SECOND[0]: {"follow": 3, "reason": "x"}}}, "follow phải là"), ({"items": {SECOND[0]: {"follow": 1}}}, "phải có reason")])
def test_bad_adjudication_writes_nothing(tmp_path, over, msg):
    out, path = _disputed(tmp_path, **over)
    before = out.read_bytes()
    with pytest.raises(ir.ReviewError) as e:
        ir.adjudicate(path, out)
    assert msg in "; ".join(e.value.errors) and out.read_bytes() == before


def test_lesson_change_updates_document_and_error_type(tmp_path):
    x = _first_of("translate_vi_en")
    status, _ = _status(tmp_path, {x["exercise_key"]: {"bai_ngu_phap_dung": "gram-en-b1-passive-voice-028 | The passive voice"}})
    item = status[x["exercise_key"]]["item"]
    lesson = next(y for y in rc.load_corpus() if y["document_id"] == "gram-en-b1-passive-voice-028")
    assert (item["document_id"], item["error_type"], item["topic"]) == (lesson["document_id"], "passive", lesson["topic"])
    assert lesson["title"] in item["explanation"] and x["source_en"] in item["explanation"]


# ---------- các phiếu đo tỉ lệ ----------


def test_measurement_packs_report_rates_with_wilson(tmp_path):
    place = [q["question_id"] for q in rc.read_json(rc.PLACEMENT)]
    files = [
        _fill(tmp_path, ir.PLACEMENT_PACK, {"dap_an_dung_duy_nhat": "Có", "co_dap_an_khac_cung_dung": "Không", "dung_cap_do": "Có",
                                            "giai_thich_dung": "Có", "quyet_dinh": "Giữ", **WHO}, {place[0]: {"co_dap_an_khac_cung_dung": "B"}}),
        _fill(tmp_path, ir.QUERY_PACK, {"bai_dap_an_dung": "Đúng", "truy_van_tu_nhien": "Có", "quyet_dinh": "Giữ", **WHO},
              {ex.build_packs()[ir.QUERY_PACK].rows[i]["id"]: {"bai_dap_an_dung": v} for i, v in
               enumerate(["Sai", "Sai", "Sai", "Có bài khác cũng đúng: gram-en-a1-be-001"])}),
        _fill(tmp_path, ir.CORPUS_PACK, {"giai_thich_dung": "Có", "vi_du_dung": "Có", "dung_cap_do": "Có",
                                         "tieng_viet_tu_nhien": "Không áp dụng", "quyet_dinh": "Duyệt", **WHO}),
        _fill(tmp_path, ir.OWN, {}, {"tv-01": {"nguoi_viet": "C", "truy_van": "Khi nào dùng was?", "bai_dap_an": "gram-en-a2-past-simple-006"}})]
    summary = ir.import_files(files, tmp_path / "r.json")[0]["summary"]
    assert summary["query_label_wrong"] == {"k": 3, "n": 30, "rate": 0.1, "wilson95": [0.0346, 0.2562]}
    assert summary["query_other_also_right"]["k"] == 1 and summary["placement_answer_wrong_or_not_unique"]["k"] == 1
    assert summary["corpus_not_approved"]["k"] == 0 and summary["own_queries"] == 1


def test_own_queries_reject_partial_rows_and_duplicates(tmp_path):
    out, row = tmp_path / "r.json", {"nguoi_viet": "C", "truy_van": "Khi nào dùng was?", "bai_dap_an": "gram-en-a2-past-simple-006"}
    assert "thiếu bai_dap_an" in _errors([_fill(tmp_path, ir.OWN, {}, {"tv-01": {**row, "bai_dap_an": ""}})], out)
    assert "truy vấn trùng" in _errors([_fill(tmp_path, ir.OWN, {}, {"tv-01": row, "tv-02": {**row, "truy_van": "khi nào dùng WAS"}})], out)


def test_import_refuses_frozen_output_and_unknown_file(tmp_path):
    with pytest.raises(rc.FrozenPathError):
        ir.import_files([_gold1(tmp_path)], rc.ROOT / "experiments" / "khong_duoc_tao.json")
    assert not (rc.ROOT / "experiments" / "khong_duoc_tao.json").exists()
    other = tmp_path / "la.xlsx"
    other.write_bytes(b"x")
    assert "không thuộc gói duyệt" in _errors([other], tmp_path / "r.json")


# ---------- nạp ----------


def _count(db):
    return db.scalar(select(func.count()).select_from(Exercise).where(Exercise.generation_meta["source"].astext == lg.SOURCE))


def _gold_file(tmp_path, ch1=None, ch2=None):
    out = tmp_path / "r.json"
    ir.import_files([_gold1(tmp_path, ch1), _gold2(tmp_path, ch2)], out)
    return out


def test_load_inserts_only_gold_as_approved(tmp_path, db_session):
    dispute, dropped = SECOND[0], NOT_SECOND[0]
    items, status = lg.gold_items(_gold_file(tmp_path, {dispute: {"quyet_dinh": "Bỏ"}, dropped: {"quyet_dinh": "Bỏ"}}))
    assert status == {"gold": 148, "dispute": 1, "dropped": 1}
    report = lg.load(db_session, items, dry_run=False, main_names=MAIN)
    assert report["them"] == 148 == _count(db_session)
    rows = db_session.scalars(select(Exercise).where(Exercise.generation_meta["source"].astext == lg.SOURCE)).all()
    assert {r.review_status for r in rows} == {"approved"} and {r.validation_status for r in rows} == {"validated"}
    assert {r.reviewer for r in rows} == {"Người thử A"} and {r.reviewed_at.date().isoformat() for r in rows} == {"2026-12-20"}
    assert not {dispute, dropped} & {r.generation_meta["source_key"] for r in rows}
    again = lg.load(db_session, items, dry_run=False, main_names=MAIN)
    assert again["them"] == 0 and again["da_co"] == 148 and _count(db_session) == 148


def test_nothing_reviewed_means_nothing_loaded(tmp_path, db_session):
    items, status = lg.gold_items(tmp_path / "chua_co.json")
    assert items == [] and status == {"unreviewed": 150}
    lg.load(db_session, items, dry_run=False, main_names=MAIN)
    assert _count(db_session) == 0


def test_without_second_reviewer_the_sample_waits(tmp_path):
    out = tmp_path / "r.json"
    ir.import_files([_gold1(tmp_path)], out)
    items, status = lg.gold_items(out)
    assert status == {"gold": 110, "waiting_second": 40}
    assert not {s["item"]["exercise_key"] for s in items} & set(SECOND)


def test_only_second_reviewer_is_not_enough(tmp_path):
    """Chưa có phiếu người 1 → mọi bài vẫn 'unreviewed', kể cả 40 bài người 2 đã giữ."""
    out = tmp_path / "r.json"
    ir.import_files([_gold2(tmp_path)], out)
    items, status = lg.gold_items(out)
    assert items == [] and status == {"unreviewed": 150}


def test_dry_run_reports_but_does_not_write(tmp_path, db_session):
    items, _ = lg.gold_items(_gold_file(tmp_path))
    assert lg.load(db_session, items, dry_run=True, main_names=MAIN)["them"] == 150
    db_session.flush()
    assert _count(db_session) == 0


@pytest.mark.parametrize("name", ["ai_language_tutor", "", None])
def test_main_db_is_refused(name):
    with pytest.raises(lg.LoadRefused):
        lg.check_target(name, False, MAIN)
    lg.check_target(name, True, MAIN)
    lg.check_target("ai_language_tutor_test", False, MAIN)


@pytest.mark.parametrize("confirm", ["", "ai_language_tutor_test", "AI_LANGUAGE_TUTOR", "yes"])
def test_main_db_needs_its_exact_name_to_confirm(confirm):
    with pytest.raises(lg.LoadRefused):
        lg.check_target("ai_language_tutor", False, MAIN, confirm)
    lg.check_target("ai_language_tutor", False, MAIN, "ai_language_tutor")
    with pytest.raises(lg.LoadRefused):
        lg.check_target("", False, MAIN, "")


def test_load_checks_the_real_connection_not_a_flag(tmp_path, db_session):
    """Coi DB đang nối là 'DB chính' → phải từ chối trước khi ghi."""
    items, _ = lg.gold_items(_gold_file(tmp_path))
    with pytest.raises(lg.LoadRefused):
        lg.load(db_session, items, dry_run=False, main_names={db_session.get_bind().engine.url.database})
    assert _count(db_session) == 0


def test_cli_refuses_main_without_dry_run(monkeypatch):
    import sqlalchemy

    def forbid(*a, **k):
        raise AssertionError("đã mở kết nối DB")
    monkeypatch.setattr(sqlalchemy, "create_engine", forbid)
    assert lg.main(["--target", "main"]) == 2


def test_stale_draft_is_refused(tmp_path):
    out = _gold_file(tmp_path)
    data = rc.read_json(out)
    data["packs"][ir.GOLD1]["draft_sha256"] = "0" * 64
    rc.write_json(out, data)
    with pytest.raises(lg.LoadRefused, match="duyệt lại"):
        lg.gold_items(out)


def test_missing_column_stops(db_session, monkeypatch):
    monkeypatch.setattr(lg, "NEEDED_COLUMNS", lg.NEEDED_COLUMNS | {"cot_khong_co"})
    with pytest.raises(lg.LoadRefused, match="cot_khong_co"):
        lg.load(db_session, [], dry_run=False, main_names=MAIN)


def test_default_visibility_setting_is_unchanged():
    from app.core.config import Settings
    assert Settings.model_fields["show_unreviewed_exercises"].default is True
