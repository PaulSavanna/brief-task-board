from __future__ import annotations

import re
import uuid
from collections import Counter

from backend.domain.entities import Task
from backend.domain.enums import TaskPriority, TaskStatus
from config.task_library import DEFAULT_TASKS, TASK_LIBRARY, TopicTemplate

WORD_PATTERN = re.compile(r"[\w-]+", flags=re.UNICODE)
SENTENCE_SPLIT_PATTERN = re.compile(r"[.!?\n]+")


class RuleBasedBoardGenerator:
    def generate_title(self, prompt: str) -> str:
        first_sentence = SENTENCE_SPLIT_PATTERN.split(prompt, maxsplit=1)[0]
        normalized = " ".join(first_sentence.split()).strip(" -,:;")
        return (normalized or "Новая доска проекта")[:120]

    def generate_tasks(self, prompt: str) -> tuple[Task, ...]:
        normalized_prompt = prompt.casefold()
        token_set = set(WORD_PATTERN.findall(normalized_prompt))

        ranked_templates = sorted(
            TASK_LIBRARY,
            key=lambda template: self._score_template(template, normalized_prompt, token_set),
            reverse=True,
        )
        matched_templates = [
            template
            for template in ranked_templates
            if self._score_template(template, normalized_prompt, token_set) > 0
        ]

        collected_items: list[tuple[str, TaskPriority, TaskStatus]] = []
        for template in matched_templates[:4]:
            collected_items.extend(template.items)

        if not collected_items:
            collected_items = list(DEFAULT_TASKS)

        deduplicated_items = self._deduplicate_items(collected_items)
        balanced_items = self._ensure_phase_coverage(deduplicated_items)

        return tuple(
            Task(
                task_id=uuid.uuid4().hex,
                title=title,
                priority=priority,
                status=status,
            )
            for title, priority, status in balanced_items[:12]
        )

    @staticmethod
    def _score_template(
        template: TopicTemplate, normalized_prompt: str, token_set: set[str]
    ) -> int:
        score = 0
        for keyword in template.keywords:
            keyword_cf = keyword.casefold()
            if keyword_cf in token_set:
                score += 3
            elif keyword_cf in normalized_prompt:
                score += 1
        return score

    @staticmethod
    def _deduplicate_items(
        items: list[tuple[str, TaskPriority, TaskStatus]],
    ) -> list[tuple[str, TaskPriority, TaskStatus]]:
        unique_items: list[tuple[str, TaskPriority, TaskStatus]] = []
        seen_titles: set[str] = set()

        for title, priority, status in items:
            if title in seen_titles:
                continue
            seen_titles.add(title)
            unique_items.append((title, priority, status))

        return unique_items

    @staticmethod
    def _ensure_phase_coverage(
        items: list[tuple[str, TaskPriority, TaskStatus]],
    ) -> list[tuple[str, TaskPriority, TaskStatus]]:
        status_counter = Counter(status for _, _, status in items)
        if status_counter.get(TaskStatus.idea, 0) == 0:
            items.insert(0, DEFAULT_TASKS[0])
        if status_counter.get(TaskStatus.build, 0) == 0:
            items.append(DEFAULT_TASKS[1])
        if status_counter.get(TaskStatus.review, 0) == 0:
            items.append(DEFAULT_TASKS[2])
        if status_counter.get(TaskStatus.done, 0) == 0:
            items.append(DEFAULT_TASKS[3])
        return items
