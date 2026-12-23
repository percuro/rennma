import type { Rule } from '../lib/types';
import { useT } from '../i18n';

/** What the plan rests on: each rule in a sentence, how well it is known, and where that comes from. */
export function Rules({ rules }: { rules: Rule[] }) {
  const s = useT().plan.session;
  return (
    <ul className="list why">
      {rules.map((rule) => (
        <li key={rule.rule}>
          <p>{rule.text}</p>
          <p className="subtle small">{s.evidence(rule.evidence)}</p>
          {rule.sources.length > 0 && (
            <details>
              <summary className="link-button">{s.sources} ({rule.sources.length})</summary>
              <ul className="small">
                {rule.sources.map((source) => <li key={source.doi || source.cite}>{source.doi ? <a href={`https://doi.org/${source.doi}`} target="_blank" rel="noreferrer">{source.cite}</a> : source.cite}</li>)}
              </ul>
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}
