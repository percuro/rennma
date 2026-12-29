import type { ReactNode } from 'react';
import type { Ask, Balance } from '../../lib/types';
import { endedOn, sportName } from '../../lib/balance';
import { duration, kindName } from '../../lib/training';
import { errorText } from '../../lib/api';
import { useChangeHealth } from '../../hooks/useHealth';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { Exertion } from '../../components/Exertion';
import { useFeedback } from '../../components/feedback-context';
import type { PartProps } from './Balance';

interface AskProps extends PartProps {
  ask: Ask;
  balance: Balance;
  show: (sheet: string) => void;
}

/** The one question there is right now; the next comes only once this one is answered. */
export function AskNow({ ask, balance, show, act, busy }: AskProps) {
  const t = useT();
  const f = useFormat();
  const { asks: a } = t.balance;
  const h = t.health;
  const { toast } = useFeedback();
  const change = useChangeHealth();
  const entry = balance.health.running.find((one) => one.id === ask.entry_id);
  const off = busy || change.isPending;
  const path = `entries/${ask.entry_id}`;
  const sport = ask.modality ? sportName(ask.modality, t) : '';
  const over = () =>
    entry && change.mutate({ what: 'save', id: entry.id, entry: endedOn(entry, balance.today) }, { onSuccess: () => toast(h.wellSaved) });
  const same = () => act({ path: `${path}/unchanged`, method: 'PUT' });
  const button = (text: string, onClick: () => void) => <button key={text} type="button" className="button" disabled={off} onClick={onClick}>{text}</button>;
  const question = (text: string, buttons: ReactNode) => (
    <div className="ask" role="group" aria-label={text}>
      <p aria-hidden="true"><strong>{text}</strong></p>
      <div className="button-row mt-0">{buttons}</div>
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </div>
  );
  switch (ask.kind) {
    case 'still_ill':
      return question(a.stillIll, [button(a.stillIllYes, same), button(h.well, over)]);
    case 'injury_changed':
      return question(a.injuryChanged, [button(a.unchanged, same), button(h.fit, over), button(h.change, () => show(`entry-${ask.entry_id}`))]);
    case 'pain':
      return question(a.pain(sport), (['none', 'some', 'clear'] as const).map((pain) =>
        button(a.pains[pain], () => act({ path: `${path}/pain`, method: 'PUT', body: { modality: ask.modality, pain } }))));
    case 'block_sport':
      return question(a.block(sport), [true, false].map((block) =>
        button(block ? a.blockYes : a.blockNo, () => act({ path: `${path}/block`, method: 'PUT', body: { modality: ask.modality, block } }))));
    case 'replan':
      return question(a.replan, [true, false].map((replan) =>
        button(replan ? a.replanYes : a.replanNo, () => act({ path: `${path}/replan`, method: 'PUT', body: { replan } }, replan ? a.replanned : undefined))));
    case 'exertion': {
      const { activity } = ask;
      if (!activity) return null;
      // Which one, with two on the same day
      const when = `${activity.started_local.slice(0, 10) === balance.today ? '' : `${f.short(activity.started_local)} `}${f.clock(activity.started_local)}`;
      return (
        <div className="ask">
          <p className="subtle small">{[kindName(activity, t), when, duration(activity.seconds)].join(' · ')}</p>
          <Exertion id={activity.id} value={null} />
        </div>
      );
    }
  }
}
