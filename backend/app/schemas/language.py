from pydantic import BaseModel


class LevelRead(BaseModel):
    code: str
    display_name: str
    display_name_vi: str


class ErrorTypeRead(BaseModel):
    id: str
    name_vi: str
    description_vi: str
    topics: list[str]
    example_wrong: str
    example_right: str


class LessonRead(BaseModel):
    document_id: str
    title: str
    level: str


class LanguageRead(BaseModel):
    """Thông tin công khai của một ngôn ngữ (không gồm ngưỡng placement)."""

    language_code: str
    display_name: str
    display_name_vi: str
    levels: list[LevelRead]
    # Tuần 7A: cấu hình công khai cho giao diện (tên loại lỗi, tiêu đề bài học) — không có dữ liệu người dùng.
    error_types: list[ErrorTypeRead] = []
    lessons: list[LessonRead] = []
