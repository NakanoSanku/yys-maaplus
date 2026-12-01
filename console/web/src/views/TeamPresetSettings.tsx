import { useMemo, useState, type ReactNode } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Heading } from '@astryxdesign/core/Heading';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { ChevronDown, ChevronUp, Clock, Layers, LayoutList, RefreshCw, RotateCcw, Search } from 'lucide-react';
import type { ConfigView, Device, TaskCatalogEntry } from '../api/types';
import { isPresetReference, TeamPresetField } from '../components/TaskChallengeFields';
import { useDeviceRosterCatalog } from '../hooks/useDeviceRosterCatalog';
import { classifyTaskGroup, TASK_GROUP_LABELS, TASK_GROUP_ORDER, type TaskGroupKey } from '../utils/labels';

export type PresetDrafts = Record<string, string | false>;

type PresetFilter = 'all' | 'configured' | 'default' | 'dirty';

const compactDateFormat = new Intl.DateTimeFormat('zh-CN', {
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

export function configuredTeamPreset(settings?: Record<string, unknown>): string | false {
  return settings?.preset_enabled === true && typeof settings.preset === 'string' ? settings.preset : false;
}

function formatPresetDisplay(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return '';
  const slash = trimmed.indexOf('/');
  if (slash > 0) {
    return `${trimmed.slice(0, slash).trim()} / ${trimmed.slice(slash + 1).trim()}`;
  }
  return trimmed;
}

export interface TeamPresetSettingsProps {
  device: Device | null;
  tasks: TaskCatalogEntry[];
  settings?: ConfigView['settings'];
  drafts: PresetDrafts;
  isPhone: boolean;
  disabled: boolean;
  canSync: boolean;
  rosterSyncBusy: boolean;
  notice?: ReactNode;
  actions?: ReactNode;
  dirtySummary?: string;
  onChange: (taskKey: string, value: string | false) => void;
  onResetTask: (taskKey: string) => void;
  onRunRosterSync: (deviceId: string) => Promise<void>;
}

export function TeamPresetSettings({
  device,
  tasks,
  settings,
  drafts,
  isPhone,
  disabled,
  canSync,
  rosterSyncBusy,
  notice,
  actions,
  dirtySummary,
  onChange,
  onResetTask,
  onRunRosterSync,
}: TeamPresetSettingsProps) {
  const { catalog, status } = useDeviceRosterCatalog(device?.id);
  const [expandedTask, setExpandedTask] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<PresetFilter>('all');
  const [directoryOpen, setDirectoryOpen] = useState(false);

  const presetTasks = useMemo(
    () => tasks.filter((task) => task.supports_team_preset && !task.internal),
    [tasks],
  );

  const groups = useMemo(
    () => (catalog?.groups ?? []).filter((group) => group.teams.length > 0),
    [catalog],
  );
  const groupCount = catalog?.groups.length ?? 0;
  const teamCount = useMemo(
    () => (catalog?.groups ?? []).reduce((count, group) => count + group.teams.length, 0),
    [catalog],
  );
  const lastRead = Date.parse(catalog?.updated_at ?? '');
  const hasSyncedCatalog = Number.isFinite(lastRead);

  const taskRows = useMemo(() => {
    return presetTasks.map((task) => {
      const stored = configuredTeamPreset(settings?.[task.key]);
      const hasDraft = Object.prototype.hasOwnProperty.call(drafts, task.key);
      const value = hasDraft ? drafts[task.key] : stored;
      const isInvalid = value !== false && !isPresetReference(value);
      const isConfigured = value !== false;
      return {
        task,
        value,
        hasDraft,
        isInvalid,
        isConfigured,
        group: classifyTaskGroup(task),
      };
    });
  }, [presetTasks, settings, drafts]);

  const configuredCount = useMemo(() => taskRows.filter((row) => row.isConfigured).length, [taskRows]);
  const unconfiguredCount = taskRows.length - configuredCount;
  const dirtyCount = useMemo(() => taskRows.filter((row) => row.hasDraft).length, [taskRows]);
  const effectiveFilter: PresetFilter = filter === 'dirty' && dirtyCount === 0 ? 'all' : filter;
  const query = search.trim().toLowerCase();

  const groupedRows = useMemo(() => {
    const buckets: Record<TaskGroupKey, typeof taskRows> = {
      routine: [],
      battle: [],
      activity: [],
      other: [],
    };
    for (const row of taskRows) {
      if (effectiveFilter === 'configured' && !row.isConfigured) continue;
      if (effectiveFilter === 'default' && row.isConfigured) continue;
      if (effectiveFilter === 'dirty' && !row.hasDraft) continue;
      if (query) {
        const displayValue = row.value === false ? '沿用当前阵容' : row.value;
        const haystack = `${row.task.name} ${row.task.key} ${displayValue}`.toLowerCase();
        if (!haystack.includes(query)) continue;
      }
      buckets[row.group].push(row);
    }
    return TASK_GROUP_ORDER
      .map((key) => ({ key, label: TASK_GROUP_LABELS[key], rows: buckets[key] }))
      .filter((section) => section.rows.length > 0);
  }, [taskRows, effectiveFilter, query]);

  const catalogStatusLine = !device
    ? '连接模拟器后可配置各任务的默认队伍预设'
    : status === 'error'
      ? `${device.name} · 预设目录读取失败`
      : hasSyncedCatalog
        ? `${device.name} · ${groupCount} 个分组 · ${teamCount} 支队伍`
        : status === 'ready'
          ? `${device.name} · 尚未同步游戏队伍预设`
          : `${device.name} · 正在读取预设目录…`;

  return (
    <Card padding={0} className="yys-settings-card-shell">
      <Layout
        height="auto"
        defaultHasDividers
        header={(
          <LayoutHeader padding={4}>
            <VStack gap={2}>
              <HStack justify="between" align="start" gap={3} wrap="wrap">
                <VStack gap={0.5} className="yys-settings-header-main">
                  <Heading level={2}>队伍预设</Heading>
                  <Text type="supporting" role="status">{catalogStatusLine}</Text>
                </VStack>
                {device && (
                  <Button
                    label="同步游戏队伍预设"
                    size="sm"
                    variant="secondary"
                    icon={<RefreshCw size={14} />}
                    isDisabled={!canSync || rosterSyncBusy}
                    isLoading={rosterSyncBusy}
                    onClick={() => void onRunRosterSync(device.id)}
                  />
                )}
              </HStack>

              {device && (
                <HStack gap={1.5} align="center" wrap="wrap">
                  {settings && presetTasks.length > 0 && (
                    <Token
                      size="sm"
                      color={configuredCount > 0 ? 'green' : undefined}
                      label={`已配置 ${configuredCount} / ${presetTasks.length}`}
                    />
                  )}
                  {hasSyncedCatalog && (
                    <Token
                      size="sm"
                      icon={<Clock size={12} />}
                      label={`同步于 ${compactDateFormat.format(lastRead)}`}
                    />
                  )}
                  {groups.length > 0 && (
                    <Token
                      size="sm"
                      color="blue"
                      icon={<Layers size={12} />}
                      label={directoryOpen ? '收起队伍目录' : '查看队伍目录'}
                      onClick={() => setDirectoryOpen((open) => !open)}
                    />
                  )}
                </HStack>
              )}
            </VStack>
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

              {device && directoryOpen && groups.length > 0 && (
                <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-label="已同步队伍目录">
                  <VStack gap={3}>
                    <HStack justify="between" align="center" gap={2} wrap="wrap">
                      <Text type="label" weight="semibold">
                        已同步队伍目录（{groupCount > groups.length ? `${groups.length} 个有效分组` : `${groups.length} 个分组`} · {teamCount} 支队伍）
                      </Text>
                      <Button
                        label="收起"
                        size="sm"
                        variant="ghost"
                        onClick={() => setDirectoryOpen(false)}
                      />
                    </HStack>
                    <div className="yys-roster-dir-grid">
                      {groups.map((group) => (
                        <div key={group.name} className="yys-roster-dir-group">
                          <div className="yys-roster-dir-head">
                            <strong>{group.name}</strong>
                            <span className="yys-muted">{group.teams.length} 队</span>
                          </div>
                          <div className="yys-roster-dir-teams">
                            {group.teams.map((team) => (
                              <span key={team} className="yys-roster-team-tag">{team}</span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </VStack>
                </Section>
              )}

              {!device ? (
                <Section variant="transparent" padding={5}>
                  <EmptyState
                    icon={<LayoutList size={22} aria-hidden="true" />}
                    title="暂未连接模拟器"
                    description="连接模拟器后可同步游戏内队伍预设，并为各任务配置默认阵容。"
                    isCompact
                  />
                </Section>
              ) : settings ? (
                presetTasks.length === 0 ? (
                  <Section variant="transparent" padding={5}>
                    <EmptyState
                      icon={<LayoutList size={22} aria-hidden="true" />}
                      title="暂无支持队伍预设的任务"
                      description="当前任务目录中没有可配置默认阵容的任务。"
                      isCompact
                    />
                  </Section>
                ) : (
                  <>
                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <div className="yys-team-toolbar">
                        <div className="yys-team-search">
                          <TextInput
                            label="搜索任务或阵容"
                            isLabelHidden
                            size="sm"
                            placeholder="搜索任务名或已选阵容…"
                            startIcon={<Search size={14} aria-hidden="true" />}
                            value={search}
                            hasClear
                            onChange={setSearch}
                          />
                        </div>
                        <div className="yys-chip-row" role="group" aria-label="筛选队伍预设状态">
                          <button
                            type="button"
                            className={`yys-chip is-small${effectiveFilter === 'all' ? ' is-active' : ''}`}
                            aria-pressed={effectiveFilter === 'all'}
                            onClick={() => setFilter('all')}
                          >
                            全部 {presetTasks.length}
                          </button>
                          <button
                            type="button"
                            className={`yys-chip is-small${effectiveFilter === 'configured' ? ' is-active' : ''}`}
                            aria-pressed={effectiveFilter === 'configured'}
                            onClick={() => setFilter('configured')}
                          >
                            已配置 {configuredCount}
                          </button>
                          <button
                            type="button"
                            className={`yys-chip is-small${effectiveFilter === 'default' ? ' is-active' : ''}`}
                            aria-pressed={effectiveFilter === 'default'}
                            onClick={() => setFilter('default')}
                          >
                            未配置 {unconfiguredCount}
                          </button>
                          {dirtyCount > 0 && (
                            <button
                              type="button"
                              className={`yys-chip is-small${effectiveFilter === 'dirty' ? ' is-active' : ''}`}
                              aria-pressed={effectiveFilter === 'dirty'}
                              onClick={() => setFilter('dirty')}
                            >
                              待保存 {dirtyCount}
                            </button>
                          )}
                        </div>
                      </div>
                    </Section>

                    <Section variant="transparent" padding={4}>
                      {groupedRows.length === 0 ? (
                        <EmptyState
                          icon={<Search size={20} aria-hidden="true" />}
                          title="没有匹配的任务"
                          description="换个关键词试试，或切换到「全部」查看全部任务。"
                          isCompact
                        />
                      ) : (
                        <VStack gap={4}>
                          {groupedRows.map((section) => (
                            <div key={section.key} className="yys-all-group">
                              <div className="yys-all-group-title">{section.label}</div>
                              <div className="yys-team-preset-list" role="list" aria-label={section.label}>
                                {section.rows.map(({ task, value, hasDraft, isInvalid, isConfigured }) => {
                                  const isExpanded = expandedTask === task.key;
                                  const displayValue = value === false
                                    ? '沿用当前阵容'
                                    : formatPresetDisplay(value) || '待填写阵容';
                                  return (
                                    <div
                                      key={task.key}
                                      role="listitem"
                                      className={[
                                        'yys-team-preset-item',
                                        isExpanded && 'is-expanded',
                                        hasDraft && 'is-dirty',
                                        isInvalid && 'is-error',
                                      ].filter(Boolean).join(' ')}
                                      data-testid={`team-preset-row-${task.key}`}
                                    >
                                      <button
                                        type="button"
                                        className="yys-team-preset-trigger"
                                        aria-expanded={isExpanded}
                                        onClick={() => setExpandedTask((current) => (current === task.key ? '' : task.key))}
                                      >
                                        <span className="yys-team-preset-name">
                                          <strong>{task.name}</strong>
                                          {isInvalid ? (
                                            <Token size="sm" color="red" label="需修正" />
                                          ) : hasDraft ? (
                                            <Token size="sm" color="blue" label="已修改" />
                                          ) : null}
                                        </span>
                                        <span className="yys-team-preset-meta">
                                          <span
                                            className={[
                                              'yys-team-preset-value',
                                              isInvalid ? 'is-invalid' : isConfigured ? 'is-configured' : 'is-default',
                                            ].join(' ')}
                                          >
                                            {displayValue}
                                          </span>
                                          {isExpanded
                                            ? <ChevronUp size={15} className="yys-muted" aria-hidden="true" />
                                            : <ChevronDown size={15} className="yys-muted" aria-hidden="true" />}
                                        </span>
                                      </button>

                                      {isExpanded && (
                                        <div className="yys-team-preset-editor">
                                          <TeamPresetField
                                            key={task.key}
                                            deviceId={device.id}
                                            isPhone={isPhone}
                                            disabled={disabled}
                                            label="默认阵容"
                                            allowDeviceDefault={false}
                                            layout="columns"
                                            showCatalogMeta={false}
                                            value={value}
                                            onChange={(next) => {
                                              if (next !== undefined) onChange(task.key, next);
                                            }}
                                          />
                                          {!disabled && (isConfigured || hasDraft) && (
                                            <div className="yys-team-preset-editor-actions">
                                              {isConfigured && (
                                                <Button
                                                  label="恢复沿用当前阵容"
                                                  size="sm"
                                                  variant="ghost"
                                                  onClick={() => onChange(task.key, false)}
                                                />
                                              )}
                                              {hasDraft && (
                                                <Button
                                                  label="撤销此项"
                                                  size="sm"
                                                  variant="ghost"
                                                  icon={<RotateCcw size={13} />}
                                                  onClick={() => onResetTask(task.key)}
                                                />
                                              )}
                                            </div>
                                          )}
                                        </div>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            </div>
                          ))}
                        </VStack>
                      )}
                    </Section>
                  </>
                )
              ) : null}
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
  );
}
