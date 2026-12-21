import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUrl, errorText } from '../lib/api';
import type { ApiKeyCreated } from '../lib/types';
import { useI18n, useT } from '../i18n';
import { API_KEYS_KEY } from '../hooks/useApiKeys';

/** An address the person's calendar subscribes to. It holds a key that opens the feed and nothing else. */
export function CalendarFeed() {
  const t = useT();
  const c = t.calendar;
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  const [feed, setFeed] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const make = useMutation({
    mutationFn: () =>
      apiFetch<ApiKeyCreated>('/v1/account/tokens', { method: 'POST', body: JSON.stringify({ label: c.label, scopes: ['calendar'] }) }),
    onSuccess: (key) => {
      const url = new URL(apiUrl('/v1/plan/calendar.ics'), window.location.origin);
      url.searchParams.set('key', key.token);
      // A calendar app does not say which language it reads: the one of this page
      url.searchParams.set('lang', lang);
      setFeed(url.toString());
      setCopied(false);
      void queryClient.invalidateQueries({ queryKey: API_KEYS_KEY });
    },
  });
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      // Not allowed: the field stays selectable
    }
  };
  return (
    <section className="card calendar-feed" aria-labelledby="calendar-feed">
      <h2 id="calendar-feed" className="mt-0">{c.title}</h2>
      <p className="subtle">{c.intro}</p>
      {feed ? (
        <div className="notice key-box" role="status">
          <p className="m-0"><strong>{c.ready}</strong> {c.onlyNow}</p>
          <input readOnly value={feed} onFocus={(e) => e.target.select()} aria-label={c.url} spellCheck={false} />
          <div className="button-row mt-0">
            <a className="button" href={feed.replace(/^https?:/, 'webcal:')}>{c.open}</a>
            <button type="button" className="button" onClick={() => void copy(feed)}>{copied ? c.copied : c.copy}</button>
            <button type="button" className="button" onClick={() => setFeed(null)}>{t.common.close}</button>
          </div>
        </div>
      ) : (
        <div className="button-row">
          <button type="button" className="button" disabled={make.isPending} onClick={() => make.mutate()}>{c.create}</button>
        </div>
      )}
      <p className="hint">{c.hint}</p>
      {make.isError && <p className="error" role="alert">{errorText(make.error)}</p>}
    </section>
  );
}
