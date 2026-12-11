import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { PanelHeader } from '../components/Panel';
import { ArrowLeft, CalendarClock, Coffee, Copy, ListOrdered, Pencil, Plus, Repeat, Trash2 } from 'lucide-react';
import type { Device, QueuePreset, ScheduleRule, TaskCatalogEntry } from '../api/types';
import { AccountSelector } from '../components/AccountSelector';
import { formatScheduleRuleName } from '../utils/queuePlans';
import { describeStepDetails } from './planDraft';

export function PlanDetailPane({
  preset,
  device,
  deviceBusy,
  tasksByKey,
  references,
  isDesktop,
  onBack,
  onApply,
  onEdit,
  onDuplicate,
  onDelete,
  onEditSchedule,
  onSchedulePreset,
}: {
  preset: QueuePreset;
  device: Device | null;
  deviceBusy: boolean;
  tasksByKey: Map<string, TaskCatalogEntry>;
  references: ScheduleRule[];
  isDesktop: boolean;
  onBack?: () => void;
  onApply: (accountId?: string) => void;
  onEdit: () => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onSchedulePreset?: (presetId: string) => void;
  onEditSchedule?: (ruleId: string) => void;
}) {
  const rounds = preset.rounds ?? 1;
  const [selectedAccount, setSelectedAccount] = useState('');
  const accountId = device?.accounts?.[selectedAccount] ? selectedAccount : '';
  const policies = [
    preset.max_stamina_budget != null ? `体力预算 ${preset.max_stamina_budget}` : '',
    preset.on_no_stamina ? { stop: '体力耗尽后停止', skip_stamina_tasks: '耗尽后继续零体力任务', refill_from_stamina_box: '耗尽后领取食盒' }[preset.on_no_stamina] : '',
    preset.on_task_failed ? { stop: '失败时停止方案', continue: '失败时继续下一步' }[preset.on_task_failed] : '',
  ].filter(Boolean);
  const refNames = references.map((rule) => formatScheduleRuleName(rule, preset.name)).join('、');

  return (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      defaultHasDividers
      header={
        <LayoutHeader padding={4}>
          <VStack gap={3}>
            {!isDesktop && onBack && (
              <HStack justify="start">
                <Button label="返回方案列表" variant="ghost" size="sm" icon={<ArrowLeft size={15} />} onClick={onBack} />
              </HStack>
            )}

            <PanelHeader title={preset.name} level={1} description={preset.description}
              actions={<>
                <Button
                  label="加入队列"
                  variant="primary"
                  size="sm"
                  icon={<Plus size={16} />}
                  isDisabled={!device || deviceBusy}
                  tooltip={!device ? '请先连接模拟器' : `加入到「${device.name}」的队列`}
                  onClick={() => onApply(accountId || undefined)}
                />
                <Button
                  label={`编辑方案 ${preset.name}`}
                  variant="secondary"
                  size="sm"
                  icon={<Pencil size={14} />}
                  onClick={onEdit}
                >
                  编辑
                </Button>
                <MoreMenu
                  label={`更多操作 ${preset.name}`}
                  size="sm"
                  variant="ghost"
                  alignment="end"
                  items={[
                    {
                      label: '复制方案',
                      icon: <Copy size={15} />,
                      onClick: onDuplicate,
                    },
                    ...(onSchedulePreset && device ? [{ label: '设为定时', onClick: () => onSchedulePreset(preset.id) }] : []),
                    { type: 'divider' },
                    {
                      label: '删除方案',
                      icon: <Trash2 size={15} />,
                      variant: 'destructive',
                      isDisabled: references.length > 0,
                      description: references.length > 0 ? `定时「${refNames}」正在引用` : undefined,
                      onClick: onDelete,
                    },
                  ]}
                />
              </>}
            />

            <HStack gap={1.5} wrap="wrap" align="center">
              <Token size="sm" icon={<ListOrdered size={12} />} label={`${preset.items.length} 项任务`} />
              <Token size="sm" icon={<Repeat size={12} />} label={rounds > 1 ? `循环 ${rounds} 轮` : '单轮执行'} />
              {rounds > 1 && preset.rest && (
                <Token size="sm" color="green" icon={<Coffee size={12} />} label="轮间随机休息" />
              )}
              {references.map((rule) => (
                <Token
                  key={rule.id}
                  size="sm"
                  color="blue"
                  icon={<CalendarClock size={12} />}
                  label={`定时 · ${formatScheduleRuleName(rule, preset.name)}`}
                  onClick={onEditSchedule ? () => onEditSchedule(rule.id) : undefined}
                />
              ))}
            </HStack>
          </VStack>
        </LayoutHeader>
      }
      content={
        <LayoutContent padding={4} isScrollable={isDesktop} label="方案步骤">
          <VStack gap={3}>
            <AccountSelector accounts={device?.accounts} value={accountId} onChange={setSelectedAccount}
              label="方案运行账号" isPhone={!isDesktop} />
            {policies.length > 0 && <HStack gap={3} wrap="wrap" aria-label="方案预算与策略">
              {policies.map((policy) => <Text key={policy} textWrap="nowrap">{policy}</Text>)}
            </HStack>}
            <PanelHeader title="每轮执行步骤"
              description={rounds > 1 ? '每轮完成后自动进入下一轮。' : undefined} />

            <List listStyle="decimal" edge="flush" hasDividers aria-label="方案步骤" data-testid="plan-detail-steps">
              {preset.items.map((item, index) => {
                const task = tasksByKey.get(item.task);
                const details = describeStepDetails(item, task, device?.accounts);
                return (
                  <ListItem
                    key={`${item.task}-${index}`}
                    label={task?.name ?? item.task}
                    description={details.length > 0 ? details.join(' · ') : undefined}
                    endContent={
                      !task ? <Token size="sm" color="orange" label="任务已移除" /> : undefined
                    }
                  />
                );
              })}
            </List>
          </VStack>
        </LayoutContent>
      }
    />
  );
}
