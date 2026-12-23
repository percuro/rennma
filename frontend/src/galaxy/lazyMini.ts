import { lazy } from 'react';

/** Not part of the page's start. Without it (offline, or an update in between) the way there is a dark band. */
export const MiniSky = lazy(() => import('./MiniSky').then((loaded) => ({ default: loaded.MiniSky }), () => ({ default: () => null })));
