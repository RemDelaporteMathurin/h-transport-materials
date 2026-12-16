import { readHelp } from '#lib/help.ts';
import text from '#lib/help.md?raw';

export const load = () => ({ groups: readHelp(text) });
