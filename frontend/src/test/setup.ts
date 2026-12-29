import { vi } from 'vitest';

// Node provides navigator with the system language; tests must not depend on the machine they run on
vi.stubGlobal('navigator', { language: '', languages: [] });
// The apps show times where the browser is: here always in Vienna, on a CI runner in UTC as well
process.env.TZ = 'Europe/Vienna';
