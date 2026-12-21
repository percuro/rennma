import type { CSSProperties, ReactNode } from 'react';
import { Link } from 'react-router-dom';

interface TileProps {
  title: string;
  icon: ReactNode;
  /** The page with the details; the whole tile opens it */
  to?: string;
  /** The name of that link: "Trainingszeit diese Woche: zum Verlauf" */
  opens?: string;
  /** The place in the row of tiles that rise one after the other */
  order: number;
  className?: string;
  children: ReactNode;
}

/** One thing at a glance: a number or a sentence first, its instrument beside it. */
export function Tile({ title, icon, to, opens, order, className = '', children }: TileProps) {
  return (
    <section className={`tile ${className}`.trim()} style={{ '--n': order } as CSSProperties} aria-label={title}>
      <h2 className="tile-head">{icon}{title}</h2>
      {children}
      {to && <Link className="cover" to={to} aria-label={opens ?? title} viewTransition />}
    </section>
  );
}
