import type { Actor } from '../types/api';
import { requestJson } from './api';

/**
 * Session authentication uses FastAPI's HttpOnly + SameSite=Strict cookie (`mcv_session`).
 * No session tokens or passwords are ever persisted in localStorage or sessionStorage.
 */
export const authService = {
  signIn: (username: string, password: string) =>
    requestJson<{ actor: Actor }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.trim(), password }),
    }),

  signOut: () =>
    requestJson<{ ok: boolean }>('/api/auth/logout', {
      method: 'POST',
    }),
};
