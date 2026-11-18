import { IconButton } from '@astryxdesign/core/IconButton';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react';

export function cardTypesFromOptions(options?: Record<string, unknown>): string[] | null {
  const types = options?.card_types;
  return Array.isArray(types) && types.length > 0 && types.every((type) => typeof type === 'string') ? types : null;
}

export function barrierCardOptions(types: string[] | undefined, priorities: string[] | null): Record<string, string[]> {
  return types?.length && priorities ? { card_types: priorities } : {};
}

export function BarrierCardPriorityField({ types, value, onChange, allowDefault = true, disabled }: {
  types?: string[];
  value: string[] | null;
  onChange: (value: string[] | null) => void;
  allowDefault?: boolean;
  disabled?: boolean;
}) {
  if (!types?.length) return null;

  const useDefault = allowDefault && value === null;
  const selected = value ?? types.slice(0, 1);
  const available = types.filter((type) => !selected.includes(type));

  function move(index: number, offset: -1 | 1) {
    const next = [...selected];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    onChange(next);
  }

  return (
    <div className="barrier-card-priority">
      <strong>{allowDefault ? '结界卡优先级' : '默认结界卡优先级'}</strong>
      {allowDefault && (
        <Switch label="使用设备默认优先级" value={useDefault} isDisabled={disabled}
          onChange={(enabled) => onChange(enabled ? null : selected)} />
      )}
      {!useDefault && (
        <>
          <ol className="barrier-card-order" aria-label="结界卡优先级">
            {selected.map((type, index) => (
              <li key={type}>
                <div className="barrier-card-order-row">
                  <span>{type}</span>
                  <div className="console-row">
                    <IconButton label={`上移 ${type}`} icon={<ArrowUp size={15} />} size="sm" variant="ghost"
                      isDisabled={disabled || index === 0} onClick={() => move(index, -1)} />
                    <IconButton label={`下移 ${type}`} icon={<ArrowDown size={15} />} size="sm" variant="ghost"
                      isDisabled={disabled || index === selected.length - 1} onClick={() => move(index, 1)} />
                    <IconButton label={`移除 ${type}`} icon={<Trash2 size={15} />} size="sm" variant="ghost"
                      isDisabled={disabled || selected.length === 1} onClick={() => onChange(selected.filter((entry) => entry !== type))} />
                  </div>
                </div>
              </li>
            ))}
          </ol>
          {available.length > 0 && (
            <Selector label="添加卡种" options={available} value="" placeholder="选择卡种"
              size="sm" isDisabled={disabled} onChange={(type) => onChange([...selected, type])} />
          )}
        </>
      )}
    </div>
  );
}
