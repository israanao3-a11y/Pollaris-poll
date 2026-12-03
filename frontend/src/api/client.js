import axios from 'axios';

export const TOKEN_STORAGE_KEY = 'polaris_token';
export const USER_STORAGE_KEY = 'polaris_user';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

let unauthorizedCallback = null;

export function setUnauthorizedHandler(fn) {
  unauthorizedCallback = fn;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const url = error?.config?.url || '';
    const isAuthAttempt = url.includes('/auth/login') || url.includes('/auth/register');

    if (status === 401 && !isAuthAttempt && localStorage.getItem(TOKEN_STORAGE_KEY)) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      localStorage.removeItem(USER_STORAGE_KEY);
      if (unauthorizedCallback) {
        unauthorizedCallback();
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(error, fallback = 'Une erreur est survenue.') {
  return error?.response?.data?.error?.message || fallback;
}

export function extractErrorCode(error) {
  return error?.response?.data?.error?.code || null;
}

export default api;
