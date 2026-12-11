import cors from 'cors';
import express, { type ErrorRequestHandler } from 'express';
import pino from 'pino';
import { z } from 'zod';
import { AgentClient, HttpError, type Input, type SearchResult } from './agent.js';

const inputSchema = z.object({ query: z.string().trim().min(3).max(300), user_id: z.string().optional() });
const limitSchema = z.coerce.number().int().min(1).max(100).default(20);
const logger = pino();

export interface History {
  save(input: Input, result: SearchResult): Promise<void>;
  list(limit: number): Promise<unknown>;
}

export function createApp(agent: Pick<AgentClient, 'search' | 'status'>, history: History, origin: string) {
  const app = express();
  app.use(cors({ origin }));
  app.use(express.json({ limit: '16kb' }));
  app.use((req, res, next) => {
    res.on('finish', () => logger.info({ method: req.method, path: req.path, status: res.statusCode }));
    next();
  });

  app.get('/api/health', (_req, res) => res.json({ status: 'ok' }));
  app.get('/api/providers/status', async (_req, res) => res.json(await agent.status()));
  app.get('/api/history', async (req, res) => {
    const limit = limitSchema.safeParse(req.query.limit);
    if (!limit.success) throw new HttpError(400, 'Limit must be an integer from 1 to 100.');
    res.json(await history.list(limit.data));
  });
  app.post('/api/search', async (req, res) => {
    const input = inputSchema.safeParse(req.body);
    if (!input.success) throw new HttpError(400, 'Enter a query between 3 and 300 characters.');
    const result = await agent.search(input.data);
    await history.save(input.data, result);
    res.json(result);
  });

  const errors: ErrorRequestHandler = (error: unknown, _req, res, _next) => {
    if (error instanceof HttpError) {
      res.status(error.status).json({ message: error.message });
    } else if (error instanceof SyntaxError && 'status' in error && error.status === 400) {
      res.status(400).json({ message: 'The request body must be valid JSON.' });
    } else if (error instanceof Error && 'status' in error && error.status === 413) {
      res.status(413).json({ message: 'The request body is too large.' });
    } else {
      logger.error({ kind: error instanceof Error ? error.name : 'unknown' }, 'Request failed');
      res.status(500).json({ message: 'The request could not be completed.' });
    }
  };
  app.use(errors);
  return app;
}
