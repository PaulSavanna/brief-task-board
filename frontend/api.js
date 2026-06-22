export class ApiError extends Error {
  constructor(message, { status = 0, code = 'unknown_error', errors = [] } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.errors = errors;
  }
}

function buildRequestHeaders(options) {
  const headers = new Headers(options.headers ?? {});
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  return headers;
}

async function parseResponsePayload(response) {
  const rawBody = await response.text();
  if (!rawBody) {
    return null;
  }

  try {
    return JSON.parse(rawBody);
  } catch {
    throw new ApiError('Сервер вернул некорректный JSON.', {
      status: response.status,
      code: 'invalid_json_response',
    });
  }
}

async function requestJson(url, options = {}) {
  let response;

  try {
    response = await fetch(url, {
      ...options,
      headers: buildRequestHeaders(options),
    });
  } catch {
    throw new ApiError('Не удалось связаться с сервером. Проверьте, что backend запущен.', {
      code: 'network_error',
    });
  }

  const payload = await parseResponsePayload(response);

  if (!response.ok) {
    throw new ApiError(payload?.detail ?? `Запрос завершился с ошибкой ${response.status}.`, {
      status: response.status,
      code: payload?.code ?? 'http_error',
      errors: Array.isArray(payload?.errors) ? payload.errors : [],
    });
  }

  return payload;
}

export const api = {
  listBoards() {
    return requestJson('/api/boards');
  },
  getBoard(boardId) {
    return requestJson(`/api/boards/${boardId}`);
  },
  createBoard(prompt) {
    return requestJson('/api/boards', {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    });
  },
  updateTaskStatus(boardId, taskId, version, status) {
    return requestJson(`/api/boards/${boardId}/tasks/${taskId}`, {
      method: 'PATCH',
      body: JSON.stringify({ version, status }),
    });
  },
};
