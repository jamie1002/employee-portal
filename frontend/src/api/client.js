import axios from 'axios';

const SLOW_REQUEST_THRESHOLD_MS = 3000;

let requestSeq = 0;
const pendingTimers = new Map();
const slowRequestIds = new Set();
const listeners = new Set();

function notify() {
  for (const listener of listeners) listener();
}

// ColdStartBanner 透過 useSyncExternalStore 訂閱這個集合的變化。
// 用集合而非單一布林值，是因為兩個並行的慢請求中，先完成的那個不該把橫幅關掉
// （見 design 決策 5）。
export function subscribeSlowRequests(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getSlowRequestCount() {
  return slowRequestIds.size;
}

function clearRequest(requestId) {
  const timerId = pendingTimers.get(requestId);
  if (timerId !== undefined) {
    clearTimeout(timerId);
    pendingTimers.delete(requestId);
  }
  if (slowRequestIds.delete(requestId)) {
    notify();
  }
}

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api';

export const apiClient = axios.create({ baseURL });

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  const requestId = ++requestSeq;
  config.__requestId = requestId;
  const timerId = setTimeout(() => {
    slowRequestIds.add(requestId);
    notify();
  }, SLOW_REQUEST_THRESHOLD_MS);
  pendingTimers.set(requestId, timerId);

  return config;
});

apiClient.interceptors.response.use(
  (response) => {
    clearRequest(response.config.__requestId);
    return response;
  },
  (error) => {
    if (error.config) {
      clearRequest(error.config.__requestId);
    }
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      unauthorizedHandler?.();
    }
    return Promise.reject(error);
  }
);
