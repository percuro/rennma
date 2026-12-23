import { useSyncExternalStore } from 'react';

const WIDE = '(min-width: 52.5rem)';

function subscribe(changed: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener('change', changed);
  return () => query.removeEventListener('change', changed);
}

/** A wide window (design language, "Fensterklassen"): only where a drawing has to know; layout is for CSS. */
export function useWide(): boolean {
  return useSyncExternalStore(subscribe, () => window.matchMedia(WIDE).matches, () => false);
}
