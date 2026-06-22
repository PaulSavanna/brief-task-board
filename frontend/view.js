import { COLUMN_CONFIG } from './constants.js';
import { getCurrentBoard, isBoardInteractionBlocked, state } from './store.js';

const elements = {
  alert: document.getElementById('alert'),
  announcement: document.getElementById('announcement'),
  boardContent: document.getElementById('boardContent'),
  boardCount: document.getElementById('boardCount'),
  boardEmptyState: document.getElementById('boardEmptyState'),
  boardsList: document.getElementById('boardsList'),
  boardPrompt: document.getElementById('boardPrompt'),
  boardTaskCount: document.getElementById('boardTaskCount'),
  boardTitle: document.getElementById('boardTitle'),
  boardUpdatedAt: document.getElementById('boardUpdatedAt'),
  boardSummary: document.getElementById('boardSummary'),
  connectionStatus: document.getElementById('connectionStatus'),
  generateButton: document.getElementById('generateButton'),
  kanbanBoard: document.getElementById('kanbanBoard'),
  promptInput: document.getElementById('promptInput'),
  taskFilterInput: document.getElementById('taskFilterInput'),
  priorityFilterSelect: document.getElementById('priorityFilterSelect'),
  activityList: document.getElementById('activityList'),
  activityCount: document.getElementById('activityCount'),
};

let currentCallbacks = {
  onMoveTask: async () => {},
  onSelectBoard: async () => {},
};

function formatTimestamp(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return '—';
  }
  return new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

function getColumnIndex(status) {
  return COLUMN_CONFIG.findIndex((column) => column.id === status);
}

function buildSummaryCard(label, value, detail = '') {
  const card = document.createElement('div');
  card.className = 'summary-card';

  const heading = document.createElement('span');
  heading.className = 'summary-label';
  heading.textContent = label;

  const metric = document.createElement('strong');
  metric.className = 'summary-value';
  metric.textContent = value;

  card.append(heading, metric);
  if (detail) {
    const caption = document.createElement('span');
    caption.className = 'summary-detail';
    caption.textContent = detail;
    card.append(caption);
  }
  return card;
}

function createButton({ label, className, disabled = false, title = '', onClick }) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = className;
  button.textContent = label;
  button.disabled = disabled;
  if (title) {
    button.title = title;
  }
  button.addEventListener('click', onClick);
  return button;
}

function buildTaskCard(task, { onMoveTask }) {
  const card = document.createElement('article');
  card.className = 'task-card';
  card.draggable = true;
  card.tabIndex = 0;
  card.setAttribute(
    'aria-label',
    `${task.title}. Статус: ${task.status}. Приоритет: ${task.priority}.`,
  );

  card.addEventListener('dragstart', (event) => {
    if (isBoardInteractionBlocked()) {
      event.preventDefault();
      return;
    }

    state.draggingTaskId = task.id;
    card.classList.add('dragging');
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', task.id);
  });

  card.addEventListener('dragend', () => {
    state.draggingTaskId = null;
    card.classList.remove('dragging');
    document.querySelectorAll('.column.drag-over').forEach((column) => {
      column.classList.remove('drag-over');
    });
  });

  card.addEventListener('keydown', (event) => {
    if (event.altKey && event.key === 'ArrowLeft') {
      const previousColumn = COLUMN_CONFIG[getColumnIndex(task.status) - 1];
      if (previousColumn) {
        event.preventDefault();
        void onMoveTask(task.id, previousColumn.id);
      }
    }
    if (event.altKey && event.key === 'ArrowRight') {
      const nextColumn = COLUMN_CONFIG[getColumnIndex(task.status) + 1];
      if (nextColumn) {
        event.preventDefault();
        void onMoveTask(task.id, nextColumn.id);
      }
    }
  });

  const title = document.createElement('div');
  title.className = 'task-title';
  title.textContent = task.title;

  const footer = document.createElement('div');
  footer.className = 'task-footer';

  const priorityPill = document.createElement('span');
  priorityPill.className = `pill ${task.priority}`;
  priorityPill.textContent = `Приоритет: ${task.priority}`;

  const actions = document.createElement('div');
  actions.className = 'task-actions';

  const currentIndex = getColumnIndex(task.status);
  const previousColumn = COLUMN_CONFIG[currentIndex - 1];
  const nextColumn = COLUMN_CONFIG[currentIndex + 1];

  actions.append(
    createButton({
      label: '←',
      className: 'move-button',
      disabled: !previousColumn || isBoardInteractionBlocked(),
      title: previousColumn
        ? `Переместить задачу в колонку «${previousColumn.title}»`
        : 'Задача уже в первой колонке',
      onClick: () => onMoveTask(task.id, previousColumn.id),
    }),
    createButton({
      label: '→',
      className: 'move-button',
      disabled: !nextColumn || isBoardInteractionBlocked(),
      title: nextColumn
        ? `Переместить задачу в колонку «${nextColumn.title}»`
        : 'Задача уже в последней колонке',
      onClick: () => onMoveTask(task.id, nextColumn.id),
    }),
  );

  footer.append(priorityPill, actions);
  card.append(title, footer);

  return card;
}

function buildColumn(column, tasks, { onMoveTask }) {
  const section = document.createElement('section');
  section.className = 'column';
  section.dataset.status = column.id;

  section.addEventListener('dragover', (event) => {
    if (isBoardInteractionBlocked()) {
      return;
    }
    event.preventDefault();
    section.classList.add('drag-over');
  });

  section.addEventListener('dragleave', () => {
    section.classList.remove('drag-over');
  });

  section.addEventListener('drop', async (event) => {
    event.preventDefault();
    section.classList.remove('drag-over');
    if (isBoardInteractionBlocked()) {
      return;
    }
    const taskId = event.dataTransfer.getData('text/plain') || state.draggingTaskId;
    if (taskId) {
      await onMoveTask(taskId, column.id);
    }
  });

  const header = document.createElement('div');
  header.className = 'column-header';

  const title = document.createElement('h3');
  title.className = 'column-title';
  title.textContent = column.title;

  const count = document.createElement('span');
  count.className = 'badge';
  count.textContent = String(tasks.length);

  header.append(title, count);
  section.append(header);

  const list = document.createElement('div');
  list.className = 'task-list';
  list.setAttribute('aria-label', `${column.title}: ${tasks.length} задач`);

  if (tasks.length === 0) {
    const emptyState = document.createElement('div');
    emptyState.className = 'empty-column';
    emptyState.textContent = 'Нет задач в этой фазе.';
    list.append(emptyState);
  } else {
    tasks.forEach((task) => list.append(buildTaskCard(task, { onMoveTask })));
  }

  section.append(list);
  return section;
}

function renderActivity(board) {
  elements.activityList.replaceChildren();
  const activity = Array.isArray(board?.activity) ? board.activity : [];
  elements.activityCount.textContent = String(activity.length);

  if (!board || activity.length === 0) {
    const emptyState = document.createElement('div');
    emptyState.className = 'empty-list';
    emptyState.textContent = 'Пока нет записей об изменениях.';
    elements.activityList.append(emptyState);
    return;
  }

  activity.forEach((entry) => {
    const item = document.createElement('article');
    item.className = 'activity-item';

    const title = document.createElement('div');
    title.className = 'activity-title';
    title.textContent = entry.task_title;

    const meta = document.createElement('div');
    meta.className = 'activity-meta';
    meta.textContent = `${entry.from_status} → ${entry.to_status} · ${formatTimestamp(entry.changed_at)}`;

    item.append(title, meta);
    elements.activityList.append(item);
  });
}

function renderSummary(board) {
  elements.boardSummary.replaceChildren();
  if (!board?.summary) {
    return;
  }

  const summary = board.summary;
  elements.boardSummary.append(
    buildSummaryCard('Всего задач', String(summary.total_tasks), `${summary.high_priority} высокого приоритета`),
    buildSummaryCard('Готово', String(summary.done), `${Math.round(summary.completed_ratio * 100)}% завершено`),
    buildSummaryCard('На проверке', String(summary.review), 'Задачи в проверке'),
    buildSummaryCard('Изменения', String(summary.recent_activity_count), 'Последние переходы статусов'),
  );
}

export function setStatusMessage(message) {
  elements.connectionStatus.textContent = message;
}

export function showAlert(message) {
  elements.alert.textContent = message;
  elements.alert.classList.remove('hidden');
}

export function clearAlert() {
  elements.alert.textContent = '';
  elements.alert.classList.add('hidden');
}

export function announce(message) {
  elements.announcement.textContent = '';
  window.requestAnimationFrame(() => {
    elements.announcement.textContent = message;
  });
}

export function updateFormState() {
  elements.generateButton.disabled = state.pending.creatingBoard || state.pending.refreshingBoards;
  elements.promptInput.disabled = state.pending.creatingBoard;
  elements.taskFilterInput.disabled = state.pending.syncingBoard;
  elements.priorityFilterSelect.disabled = state.pending.syncingBoard;
  elements.boardsList.setAttribute('aria-busy', String(state.pending.refreshingBoards));
  elements.kanbanBoard.setAttribute('aria-busy', String(state.pending.syncingBoard));
}

function renderBoardsList() {
  elements.boardCount.textContent = String(state.boards.length);
  elements.boardsList.replaceChildren();

  if (state.boards.length === 0) {
    const emptyState = document.createElement('div');
    emptyState.className = 'empty-list';
    emptyState.textContent = 'Пока нет сохранённых досок.';
    elements.boardsList.append(emptyState);
    return;
  }

  for (const board of state.boards) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `board-select-button${board.id === state.currentBoardId ? ' active' : ''}`;
    button.setAttribute('aria-pressed', String(board.id === state.currentBoardId));
    button.addEventListener('click', () => {
      void currentCallbacks.onSelectBoard(board.id);
    });

    const title = document.createElement('span');
    title.className = 'board-select-title';
    title.textContent = board.title;

    const meta = document.createElement('div');
    meta.className = 'board-select-meta';

    const taskCount = document.createElement('span');
    taskCount.textContent = `${board.summary?.total_tasks ?? board.tasks?.length ?? 0} задач`;

    const updated = document.createElement('span');
    updated.textContent = formatTimestamp(board.updated_at);

    meta.append(taskCount, updated);
    button.append(title, meta);
    elements.boardsList.append(button);
  }
}

function getFilteredTasks(board) {
  const search = state.taskFilter;
  const priorityFilter = state.priorityFilter;

  return board.tasks.filter((task) => {
    const searchMatch = !search || task.title.toLowerCase().includes(search);
    const priorityMatch = priorityFilter === 'all' || task.priority === priorityFilter;
    return searchMatch && priorityMatch;
  });
}

function renderBoardDetails(board, { onMoveTask }) {
  if (!board || !Array.isArray(board.tasks) || typeof board.prompt !== 'string') {
    elements.boardEmptyState.classList.remove('hidden');
    elements.boardContent.classList.add('hidden');
    elements.kanbanBoard.replaceChildren();
    elements.boardSummary.replaceChildren();
    renderActivity(null);
    return;
  }

  elements.boardEmptyState.classList.add('hidden');
  elements.boardContent.classList.remove('hidden');
  elements.boardTitle.textContent = board.title;
  elements.boardPrompt.textContent = board.prompt;
  elements.boardUpdatedAt.textContent = `Обновлено: ${formatTimestamp(board.updated_at)}`;
  elements.boardTaskCount.textContent = `${board.tasks.length} задач`;
  elements.kanbanBoard.replaceChildren();
  renderSummary(board);
  renderActivity(board);

  const tasks = getFilteredTasks(board);
  for (const column of COLUMN_CONFIG) {
    const columnTasks = tasks.filter((task) => task.status === column.id);
    elements.kanbanBoard.append(buildColumn(column, columnTasks, { onMoveTask }));
  }
}

export function render(callbacks) {
  currentCallbacks = callbacks;
  updateFormState();
  renderBoardsList();
  renderBoardDetails(getCurrentBoard(), callbacks);
}

export function getElements() {
  return elements;
}
