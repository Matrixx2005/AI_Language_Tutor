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


# Lượt 3: câu hỏi SOẠN SẴN cho từng bước (dùng khi LLM vẫn không có câu hỏi hợp lệ sau 1 lần sinh lại).
# Phần tử 0 ứng với câu mở đầu; tiếng Anh đơn giản (A1–A2), không hỏi thông tin cá nhân. Do Claude soạn — CHƯA DUYỆT.
# scenario_id -> (câu hỏi người lớn/teen, câu hỏi child)
STEP_QUESTIONS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "introduce_yourself": (
        ("What do you like to do after class?", "What is your favourite food or colour?", "Which animal or game do you like?",
         "What do you usually do at the weekend?", "What do you want to learn next?"),
        ("What do you like to do after class?", "What is your favourite colour?", "Which animal do you like?",
         "What do you do at the weekend?", "What do you want to learn?"),
    ),
    "ordering_food": (
        ("What would you like to eat today?", "What would you like to drink?", "Do you want it spicy or not spicy?",
         "Would you like a dessert?", "Are you ready for the bill?"),
        ("What would you like to eat?", "What do you want to drink?", "Do you want a big bowl or a small bowl?",
         "Do you want some fruit after that?", "Are you happy with your food?"),
    ),
    "at_school": (
        ("Which subject do you like best?", "What do you do in that class?", "What do you do at break time?",
         "Who do you sit with in class?", "Do you have homework or a test this week?"),
        ("Which subject do you like best?", "What do you do in that class?", "What do you play at break time?",
         "Who is your friend in class?", "Do you like homework?"),
    ),
    "asking_directions": (
        ("Where do you want to go?", "Can you see the big street on the map?", "Is ten minutes on foot OK for you?",
         "Do you see the tall tree near the place?", "Can you tell me the way back in your own words?"),
        ("Where do you want to go today?", "Can you see the big street?", "Do you want to walk there?",
         "Do you see the big tree?", "Can you show me the way with your hand?"),
    ),
    "family": (
        ("Who do you live with?", "What does one person in your family like?", "What does your family do together?",
         "What does your family do every day?", "What do you do with your family at the weekend?"),
        ("Who do you live with?", "What does your mother or father like?", "What do you play together?",
         "Who cooks in your family?", "What do you do at the weekend?"),
    ),
    FREE_TOPIC_ID: (
        ("What would you like to talk about today?", "Can you tell me more about it?", "What do you think about it?",
         "Have you done it before?"),
        ("What do you want to talk about?", "Can you tell me more?", "Do you like it?", "Is it fun?"),
    ),
}
# Hết bước → câu kết thúc nhẹ (thử lần lượt câu chưa hỏi; nếu đều đã hỏi thì dùng câu đầu).
CLOSING_QUESTIONS: tuple[str, ...] = ("Do you want to try again?", "Do you want to say one more sentence?",
                                      "Shall we practise this one more time?")


# Lượt 5 (H5): "ô thông tin" của từng kịch bản — người học đã nói rồi thì giáo viên không hỏi lại. Do Claude soạn — CHƯA DUYỆT.
# `keywords` lấy từ danh sách từ của kịch bản (Scenario.words) cùng vài đồ uống/món tráng miệng rất phổ biến; không có ô nào
# về thông tin cá nhân (tên thật, tuổi, địa chỉ, trường...). Kịch bản không có ô phù hợp thì không khai báo (nói chuyện tự do).
@dataclass(frozen=True)
class Slot:
    name: str
    keywords: tuple[str, ...]  # từ người học nói ra → ô đã có thông tin
    topics: tuple[str, ...]  # từ/cụm trong câu hỏi của giáo viên → đang hỏi ô này
    options_are_topics: bool = False  # hỏi một lựa chọn KHÁC trong keywords ("Would you like water?") cũng là hỏi lại ô này
    options_in_models: bool = False  # như trên nhưng chỉ xét câu mẫu ("I would like some rice" khi đã gọi mì)
    from_questions: bool = False  # người học trả lời ô này bằng câu hỏi (hỏi đường: "Where is the library?")


SLOTS: dict[str, tuple[Slot, ...]] = {
    "introduce_yourself": (
        Slot("hobby", ("hobby", "play", "read", "draw", "sing", "music", "sport"), ("like to do", "hobby", "free time")),
        Slot("colour", ("color", "colour"), ("color", "colour")),
        Slot("animal", ("animal",), ("animal",)),
        Slot("weekend", ("weekend",), ("weekend",)),
    ),
    "ordering_food": (
        Slot("drink", ("apple juice", "orange juice", "juice", "water", "tea", "milk", "coffee"),
             ("drink", "beverage", "thirsty"), options_are_topics=True),
        Slot("food", ("chicken noodles", "chicken rice", "chicken soup", "noodle soup", "noodles", "rice", "chicken", "soup",
                      "salad", "bread", "egg"), ("to eat", "main dish", "like to order", "what food", "which food"),
             options_in_models=True),
        Slot("dessert", ("ice cream", "dessert", "fruit", "cake"), ("dessert", "ice cream", "fruit")),
        Slot("payment", ("bill", "pay", "cash", "card"), ("for the bill", "want the bill", "like the bill", "have the bill")),
    ),
    "at_school": (
        Slot("subject", ("math", "english", "art", "music"), ("which subject", "what subject", "favourite subject", "favorite subject")),
        Slot("break", ("break", "lunch"), ("break time", "lunch time")),
        Slot("homework", ("homework", "test"), ("have homework", "like homework", "have a test")),
    ),
    "asking_directions": (
        Slot("place", ("park", "library", "bus stop", "station"),
             ("want to go", "are you going", "looking for", "which place", "what place"), from_questions=True),
        Slot("walking", ("walk", "on foot"), ("on foot", "to walk")),
    ),
    "family": (
        Slot("members", ("mother", "father", "sister", "brother", "grandma", "grandpa", "parents", "cousin", "aunt", "uncle"),
             ("live with", "who is in", "who else")),
        Slot("cooking", ("cook",), ("who cooks",)),
        Slot("together", ("together", "visit"), ("together",)),
    ),
}


# Ô tương ứng với từng bước trong GUIDES (cùng thứ tự; None = bước không gắn ô): ô đã nói thì bỏ bước đó khỏi prompt.
STEP_SLOTS: dict[str, tuple[str | None, ...]] = {
    "introduce_yourself": ("hobby", "colour", "animal", "weekend", None),
    "ordering_food": ("food", "drink", None, "dessert", "payment"),
    "at_school": ("subject", None, "break", None, "homework"),
    "asking_directions": ("place", None, None, None, None),
    "family": ("members", None, "together", None, None),
}


# Lượt 7: câu trả lời SOẠN SẴN khi người học hỏi mà giáo viên không trả lời. Do Claude soạn — CHƯA DUYỆT.
# scenario_id -> {loại câu hỏi: câu trả lời}; loại câu hỏi và dấu hiệu "đã trả lời" ở logic.QUESTION_KINDS.
PREPARED_ANSWERS: dict[str, dict[str, str]] = {
    "ordering_food": {"price": "It is five dollars.", "dessert_options": "We have ice cream and fruit.",
                      "drink_options": "We have juice, water and tea.", "food_options": "We have noodles, rice and soup."},
    "asking_directions": {"distance": "It is about ten minutes on foot.", "way": "Go straight, then turn left."},
}


def remaining_steps(scenario_id: str, covered) -> tuple[str, ...]:
    """Các bước hội thoại còn lại sau khi bỏ bước thuộc ô người học đã nói."""
    steps = guide_for(scenario_id)[1]
    owners = STEP_SLOTS.get(scenario_id, (None,) * len(steps))
    return tuple(step for step, slot in zip(steps, owners, strict=True) if slot is None or slot not in covered)


def slots_for(scenario_id: str) -> tuple[Slot, ...]:
    return SLOTS.get(scenario_id, ())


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
