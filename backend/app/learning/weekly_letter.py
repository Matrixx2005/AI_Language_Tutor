"""Tuần 13 – Lượt 2 (C2 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm):
Thư bạn đồng hành hằng tuần (Bé Mèo / Rùa Bảo / Thỏ Bông).

Hàm thuần: KHÔNG DB, KHÔNG HTTP, KHÔNG LLM, tất định 100%.
- Giọng bạn đồng hành: chỉ Bé Mèo, Rùa Bảo, Thỏ Bông (mặc định Bé Mèo); không dùng nhân vật bản quyền hay tên tự do.
- Xoay vòng mẫu theo băm tất định `(user_id, số tuần ISO)` để tuần kế tiếp không lặp cùng mẫu.
- Nội dung tối đa 80 từ; chỉ dùng con số thật từ dữ liệu truyền vào (`active_days_7d`, `total_exercises_7d`), không bịa số.
- Không có hoạt động trong tuần: động viên nhẹ nhàng, KHÔNG đếm số ngày nghỉ, KHÔNG gây áp lực.
- Nhóm tuổi `child`: câu ngắn, không nhắc điểm yếu, không dùng từ "sai", "kém", "yếu", chỉ điều tích cực + 1 việc tiếp theo.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.i18n import localize
from app.learning.weakness_report import TrendComparison, WeaknessItem

MAX_WORDS_ADULT = 80
MAX_WORDS_CHILD = 55

ALLOWED_BUDDY_NAMES: dict[str, str] = {
    "dino": "Bé Mèo",
    "turtle": "Rùa Bảo",
    "bunny": "Thỏ Bông",
}

# Mẫu mở đầu theo nhân vật (3 mẫu xoay vòng để không lặp giữa các tuần liên tiếp). Không chứa chữ số nào.
_GREETINGS_ADULT: dict[str, tuple[str, str, str]] = {
    "Bé Mèo": (
        "Chào bạn, Bé Mèo ghé thăm đầu tuần đây!",
        "Meo meo, Bé Mèo gửi thư nhỏ cho bạn nè!",
        "Bạn ơi, Bé Mèo mang tin vui tuần qua tới đây!",
    ),
    "Rùa Bảo": (
        "Chào bạn, Rùa Bảo chậm rãi điểm lại tuần qua cùng bạn nhé!",
        "Bạn ơi, Rùa Bảo gửi đôi dòng tổng kết nhịp học bền bỉ nè!",
        "Chào tuần mới, Rùa Bảo rất vui được đồng hành từng bước cùng bạn!",
    ),
    "Thỏ Bông": (
        "Chào bạn, Thỏ Bông nhảy chân sáo mang thư tuần mới tới nè!",
        "Bạn ơi, Thỏ Bông gửi lời chào tươi tắn cho tuần học mới!",
        "Chào ngày mới, Thỏ Bông điểm lại hành trình tuần qua cùng bạn nhé!",
    ),
}

_GREETINGS_CHILD: dict[str, tuple[str, str, str]] = {
    "Bé Mèo": (
        "Chào bé, Bé Mèo đây nè!",
        "Meo meo, Bé Mèo khen bé chăm ngoan!",
        "Bé ơi, Bé Mèo gửi thư tuần mới nè!",
    ),
    "Rùa Bảo": (
        "Chào bé, Rùa Bảo tới thăm bé đây!",
        "Bé ơi, Rùa Bảo rất vui đi học cùng bé!",
        "Chào tuần mới, Rùa Bảo khen bé kiên trì nhé!",
    ),
    "Thỏ Bông": (
        "Chào bé, Thỏ Bông vẫy tai chào bé nè!",
        "Bé ơi, Thỏ Bông mang niềm vui tuần mới tới đây!",
        "Chào ngày mới, Thỏ Bông thích học cùng bé lắm!",
    ),
}

# Mẫu khi tuần qua KHÔNG có hoạt động (0 chữ số -> không bao giờ đếm số ngày nghỉ hay gây áp lực).
_INACTIVE_ADULT: dict[str, tuple[str, str, str]] = {
    "Bé Mèo": (
        "Chào bạn, Bé Mèo vẫn luôn chờ bạn quay lại bất cứ lúc nào rảnh nhé. Hôm nay mình khởi động nhẹ bằng một bài ngắn trên trang Học nha!",
        "Meo meo, tuần vừa rồi chắc bạn bận rộn lắm. Khi nào thoải mái, Bé Mèo mời bạn mở một bài thật gọn để lấy lại nhịp nhé!",
        "Bạn ơi, học ngôn ngữ cứ thong thả từng chút một thôi. Bé Mèo để sẵn một bài khởi động nhẹ nhàng cho bạn rồi nè!",
    ),
    "Rùa Bảo": (
        "Chào bạn, Rùa Bảo hiểu có những tuần thật nhiều việc. Đi chậm mà chắc vẫn tuyệt lắm, hôm nay mình làm thử một bài ngắn nhé!",
        "Bạn ơi, nghỉ ngơi xong mình lại tiếp tục hành trình thôi. Rùa Bảo chọn sẵn một bài vừa sức để bạn bắt đầu lại thật êm nhé!",
        "Chào tuần mới, Rùa Bảo luôn sẵn sàng đồng hành khi bạn có thời gian. Mình mở trang Học làm nhẹ một bài nhé!",
    ),
    "Thỏ Bông": (
        "Chào bạn, Thỏ Bông gửi lời hỏi thăm dịu dàng tới bạn nè. Lúc nào thư thả, mình cùng làm một bài ngắn cho vui nhé!",
        "Bạn ơi, mỗi bước nhỏ đều đáng quý cả. Hôm nay Thỏ Bông rủ bạn ghé trang Học khởi động nhẹ nhàng nha!",
        "Chào ngày mới, Thỏ Bông luôn ở đây cổ vũ bạn. Mình dành vài phút mở một bài thật dễ chịu hôm nay nhé!",
    ),
}

_INACTIVE_CHILD: dict[str, tuple[str, str, str]] = {
    "Bé Mèo": (
        "Chào bé, Bé Mèo nhớ bé lắm! Hôm nay mình cùng chơi một bài học ngắn thật vui nhé!",
        "Meo meo, khi nào bé sẵn sàng, Bé Mèo cùng bé khám phá một bài mới thật dễ nhé!",
        "Bé ơi, hôm nay Bé Mèo có bài học thú vị chờ bé mở ra cùng xem nè!",
    ),
    "Rùa Bảo": (
        "Chào bé, Rùa Bảo chờ bé cùng đi từng bước nhỏ hôm nay nhé! Mình mở một bài thật vui nha!",
        "Bé ơi, thong thả học từng chút rất giỏi đó! Hôm nay Rùa Bảo mời bé làm một bài ngắn nhé!",
        "Chào tuần mới, Rùa Bảo rủ bé ghé góc học tập khám phá điều mới nha!",
    ),
    "Thỏ Bông": (
        "Chào bé, Thỏ Bông vẫy tai đón bé quay lại nè! Mình cùng làm một bài thật vui hôm nay nhé!",
        "Bé ơi, lúc nào rảnh mình cùng Thỏ Bông mở một bài học dễ thương nha!",
        "Chào ngày mới, Thỏ Bông để sẵn một bài học nhỏ thật vui cho bé rồi đó!",
    ),
}


@dataclass(frozen=True)
class WeeklyLetter:
    buddy_kind: str
    buddy_name: str
    age_group: str
    iso_year: int
    iso_week: int
    local_date: str
    template_index: int
    has_activity: bool
    active_days_7d: int
    total_exercises_7d: int
    trend_status: str
    trend_label_vi: str
    title_vi: str
    body_vi: str
    word_count: int
    next_label_vi: str
    next_path: str

    def to_dict(self) -> dict:
        return {
            "buddy_kind": self.buddy_kind,
            "buddy_name": self.buddy_name,
            "age_group": self.age_group,
            "iso_year": self.iso_year,
            "iso_week": self.iso_week,
            "iso_week_key": f"{self.iso_year}-W{self.iso_week:02d}",
            "local_date": self.local_date,
            "template_index": self.template_index,
            "has_activity": self.has_activity,
            "active_days_7d": self.active_days_7d,
            "total_exercises_7d": self.total_exercises_7d,
            "trend_status": self.trend_status,
            "trend_label_vi": self.trend_label_vi,
            "title_vi": self.title_vi,
            "body_vi": self.body_vi,
            "word_count": self.word_count,
            "next_label_vi": self.next_label_vi,
            "next_path": self.next_path,
        }


def resolve_buddy(profile: object | None) -> tuple[str, str]:
    kind = str(getattr(profile, "buddy_kind", "") or "") if profile is not None else ""
    if kind not in ALLOWED_BUDDY_NAMES:
        kind = "dino"
    # Chỉ dùng đúng 3 nhân vật gốc (Bé Mèo, Rùa Bảo, Thỏ Bông), không bao giờ lấy tên tự do hay thương hiệu ngoài
    return kind, ALLOWED_BUDDY_NAMES[kind]


def select_template_index(user_id: object, iso_year: int, iso_week: int, pool_size: int = 3) -> int:
    """Chọn mẫu tất định theo (user_id, tuần ISO) sao cho hai tuần liên tiếp luôn đổi sang mẫu khác."""
    if pool_size <= 1:
        return 0
    digest = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()
    user_offset = int(digest[:12], 16)
    linear_week = int(iso_year) * 53 + int(iso_week)
    return (user_offset + linear_week) % pool_size


def _trim_to_max_words(text: str, max_words: int) -> str:
    words = localize(text).split()  # dịch TRƯỚC khi cắt: câu bị cắt dở không còn khớp bảng dịch
    if len(words) <= max_words:
        return " ".join(words)
    clipped = " ".join(words[:max_words]).rstrip(",;:")
    if clipped and clipped[-1] not in ".!?":
        clipped += "."
    return clipped


def build_weekly_letter(
    *,
    user_id: object,
    profile: object | None,
    active_days_7d: int,
    total_exercises_7d: int,
    trend_14d: TrendComparison,
    top_weakness: WeaknessItem | None = None,
    recommended_lesson_id: str | None = None,
    recommended_lesson_title: str | None = None,
    now: datetime,
    timezone: str = "Asia/Ho_Chi_Minh",
) -> WeeklyLetter:
    """Dựng thư hằng tuần tất định (0 DB, 0 HTTP, 0 LLM), tối đa 80 từ, chỉ dùng con số thật."""
    kind, buddy_name = resolve_buddy(profile)
    raw_age = str(getattr(profile, "age_group", "") or "") if profile is not None else ""
    age = raw_age if raw_age in ("child", "teen", "adult") else "adult"

    local_dt = now.astimezone(ZoneInfo(timezone))
    iso_year, iso_week, _ = local_dt.isocalendar()
    local_date = local_dt.date().isoformat()

    days = max(0, min(7, int(active_days_7d)))
    exercises = max(0, int(total_exercises_7d))
    has_activity = days > 0 or exercises > 0
    idx = select_template_index(user_id, iso_year, iso_week, pool_size=3)
    title_vi = f"Thư tuần từ {buddy_name}"

    if not has_activity:
        pool = _INACTIVE_CHILD[buddy_name] if age == "child" else _INACTIVE_ADULT[buddy_name]
        body_vi = pool[idx]
        max_w = MAX_WORDS_CHILD if age == "child" else MAX_WORDS_ADULT
        body_vi = _trim_to_max_words(body_vi, max_w)
        return WeeklyLetter(
            buddy_kind=kind,
            buddy_name=buddy_name,
            age_group=age,
            iso_year=iso_year,
            iso_week=iso_week,
            local_date=local_date,
            template_index=idx,
            has_activity=False,
            active_days_7d=0,
            total_exercises_7d=0,
            trend_status=trend_14d.status,
            trend_label_vi=trend_14d.label_vi,
            title_vi=title_vi,
            body_vi=body_vi,
            word_count=len(body_vi.split()),
            next_label_vi="Khởi động nhẹ hôm nay",
            next_path="/learn",
        )

    if age == "child":
        greeting = _GREETINGS_CHILD[buddy_name][idx]
        stats_line = f"Tuần qua bé đã học {days} ngày và hoàn thành {exercises} bài tập thật đáng khen."
        progress_line = (
            "Bé đang tiến bộ đều đặn hơn đợt trước rồi đó!"
            if trend_14d.status == "improving"
            else "Mỗi ngày một chút giúp bé nhớ từ lâu hơn thật vui!"
        )
        if recommended_lesson_id:
            next_path = f"/learn?topic={recommended_lesson_id}"
            next_line = "Tiếp theo, mình cùng khám phá bài học mới trên đường xếp khối nhé!"
            next_label = "Học bài tiếp theo"
        else:
            next_path = "/learn"
            next_line = "Tiếp theo, mình cùng mở thêm một bài vui hôm nay nhé!"
            next_label = "Cùng học tiếp nhé"
        body_vi = _trim_to_max_words(f"{greeting} {stats_line} {progress_line} {next_line}", MAX_WORDS_CHILD)
        return WeeklyLetter(
            buddy_kind=kind,
            buddy_name=buddy_name,
            age_group=age,
            iso_year=iso_year,
            iso_week=iso_week,
            local_date=local_date,
            template_index=idx,
            has_activity=True,
            active_days_7d=days,
            total_exercises_7d=exercises,
            trend_status=trend_14d.status,
            trend_label_vi=trend_14d.label_vi,
            title_vi=title_vi,
            body_vi=body_vi,
            word_count=len(body_vi.split()),
            next_label_vi=next_label,
            next_path=next_path,
        )

    # Nhóm teen / adult: tối đa 80 từ; chỉ nêu điều tiến bộ khi đủ dữ liệu theo quy tắc C1 (`improving`)
    greeting = _GREETINGS_ADULT[buddy_name][idx]
    stats_line = f"Trong tuần qua, bạn đã duy trì {days} ngày học và làm {exercises} bài luyện."
    parts = [greeting, stats_line]
    if trend_14d.status == "improving":
        parts.append("So với hai tuần trước, các điểm vấp của bạn đã giảm và tiến bộ rõ rệt.")

    if top_weakness is not None:
        next_path = top_weakness.practice_path
        next_label = "Luyện gói câu ngắn"
        parts.append(f"Bước tiếp theo, mình ôn nhẹ phần {top_weakness.name_vi.lower()} (gợi ý) nhé!")
    elif recommended_lesson_id:
        next_path = f"/learn?topic={recommended_lesson_id}"
        next_label = "Mở bài gợi ý"
        lesson_hint = f" {recommended_lesson_title}" if recommended_lesson_title else ""
        parts.append(f"Bước tiếp theo, bạn thử xem tiếp bài{lesson_hint} trên lộ trình nhé!")
    else:
        next_path = "/learn"
        next_label = "Tiếp tục học hôm nay"
        parts.append("Bước tiếp theo, bạn ghé trang Học làm một phiên ngắn giữ nhịp nhé!")

    body_vi = _trim_to_max_words(" ".join(parts), MAX_WORDS_ADULT)
    return WeeklyLetter(
        buddy_kind=kind,
        buddy_name=buddy_name,
        age_group=age,
        iso_year=iso_year,
        iso_week=iso_week,
        local_date=local_date,
        template_index=idx,
        has_activity=True,
        active_days_7d=days,
        total_exercises_7d=exercises,
        trend_status=trend_14d.status,
        trend_label_vi=trend_14d.label_vi,
        title_vi=title_vi,
        body_vi=body_vi,
        word_count=len(body_vi.split()),
        next_label_vi=next_label,
        next_path=next_path,
    )
