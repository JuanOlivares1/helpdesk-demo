import axios from "axios";
import type { AxiosError, InternalAxiosRequestConfig } from "axios";
import {
  CSRF_COOKIE_NAME,
  createSingleFlight,
  readCookie,
} from "./auth/session";
import type {
  Assignee,
  Comment,
  PaginatedTickets,
  Ticket,
  TicketPriority,
  TicketStatus,
  TicketUpdatePayload,
  User,
  UserCreatePayload,
  UserRoleUpdatePayload,
} from "./types";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000/api";
const AUTH_PATHS = [
  "/auth/login",
  "/auth/register",
  "/auth/refresh",
  "/auth/logout",
];

let accessToken: string | null = null;
let sessionExpiredHandler: (() => void) | null = null;

const api = axios.create({
  baseURL: API_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

// The refresh endpoint must bypass the interceptors that add the access token
// and retry failed requests, otherwise a 401 would recurse.
const refreshClient = axios.create({
  baseURL: API_URL,
  withCredentials: true,
});

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  sessionExpiredHandler = handler;
}

async function requestNewAccessToken(): Promise<string> {
  const csrfToken = readCookie(CSRF_COOKIE_NAME);
  const response = await refreshClient.post<{ access_token: string }>(
    "/auth/refresh",
    null,
    csrfToken ? { headers: { "X-CSRF-TOKEN": csrfToken } } : undefined,
  );

  return response.data.access_token;
}

const refreshRequest = createSingleFlight(requestNewAccessToken);

export async function refreshAccessToken(): Promise<string> {
  const token = await refreshRequest();
  accessToken = token;
  return token;
}

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetryableConfig | undefined;
    const isAuthRequest = AUTH_PATHS.some((path) => config?.url?.includes(path));

    if (error.response?.status !== 401 || !config || isAuthRequest) {
      return Promise.reject(error);
    }

    if (!accessToken || config._retry) {
      setAccessToken(null);
      sessionExpiredHandler?.();
      return Promise.reject(error);
    }

    config._retry = true;

    try {
      await refreshAccessToken();
      return api(config);
    } catch {
      setAccessToken(null);
      sessionExpiredHandler?.();
      return Promise.reject(error);
    }
  },
);

interface ApiErrorBody {
  error?: string;
  errors?: Record<string, unknown>;
}

function formatFieldErrors(errors: Record<string, unknown>): string {
  return Object.entries(errors)
    .map(([field, value]) => {
      if (Array.isArray(value)) {
        return `${field}: ${value.join(", ")}`;
      }
      if (typeof value === "string") {
        return `${field}: ${value}`;
      }
      return "";
    })
    .filter(Boolean)
    .join("; ");
}

export function getApiError(error: unknown, fallback: string): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    const data = error.response?.data;

    if (data?.error) {
      return data.error;
    }

    if (data?.errors) {
      const message = formatFieldErrors(data.errors);
      if (message) {
        return message;
      }
    }
  }

  return fallback;
}

export function getFieldErrors(error: unknown): Record<string, string> {
  if (!axios.isAxiosError<ApiErrorBody>(error)) return {};

  const errors = error.response?.data?.errors;
  if (!errors) return {};

  return Object.fromEntries(
    Object.entries(errors).map(([field, value]) => [
      field,
      Array.isArray(value) ? value.join(", ") : String(value),
    ]),
  );
}

interface AuthResponse {
  access_token: string;
  user: User;
}

interface RegisterResponse {
  message: string;
  user: User;
}

interface UserResponse {
  user: User;
}

interface TicketResponse {
  message: string;
  ticket: Ticket;
}

interface CommentResponse {
  message: string;
  comment: Comment;
}

interface CommentsResponse {
  comments: Comment[];
}

interface AssigneesResponse {
  assignees: Assignee[];
}

interface UsersResponse {
  users: User[];
}

interface UserMutationResponse {
  message: string;
  user: User;
}

export const authApi = {
  register: (email: string, password: string) =>
    api.post<RegisterResponse>("/auth/register", { email, password }),

  login: (email: string, password: string) =>
    api.post<AuthResponse>("/auth/login", { email, password }),

  getMe: () => api.get<UserResponse>("/auth/me"),

  logout: () => api.post<{ message: string }>("/auth/logout"),
};

export const usersApi = {
  listAssignees: () => api.get<AssigneesResponse>("/users/assignees"),
  list: () => api.get<UsersResponse>("/users/"),
  create: (data: UserCreatePayload) =>
    api.post<UserMutationResponse>("/users/", data),
  updateRole: (id: number, data: UserRoleUpdatePayload) =>
    api.patch<UserMutationResponse>(`/users/${id}`, data),
};

export const ticketApi = {
  create: (title: string, description: string, priority: TicketPriority) =>
    api.post<TicketResponse>("/tickets/", { title, description, priority }),

  list: (page = 1, perPage = 10, status?: TicketStatus) => {
    const params = new URLSearchParams({
      page: String(page),
      per_page: String(perPage),
    });
    if (status) params.append("status", status);
    return api.get<PaginatedTickets>(`/tickets/?${params.toString()}`);
  },

  get: (id: number) => api.get<TicketResponse>(`/tickets/${id}`),

  update: (id: number, data: TicketUpdatePayload) =>
    api.patch<TicketResponse>(`/tickets/${id}`, data),

  addComment: (ticketId: number, body: string) =>
    api.post<CommentResponse>(`/tickets/${ticketId}/comments`, { body }),

  getComments: (ticketId: number) =>
    api.get<CommentsResponse>(`/tickets/${ticketId}/comments`),
};

export default api;
