"""Fixture dùng chung. Test DB chạy trên POSTGRES_TEST_DB, không bao giờ chạm DB chính."""
import os
import warnings

# Test mặc định không bao giờ tải model nhúng hay gọi Qdrant thật, kể cả khi .env đặt RAG_MODE khác.
os.environ["RAG_MODE"] = "llm_only"
os.environ["TYPESAFE_API_KEY"] = ""  # không bao giờ gọi Jev thật trong test
# Cờ sản phẩm về đúng giá trị mặc định trong code, kể cả khi .env của máy dev bật khác
# (mã mời bật → đăng ký trong test bị 403; nội dung chưa duyệt bật → test ẩn/hiện nội dung sai).
# Test cần giá trị khác thì tự đặt bằng fixture `limited` hoặc monkeypatch.
os.environ["INVITE_REQUIRED"] = "false"
os.environ["SHOW_UNREVIEWED_CONTENT"] = "false"
os.environ["SHOW_UNREVIEWED_CONTENT_ADULTS"] = "false"
os.environ["SHOW_UNREVIEWED_EXERCISES"] = "true"
os.environ.setdefault("CHAT_MAX_REGENERATIONS", "0")
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.limits import AppLimits
from app.db.session import get_db
from app.main import create_app


# Bảng được phép có dữ liệu trong DB test (do migration tạo). Mọi bảng khác phải trống khi bắt đầu phiên test.
TEST_DB_SEEDED_TABLES = frozenset({"alembic_version"})
ALLOW_DIRTY_ENV = "PYTEST_ALLOW_DIRTY_TEST_DB"


def leftover_rows(engine: Engine) -> tuple[dict[str, int], list]:
    """Số dòng ở các bảng lẽ ra phải trống (test luôn rollback, nên mọi dòng ở đây là do tiến trình khác commit)."""
    tables = sorted(set(inspect(engine).get_table_names()) - TEST_DB_SEEDED_TABLES)
    with engine.connect() as conn:
        counts = {t: int(conn.execute(text(f'SELECT count(*) FROM "{t}"')).scalar() or 0) for t in tables}
        usage = []
        if counts.get("llm_usage"):
            usage = conn.execute(text("SELECT purpose, model_id, ts::date AS day, sum(calls) FROM llm_usage "
                                      "GROUP BY 1, 2, 3 ORDER BY 3, 1")).all()
    return {t: n for t, n in counts.items() if n}, list(usage)


def dirty_test_db_message(leftovers: dict[str, int], usage: list, database: str) -> str:
    """Thông báo khi DB test còn dữ liệu sót (chỉ siêu dữ liệu: bảng, số dòng, mục/model/ngày; không in nội dung)."""
    lines = [f"DB test '{database}' còn dữ liệu tồn đọng từ trước (không phải do test này tạo):"]
    lines += [f"  - {t}: {n} dòng" for t, n in sorted(leftovers.items())]
    if usage:
        lines.append("  llm_usage theo mục/model/ngày:")
        lines += [f"    {purpose} · {model} · {day}: {calls} lượt" for purpose, model, day, calls in usage]
    lines += [
        "Nguyên nhân thường gặp: chạy thử backend hoặc script với POSTGRES_DB=<DB test> (kể cả eval_answers / eval_adversarial).",
        "Trước khi xóa llm_usage là lượt gọi Gemini THẬT: ghi vào 'adjustments' của experiments/week7_llm_budget.json"
        " (kèm bằng chứng) để sổ ngân sách không đếm thiếu.",
        "Sau đó xóa đúng các dòng đó trong DB test (KHÔNG phải DB chính) rồi chạy lại.",
        f"Muốn vẫn chạy test (chỉ cảnh báo): đặt {ALLOW_DIRTY_ENV}=1.",
    ]
    return "\n".join(lines)


@pytest.fixture(scope="session", autouse=True)
def _no_schema_check_on_main_db():
    """create_app() kiểm phiên bản DB khi khởi động (app.core.startup.check_schema_revision) bằng engine của DB CHÍNH.
    Test không được chạm DB chính → coi như đã kiểm; DB TEST được kiểm riêng trong fixture test_engine."""
    from app.core import startup

    startup._SCHEMA_CHECKED = True
    yield


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    settings = get_settings()
    try:
        url = settings.database_url(test=True)
    except RuntimeError as exc:
        pytest.skip(f"Không có cấu hình DB test: {exc}")
    assert url.database == settings.postgres_test_db != settings.postgres_db

    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with engine.connect():
            pass
    except OperationalError:
        engine.dispose()
        pytest.skip("PostgreSQL chưa chạy (docker compose up -d)")
    if not inspect(engine).has_table("users"):
        engine.dispose()
        pytest.fail("DB test chưa migrate: cd backend && alembic -x db=test upgrade head")
    from app.core.startup import check_schema_revision

    if check_schema_revision(settings, engine=engine) != "ok":  # DB test cũ → hàng loạt lỗi UndefinedColumn khó hiểu
        engine.dispose()
        pytest.exit("DB test chưa ở đầu chuỗi migration: cd backend && alembic -x db=test upgrade head", returncode=3)
    leftovers, usage = leftover_rows(engine)
    if leftovers:
        message = dirty_test_db_message(leftovers, usage, url.database)
        if os.environ.get(ALLOW_DIRTY_ENV) == "1":
            warnings.warn(message, stacklevel=1)
        else:
            engine.dispose()
            pytest.exit(message, returncode=3)  # dừng cả phiên với MỘT thông báo rõ, thay vì hàng trăm test hỏng khó hiểu
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Iterator[Session]:
    """Mỗi test một transaction, rollback khi kết thúc: DB test luôn sạch."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """API client dùng DB test; session.commit() trong service chỉ giải phóng savepoint."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client


class FakeClock:
    """Đồng hồ đơn điệu giả cho bộ giới hạn: test tua thời gian thay vì ngủ thật."""

    def __init__(self, start: float = 10_000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def limited(client: TestClient, monkeypatch):
    """Đặt ngưỡng riêng cho test: `clock = limited(chat_user_per_minute=2, ...)`.

    Thay AppLimits của app (đồng hồ giả) và Settings mà service/route đọc; không đụng .env."""

    def _apply(**overrides) -> FakeClock:
        settings = get_settings().model_copy(update=overrides)
        clock = FakeClock()
        client.app.state.limits = AppLimits(settings, clock=clock)
        monkeypatch.setattr("app.services.chat.get_settings", lambda: settings)
        monkeypatch.setattr("app.api.routes.auth.get_settings", lambda: settings)
        return clock

    return _apply


@pytest.fixture
def register_and_login(client: TestClient):
    """Đăng ký rồi đăng nhập, trả header Authorization."""

    def _register_and_login(
        email: str = "learner@example.com",
        password: str = "mat-khau-an-toan",
        age_group: str = "adult",
    ) -> dict[str, str]:
        assert client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "age_group": age_group},
        ).status_code == 201
        response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _register_and_login


@pytest.fixture()
def topics_unreviewed(monkeypatch):
    """Bộ từ theo chủ đề ở trạng thái CHƯA duyệt: để kiểm cờ ẩn/hiện mà không phụ thuộc dữ liệu thật đã duyệt đến đâu."""
    from app.learning import vocab_catalog

    words, sets = vocab_catalog.load_topic_data()
    fake = ({w: {**e, "review_status": "unreviewed"} for w, e in words.items()}, sets)
    monkeypatch.setattr(vocab_catalog, "load_topic_data", lambda *a, **k: fake)
