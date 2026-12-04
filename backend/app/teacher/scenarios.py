"""Tuần 13 (B1 — sau đăng ký): 5 kịch bản hội thoại cho giáo viên ảo. Dữ liệu thuần, 0 LLM.

Mỗi kịch bản khai báo: trình độ phù hợp, câu mở đầu cố định (không tốn lời gọi LLM), tối đa 3 mục tiêu mặc định
(từ vựng / cấu trúc), và danh sách từ nên dùng theo mức A1/A2/B1. Danh sách do Claude soạn — CHƯA DUYỆT.
Không dùng thương hiệu hay nhân vật có bản quyền; chỉ Bé Mèo, Rùa Bảo, Thỏ Bông.
"""
from __future__ import annotations

from dataclasses import dataclass

LEVELS = ("A1", "A2", "B1")
FREE_TOPIC_ID = "free_talk"


@dataclass(frozen=True)
class Goal:
    kind: str  # "vocab" | "structure"
    label_vi: str
    words: tuple[str, ...] = ()  # từ để khớp đơn giản trong câu người học (tóm tắt cuối phiên)
    code: str = ""  # mã lỗi taxonomy khi mục tiêu đến từ thẻ ngữ cảnh

    def to_dict(self) -> dict:
        return {"kind": self.kind, "label_vi": self.label_vi, "words": list(self.words), "code": self.code}


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    title_vi: str
    brief_en: str  # mô tả vai/tình huống cho prompt (tiếng Anh, không có dữ liệu người học)
    emoji: str
    levels: tuple[str, ...]
    opening_en: str
    opening_child_en: str
    goals: tuple[Goal, ...]
    words: dict  # level -> tuple[str, ...]

    def words_for(self, level: str) -> tuple[str, ...]:
        if level in self.words:
            return self.words[level]
        # Trình độ ngoài danh sách → dùng mức gần nhất có khai báo (thấp nhất nếu không rõ).
        return self.words[self.levels[0]] if self.levels else ()

    def suitable_for(self, level: str) -> bool:
        return level in self.levels


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        "introduce_yourself", "Giới thiệu bản thân", "Two new classmates meet and introduce themselves (no real personal data needed; "
        "the learner may invent a nickname).", "👋", ("A1", "A2", "B1"),
        "Hi! I'm your English teacher. What do you like to do after school?",
        "Hi! I'm Bé Mèo. What do you like to do after school?",
        (Goal("structure", "Dùng I am / I like", ("i am", "i'm", "i like")),
         Goal("vocab", "Nói về sở thích: like, play, read", ("like", "play", "read"))),
        {"A1": ("hello", "name", "like", "play", "read", "draw", "sing", "game", "book", "friend", "happy", "school", "favorite", "color", "animal"),
         "A2": ("hobby", "usually", "weekend", "enjoy", "music", "sport", "team", "because", "often", "free time"),
         "B1": ("interested in", "spend time", "recently", "describe", "personality", "dream", "goal", "practice")},
    ),
    Scenario(
        "ordering_food", "Gọi món", "The learner is a customer at a small family restaurant; the teacher is a friendly waiter.",
        "🍜", ("A1", "A2", "B1"),
        "Hello! Welcome to our restaurant. What would you like to eat today?",
        "Hello! I'm Bé Mèo, your waiter today. What would you like to eat?",
        (Goal("structure", "Dùng I would like / Can I have", ("would like", "i'd like", "can i have")),
         Goal("vocab", "Từ gọi món: please, water, rice", ("please", "water", "rice"))),
        {"A1": ("menu", "please", "thank you", "water", "rice", "noodles", "chicken", "juice", "bread", "egg", "milk", "want", "like"),
         "A2": ("would like", "order", "drink", "dessert", "spicy", "bill", "how much", "delicious", "soup", "salad"),
         "B1": ("recommend", "vegetarian", "allergic", "portion", "reservation", "receipt", "flavour", "ingredients")},
    ),
    Scenario(
        "at_school", "Ở trường", "The learner talks with a teacher about classes, subjects and the school day.", "🏫", ("A1", "A2", "B1"),
        "Good morning! Which subject do you like best at school?",
        "Good morning! I'm Bé Mèo. Which subject do you like best?",
        (Goal("vocab", "Tên môn học: English, math, art", ("english", "math", "art")),
         Goal("structure", "Thì hiện tại đơn: I have / We study", ("i have", "we study", "we have"))),
        {"A1": ("class", "teacher", "book", "pen", "math", "english", "art", "music", "lunch", "break", "classroom", "friend", "today"),
         "A2": ("subject", "homework", "timetable", "test", "library", "uniform", "difficult", "easy", "usually", "every day"),
         "B1": ("project", "presentation", "exam", "improve", "group work", "schedule", "deadline", "explain")},
    ),
    Scenario(
        "asking_directions", "Hỏi đường", "The learner is a visitor in a small town asking a local (the teacher) for directions to "
        "public places (park, library, bus stop).", "🧭", ("A1", "A2", "B1"),
        "Hello! You look a little lost. Where do you want to go?",
        "Hello! I'm Bé Mèo. Where do you want to go today?",
        (Goal("structure", "Hỏi Where is ...? / How can I get to ...?", ("where is", "how can i get")),
         Goal("vocab", "Từ chỉ hướng: left, right, straight", ("left", "right", "straight"))),
        {"A1": ("where", "left", "right", "straight", "park", "library", "bus stop", "near", "next to", "go", "street", "map"),
         "A2": ("turn", "corner", "opposite", "between", "crossroads", "how far", "walk", "minutes", "station", "behind"),
         "B1": ("directions", "traffic lights", "roundabout", "take the second", "on foot", "landmark", "get lost", "along")},
    ),
    Scenario(
        "family", "Gia đình", "The learner describes a family (real or imaginary; no real names needed) to a friendly teacher.",
        "🏡", ("A1", "A2", "B1"),
        "Hi! Let's talk about families. Who do you live with?",
        "Hi! I'm Bé Mèo. Who do you live with?",
        (Goal("vocab", "Thành viên gia đình: mother, father, sister", ("mother", "father", "sister", "brother")),
         Goal("structure", "Dùng has / have đúng ngôi", ("has", "have"))),
        {"A1": ("mother", "father", "sister", "brother", "baby", "grandma", "grandpa", "family", "home", "love", "cook", "big", "small"),
         "A2": ("parents", "cousin", "aunt", "uncle", "older", "younger", "together", "visit", "kind", "funny"),
         "B1": ("relatives", "get along with", "look after", "take after", "household", "responsible", "tradition", "celebrate")},
    ),
)

FREE_TOPIC = Scenario(
    FREE_TOPIC_ID, "Nói chuyện tự do", "A free, friendly everyday conversation chosen by the learner (school-safe topics only).",
    "💬", ("A1", "A2", "B1"),
    "Hi! What would you like to talk about today?", "Hi! What would you like to talk about today?",
    (Goal("structure", "Trả lời bằng câu đầy đủ", ()),),
    {"A1": ("like", "want", "go", "see", "today", "fun"), "A2": ("because", "usually", "favourite"), "B1": ("opinion", "experience")},
)

BY_ID = {s.scenario_id: s for s in SCENARIOS}

# Vai cố định (chống đảo vai) + các bước tiến của hội thoại (giáo viên đi tiếp từng bước, không hỏi lặp).
GUIDES: dict[str, tuple[str, tuple[str, ...]]] = {
    "introduce_yourself": ("You are a friendly new classmate. The learner introduces themself to you (a nickname is fine).",
                           ("hobbies after school", "favourite food or colour", "a favourite animal or game", "what they do at weekends",
                            "something they want to learn")),
    "ordering_food": ("You are the waiter. The learner is the customer who orders. You never order food yourself.",
                      ("main dish", "drink", "size or taste (spicy, big, small)", "dessert or anything else", "the bill and paying")),
    "at_school": ("You are a kind teacher. The learner is a student talking about their school day.",
                  ("favourite subject and why", "what they do in that class", "school timetable or break time",
                   "friends at school", "homework or a test")),
    "asking_directions": ("You are a local person in the town. The learner is the visitor who asks YOU the way. You give directions; "
                          "you never ask the learner for directions.",
                          ("which place the learner wants", "give simple directions (straight, left, right)",
                           "how far or how many minutes", "a landmark near the place", "check the learner understood the way")),
    "family": ("You are a friendly teacher. The learner talks about a family (real or imaginary).",
               ("who lives with them", "what one family member looks like or likes", "what the family does together",
                "jobs or daily activities", "a weekend or holiday with the family")),
    FREE_TOPIC_ID: ("You are a friendly conversation partner.", ("the learner's chosen topic", "details", "opinions", "experiences")),
}


def guide_for(scenario_id: str) -> tuple[str, tuple[str, ...]]:
    return GUIDES.get(scenario_id, GUIDES[FREE_TOPIC_ID])


def available_scenarios(*, free_topic_enabled: bool, age_group: str) -> tuple[Scenario, ...]:
    """Chế độ tự do chỉ khi cờ TEACHER_FREE_TOPIC bật VÀ người học không thuộc nhóm child."""
    if free_topic_enabled and age_group != "child":
        return (*SCENARIOS, FREE_TOPIC)
    return SCENARIOS


def get_scenario(scenario_id: str, *, free_topic_enabled: bool, age_group: str) -> Scenario | None:
    return next((s for s in available_scenarios(free_topic_enabled=free_topic_enabled, age_group=age_group)
                 if s.scenario_id == scenario_id), None)
