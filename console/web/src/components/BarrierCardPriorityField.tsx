import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { Button } from '@astryxdesign/core/Button';
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react';

export function cardTypesFromOptions(options?: Record<string, unknown>): string[] | null {
  const types = options?.card_types;
  return Array.isArray(types) && types.length > 0 && types.every((type) => typeof type === 'string') ? types : null;
}

interface BarrierCardPriorityDraft {
  useDefault: boolean;
  order: string[];
}

export function readBarrierCardPriority(options?: Record<string, unknown>): BarrierCardPriorityDraft {
  const order = cardTypesFromOptions(options);
  return { useDefault: order === null, order: order ?? [] };
}

export function barrierCardOptions(types: string[] | undefined, value: BarrierCardPriorityDraft): Record<string, string[]> {
  return types?.length && !value.useDefault ? { card_types: value.order } : {};
}

export function BarrierCardPriorityField({ types, value, onChange, isPhone, allowDefault = true, disabled }: {
  types?: string[];
  value: BarrierCardPriorityDraft;
  onChange: (value: BarrierCardPriorityDraft) => void;
  isPhone: boolean;
  allowDefault?: boolean;
  disabled?: boolean;
}) {
  if (!types?.length) return null;

  const useDefault = allowDefault && value.useDefault;
  const selected = value.order.length ? value.order : types.slice(0, 1);
  const available = types.filter((type) => !selected.includes(type));
  const changeOrder = (order: string[]) => onChange({ useDefault: false, order });

  function move(index: number, position: number) {
    const next = [...selected];
    const [type] = next.splice(index, 1);
    next.splice(position, 0, type);
    changeOrder(next);
  }
  const remove = (type: string) => changeOrder(selected.filter((entry) => entry !== type));

  return (
    <div className="barrier-card-priority">
      <strong>{allowDefault ? '结界卡优先级' : '默认结界卡优先级'}</strong>
      {allowDefault && (
        <Switch label="使用设备默认优先级" value={useDefault} isDisabled={disabled}
          onChange={(enabled) => onChange({ useDefault: enabled, order: selected })} />
      )}
      {useDefault && value.order.length > 0 && (
        <p className="console-muted barrier-card-saved-order">保留的自选顺序 {value.order.join(' → ')}</p>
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
                      className={isPhone ? 'touch-target-btn' : undefined}
                      isDisabled={disabled || index === 0} onClick={() => move(index, index - 1)} />
                    <IconButton label={`下移 ${type}`} icon={<ArrowDown size={15} />} size="sm" variant="ghost"
                      className={isPhone ? 'touch-target-btn' : undefined}
                      isDisabled={disabled || index === selected.length - 1} onClick={() => move(index, index + 1)} />
                    {isPhone ? (
                      <MoreMenu label={`卡种操作 ${type}`} size="sm" className="touch-target-btn" presentation="bottom-sheet"
                        isDisabled={disabled || selected.length === 1} items={[
                          { label: '移到首位', isDisabled: index === 0, onClick: () => move(index, 0) },
                          { label: '移除卡种', variant: 'destructive', onClick: () => remove(type) },
                        ]} />
                    ) : (
                      <IconButton label={`移除 ${type}`} icon={<Trash2 size={15} />} size="sm" variant="ghost"
                        isDisabled={disabled || selected.length === 1} onClick={() => remove(type)} />
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ol>
          {available.length > 0 && (isPhone ? (
            <div className="barrier-card-add">
              <div className="barrier-card-add-heading">
                <span className="console-muted">添加卡种</span>
                {available.length > 1 && (
                  <Button label={`添加其余 ${available.length} 种`} size="sm" variant="ghost"
                    className="touch-target-btn" isDisabled={disabled}
                    onClick={() => changeOrder([...selected, ...available])} />
                )}
              </div>
              <div className="console-row" role="group" aria-label="添加卡种">
                {available.map((type) => (
                  <Button key={type} label={type} aria-label={`添加 ${type}`} icon={<Plus size={15} />}
                    variant="secondary" size="sm" className="touch-target-btn" isDisabled={disabled}
                    onClick={() => changeOrder([...selected, type])} />
                ))}
              </div>
            </div>
          ) : (
            <Selector label="添加卡种" options={available} value="" placeholder="选择卡种"
              size="sm" isDisabled={disabled} onChange={(type) => changeOrder([...selected, type])} />
          ))}
        </>
      )}
    </div>
  );
}
