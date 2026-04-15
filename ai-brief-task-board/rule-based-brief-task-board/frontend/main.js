import { api, ApiError } from './api.js';
import { DEFAULT_STATUS_MESSAGE, ERROR_CODES } from './constants.js';
import {
  cloneState,
  getCurrentBoard,
  replaceBoards,
  restoreCurrentBoardId,
  setCurrentBoardId,
  setPending,
  setPriorityFilter,
  setStatusMessage,
  setTaskFilter,
  syncCurrentBoardSelection,
  upsertBoard,
} from './store.js';
import {
  announce,
  clearAlert,
  getElements,
  render,
  setStatusMessage as renderStatusMessage,
  showAlert,
} from './view.js';

const elements = getElements();

function updateStatus(message = DEFAULT_STATUS_MESSAGE) {
  setStatusMessage(message);
  renderStatusMessage(message);
}

function boardHasDetails(board) {
  return Array.isArray(board?.tasks) && typeof board?.prompt === 'string';
}

async function loadBoards({ preserveAlert = false } = {}) {
  setPending('refreshingBoards', true);
  updateStatus('Загружаю доски…');
  try {
    const data = await api.listBoards();
    replaceBoards(Array.isArray(data.items) ? data.items : []);
    syncCurrentBoardSelection();

    const currentBoard = getCurrentBoard();
    if (currentBoard && !boardHasDetails(currentBoard)) {
      await loadBoardById(currentBoard.id, { preserveAlert: true });
    }

    if (!preserveAlert) {
      clearAlert();
    }
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  } catch (error) {
    showAlert(error.message);
  } finally {
    setPending('refreshingBoards', false);
    updateStatus();
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  }
}

async function loadBoardById(boardId, { preserveAlert = false } = {}) {
  updateStatus('Загружаю выбранную доску…');
  try {
    const board = await api.getBoard(boardId);
    upsertBoard(board);
    setCurrentBoardId(board.id);
    if (!preserveAlert) {
      clearAlert();
    }
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  } catch (error) {
    showAlert(error.message);
  } finally {
    updateStatus();
  }
}

async function createBoard() {
  const prompt = elements.promptInput.value.trim();
  if (prompt.length < 10) {
    showAlert('Введите осмысленный бриф длиной не менее 10 символов.');
    elements.promptInput.focus();
    return;
  }

  setPending('creatingBoard', true);
  updateStatus('Создаю доску…');
  render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  try {
    const board = await api.createBoard(prompt);
    elements.promptInput.value = '';
    upsertBoard(board);
    setCurrentBoardId(board.id);
    clearAlert();
    announce(`Создана доска «${board.title}».`);
  } catch (error) {
    showAlert(error.message);
  } finally {
    setPending('creatingBoard', false);
    updateStatus();
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  }
}

async function persistTaskStatus(board, fallbackBoard, taskId, nextStatus) {
  try {
    const updatedBoard = await api.updateTaskStatus(board.id, taskId, board.version, nextStatus);
    upsertBoard(updatedBoard);
    clearAlert();
    announce('Статус задачи сохранён.');
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
    return true;
  } catch (error) {
    upsertBoard(fallbackBoard);
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });

    if (error instanceof ApiError && error.code === ERROR_CODES.BOARD_VERSION_CONFLICT) {
      showAlert('Доска уже была изменена в другой сессии. Загружаю актуальную версию…');
      try {
        await loadBoardById(board.id, { preserveAlert: true });
      } catch {
        await loadBoards({ preserveAlert: true });
      }
      return false;
    }

    showAlert(error.message);
    return false;
  }
}

async function moveTask(taskId, nextStatus) {
  const currentBoard = getCurrentBoard();
  if (!currentBoard || !boardHasDetails(currentBoard) || elements.kanbanBoard.getAttribute('aria-busy') === 'true') {
    return;
  }

  const originalBoard = cloneState(currentBoard);
  const updatedBoard = cloneState(currentBoard);
  const task = updatedBoard.tasks.find((item) => item.id === taskId);

  if (!task || task.status === nextStatus) {
    return;
  }

  task.status = nextStatus;
  upsertBoard(updatedBoard);
  setPending('syncingBoard', true);
  updateStatus('Сохраняю изменения…');
  render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  await persistTaskStatus(updatedBoard, originalBoard, taskId, nextStatus);
  setPending('syncingBoard', false);
  updateStatus();
  render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
}

function registerEventListeners() {
  elements.generateButton.addEventListener('click', () => {
    void createBoard();
  });
  elements.promptInput.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      void createBoard();
    }
  });
  elements.taskFilterInput.addEventListener('input', (event) => {
    setTaskFilter(event.target.value);
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  });
  elements.priorityFilterSelect.addEventListener('change', (event) => {
    setPriorityFilter(event.target.value);
    render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  });
}

document.addEventListener('DOMContentLoaded', () => {
  setCurrentBoardId(restoreCurrentBoardId());
  registerEventListeners();
  render({ onMoveTask: moveTask, onSelectBoard: loadBoardById });
  void loadBoards();
});
