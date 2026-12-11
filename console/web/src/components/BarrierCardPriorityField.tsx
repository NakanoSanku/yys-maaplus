import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { IconButton } from '@astryxdesign/core/IconButton';
import { List, ListItem } from '@astryxdesign/core/List';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react';

export function cardTypesFromOptions(options?: Record<string, unknown>): string[] | null {
  const types = options?.card_types;
  return Array.isArray(types) && types.length > 0 && types.every((type) => typeof type === 'string') ? types : null;
}

export interface BarrierCardPriorityDraft {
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

export function BarrierCardPriorityField({ types, value, onChange, isPhone, allowDefault = true, showTitle = true, disabled }: {
  types?: string[];
  value: BarrierCardPriorityDraft;
  onChange: (value: BarrierCardPriorityDraft) => void;
  isPhone: boolean;
  allowDefault?: boolean;
  showTitle?: boolean;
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
    <VStack gap={2}>
      {showTitle && <Text type="label" weight="semibold">{allowDefault ? '结界卡优先级' : '默认结界卡优先级'}</Text>}
      {allowDefault && (
        <CheckboxInput label="使用设备默认优先级" value={useDefault} isDisabled={disabled}
          onChange={(enabled) => onChange({ useDefault: enabled, order: selected })} />
      )}
      {useDefault && value.order.length > 0 && (
        <Text type="supporting">保留的自选顺序 {value.order.join(' → ')}</Text>
      )}
      {!useDefault && (
        <>
          {selected.length > 1 && (
            <HStack gap={2} justify="between" align="center" wrap="wrap">
              <Text type="supporting">缺货时按顺序尝试下一种</Text>
              <Button label="只保留首选" size="sm" variant="ghost"
                className={isPhone ? 'touch-target-btn' : undefined} isDisabled={disabled}
                onClick={() => changeOrder(selected.slice(0, 1))} />
            </HStack>
          )}
          <List edge="flush" hasDividers aria-label="结界卡优先级">
            {selected.map((type, index) => (
              <ListItem
                key={type}
                align="center"
                startContent={<span className="yys-priority-index" aria-hidden="true">{index + 1}.</span>}
                label={type}
                endContent={(
                  <HStack gap={0.5} align="center">
                    <IconButton label={`上移 ${type}`} tooltip="上移" icon={<ArrowUp size={15} />} size="sm" variant="ghost"
                      className={isPhone ? 'touch-target-btn' : undefined}
                      isDisabled={disabled || index === 0} onClick={() => move(index, index - 1)} />
                    <IconButton label={`下移 ${type}`} tooltip="下移" icon={<ArrowDown size={15} />} size="sm" variant="ghost"
                      className={isPhone ? 'touch-target-btn' : undefined}
                      isDisabled={disabled || index === selected.length - 1} onClick={() => move(index, index + 1)} />
                    {isPhone ? (
                      <MoreMenu label={`卡种操作 ${type}`} size="sm" className="touch-target-btn" presentation="bottom-sheet"
                        isDisabled={disabled || selected.length === 1} items={[
                          { label: '移到首位', isDisabled: index === 0, onClick: () => move(index, 0) },
                          { label: '移除卡种', variant: 'destructive', onClick: () => remove(type) },
                        ]} />
                    ) : (
                      <IconButton label={`移除 ${type}`} tooltip="移除" icon={<Trash2 size={15} />} size="sm" variant="ghost"
                        isDisabled={disabled || selected.length === 1} onClick={() => remove(type)} />
                    )}
                  </HStack>
                )}
              />
            ))}
          </List>
          {available.length > 0 && (
            <VStack gap={2}>
              <HStack gap={2} justify="between" align="center" wrap="wrap">
                <Text type="supporting">添加备选卡种</Text>
                {available.length > 1 && (
                  <Button
                    label={`添加其余 ${available.length} 种`}
                    size="sm"
                    variant="ghost"
                    className={isPhone ? 'touch-target-btn' : undefined}
                    isDisabled={disabled}
                    onClick={() => changeOrder([...selected, ...available])}
                  />
                )}
              </HStack>
              <HStack gap={1.5} wrap="wrap" role="group" aria-label="添加卡种">
                {available.map((type) => (
                  <Button
                    key={type}
                    label={type}
                    aria-label={`添加 ${type}`}
                    icon={<Plus size={14} />}
                    variant="secondary"
                    size="sm"
                    className={isPhone ? 'touch-target-btn' : undefined}
                    isDisabled={disabled}
                    onClick={() => changeOrder([...selected, type])}
                  />
                ))}
              </HStack>
            </VStack>
          )}
        </>
      )}
    </VStack>
  );
}
