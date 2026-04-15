import { DEFAULT_STATUS_MESSAGE, SELECTED_BOARD_STORAGE_KEY } from './constants.js';

export const state = {
  boards: [],
  currentBoardId: null,
  draggingTaskId: null,
  taskFilter: '',
  priorityFilter: 'all',
  pending: {
    creatingBoard: false,
    refreshingBoards: false,
    syncingBoard: false,
  },
  statusMessage: DEFAULT_STATUS_MESSAGE,
};

export function getCurrentBoard() {
  return state.boards.find((board) => board.id === state.currentBoardId) ?? null;
}

export function restoreCurrentBoardId() {
  try {
    return window.localStorage.getItem(SELECTED_BOARD_STORAGE_KEY);
  } catch (error) {
    console.warn('Unable to restore selected board id.', error);
    return null;
  }
}

export function setCurrentBoardId(boardId) {
  state.currentBoardId = boardId;
  try {
    if (boardId) {
      window.localStorage.setItem(SELECTED_BOARD_STORAGE_KEY, boardId);
    } else {
      window.localStorage.removeItem(SELECTED_BOARD_STORAGE_KEY);
    }
  } catch (error) {
    console.warn('Unable to persist selected board id.', error);
  }
}

export function setPending(key, value) {
  state.pending[key] = value;
}

export function setStatusMessage(message) {
  state.statusMessage = message || DEFAULT_STATUS_MESSAGE;
}

export function setTaskFilter(value) {
  state.taskFilter = String(value ?? '').trim().toLowerCase();
}

export function setPriorityFilter(value) {
  state.priorityFilter = value || 'all';
}

export function cloneState(value) {
  if (typeof structuredClone === 'function') {
    return structuredClone(value);
  }
  return JSON.parse(JSON.stringify(value));
}

export function sortBoards(boards) {
  return [...boards].sort((left, right) => {
    const rightKey = [Date.parse(right.updated_at), Date.parse(right.created_at), right.id];
    const leftKey = [Date.parse(left.updated_at), Date.parse(left.created_at), left.id];

    for (let index = 0; index < 2; index += 1) {
      const delta = rightKey[index] - leftKey[index];
      if (!Number.isNaN(delta) && delta !== 0) {
        return delta;
      }
    }

    return right.id.localeCompare(left.id, 'en');
  });
}

export function upsertBoard(board) {
  const boards = state.boards.filter((item) => item.id !== board.id);
  state.boards = sortBoards([board, ...boards]);
}

export function replaceBoards(boards) {
  state.boards = sortBoards(boards);
}

export function syncCurrentBoardSelection() {
  if (state.boards.length === 0) {
    setCurrentBoardId(null);
    return;
  }

  if (!state.currentBoardId || !getCurrentBoard()) {
    setCurrentBoardId(state.boards[0].id);
  }
}

export function isBoardInteractionBlocked() {
  return state.pending.creatingBoard || state.pending.syncingBoard;
}
