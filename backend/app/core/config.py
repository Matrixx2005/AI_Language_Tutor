"""Cấu hình ứng dụng, đọc từ biến môi trường hoặc file `.env` ở thư mục gốc dự án."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MIN_JWT_SECRET_LENGTH = 32
DEV_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")  # Vite dev server


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env còn chứa biến của tuần sau (LLM, Qdrant...)
    )

    app_name: str = "AI Language Tutor"
    environment: str = "development"

    # PostgreSQL: cùng các biến này được docker-compose.yml dùng để tạo DB.
    # Dùng 127.0.0.1, không dùng "localhost": Windows thử IPv6 ::1 trước, mà Docker chỉ
    # bind 127.0.0.1 → mỗi kết nối chậm/treo (đo được 8s so với 0,04s).
    postgres_host: str = "127.0.0.1"
    postgres_connect_timeout: int = 10  # giây; DB chưa chạy thì báo lỗi thay vì treo
    postgres_port: int = 5432
    postgres_user: str = "tutor"
    postgres_password: SecretStr | None = None
    postgres_db: str = "ai_language_tutor"
    postgres_test_db: str = "ai_language_tutor_test"

    default_language_code: str = "en"

    # LLM (dùng chung, không chứa thông tin riêng của nhà cung cấp; key nằm ở module nhà cung cấp).
    llm_provider: str = "fake"  # an toàn mặc định: không gọi mạng, không tốn hạn mức
    llm_model_id: str = ""
    llm_fallback_model_ids: str = ""  # cách nhau bằng dấu phẩy; dùng khi model chính hết hạn mức
    llm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    llm_max_retries: int = Field(default=1, ge=0, le=3)  # ít, để tiết kiệm hạn mức gói miễn phí
    llm_max_output_tokens: int = Field(default=2048, ge=64, le=8192)  # 1024 cắt 19/93 câu trả lời (Tuần 7B)

    # Chat (quyết định Tuần 3, mục 4): gửi N lượt gần nhất; giới hạn độ dài mỗi tin người dùng.
    chat_history_turns: int = Field(default=10, ge=0, le=50)
    chat_max_message_chars: int = Field(default=2000, ge=1, le=10_000)
    # Tuần 8 (A2): tối đa số lần tự sinh lại khi câu trả lời bị cắt hoặc RAG thiếu trích dẫn (0 = tắt).
    chat_max_regenerations: int = Field(default=1, ge=0, le=2)
    # Tuần 9 (A1–A5, B1): gia sư v2 sau cờ cấu hình (đường đánh giá Tuần 7 giữ explain + frozen).
    tutor_v2_enabled: bool = True
    corpus_set: Literal["frozen", "extended"] = "frozen"
    # Trọng số lỗi lưu từ phân tích chat (thấp hơn trọng số bài tập 0,15–0,30 trong languages/en.yaml).
    chat_analysis_error_weight: float = Field(default=0.05, gt=0.0, le=0.14)
    # Tuần 8 (A4, A5, B3', B7'): bảo mật cookie, lưu giữ dữ liệu, mã mời, định dạng log.
    cookie_secure: bool | None = None  # None = tự bật True khi ENVIRONMENT=production
    data_retention_days: int = Field(default=30, ge=1, le=365)
    invite_required: bool = False  # B3': bật chế độ mã mời khi mở bản demo công khai
    invite_codes: str = ""  # danh sách mã mời dạng "MA" hoặc "MA:SO_LUOT" cách nhau bằng dấu phẩy
    invite_default_max_uses: int = Field(default=5, ge=1, le=10_000)  # số lượt mặc định khi mã mời không ghi ":SO_LUOT"
    allow_multi_worker: bool = False  # A6: chỉ cho phép WEB_CONCURRENCY > 1 ở production khi đặt tường minh true
    log_format: Literal["text", "json"] = "text"

    # Giới hạn tần suất (Tuần 3, Buổi 4). 0 = tắt giới hạn đó. Bộ đếm phút/IP nằm trong bộ nhớ
    # (chỉ đúng khi chạy MỘT tiến trình); giới hạn NGÀY đếm từ DB.
    chat_user_per_minute: int = Field(default=6, ge=0, le=1000)
    chat_user_per_day: int = Field(default=40, ge=0, le=100_000)
    chat_max_concurrent_per_user: int = Field(default=1, ge=1, le=10)
    # Ngưỡng TOÀN HỆ THỐNG (cả app dùng chung một key): gói free gemini-3.5-flash-lite 15 RPM →
    # mặc định 10 để chừa dư địa cho thử lại/model dự phòng. RPD chưa biết → mặc định tắt.
    llm_global_per_minute: int = Field(default=10, ge=0, le=100_000)
    llm_global_per_day: int = Field(default=0, ge=0, le=10_000_000)
    # Hết hạn mức NGÀY thật từ nhà cung cấp (sau khi đã thử cả model dự phòng): tạm khóa gọi LLM toàn hệ
    # thống trong bấy nhiêu giây (60–3600). 0 = như giới hạn theo phút (retry_after, tối đa 60s).
    llm_quota_cooldown_seconds: int = Field(default=900, ge=0, le=3600)

    @field_validator("llm_quota_cooldown_seconds")
    @classmethod
    def _quota_cooldown_range(cls, value: int) -> int:
        if 0 < value < 60:
            raise ValueError("LLM_QUOTA_COOLDOWN_SECONDS phải là 0 hoặc trong khoảng 60–3600")
        return value
    auth_login_fails_per_email: int = Field(default=5, ge=0, le=1000)
    auth_login_fails_per_ip: int = Field(default=20, ge=0, le=100_000)
    auth_login_window_seconds: int = Field(default=900, ge=60, le=86_400)
    auth_register_per_ip_per_hour: int = Field(default=10, ge=0, le=100_000)
    user_timezone: str = "Asia/Ho_Chi_Minh"  # ranh giới "ngày" cho giới hạn theo ngày
    # Số proxy tin cậy đứng trước app. 0 = KHÔNG tin X-Forwarded-For (dễ giả mạo), chỉ dùng IP kết nối.
    # Chỉ đặt > 0 khi triển khai sau reverse proxy mà mình kiểm soát (Tuần 8).
    trusted_proxy_count: int = Field(default=0, ge=0, le=5)

    # RAG (Tuần 4). Mặc định llm_only: bật dense/hybrid khi đã có Qdrant + index + model.
    rag_mode: Literal["llm_only", "dense", "hybrid"] = "llm_only"
    # Khi RAG đã bật (rag_mode khác llm_only) và người học không chọn chế độ: máy tự chọn theo câu hỏi (app/retrieval/auto.py).
    rag_auto: bool = True
    # Hiện ô chọn llm_only/dense/hybrid ở trang Gia sư để so sánh khi demo. Người học bình thường không cần thấy.
    rag_mode_picker: bool = False
    rag_top_k: int = Field(default=3, ge=1, le=10)
    rag_rrf_k: int = Field(default=60, ge=1, le=1000)  # hằng số k trong RRF
    rag_candidates: int = Field(default=20, ge=1, le=200)  # top-N mỗi nhánh trước khi hợp nhất RRF
    rag_index_keywords_vi: bool = False  # index_text có thêm keywords_vi (quyết định theo số đo dev)
    rag_filter_level: bool = False  # lọc theo trình độ: mặc định TẮT (đánh giá công bằng)
    embedding_model: str = "BAAI/bge-m3"
    embedding_model_revision: str = "5617a9f61b028005a4858fdac845db406aefb181"
    embedding_cache_dir: str = "models/hf"  # tương đối với thư mục gốc dự án; /models/ đã nằm trong .gitignore
    qdrant_url: str = "http://127.0.0.1:6333"
    # Tuần 5B — chỉ bật mặc định khi thỏa quy tắc quyết định trong experiments/README.md (B1).
    rag_query_rewrite: bool = False  # viết lại truy vấn sang từ khóa tiếng Anh bằng LLM trước khi truy xuất
    rag_min_confidence: float | None = Field(default=None, ge=0, le=1)  # ngưỡng điểm dense hạng 1; None = tắt
    # Bài tập (Tuần 5B)
    exercise_submit_per_minute: int = Field(default=10, ge=0, le=1000)
    exercise_submit_per_day: int = Field(default=200, ge=0, le=100_000)
    # Tuần 7B: số phản hồi 👍/👎 mỗi phút mỗi người (0 = tắt giới hạn).
    feedback_per_minute: int = Field(default=10, ge=0, le=1000)
    # Tuần 8 (A6): giới hạn tần suất tạo/nộp placement mỗi phút mỗi người (0 = tắt).
    placement_per_minute: int = Field(default=10, ge=0, le=1000)
    # Tuần 9 (Sửa nhanh 2): giới hạn tần suất lưu lỗi từ phân tích chat mỗi giờ mỗi người (0 = tắt).
    chat_analysis_save_per_hour: int = Field(default=30, ge=0, le=1000)
    # Tuần 10 (Phần A): từ vựng, chép chính tả, bài hôm nay, gói bài ngắn.
    vocab_default_daily_new: int = Field(default=5, ge=1, le=20)
    dictation_flag_hide_threshold: int = Field(default=2, ge=1, le=20)
    daily_plan_min_minutes: int = Field(default=5, ge=3, le=15)
    daily_plan_max_minutes: int = Field(default=10, ge=5, le=20)
    week10_action_per_minute: int = Field(default=60, ge=0, le=1000)
    # Tuần 11B: ẩn nội dung mở rộng Tuần 10 chưa duyệt (mặc định false; chỉ bật true trên máy dev).
    show_unreviewed_content: bool = False
    # Sau đăng ký – sản phẩm: bật true thì người học adult/teen được thấy nội dung Tuần 10 chưa duyệt (từ vựng, chép chính tả,
    # gói bài). Mặc định false: mọi nhóm tuổi chỉ thấy nội dung đã duyệt (trừ khi SHOW_UNREVIEWED_CONTENT=true).
    show_unreviewed_content_adults: bool = False
    # Tuần 11B (Hướng 2): tách cờ riêng cho ngân hàng bài tập cốt lõi đã qua validator.
    # Mặc định true trong giai đoạn chưa duyệt hết 162 bài; đặt false khi đã duyệt xong để chỉ phục vụ bài approved.
    show_unreviewed_exercises: bool = True
    # Sau đăng ký (Giai đoạn 2 – thay đổi sản phẩm, không thuộc thí nghiệm):
    # v1 = prompt gốc đóng băng (mặc định an toàn, luôn dùng cho eval); product_v2 = prompt trả lời tập trung.
    tutor_prompt_version: Literal["v1", "product_v2"] = "v1"
    exercise_admin_enabled: bool = False  # bật API duyệt bài tập (chỉ dùng trong console)
    # C0.3: email được duyệt bài, cách nhau dấu phẩy. Rỗng = không ai (kể cả khi cờ bật).
    exercise_admin_emails: str = ""
    # C0.5: ưu tiên bài chấm bằng quy tắc: auto (khi đã dùng > 70% LLM_GLOBAL_PER_DAY) | true | false
    exercise_prefer_rule_graded: Literal["auto", "true", "false"] = "auto"
    review_daily_cap: int = Field(default=15, ge=1, le=200)  # C2: số bài ôn tối đa mỗi ngày
    learner_context_in_tutor: bool = True  # C5: thêm hồ sơ người học ngắn vào prompt gia sư
    # Tuần 13 (sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm). Đường eval luôn ép tắt (scripts/eval_freeze.py).
    # A2: thẻ ngữ cảnh người học THAY khối C5 trong prompt gia sư khi bật.
    personalized_context: bool = False
    # B2: giáo viên ảo (hội thoại nhiều lượt, bản chữ); B1: nói chuyện tự do (luôn tắt với nhóm tuổi child).
    teacher_enabled: bool = True  # bật mặc định từ 2026-12-13 (chủ dự án quyết định); eval vẫn ép tắt
    teacher_free_topic: bool = False
    teacher_per_minute: int = Field(default=10, ge=0, le=1000)  # tạo phiên + gửi lượt, mỗi người mỗi phút (0 = tắt)
    # Tuần 13 – Lượt 2 (sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm). Bật mặc định từ 2026-12-13; đường eval luôn ép tắt.
    weakness_report_enabled: bool = True
    weekly_letter_enabled: bool = True
    adaptive_placement: bool = False
    report_per_minute: int = Field(default=30, ge=0, le=1000)
    exercise_independent_check: bool = True  # script sinh: LLM giải bài không kèm đáp án để đối chiếu
    # Tuần 16 (sau đăng ký — pilot Gia sư, docs/tuan-16/KE_HOACH_PILOT_GIA_SU.md). Đường eval luôn ép "off".
    # off = như cũ; split = chia 50/50 theo từng câu hỏi (cần TUTOR_PILOT_SALT); jev / control = ép một nhánh (chạy thử, dừng khẩn).
    tutor_pilot_jev: Literal["off", "split", "jev", "control"] = "off"
    tutor_pilot_salt: SecretStr | None = None
    qdrant_timeout_seconds: int = Field(default=5, ge=1, le=60)

    @model_validator(mode="after")
    def _pilot_needs_salt(self) -> "Settings":
        # Không có muối thì người vận hành đoán được nhánh của từng câu (băm công khai) → không cho khởi động ở chế độ split.
        salt = self.tutor_pilot_salt.get_secret_value().strip() if self.tutor_pilot_salt else ""
        if self.tutor_pilot_jev == "split" and len(salt) < 16:
            raise ValueError("TUTOR_PILOT_JEV=split cần TUTOR_PILOT_SALT (ít nhất 16 ký tự ngẫu nhiên)")
        return self

    @field_validator("rag_min_confidence", mode="before")
    @classmethod
    def _empty_means_off(cls, value: object) -> object:
        # .env.example để "RAG_MIN_CONFIDENCE=" (trống) = tắt; chuỗi rỗng không được làm backend không khởi động.
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("qdrant_url")
    @classmethod
    def _qdrant_ipv4(cls, value: str) -> str:
        # Như PostgreSQL: trên Windows "localhost" thử IPv6 ::1 trước, Docker chỉ mở IPv4 → mỗi lời gọi
        # chậm ~2 giây (đo được 2024 ms so với 5 ms). Đổi sang 127.0.0.1.
        return value.replace("://localhost:", "://127.0.0.1:").replace("://localhost/", "://127.0.0.1/")

    @property
    def exercise_admin_email_set(self) -> frozenset[str]:
        return frozenset(e.strip().lower() for e in self.exercise_admin_emails.split(",") if e.strip())

    @property
    def embedding_cache_path(self) -> Path:
        path = Path(self.embedding_cache_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @field_validator("user_timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"USER_TIMEZONE không hợp lệ: {value!r}") from exc
        return value

    def llm_fallback_model_id_list(self) -> list[str]:
        return [model.strip() for model in self.llm_fallback_model_ids.split(",") if model.strip()]

    # CORS: danh sách origin cách nhau bằng dấu phẩy. Để trống → development dùng
    # DEV_CORS_ORIGINS (Vite), môi trường khác tắt CORS.
    cors_origins: str = ""

    @field_validator("cors_origins")
    @classmethod
    def _no_wildcard_origin(cls, value: str) -> str:
        if "*" in value:
            raise ValueError("CORS_ORIGINS không được chứa '*'; liệt kê từng origin cụ thể")
        return value

    def effective_cors_origins(self) -> list[str]:
        configured = [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]
        if configured:
            return configured
        return list(DEV_CORS_ORIGINS) if self.environment == "development" else []

    # JWT: secret chỉ đọc từ .env; thuật toán cố định trong app.core.security.
    jwt_secret: SecretStr | None = None
    access_token_expire_minutes: int = Field(default=60, ge=1, le=24 * 60)

    @field_validator("jwt_secret")
    @classmethod
    def _secret_long_enough(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET phải dài ít nhất {MIN_JWT_SECRET_LENGTH} ký tự")
        return value

    def require_jwt_secret(self) -> str:
        if self.jwt_secret is None:
            raise RuntimeError("JWT_SECRET chưa được đặt trong .env")
        return self.jwt_secret.get_secret_value()

    def database_url(self, *, test: bool = False) -> URL:
        """URL SQLAlchemy; mật khẩu được escape đúng, không ghép chuỗi thủ công."""
        if self.postgres_password is None:
            raise RuntimeError("POSTGRES_PASSWORD chưa được đặt trong .env")
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_test_db if test else self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
