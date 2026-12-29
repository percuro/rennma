import { useId } from 'react';
import type { Plan } from '../../lib/types';
import { errorText } from '../../lib/api';
import { hasTraining } from '../../lib/balance';
import { useBalance, useChangeBalance, type BalanceChange } from '../../hooks/useBalance';
import { useT } from '../../i18n';
import { useFeedback } from '../../components/feedback-context';
import { MoonIcon, SunIcon } from '../../components/Icons';
import { queryState } from '../../components/queryState';
import { AskNow } from './Ask';
import { ChallengeOfTheDay } from './Challenge';
import { EveningPart } from './Evening';
import { HealthNowPart } from './Health';
import { MorningPart, Why } from './Morning';
import { TrainingOfTheDay } from './Training';

/** One answer or tap, and what is said once it is done */
export type Act = (change: BalanceChange, said?: string) => void;

export interface PartProps {
  act: Act;
  busy: boolean;
}

/**
 * In the morning first today's training, then how the night was; in the evening what the day was and what comes
 * tomorrow. One question at a time, and below it the challenges to choose from. The chosen one moves up:
 * it is what the page is opened for during the day.
 */
export function BalanceOfTheDay({ plan, show }: { plan: Plan | null; show: (sheet: string) => void }) {
  const t = useT();
  const id = useId();
  const balance = useBalance();
  const change = useChangeBalance();
  const { toast } = useFeedback();
  const { data } = balance;
  if (!data) return queryState([balance], false);
  const act: Act = (what, said) => change.mutate(what, { onSuccess: () => { if (said) toast(said); } });
  const part = { act, busy: change.isPending };
  const evening = data.part === 'evening' && data.evening !== null;
  const asking = !evening && data.morning.asks_feeling;
  const { chosen } = data.challenge;
  // First how one feels, then what the night was like and what one sets out to do
  const challenge = <ChallengeOfTheDay challenge={asking ? { ...data.challenge, yesterday: null } : data.challenge} evening={evening} {...part} />;
  const training = !evening && hasTraining(data.morning);
  const health = <HealthNowPart health={data.health} today={data.today} asked={data.ask} show={show} />;
  // Where it was tapped: a session has its answer beside it, everything else in the card of the day
  const failed = change.isError && <p className="error" role="alert">{errorText(change.error)}</p>;
  const ofSession = training && /^(sessions|vacation)/.test(change.variables?.path ?? '');
  return (
    <>
      {training && <TrainingOfTheDay morning={data.morning} plan={plan} {...part}>{ofSession && failed}{health}</TrainingOfTheDay>}
      {chosen && challenge}
      <section className="card pane balance" aria-labelledby={id}>
        <h2 id={id} className="tile-head">{evening ? <MoonIcon /> : <SunIcon />}{evening ? t.balance.evening : t.balance.morning}</h2>
        {data.ask && <AskNow key={`${data.ask.kind}-${data.ask.entry_id ?? data.ask.activity?.id ?? ''}`} ask={data.ask} balance={data} show={show} {...part} />}
        {evening
          ? <EveningPart evening={data.evening!} morning={data.morning} plan={plan} {...part} />
          : <MorningPart morning={data.morning} {...part} />}
        {!evening && !training && !asking && <Why rules={data.morning.why} />}
        {!ofSession && failed}
        {!training && health}
      </section>
      {!chosen && !asking && challenge}
    </>
  );
}
