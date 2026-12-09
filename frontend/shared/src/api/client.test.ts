import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { ApiError, createApiClient } from './client';

const SPEC = JSON.parse(
  readFileSync(new URL('../../../../docs/openapi.json', import.meta.url), 'utf8'),
) as { paths: Record<string, Record<string, unknown>> };
const SCHEMA_TS = readFileSync(new URL('./schema.d.ts', import.meta.url), 'utf8');

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

const user = {
  id: '00000000-0000-4000-8000-000000000001',
  email: 'owner@example.test',
  full_name: 'Sample Owner',
  phone: null,
  role: 'owner',
  permissions: ['quotations.view'],
};

describe('A0-12 generated types and typed client', () => {
  it('the generated types contain every path of docs/openapi.json', () => {
    const paths = Object.keys(SPEC.paths);
    expect(paths.length).toBeGreaterThan(40);
    for (const p of paths) expect(SCHEMA_TS).toContain(`"${p}":`);
  });

  it('adds the CSRF header to writes after login, never to reads', async () => {
    const seen: Request[] = [];
    const fetch = vi.fn(async (request: Request) => {
      seen.push(request);
      if (request.url.endsWith('/api/auth/login')) return json({ csrf_token: 'tok-1', user });
      return json([]);
    });
    const api = createApiClient({ baseUrl: 'http://api.test', fetch });
    expect(api.getCsrfToken()).toBeUndefined();

    const me = await api.login('owner@example.test', 'x');
    expect(me.role).toBe('owner');
    expect(api.getCsrfToken()).toBe('tok-1');

    await api.client.GET('/api/categories');
    await api.client.POST('/api/categories', { body: { name: 'SAMPLE', slug: 'sample' } });

    const [, read, write] = seen;
    expect(read?.method).toBe('GET');
    expect(read?.headers.get('X-CSRF-Token')).toBeNull();
    expect(write?.method).toBe('POST');
    expect(write?.headers.get('X-CSRF-Token')).toBe('tok-1');
    expect(write?.credentials).toBe('include');
    expect(fetch).toHaveBeenCalledTimes(3);
  });

  it('turns a documented error response into an ApiError with code, message and details', async () => {
    const server = { id: 'q1', version: 3 };
    const fetch = vi.fn(async () =>
      json(
        {
          error: {
            code: 'version_conflict',
            message: 'Quotation changed on another device',
            details: { server },
          },
        },
        409,
      ),
    );
    const api = createApiClient({ baseUrl: 'http://api.test', fetch });
    const call = api.client.POST('/api/quotations/{quotation_id}/confirm', {
      params: { path: { quotation_id: '00000000-0000-4000-8000-000000000002' } },
    });
    const error = await call.then(api.unwrap).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    const e = error as ApiError;
    expect(e.status).toBe(409);
    expect(e.code).toBe('version_conflict');
    expect(e.message).toBe('Quotation changed on another device');
    expect(e.details).toEqual({ server });
  });

  it('is typed: an unknown path does not compile', () => {
    const api = createApiClient({ fetch: async () => json([]) });
    // Never called: this only has to fail to compile if the path were allowed.
    // @ts-expect-error '/api/nope' is not a path of the contract
    const unknownPath = () => api.client.GET('/api/nope');
    expect(unknownPath).toBeTypeOf('function');
  });
});
