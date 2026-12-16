import { marked } from 'marked';

export interface Question {
  id: string;
  title: string;
  /** HTML, in which site: addresses are still to be resolved */
  answer: string;
}
export interface Group {
  title: string;
  questions: Question[];
}

/** Reads help.md. Runs when the site is built: the pages only hold the HTML. */
export function readHelp(markdown: string): Group[] {
  const groups: Group[] = [];
  for (const part of markdown.replace(/<!--.*?-->/gs, '').split(/^(?=##? )/m)) {
    const [heading = '', ...rest] = part.split('\n');
    if (heading.startsWith('# ')) groups.push({ title: heading.slice(2).trim(), questions: [] });
    else if (heading.startsWith('## ')) {
      const [, title, id] = heading.match(/^## (.+?) \{#([a-z]+)\}\s*$/) ?? [];
      if (!title || !id) throw new Error(`help.md: no {#address} after "${heading}"`);
      const group = groups.at(-1);
      if (!group) throw new Error(`help.md: "${title}" is in no group`);
      group.questions.push({ id, title, answer: marked.parse(rest.join('\n'), { async: false }) });
    }
  }
  return groups;
}
