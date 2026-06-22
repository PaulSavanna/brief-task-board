from enum import StrEnum


class TaskPriority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class TaskStatus(StrEnum):
    idea = "idea"
    build = "build"
    review = "review"
    done = "done"
