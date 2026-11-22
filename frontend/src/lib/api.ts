import axios from 'axios';

export const API_BASE_URL = '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
});

apiClient.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    try {
      const token = localStorage.getItem('posh_token');
      if (token) {
        if (config.headers && typeof (config.headers as any).set === 'function') {
          (config.headers as any).set('Authorization', `Bearer ${token}`);
        } else if (config.headers) {
          config.headers.Authorization = `Bearer ${token}`;
        }
      }
    } catch {
      // Safe fallback if localStorage is blocked by browser policy
    }
  }
  return config;
});

// Self-healing response interceptor: retries idempotent requests on network/cold-start glitches and clears revoked sessions
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error.config;

    // Transparently retry idempotent GET requests once on 502/503/504 or cold-start timeouts
    if (
      config &&
      !config._hasRetried &&
      (config.method === 'get' || config.method === 'GET') &&
      ([502, 503, 504].includes(error.response?.status) || error.code === 'ECONNABORTED')
    ) {
      config._hasRetried = true;
      await new Promise((resolve) => setTimeout(resolve, 1500));
      return apiClient(config);
    }

    // Auto-clean stale or revoked token on 401
    if (error.response?.status === 401 && typeof window !== 'undefined') {
      const isAuthRoute =
        config?.url?.includes('/auth/login') ||
        config?.url?.includes('/auth/google');
      if (!isAuthRoute) {
        try {
          localStorage.removeItem('posh_token');
        } catch {}
      }
    }

    return Promise.reject(error);
  }
);
