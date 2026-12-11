import request from 'supertest';
import { expect, it, vi } from 'vitest';
import { AgentClient } from './agent.js';
import { createApp } from './app.js';

it('validates searches before calling the agent', async () => {
  const search = vi.fn();
  const app = createApp({ search, status: vi.fn() }, { save: vi.fn(), list: vi.fn() }, 'http://example.test');
  expect((await request(app).post('/api/search').send({ query: '  ' })).status).toBe(400);
  expect(search).not.toHaveBeenCalled();
});

it('forwards friendly quota errors', async () => {
  const mockedFetch = vi.fn<typeof fetch>().mockResolvedValue(Response.json({ detail: 'Daily cap.' }, { status: 429 }));
  const client = new AgentClient('http://agent.test', mockedFetch);
  const app = createApp(client, { save: vi.fn(), list: vi.fn() }, 'http://example.test');
  const response = await request(app).post('/api/search').send({ query: 'Go concurrency' });
  expect(response.status).toBe(429);
  expect(response.body).toEqual({ message: 'Daily cap.' });
  expect(mockedFetch.mock.calls[0]?.[0].toString()).toBe('http://agent.test/agent/search');
});

it('rejects malformed success responses from the agent', async () => {
  const mockedFetch = vi.fn<typeof fetch>().mockResolvedValue(Response.json({}));
  await expect(new AgentClient('http://agent.test', mockedFetch).search({ query: 'Go concurrency' }))
    .rejects.toMatchObject({ status: 502 });
});
