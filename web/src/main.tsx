import { StrictMode, useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { api, type HistoryItem, type ProviderStatus, type Scores, type SearchResult } from './api';
import './style.css';

const examples = ['Go concurrency for beginners', 'Learn watercolor landscapes', 'Introduction to SQL joins'];
const signals: { key: Exclude<keyof Scores, 'total'>; label: string; weight: number; rule: string }[] = [
  { key: 'relevance', label: 'Relevance', weight: .30, rule: 'Model rating from YouTube metadata, or the share of query terms found in the title and description.' },
  { key: 'recency', label: 'Recency', weight: .15, rule: 'Declines from full points for a new video to zero after about 10 years.' },
  { key: 'like_ratio', label: 'Like ratio', weight: .20, rule: 'Likes divided by views. A 12% ratio earns full points.' },
  { key: 'engagement', label: 'Engagement', weight: .15, rule: 'Views on a logarithmic scale. About 10 million views earns full points.' },
  { key: 'duration_fit', label: 'Duration fit', weight: .10, rule: 'Full points from 8 to 45 minutes. Shorter and longer videos get fewer points.' },
  { key: 'channel_signal', label: 'Channel signal', weight: .10, rule: 'Public subscriber count on a logarithmic scale. Missing counts earn zero.' },
];
const number = new Intl.NumberFormat();
const percent = (value: number) => `${Math.round(value * 100)}%`;
const duration = (seconds: number) => `${Math.floor(seconds / 60)}m ${seconds % 60}s`;

function RunInspector({ result }: { result: SearchResult }) {
  const [selected, setSelected] = useState(0);
  const step = result.trace?.[selected];
  return <section className="panel" aria-labelledby="run-heading">
    <h2 id="run-heading">LangGraph run inspector</h2>
    {result.from_cache && <p className="mt-2 text-sm muted">From cache. A recorded run, when available, appears below.</p>}
    {step ? <>
      <p className="mt-2 text-sm muted">Select a completed node to inspect its output.</p>
      <ol className="workflow mt-4">
        {result.trace.map(({ node }, index) => <li key={index}>
          <button type="button" className="trace-node" aria-pressed={index === selected}
            onClick={() => setSelected(index)}>
            <span aria-hidden="true">{index + 1}. </span>{node.replaceAll('_', ' ')}
          </button>
        </li>)}
      </ol>
      <div className="trace-output" aria-live="polite">
        <h3 className="font-mono text-sm accent">{step.node}</h3>
        <p className="mt-1 break-words text-sm">{step.detail}</p>
      </div>
    </> : <p className="mt-2 text-sm muted">No trace was recorded for this result. Try a new search to capture one.</p>}
  </section>;
}

function Result({ result }: { result: SearchResult }) {
  const video = result.best_video;
  const scores = result.scores;
  return <div className="space-y-5" aria-live="polite">
    <RunInspector result={result} />
    {result.warnings.length > 0 && <ul className="warning">{result.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
    {video && scores ? <>
      <article className="pick">
        {video.thumbnail_url && <img src={video.thumbnail_url} alt="" className="aspect-video w-full object-cover" />}
        <div className="p-6">
          <div className="mb-3 flex flex-wrap gap-2">
            <span className="badge best">Best pick</span>
            <span className="badge">{result.llm_used ? `LLM: ${result.provider_used}` : 'Fallback (no LLM)'}</span>
            {result.from_cache && <span className="badge">Cached</span>}
          </div>
          <h2>{video.title}</h2>
          <p className="mt-2 muted">{video.channel}</p>
          <ul className="metrics">
            <li>{number.format(video.views)} views</li><li>{number.format(video.likes)} likes</li>
            <li>{duration(video.duration_seconds)}</li>
            <li>{new Date(video.published_at).toLocaleDateString()}</li>
          </ul>
          <a className="action inline-block" href={video.url} target="_blank" rel="noreferrer">Watch on YouTube ↗</a>
        </div>
      </article>
      <section className="panel">
        <h2>Why this pick</h2>
        <p className="mt-3 leading-relaxed muted">{result.explanation}</p>
        <div className="my-5 flex items-center justify-between border-t border-[var(--line)] pt-4">
          <h3>Score breakdown</h3><strong className="accent">{percent(scores.total)} total</strong>
        </div>
        <p className="mb-4 text-sm muted">Multiply each signal by its weight and add the points. Displayed values are rounded.</p>
        <div className="grid gap-4 sm:grid-cols-2 sm:gap-x-6">
          {signals.map(({ key, label, weight, rule }) => <div key={key}>
            <div className="flex justify-between text-sm"><span>{label}</span><span className="muted">{percent(scores[key])}</span></div>
            <progress aria-label={label} value={scores[key]} max={1} />
            <p className="text-sm accent">{percent(weight)} weight · {(scores[key] * weight * 100).toFixed(1)} points</p>
            <p className="mt-1 text-sm muted">{rule}</p>
          </div>)}
        </div>
      </section>
    </> : <p className="panel">{result.explanation}</p>}
    {result.runner_ups.length > 0 && <section className="panel">
      <h2>Runner-ups</h2>
      <ul className="mt-3 space-y-3">
        {result.runner_ups.map(({ video, scores }) => <li key={video.video_id} className="flex justify-between gap-3">
          <a className="underline" href={video.url} target="_blank" rel="noreferrer">{video.title}</a>
          <span className="accent">{percent(scores.total)}</span>
        </li>)}
      </ul>
    </section>}
  </div>;
}

function Providers({ status, error }: { status: ProviderStatus | null; error: boolean }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(interval);
  }, []);
  return <details className="panel">
    <summary>Provider status</summary>
    {error && <p className="mt-3 muted">Status is temporarily unavailable.</p>}
    {status && <div className="mt-3 space-y-2 text-sm">
      {status.providers.map(provider => {
        const seconds = provider.until ? Math.max(0, Math.ceil((Date.parse(provider.until) - now) / 1000)) : 0;
        const state = provider.state === 'cooling_down' ? `Cooling down · ${duration(seconds)}` : provider.state;
        return <div className="border-b border-[var(--line)] pb-2" key={provider.name}>
          <strong className="capitalize">{provider.name}</strong>
          <p className="muted">{state} · {provider.calls_today} calls</p>
        </div>;
      })}
      <p className="muted">YouTube units today · {number.format(status.youtube_units_today)}</p>
      <p className="muted">New searches today · {status.searches_today}/{status.daily_search_cap}</p>
      {status.last_provider_used && <p className="muted">Last used · {status.last_provider_used}</p>}
    </div>}
  </details>;
}

function App() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<SearchResult | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [historyError, setHistoryError] = useState(false);
  const [status, setStatus] = useState<ProviderStatus | null>(null);
  const [statusError, setStatusError] = useState(false);

  const refreshHistory = () => api.history()
    .then(items => { setHistory(items); setHistoryError(false); })
    .catch(() => setHistoryError(true));
  const refreshStatus = () => api.status()
    .then(value => { setStatus(value); setStatusError(false); })
    .catch(() => setStatusError(true));

  useEffect(() => {
    void refreshHistory();
    void refreshStatus();
    const interval = window.setInterval(refreshStatus, 30_000);
    return () => window.clearInterval(interval);
  }, []);

  async function search(value: string) {
    if (loading || value.trim().length < 3) return;
    setQuery(value);
    setLoading(true);
    setError('');
    setResult(null);
    try {
      setResult(await api.search(value.trim()));
      void refreshHistory();
      void refreshStatus();
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : 'Search failed. Try again.');
    } finally {
      setLoading(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void search(query);
  }

  return <>
    <header><div className="shell brand"><span className="mark" aria-hidden="true">▶</span>VideoPick Agent</div></header>
    <main className="shell layout">
      <div className="min-w-0 space-y-6">
        <section className="hero" aria-labelledby="hero-title">
          <h1 id="hero-title">Find the right<br />video to watch.</h1>
          <p className="mt-4 max-w-md muted">Tell us what you want to learn. Get one YouTube recommendation with the scores behind it.</p>
          <form onSubmit={submit} className="search">
            <label className="sr-only" htmlFor="query">What do you want to learn?</label>
            <input id="query" value={query} onChange={event => setQuery(event.target.value)}
              minLength={3} maxLength={300} required placeholder="What do you want to learn?" />
            <button className="action" disabled={loading || query.trim().length < 3}>Find a video <span aria-hidden="true">→</span></button>
          </form>
          <div className="flex flex-wrap gap-2">
            {examples.map(example => <button className="chip" key={example} disabled={loading} onClick={() => void search(example)}>{example}</button>)}
          </div>
        </section>
        {loading && <p className="panel" role="status"><span className="spinner" /> Searching and ranking videos…</p>}
        {error && <p className="warning" role="alert">{error}</p>}
        {result && <Result result={result} />}
      </div>
      <aside className="space-y-4">
        <section className="panel">
          <h2>Search history</h2>
          {historyError && <p className="mt-3 text-sm muted">History is temporarily unavailable.</p>}
          {!historyError && history.length === 0 && <p className="mt-3 text-sm muted">Your recent searches will appear here.</p>}
          <ul className="mt-2">
            {history.map(item => <li key={item._id}>
              <button className="history" disabled={loading} onClick={() => void search(item.query)}>{item.query} <span aria-hidden="true">↗</span></button>
            </li>)}
          </ul>
        </section>
        <Providers status={status} error={statusError} />
      </aside>
    </main>
  </>;
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
