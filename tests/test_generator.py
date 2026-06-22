from backend.models.board import TaskStatus
from backend.services.board_generator import RuleBasedBoardGenerator


def test_generator_produces_balanced_tasks_for_unknown_prompt():
    generator = RuleBasedBoardGenerator()

    tasks = generator.generate_tasks("Нужно придумать workflow для нового внутреннего инструмента")
    statuses = {task.status for task in tasks}

    assert len(tasks) >= 4
    assert {TaskStatus.idea, TaskStatus.build, TaskStatus.review, TaskStatus.done}.issubset(
        statuses
    )


def test_generator_uses_prompt_sentence_as_title():
    generator = RuleBasedBoardGenerator()

    title = generator.generate_title("Нужно запустить лендинг. Потом подключить аналитику.")

    assert title == "Нужно запустить лендинг"
