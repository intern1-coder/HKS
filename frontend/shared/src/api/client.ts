// Typed API client generated from docs/openapi.json (milestone A0).
// Types: src/api/schema.d.ts (npm run generate:api -w shared). Never edit that file by hand.
// Money is whole paise and weights are whole grams (numbers); quantities and millimetre sizes are
// decimal strings. The server computes every total; this client only sends and reads them.
import createClient, { type Middleware } from 'openapi-fetch';
import type { components, paths } from './schema';

export type ApiPaths = paths;
export type Schemas = components['schemas'];
export type ErrorBody = Schemas['ErrorBody'];
export type ErrorCode = ErrorBody['code'];

/** A documented error response: `{ error: { code, message, details } }` (docs/API.md). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: ErrorCode;
  readonly details: Record<string, unknown>;

  constructor(status: number, body: ErrorBody) {
    super(body.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.code;
    this.details = body.details ?? {};
  }
}

export interface ApiClientOptions {
  /** Origin of the API ("" for the same origin; the dev server proxies /api). Paths already start with /api. */
  baseUrl?: string;
  /** For tests. */
  fetch?: (request: Request) => Promise<Response>;
}

interface Result<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

/** Return the data of a successful call, or throw an ApiError for a documented error response. */
export function unwrap<T>(result: Result<T>): T {
  if (result.error !== undefined) {
    const body = result.error as Partial<{ error: ErrorBody }>;
    if (body.error) throw new ApiError(result.response.status, body.error);
    throw new Error(`Unexpected ${result.response.status} response`);
  }
  return result.data as T;
}

export function createApiClient(options: ApiClientOptions = {}) {
  let csrfToken: string | undefined;

  const csrf: Middleware = {
    onRequest({ request }) {
      if (csrfToken && !['GET', 'HEAD', 'OPTIONS'].includes(request.method)) {
        request.headers.set('X-CSRF-Token', csrfToken);
      }
      return request;
    },
  };

  const client = createClient<paths>({
    baseUrl: options.baseUrl ?? '',
    credentials: 'include',
    ...(options.fetch ? { fetch: options.fetch } : {}),
  });
  client.use(csrf);

  return {
    client,
    unwrap,
    getCsrfToken: () => csrfToken,
    setCsrfToken(token: string | undefined) {
      csrfToken = token;
    },
    /** Sign in; remembers the CSRF token for every later write. */
    async login(email: string, password: string) {
      const data = unwrap(await client.POST('/api/auth/login', { body: { email, password } }));
      csrfToken = data.csrf_token;
      return data.user;
    },
    async logout() {
      unwrap(await client.POST('/api/auth/logout'));
      csrfToken = undefined;
    },
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
