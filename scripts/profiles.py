"""Defaults for untemplated documents. A supplied template always takes precedence."""
# Sizes in PDF points. These flag review candidates, not institutional requirements.
PROFILES = {
    "lecture": {"title": 17, "heading": 13, "body": 10, "caption": 9, "cell": 9},
    "paper": {"title": 16, "heading": 13, "body": 11, "caption": 9, "cell": 9},
    "lab": {"title": 16, "heading": 13, "body": 10.5, "caption": 9, "cell": 9},
    "defense": {"title": 28, "heading": 24, "body": 18, "caption": 12, "cell": 16},
}


def apply_profile(draft, suffix=None):
    role = draft.get("profile")
    if role is None:
        return
    if not isinstance(role, str) or role not in PROFILES:
        raise ValueError("profile 请选择 lecture、paper、lab 或 defense")
    if suffix and suffix not in ((".pptx",) if role == "defense" else (".docx",)):
        raise ValueError("此版面需要相应的可编辑格式。网页讲义请用 series.py")
    if role == "defense":
        if draft.setdefault("slide_mode", "talk") != "talk":
            raise ValueError("答辩版请提供可投影的判断和单独的讲者备注")
    else:
        expected = "lesson" if role == "lecture" else "report"
        if draft.setdefault("kind", expected) != expected:
            raise ValueError("请核对材料类型和版面选择")
