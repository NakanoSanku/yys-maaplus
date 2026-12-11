import { useEffect, useId, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';

export interface ConsoleCommand {
  id: string;
  label: string;
  keywords?: string;
  run: () => void;
}

function matchScore(command: ConsoleCommand, text: string) {
  if (!text) return 0;
  const value = (command.label + ' ' + (command.keywords ?? '')).normalize('NFKC').toLocaleLowerCase();
  const at = value.indexOf(text);
  if (at >= 0) return at;
  let position = -1;
  for (const character of text) {
    position = value.indexOf(character, position + 1);
    if (position < 0) return Infinity;
  }
  return 100 + position;
}

export function CommandPalette({ open, onOpenChange, commands }: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  commands: ConsoleCommand[];
}) {
  const prefix = useId();
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState(0);
  const search = query.trim().normalize('NFKC').toLocaleLowerCase();
  const visible = commands.map((command) => ({ command, score: matchScore(command, search) }))
    .filter(({ score }) => Number.isFinite(score)).sort((a, b) => a.score - b.score).slice(0, 24);
  const index = Math.min(Math.max(0, selected), visible.length - 1);
  useEffect(() => {
    if (open && index >= 0) document.getElementById(`${prefix}-${index}`)?.scrollIntoView?.({ block: 'nearest' });
  }, [open, prefix, index]);
  useEffect(() => {
    if (!open) { setQuery(''); setSelected(0); }
  }, [open]);

  const run = (command: ConsoleCommand) => {
    onOpenChange(false);
    command.run();
  };
  return <Dialog isOpen={open} onOpenChange={onOpenChange} width={520} maxHeight="72dvh" padding={0}>
    <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="命令面板" onOpenChange={onOpenChange} /></LayoutHeader>}
      content={<LayoutContent padding={3}>
        <div className="yys-command-search">
          {open && <TextInput label="搜索命令" type="search" enterKeyHint="search" hasAutoFocus hasClear
            width="100%" value={query} onChange={(next) => { setSelected(0); setQuery(next); }}
            onEnter={() => { if (index >= 0) run(visible[index].command); }}
            onKeyDown={(event) => {
              if (!visible.length || event.nativeEvent.isComposing || !['ArrowDown', 'ArrowUp'].includes(event.key)) return;
              event.preventDefault();
              setSelected((index + (event.key === 'ArrowDown' ? 1 : visible.length - 1)) % visible.length);
            }} />}
        </div>
        <ul className="yys-command-list" aria-label="可执行命令">
          {visible.map(({ command }, row) => <li key={command.id} id={`${prefix}-${row}`}>
            <Button label={command.label} variant={index === row ? 'secondary' : 'ghost'} width="100%"
              aria-current={index === row ? 'true' : undefined} onClick={() => run(command)} />
          </li>)}
        </ul>
        {visible.length === 0 && <Text display="block" type="supporting" role="status">没有匹配的命令</Text>}
      </LayoutContent>} />
  </Dialog>;
}
