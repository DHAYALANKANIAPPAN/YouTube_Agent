export interface Video {
  video_id: string;
  title: string;
  channel: string;
  url: string;
  published_at: string;
  duration_seconds: number;
  views: number;
  likes: number;
  thumbnail_url: string;
}

export interface Scores {
  relevance: number;
  recency: number;
  like_ratio: number;
  engagement: number;
  duration_fit: number;
  channel_signal: number;
  total: number;
}

export interface SearchResult {
  best_video: Video | null;
  scores: Scores | null;
  explanation: string;
  runner_ups: { video: Video; scores: Scores }[];
  provider_used: string | null;
  llm_used: boolean;
  warnings: string[];
  from_cache: boolean;
  trace: { node: string; detail: string }[];
}

export interface ProviderStatus {
  providers: {
    name: string;
    state: 'available' | 'disabled' | 'cooling_down';
    until: string | null;
    calls_today: number;
  }[];
  last_provider_used: string | null;
  youtube_units_today: number;
  searches_today: number;
  daily_search_cap: number;
}

export interface HistoryItem {
  _id: string;
  query: string;
  created_at: string;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const base = import.meta.env.VITE_API_URL;
  if (!base) throw new Error('Set VITE_API_URL to connect to the search API.');
  let response: Response;
  try {
    response = await fetch(new URL(path, base), options);
  } catch {
    throw new Error('Could not reach the search API. Check that the service is running.');
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    if (body && typeof body === 'object' && 'message' in body && typeof body.message === 'string') {
      throw new Error(body.message);
    }
    throw new Error(response.status === 429
      ? 'You have reached a search limit. Please try again later.'
      : 'The service could not complete your request.');
  }
  return response.json() as Promise<T>;
}

export const api = {
  search: (query: string) => request<SearchResult>('/api/search', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query }),
  }),
  history: () => request<HistoryItem[]>('/api/history?limit=20'),
  status: () => request<ProviderStatus>('/api/providers/status'),
};
