import { useState, type FormEvent, type ReactNode } from 'react';
import type { BodyPart, EntryWrite, HealthEntry, Modality, Severity, SportLimit } from '../lib/types';
import { errorText } from '../lib/api';
import { ENTRY_NAME, sportName } from '../lib/balance';
import { addDays } from '../lib/dates';
import { useFormat } from '../hooks/useFormat';
import { useChangeHealth, useHealth } from '../hooks/useHealth';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import { useFeedback } from './feedback-context';
import { Options } from './Options';
import { queryState } from './queryState';
import { Sheet } from './Sheet';

const KINDS = { ill: 'illness', injured: 'injury', vacation: 'vacation', period: 'period' } as const;
/** How far back something can have begun, and how far ahead a vacation can lie */
const DAYS_BACK = 400;
const DAYS_AHEAD = 400;

/**
 * The sheet to enter an illness, an injury, a vacation or the start of a period, or to change one (`entry-12`).
 * The names stand in the address, so the page and the profile open the same. Null for any other name.
 */
export function EntrySheet({ name, onClose }: { name: string; onClose: () => void }) {
  const t = useT();
  const f = useFormat();
  const h = t.health;
  const id = /^entry-(\d+)$/.exec(name)?.[1];
  const health = useHealth();
  const entry = id ? health.data?.entries.find((one) => one.id === Number(id)) : undefined;
  const kind = entry?.kind ?? (name in KINDS ? KINDS[name as keyof typeof KINDS] : null);
  if (!kind && !id) return null;
  // Deleted in the meantime, or a link from somewhere else
  if (id && health.data && !entry) return null;
  // Not switched on: there is no trace of it
  if (kind === 'period' && health.data && !health.data.cycle) return null;
  const titles = { illness: h.ill, injury: h.injured, vacation: h.away, period: h.period };
  const texts = { illness: h.illnessText, injury: h.injuryText, vacation: h.vacationText, period: h.periodText };
  const since = entry && (entry.kind === 'vacation' ? f.range(entry.start, entry.end!) : h.from(f.dayMonth(entry.start)));
  return (
    <Sheet
      name={kind ? h[ENTRY_NAME[kind]] : h.title}
      title={since ?? (kind ? titles[kind] : '')}
      text={kind && !entry ? texts[kind] : undefined}
      onClose={onClose}
    >
      {queryState([health], !!health.data)}
      {health.data && kind && <EntryForm kind={kind} entry={entry} sports={health.data.sports} onDone={onClose} />}
    </Sheet>
  );
}

interface EntryFormProps {
  kind: HealthEntry['kind'];
  entry?: HealthEntry;
  /** What an injury or a vacation can be entered for */
  sports: Modality[];
  onDone: () => void;
}

export function EntryForm({ kind, entry, sports, onDone }: EntryFormProps) {
  const t = useT();
  const f = useFormat();
  const h = t.health;
  const { today } = useSession();
  const { toast, confirm } = useFeedback();
  const change = useChangeHealth();
  const [start, setStart] = useState(entry?.start ?? today);
  // Of an illness or injury the first day without it, of a vacation or a period its last day
  const vacation = kind === 'vacation';
  const [end, setEnd] = useState((vacation || kind === 'period' ? entry?.end : entry?.well_on) ?? '');
  const [severity, setSeverity] = useState<Severity>(entry?.severity ?? 'mild');
  const [part, setPart] = useState<BodyPart | ''>(entry?.body_part ?? '');
  const [levels, setLevels] = useState<Partial<Record<Modality, SportLimit>>>(() => Object.fromEntries((entry?.sports ?? []).map((sport) => [sport.modality, sport.level])));
  const [possible, setPossible] = useState<Modality[]>(entry?.possible ?? []);
  const [problem, setProblem] = useState<string | null>(null);
  const all = [...new Set([...sports, ...(entry?.sports ?? []).map((sport) => sport.modality), ...(entry?.possible ?? [])])];
  const done = (message: string) => ({
    onSuccess: () => {
      toast(message);
      onDone();
    },
  });

  const written = (): EntryWrite => {
    if (kind === 'illness') return { kind, start, well_on: end || null, severity };
    if (kind === 'vacation') return { kind, start, end, possible: all.filter((modality) => possible.includes(modality)) };
    if (kind === 'period') return { kind, start, end: end || null };
    // "As usual" is only worth saying for a sport that was limited before
    const limited = all.map((modality) => ({ modality, level: levels[modality] ?? 'free' })).filter(({ modality, level }) => level !== 'free' || entry?.sports.some((sport) => sport.modality === modality));
    return { kind, start, well_on: end || null, body_part: part || null, sports: limited };
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const limited = Object.values(levels).some((level) => level !== 'free');
    const wrong = kind === 'injury' && !limited && !(entry && end) ? h.levelMissing : null;
    setProblem(wrong);
    if (!wrong) change.mutate({ what: 'save', id: entry?.id, entry: written() }, done(end && (kind === 'illness' || kind === 'injury') ? h.wellSaved : h.saved));
  };
  const remove = async (there: HealthEntry) => {
    const name = h[ENTRY_NAME[there.kind]];
    if (await confirm(h.removeAsk(name, f.dayMonth(there.start)), { confirmLabel: h.remove, danger: true })) change.mutate({ what: 'delete', id: there.id }, done(t.common.deleted));
  };
  const day = (label: string, value: string, min: string, set: (value: string) => void, required = false): ReactNode => (
    <label className="field">
      <span>{label}</span>
      <input type="date" value={value} min={min} max={vacation ? addDays(today, DAYS_AHEAD) : today} required={required} onChange={(e) => set(e.target.value)} />
    </label>
  );
  const error = problem ?? (change.isError ? errorText(change.error) : null);
  return (
    <form className="form" onSubmit={submit}>
      {kind === 'illness' && (
        <Options
          label={h.howBad}
          name="severity"
          value={severity}
          options={(['mild', 'severe'] as const).map((value) => ({ value, title: h.severities[value].name, text: h.severities[value].text }))}
          onChange={setSeverity}
        />
      )}
      {kind === 'injury' && (
        <fieldset className="plain">
          <legend>{h.whatWorks}</legend>
          <div className="limits">
            {all.map((modality) => (
              <label key={modality} className="limit">
                <span>{sportName(modality, t)}</span>
                <select
                  value={levels[modality] ?? 'free'}
                  onChange={(e) => {
                    setLevels({ ...levels, [modality]: e.target.value as SportLimit });
                    setProblem(null);
                  }}
                >
                  {(['free', 'easy', 'no'] as const).map((level) => <option key={level} value={level}>{h.levels[level]}</option>)}
                </select>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {day(vacation ? h.vacationFirst : kind === 'period' ? h.startedOn : h.since, start, addDays(today, -DAYS_BACK), setStart, true)}
      {vacation && day(h.vacationLast, end, start, setEnd, true)}
      {vacation && (
        <fieldset className="plain">
          <legend>{h.whatThere}</legend>
          {all.map((modality) => (
            <label key={modality} className="check">
              <input type="checkbox" checked={possible.includes(modality)} onChange={(e) => setPossible(e.target.checked ? [...possible, modality] : possible.filter((one) => one !== modality))} />
              <span>{sportName(modality, t)}</span>
            </label>
          ))}
          <p className="subtle small m-0">{h.whatThereHint}</p>
        </fieldset>
      )}
      {kind === 'injury' && (
        <label className="field">
          <span>{h.part}</span>
          <select value={part} onChange={(e) => setPart(e.target.value as BodyPart | '')}>
            <option value="">{h.noPart}</option>
            {(Object.keys(h.parts) as BodyPart[]).map((name) => <option key={name} value={name}>{h.parts[name]}</option>)}
          </select>
        </label>
      )}
      {/* The end is asked for only where there is something that can have ended */}
      {!vacation && (entry || kind === 'period' || start < today) && day(kind === 'period' ? h.lastDay : kind === 'illness' ? h.wellSince : h.fitSince, end, start, setEnd)}
      {(kind === 'illness' || kind === 'injury') && <p className="subtle small m-0">{kind === 'illness' ? h.illnessDoctor : h.injuryDoctor}</p>}
      <p className="subtle small m-0">{h.private}</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="button-row mt-0">
        <button type="submit" className="button primary" disabled={change.isPending}>{t.common.save}</button>
        {entry && <button type="button" className="button danger" disabled={change.isPending} onClick={() => void remove(entry)}>{h.remove}</button>}
      </div>
    </form>
  );
}
