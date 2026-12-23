import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRightIcon } from './Icons';

interface SettingRowProps {
  icon: ReactNode;
  title: string;
  /** What is set at the moment, in words */
  value?: ReactNode;
  badge?: ReactNode;
  /** Where it is changed: a page of its own … */
  to?: string;
  /** … or a sheet */
  onOpen?: () => void;
}

/** A setting in a group of rows: its name, what is set, and the way to change it. Nothing is edited here. */
export function SettingRow({ icon, title, value, badge, to, onOpen }: SettingRowProps) {
  const inside = (
    <>
      <span className="row-icon">{icon}</span>
      <span className="main">
        <span className="title">{title}</span>
        {value && <span className="meta">{value}</span>}
      </span>
      {badge}
      <ChevronRightIcon />
    </>
  );
  return <li>{to ? <Link className="row" to={to} viewTransition>{inside}</Link> : <button type="button" className="row" onClick={onOpen}>{inside}</button>}</li>;
}
