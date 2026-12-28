import type { HealthEntry } from '../../lib/types';
import { entryName } from '../../lib/balance';
import { errorText } from '../../lib/api';
import { useFormat } from '../../hooks/useFormat';
import { useChangeHealth, useHealth } from '../../hooks/useHealth';
import { useT } from '../../i18n';
import { HeartIcon } from '../../components/Icons';
import { Options } from '../../components/Options';
import { queryState } from '../../components/queryState';
import { SettingRow } from '../../components/SettingRow';

interface EntriesProps {
  show: (sheet: string) => void;
}

function Entries({ entries, show }: EntriesProps & { entries: HealthEntry[] }) {
  const t = useT();
  const f = useFormat();
  if (entries.length === 0) return <p className="subtle">{t.health.entriesNone}</p>;
  const days = (entry: HealthEntry) => {
    if (entry.kind === 'vacation') return `${f.date(entry.start)} – ${f.date(entry.end!)}`;
    // Well again on a day: the last one with it was the day before, but the day itself is what was entered
    const last = entry.kind === 'period' ? entry.end : entry.well_on;
    return entry.running || !last ? (entry.running ? t.health.from(f.date(entry.start)) : f.date(entry.start)) : `${f.date(entry.start)} – ${f.date(last)}`;
  };
  return (
    <ul className="group">
      {entries.map((entry) => <SettingRow key={entry.id} icon={<HeartIcon />} title={entryName(entry, t)} value={days(entry)} onOpen={() => show(`entry-${entry.id}`)} />)}
    </ul>
  );
}

/** Illnesses, injuries and vacations, the running ones first. */
export function HealthEntries({ show }: EntriesProps) {
  const h = useT().health;
  const health = useHealth();
  const { data } = health;
  if (!data) return queryState([health], false);
  return (
    <>
      <Entries entries={data.entries.filter((entry) => entry.kind !== 'period')} show={show} />
      {data.unreadable > 0 && <p className="subtle small">{h.unreadable(data.unreadable)}</p>}
      <div className="button-row">
        {!data.entries.some((entry) => entry.kind === 'illness' && entry.running) && <button type="button" className="button" onClick={() => show('ill')}>{h.ill}</button>}
        <button type="button" className="button" onClick={() => show('injured')}>{h.injured}</button>
        <button type="button" className="button" onClick={() => show('vacation')}>{h.away}</button>
      </div>
    </>
  );
}

/** Whether periods are entered at all. Off, there is no trace of them anywhere. */
export function CycleSwitch({ show }: EntriesProps) {
  const h = useT().health;
  const health = useHealth();
  const change = useChangeHealth();
  const { data } = health;
  if (!data) return queryState([health], false);
  return (
    <>
      <Options
        label={h.cycle}
        name="cycle"
        quiet
        value={data.cycle ? 'on' : 'off'}
        options={[
          { value: 'off', title: h.cycleOff, text: h.cycleOffText },
          { value: 'on', title: h.cycleOn, text: h.cycleOnText },
        ]}
        onChange={(value) => change.mutate({ what: 'cycle', on: value === 'on' })}
      />
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
      {data.cycle && (
        <div className="aside">
          <h3>{h.entries}</h3>
          <Entries entries={data.entries.filter((entry) => entry.kind === 'period')} show={show} />
          <div className="button-row"><button type="button" className="button" onClick={() => show('period')}>{h.period}</button></div>
        </div>
      )}
    </>
  );
}
