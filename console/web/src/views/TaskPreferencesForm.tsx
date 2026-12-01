import { useId, type ReactNode } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { Heading } from '@astryxdesign/core/Heading';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import type { ConfigView } from '../api/types';
import { BarrierCardPriorityField, readBarrierCardPriority } from '../components/BarrierCardPriorityField';

// Checked against yys/settings.py by tests/test_console_form_options.py.
export const FOSTER_STRATEGY_OPTIONS = [
  { value: 'all_cards', label: '按综合收益排序' },
  { value: 'taiko_only', label: '优先太鼓' },
  { value: 'douyu_only', label: '优先斗鱼' },
  { value: 'taiko_required', label: '仅太鼓（无太鼓跳过）' },
  { value: 'douyu_required', label: '仅斗鱼（无斗鱼跳过）' },
];

export const FOSTER_SEARCH_SCOPE_OPTIONS = [
  { value: 'all', label: '全部好友（含跨区）' },
  { value: 'friends', label: '仅本区好友' },
  { value: 'cross_region', label: '仅跨区好友' },
];

function strVal(obj: Record<string, unknown> | undefined, key: string, fallback: string): string {
  const value = obj?.[key];
  return typeof value === 'string' ? value : fallback;
}

function boolVal(obj: Record<string, unknown> | undefined, key: string, fallback: boolean): boolean {
  const value = obj?.[key];
  return typeof value === 'boolean' ? value : fallback;
}

export function TaskPreferencesForm({
  deviceName,
  settings,
  battleDefaults,
  barrierCardTypes,
  notice,
  actions,
  dirtySummary,
  isPhone,
  disabled,
  onChange,
  onSave,
}: {
  deviceName?: string;
  settings?: ConfigView['settings'];
  battleDefaults?: ReactNode;
  barrierCardTypes?: string[];
  notice?: ReactNode;
  actions?: ReactNode;
  dirtySummary?: string;
  isPhone: boolean;
  disabled: boolean;
  onChange: (section: string, key: string, value: unknown) => void;
  onSave: () => void;
}) {
  const id = useId();
  const fosterSec = settings?.foster;
  const guardSec = settings?.guards;
  const guards = [
    {
      key: 'auto_login',
      label: '断线后自动重新登录',
      description: '掉线返回登录界面时自动重新进入游戏',
      checked: boolVal(guardSec, 'auto_login', true),
    },
    {
      key: 'restart_on_disconnect',
      label: '断线后自动重启游戏',
      description: '客户端异常退出或断连超时后自动重启',
      checked: boolVal(guardSec, 'restart_on_disconnect', true),
    },
    {
      key: 'auto_confirm_kicked',
      label: '被顶号时自动确认重连',
      description: '检测到顶号弹窗时自动重连（保存时需二次确认）',
      checked: boolVal(guardSec, 'auto_confirm_kicked', false),
    },
  ];

  return (
    <form
      aria-labelledby={id}
      onSubmit={(event) => {
        event.preventDefault();
        onSave();
      }}
    >
      <Card padding={0} className="yys-settings-card-shell">
        <Layout
          height="auto"
          defaultHasDividers
          header={(
            <LayoutHeader padding={4}>
              <HStack justify="between" align="start" gap={2} wrap="wrap">
                <VStack gap={0.5} className="yys-settings-header-main">
                  <Heading level={2} id={id}>任务配置</Heading>
                  <Text type="supporting">管理战斗默认值、寄养结界与异常恢复策略</Text>
                </VStack>
                <Token size="sm" label={deviceName ?? '默认设备配置'} />
              </HStack>
            </LayoutHeader>
          )}
          content={(
            <LayoutContent padding={0} isScrollable={false}>
              <VStack>
                {notice && (
                  <Section variant="transparent" padding={4} dividers={['bottom']}>
                    {notice}
                  </Section>
                )}
                {settings && (
                  <>
                    {battleDefaults}
                    <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-labelledby={`${id}-barrier`}>
                      <VStack gap={3}>
                        <VStack gap={0.5}>
                          <Heading level={3} id={`${id}-barrier`}>寄养与结界</Heading>
                          <Text type="supporting">用于自动寄养选卡及结界卡耗尽时的默认放卡顺序。</Text>
                        </VStack>
                        <div className="yys-settings-field-grid">
                          <Selector
                            label="寄养选卡策略"
                            options={FOSTER_STRATEGY_OPTIONS}
                            value={strVal(fosterSec, 'strategy', 'all_cards')}
                            isDisabled={disabled}
                            width="100%"
                            presentation={isPhone ? 'bottom-sheet' : undefined}
                            onChange={(value) => onChange('foster', 'strategy', value)}
                          />
                          <Selector
                            label="寄养查找范围"
                            options={FOSTER_SEARCH_SCOPE_OPTIONS}
                            value={strVal(fosterSec, 'search_scope', 'all')}
                            isDisabled={disabled}
                            width="100%"
                            presentation={isPhone ? 'bottom-sheet' : undefined}
                            onChange={(value) => onChange('foster', 'search_scope', value)}
                          />
                        </div>
                        <div className="yys-barrier-priority-box">
                          <BarrierCardPriorityField
                            isPhone={isPhone}
                            types={barrierCardTypes}
                            allowDefault={false}
                            disabled={disabled}
                            value={readBarrierCardPriority(settings.barrier_card)}
                            onChange={({ order }) => onChange('barrier_card', 'card_types', order)}
                          />
                        </div>
                      </VStack>
                    </Section>
                    <Section variant="transparent" padding={4} role="region" aria-labelledby={`${id}-guards`}>
                      <VStack gap={3}>
                        <VStack gap={0.5}>
                          <Heading level={3} id={`${id}-guards`}>守卫与恢复</Heading>
                          <Text type="supporting">控制挂机期间遇到断线、闪退或顶号时的自动恢复动作。</Text>
                        </VStack>
                        <CheckboxList
                          label="自动处理"
                          isLabelHidden
                          isDisabled={disabled}
                          value={guards.filter(({ checked }) => checked).map(({ key }) => key)}
                          onChange={(selected) => {
                            for (const { key, checked } of guards) {
                              const value = selected.includes(key);
                              if (value !== checked) onChange('guards', key, value);
                            }
                          }}
                        >
                          {guards.map(({ key, label, description }) => (
                            <CheckboxListItem
                              key={key}
                              value={key}
                              align="first-line"
                              label={label}
                              description={description}
                            />
                          ))}
                        </CheckboxList>
                      </VStack>
                    </Section>
                  </>
                )}
              </VStack>
            </LayoutContent>
          )}
          footer={actions && (
            <LayoutFooter padding={4} className="yys-settings-sticky-footer">
              <HStack justify="between" align="center" gap={2} wrap="wrap">
                <Text type="supporting">{dirtySummary ?? '存在未保存的修改'}</Text>
                <HStack gap={2} align="center" className="yys-plan-footer-actions">
                  {actions}
                </HStack>
              </HStack>
            </LayoutFooter>
          )}
        />
      </Card>
    </form>
  );
}
