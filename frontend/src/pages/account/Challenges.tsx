import { useState, type FormEvent } from 'react';
import type { Challenges, Topic } from '../../lib/types';
import { errorText } from '../../lib/api';
import { useChallenges, useChangeChallenges } from '../../hooks/useChallenges';
import { useT } from '../../i18n';
import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';

const TOPICS: Topic[] = ['everyday', 'recovery', 'habit'];
/** How often a day something of one's own can be counted */
const MOST_TIMES = 20;

/** What the three of the day are drawn from: ready ones to switch off, and one's own. */
export function ChallengeChoice() {
  const challenges = useChallenges();
  if (!challenges.data) return queryState([challenges], false);
  return <Lists data={challenges.data} />;
}

function Lists({ data }: { data: Challenges }) {
  const t = useT();
  const c = t.challenges;
  const { topics } = t.balance.challenge;
  const { confirm } = useFeedback();
  const change = useChangeChallenges();
  const [adding, setAdding] = useState(false);
  const remove = async (own: Challenges['own'][number]) => {
    if (await confirm(c.removeAsk(own.text), { confirmLabel: c.remove, danger: true })) change.mutate({ what: 'remove', id: own.id });
  };
  return (
    <>
      {TOPICS.map((topic) => (
        <fieldset key={topic} className="plain">
          <legend>{topics[topic]}</legend>
          {data.ready.filter((one) => one.topic === topic).map((one) => (
            <label key={one.key} className="check">
              <input type="checkbox" checked={one.on} disabled={change.isPending} onChange={(e) => change.mutate({ what: 'switch', key: one.key, on: e.target.checked })} />
              <span>{one.text}{one.measured && <span className="subtle small"> · {c.measured}</span>}{one.times > 1 && <span className="subtle small"> · {c.timesADay(one.times)}</span>}</span>
            </label>
          ))}
        </fieldset>
      ))}
      <div className="aside">
        <h3>{c.own}</h3>
        {data.own.length > 0 && (
          <ul className="list">
            {data.own.map((own) => (
              <li key={own.id} className="row wrap">
                <span className="main"><span className="title">{own.text}</span><span className="meta">{[topics[own.topic], own.times > 1 && c.timesADay(own.times)].filter(Boolean).join(' · ')}</span></span>
                <button type="button" className="button small" disabled={change.isPending} onClick={() => void remove(own)}>{c.remove}</button>
              </li>
            ))}
          </ul>
        )}
        {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
        {adding ? <NewChallenge onDone={() => setAdding(false)} /> : <button type="button" className="button wide" onClick={() => setAdding(true)}>{c.add}</button>}
      </div>
    </>
  );
}

function NewChallenge({ onDone }: { onDone: () => void }) {
  const t = useT();
  const c = t.challenges;
  const change = useChangeChallenges();
  const [text, setText] = useState('');
  const [topic, setTopic] = useState<Topic>('habit');
  const [times, setTimes] = useState(1);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (text.trim()) change.mutate({ what: 'add', text: text.trim(), topic, times }, { onSuccess: onDone });
  };
  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{c.what}</span>
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={120} required placeholder={c.whatHint} autoFocus />
      </label>
      <label className="field">
        <span>{c.topic}</span>
        <select value={topic} onChange={(e) => setTopic(e.target.value as Topic)}>
          {TOPICS.map((one) => <option key={one} value={one}>{t.balance.challenge.topics[one]}</option>)}
        </select>
      </label>
      <label className="field">
        <span>{c.times}</span>
        <select value={times} onChange={(e) => setTimes(Number(e.target.value))}>
          {Array.from({ length: MOST_TIMES }, (_, index) => index + 1).map((n) => <option key={n} value={n}>{n === 1 ? c.once : c.timesADay(n)}</option>)}
        </select>
      </label>
      {change.isError && <p className="error m-0" role="alert">{errorText(change.error)}</p>}
      <div className="button-row mt-0">
        <button type="submit" className="button primary" disabled={change.isPending || !text.trim()}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={onDone}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
