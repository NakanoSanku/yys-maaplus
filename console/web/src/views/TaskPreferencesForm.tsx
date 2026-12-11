import { useId, type ReactNode } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { AdvancedPreferences } from './AdvancedPreferences';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import type { ChallengeField } from '../api/types';
import { TaskMultiChoiceField } from '../components/TaskMultiChoiceField';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { Sparkles } from 'lucide-react';
import type { ConfigView } from '../api/types';
import { BarrierCardPriorityField, readBarrierCardPriority } from '../components/BarrierCardPriorityField';
import { PanelHeader } from '../components/Panel';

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
  deviceName, shopField,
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
  shopField?: ChallengeField;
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
  const humanSec = settings?.humanization;
  const humanLevel = strVal(humanSec, 'level', 'off');
  const fatigueMinutes = typeof humanSec?.fatigue_after_minutes === 'number' ? humanSec.fatigue_after_minutes : 90;
  const shop = settings?.weekly_shop;
  const groups = shopField?.kind === 'multiple' ? Object.entries(shopField.groups) : [];
  const pages = typeof shop?.shelf === 'string' && shop.shelf !== 'profile_pages' ? [shop.shelf]
    : (Array.isArray(shop?.pages) ? shop.pages : groups.map(([page]) => page));
  const products = Array.isArray(shop?.products) ? shop.products : ['all'];
  const selectedProducts = groups.filter(([page]) => pages.includes(page)).flatMap(([, choices]) =>
    choices.filter((choice) => products.includes('all') || products.includes(choice)));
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
              <PanelHeader title="任务配置" id={id} level={1} icon={<Sparkles />}
                actions={<Token size="sm" label={deviceName ?? '默认设备配置'} />} />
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
                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <VStack gap={3}>
                        <TextInput label="羁绊祝福语" width="100%" value={strVal(settings.bond, 'blessing_text', '春风有信，花开有期')}
                          isDisabled={disabled} onChange={(value) => onChange('bond', 'blessing_text', value)} />
                        {shopField?.kind === 'multiple' && <details className="yys-settings-disclosure">
                          <summary>每周商店默认商品</summary>
                          <TaskMultiChoiceField field={shopField} value={selectedProducts}
                            isPhone={isPhone} disabled={disabled} onChange={(value) => {
                              onChange('weekly_shop', 'shelf', 'profile_pages');
                              onChange('weekly_shop', 'pages', groups.filter(([, choices]) =>
                                choices.some((choice) => value.includes(choice))).map(([page]) => page));
                              onChange('weekly_shop', 'products', value);
                            }} />
                        </details>}
                      </VStack>
                    </Section>
                    <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-labelledby={`${id}-barrier`}>
                      <VStack gap={3}>
                        <PanelHeader title="寄养与结界" level={2} id={`${id}-barrier`} />
                        <FormLayout>
                          <div className="yys-form-columns">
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
                          <Card variant="muted" padding={3}>
                            <BarrierCardPriorityField
                              isPhone={isPhone}
                              types={barrierCardTypes}
                              allowDefault={false}
                              disabled={disabled}
                              value={readBarrierCardPriority(settings.barrier_card)}
                              onChange={({ order }) => onChange('barrier_card', 'card_types', order)}
                            />
                          </Card>
                        </FormLayout>
                      </VStack>
                    </Section>
                    <AdvancedPreferences settings={settings} isPhone={isPhone} disabled={disabled} onChange={onChange}/>
                    <Section variant="transparent" padding={4} role="region" aria-labelledby={`${id}-guards`}>
                      <VStack gap={3}>
                        <PanelHeader title="守卫与恢复" level={2} id={`${id}-guards`} />
                        <FormLayout>
                          <Selector label="收到游戏邀请" width="100%" value={strVal(guardSec, 'invitations', 'refuse')}
                            options={[{ value: 'refuse', label: '拒绝邀请' }, { value: 'accept', label: '接受邀请' }, { value: 'jade_only', label: '仅接受勾玉奖励邀请' }, { value: 'jade_and_stamina', label: '接受勾玉和体力邀请' }]}
                            presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled} onChange={(val) => onChange('guards', 'invitations', val)} />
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
                        </FormLayout>
                      </VStack>
                    </Section>
                    <Section variant="transparent" padding={4} role="region" aria-labelledby={`${id}-humanization`}>
                      <VStack gap={3}>
                        <PanelHeader title="拟人化输入" level={2} id={`${id}-humanization`} />
                        <FormLayout>
                          <Selector label="拟人化强度" width="100%" value={humanLevel}
                            description="轻微和标准模式会让点击集中在按钮中部、移动越远越慢，并给滑动加入细微抖动。"
                            options={[{ value: 'off', label: '关闭' }, { value: 'subtle', label: '轻微' }, { value: 'standard', label: '标准' }]}
                            presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
                            onChange={(val) => onChange('humanization', 'level', val)} />
                          {humanLevel !== 'off' && (
                            <NumberInput label="疲劳节律起始" units="分钟" isIntegerOnly min={0} max={720} isWheelEnabled={false}
                              description="连续运行超过这段时间后放慢操作节奏，并在任务之间偶尔停顿 3 至 12 秒。填 0 关闭。"
                              value={fatigueMinutes} isDisabled={disabled}
                              onChange={(value) => { if (value != null && value >= 0 && value <= 720) onChange('humanization', 'fatigue_after_minutes', value); }} />
                          )}
                        </FormLayout>
                      </VStack>
                    </Section>
                  </>
                )}
              </VStack>
            </LayoutContent>
          )}
          footer={actions && (
            <LayoutFooter padding={4} className="yys-sticky-footer">
              <HStack justify="between" align="center" gap={2} wrap="wrap">
                <Text type="supporting">{dirtySummary ?? '存在未保存的修改'}</Text>
                <div className="yys-footer-actions">
                  {actions}
                </div>
              </HStack>
            </LayoutFooter>
          )}
        />
      </Card>
    </form>
  );
}
