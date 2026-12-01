export const CSRF_COOKIE_NAME = "csrf_refresh_token";

export function readCookie(name: string): string | null {
  const prefix = `${name}=`;
  const entry = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith(prefix));

  return entry ? decodeURIComponent(entry.slice(prefix.length)) : null;
}

export function hasRefreshSession(): boolean {
  return readCookie(CSRF_COOKIE_NAME) !== null;
}

export function createSingleFlight<T>(load: () => Promise<T>): () => Promise<T> {
  let pending: Promise<T> | null = null;

  return () => {
    if (!pending) {
      pending = load().finally(() => {
        pending = null;
      });
    }

    return pending;
  };
}
