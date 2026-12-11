import { z } from 'zod';

const video = z.object({
  video_id: z.string(), title: z.string(), channel: z.string(), url: z.url(),
  published_at: z.string(), duration_seconds: z.number(), views: z.number(),
  likes: z.number(), thumbnail_url: z.string(),
});
const scores = z.object({
  relevance: z.number(), recency: z.number(), like_ratio: z.number(),
  engagement: z.number(), duration_fit: z.number(), channel_signal: z.number(), total: z.number(),
});
export const resultSchema = z.object({
  best_video: video.nullable(), scores: scores.nullable(), explanation: z.string(),
  runner_ups: z.array(z.object({ video, scores })).max(2), provider_used: z.string().nullable(),
  llm_used: z.boolean(), warnings: z.array(z.string()), from_cache: z.boolean(),
  trace: z.array(z.object({ node: z.string(), detail: z.string() })).default([]),
});
const statusSchema = z.object({
  providers: z.array(z.object({
    name: z.string(), state: z.enum(['available', 'disabled', 'cooling_down']),
    until: z.string().nullable(), calls_today: z.number(),
  })),
  last_provider_used: z.string().nullable(), youtube_units_today: z.number(),
  searches_today: z.number(), daily_search_cap: z.number(),
});

export type SearchResult = z.infer<typeof resultSchema>;
export type Status = z.infer<typeof statusSchema>;
export type Input = { query: string; user_id?: string };

export class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export class AgentClient {
  constructor(private baseUrl: string, private request: typeof fetch = fetch) {}

  private async json<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
    let response: Response;
    try {
      response = await this.request(new URL(path, this.baseUrl), {
        ...init, signal: AbortSignal.timeout(240_000),
      });
    } catch {
      throw new HttpError(502, 'The search agent is temporarily unreachable.');
    }
    const body: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const error = z.object({ detail: z.string() }).safeParse(body);
      throw new HttpError(response.status === 429 ? 429 : 502,
        error.success ? error.data.detail : 'The search agent could not complete the request.');
    }
    const parsed = schema.safeParse(body);
    if (!parsed.success) throw new HttpError(502, 'The search agent returned an invalid response.');
    return parsed.data;
  }

  search(input: Input): Promise<SearchResult> {
    return this.json('/agent/search', resultSchema, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
    });
  }

  status(): Promise<Status> {
    return this.json('/providers/status', statusSchema);
  }
}
