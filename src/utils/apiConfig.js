/**
 * Centralized Frontend API & Public Auth Configuration for JalDrishti.
 *
 * - Development: API_BASE defaults to '' so relative `/api/*` requests use Vite proxy (:5501 -> :8001).
 * - Production (Vercel): API_BASE uses VITE_API_BASE_URL pointing to the deployed FastAPI backend.
 * - Security: Only public anon/publishable keys or user session JWTs may ever appear on the frontend;
 *   Supabase admin/privileged keys live strictly on the FastAPI backend.
 */

export const API_BASE = import.meta.env.VITE_API_BASE_URL
  ? import.meta.env.VITE_API_BASE_URL.replace(/\/+$/, '')
  : '';

export const SUPABASE_PUBLIC_URL = import.meta.env.VITE_SUPABASE_URL || '';
export const SUPABASE_PUBLIC_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || '';

export function apiUrl(path = '', base = API_BASE) {
  const cleanBase = String(base || '').replace(/\/+$/, '');
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${cleanBase}${cleanPath}`;
}

export function getOptionalAuthHeaders() {
  try {
    const token =
      window.sessionStorage?.getItem('jaldrishti_auth_token') ||
      window.localStorage?.getItem('jaldrishti_auth_token');
    if (token) return { Authorization: `Bearer ${token}` };
  } catch {
    // Ignore storage access errors in restricted browser contexts
  }
  return {};
}

export async function fetchApiJson(path, options = {}, base = API_BASE) {
  const headers = {
    ...(options.headers || {}),
    ...getOptionalAuthHeaders(),
  };
  const res = await fetch(apiUrl(path, base), { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Backend returned HTTP ${res.status}`);
  }
  return data;
}
