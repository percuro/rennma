import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUrl, errorText } from '../lib/api';
import type { ApiKeyCreated } from '../lib/types';
import { useI18n, useT } from '../i18n';
import { API_KEYS_KEY } from '../hooks/useApiKeys';
import { CopyField } from '../components/CopyField';
import { Sheet } from '../components/Sheet';

/** An address the person's calendar subscribes to. It holds a key that opens the feed and nothing else. */
export function CalendarFeed({ onClose }: { onClose: () => void }) {
  const t = useT();
  const c = t.calendar;
  const { lang } = useI18n();
  const queryClient = useQueryClient();
  const [feed, setFeed] = useState<string | null>(null);
  const make = useMutation({
    mutationFn: () =>
      apiFetch<ApiKeyCreated>('/v1/account/tokens', { method: 'POST', body: JSON.stringify({ label: c.label, scopes: ['calendar'] }) }),
    onSuccess: (key) => {
      const url = new URL(apiUrl('/v1/plan/calendar.ics'), window.location.origin);
      url.searchParams.set('key', key.token);
      // A calendar app does not say which language it reads: the one of this page
      url.searchParams.set('lang', lang);
      setFeed(url.toString());
      void queryClient.invalidateQueries({ queryKey: API_KEYS_KEY });
    },
  });
  return (
    <Sheet name={c.label} title={c.title} text={c.intro} onClose={onClose}>
      {feed ? (
        <div className="notice key-box" role="status">
          <p className="m-0"><strong>{c.ready}</strong> {c.onlyNow}</p>
          <CopyField value={feed} label={c.url} copy={t.common.copy} copied={t.common.copied}>
            <a className="button" href={feed.replace(/^https?:/, 'webcal:')}>{c.open}</a>
          </CopyField>
        </div>
      ) : (
        <div className="button-row mt-0">
          <button type="button" className="button primary" disabled={make.isPending} onClick={() => make.mutate()}>{c.create}</button>
        </div>
      )}
      <p className="hint">{c.hint}</p>
      {make.isError && <p className="error" role="alert">{errorText(make.error)}</p>}
    </Sheet>
  );
}
