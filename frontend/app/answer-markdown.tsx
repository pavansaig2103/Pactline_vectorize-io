import type { ReactNode } from 'react';

function Inline({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean);
  return <>{parts.map((part, index) => part.startsWith('**')
    ? <strong key={index} className="font-semibold text-zinc-100">{part.slice(2, -2)}</strong>
    : part.startsWith('`')
      ? <code key={index} className="rounded bg-zinc-800 px-1.5 py-0.5 text-[.9em] text-violet-200">{part.slice(1, -1)}</code>
      : <span key={index}>{part}</span>)}</>;
}

export default function AnswerMarkdown({ text }: { text: string }) {
  const lines = text.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let index = 0;
  let key = 0;

  while (index < lines.length) {
    const line = lines[index].trim();
    if (!line) { index += 1; continue; }

    if (line.startsWith('|')) {
      const rows: string[][] = [];
      while (index < lines.length && lines[index].trim().startsWith('|')) {
        const cells = lines[index].trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim());
        if (!cells.every(cell => /^:?-{2,}:?$/.test(cell))) rows.push(cells);
        index += 1;
      }
      if (rows.length) blocks.push(
        <div key={key++} className="my-4 overflow-x-auto rounded-lg border border-zinc-800">
          <table className="w-full text-left text-xs"><thead className="bg-zinc-900 text-zinc-300"><tr>{rows[0].map((cell, i) => <th key={i} className="px-3 py-2 font-semibold"><Inline text={cell}/></th>)}</tr></thead>
            <tbody>{rows.slice(1).map((row, i) => <tr key={i} className="border-t border-zinc-800 align-top">{rows[0].map((_, j) => <td key={j} className="max-w-sm px-3 py-2 leading-5 text-zinc-300"><Inline text={row[j] || ''}/></td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
      continue;
    }

    const heading = line.match(/^#{1,3}\s+(.+)$/) || line.match(/^\*\*(.+)\*\*$/);
    if (heading) {
      blocks.push(<h3 key={key++} className="mb-2 mt-4 text-sm font-semibold text-zinc-100"><Inline text={heading[1]}/></h3>);
      index += 1;
      continue;
    }

    const listMatch = line.match(/^([-*])\s+(.+)$/) || line.match(/^\d+[.)]\s+(.+)$/);
    if (listMatch) {
      const ordered = /^\d/.test(line);
      const items: string[] = [];
      while (index < lines.length) {
        const match = lines[index].trim().match(ordered ? /^\d+[.)]\s+(.+)$/ : /^[-*]\s+(.+)$/);
        if (!match) break;
        items.push(match[ordered ? 1 : 2] || match[1]);
        index += 1;
      }
      const List = ordered ? 'ol' : 'ul';
      blocks.push(<List key={key++} className={`my-2 space-y-1.5 pl-5 text-sm leading-6 text-zinc-300 ${ordered ? 'list-decimal' : 'list-disc'}`}>{items.map((item, i) => <li key={i}><Inline text={item}/></li>)}</List>);
      continue;
    }

    const paragraph = [line];
    index += 1;
    while (index < lines.length && lines[index].trim() && !lines[index].trim().startsWith('|') && !/^#{1,3}\s|^\*\*.+\*\*$|^[-*]\s|^\d+[.)]\s/.test(lines[index].trim())) {
      paragraph.push(lines[index].trim());
      index += 1;
    }
    blocks.push(<p key={key++} className="my-2 text-sm leading-6 text-zinc-300">{paragraph.map((part, i) => <span key={i}>{i > 0 && ' '}<Inline text={part}/></span>)}</p>);
  }

  return <div className="answer-content">{blocks}</div>;
}
