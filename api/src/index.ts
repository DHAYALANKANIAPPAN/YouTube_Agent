import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';
import mongoose from 'mongoose';
import { AgentClient } from './agent.js';
import { createApp } from './app.js';
import { mongoHistory } from './history.js';

dotenv.config({ path: fileURLToPath(new URL('../../.env', import.meta.url)) });
try {
  await mongoose.connect(process.env.MONGODB_URI ?? 'mongodb://localhost:27017/videopick');
  const agent = new AgentClient(process.env.AGENT_URL ?? 'http://localhost:8000');
  createApp(agent, mongoHistory, process.env.CORS_ORIGIN ?? 'http://localhost:5173')
    .listen(Number(process.env.PORT ?? 4000), '0.0.0.0');
} catch {
  console.error('API could not start. Check the MongoDB connection.');
  process.exitCode = 1;
}
