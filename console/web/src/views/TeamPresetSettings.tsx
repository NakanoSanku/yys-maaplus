import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Heading } from '@astryxdesign/core/Heading';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import { ChevronDown, ChevronUp, Clock, Layers, LayoutList, RefreshCw, RotateCcw, Search } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { ConfigView, Device, RosterAudit, TaskCatalogEntry } from '../api/types';
import { PanelHeader } from '../components/Panel';
import { DualTeamPresetFields, teamPresetError, TeamPresetField, type TeamPresetValue } from '../components/TaskChallengeFields';
import { useDeviceRosterCatalog } from '../hooks/useDeviceRosterCatalog';
import { classifyTaskGroup, TASK_GROUP_LABELS, TASK_GROUP_ORDER, type TaskGroupKey } from '../utils/labels';

export type PresetDrafts = Record<string, TeamPresetValue>;

type PresetFilter = 'all' | 'configured' | 'default' | 'dirty';

const compactDateFormat = new Intl.DateTimeFormat('zh-CN', {
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

export function configuredTeamPreset(settings?: Record<string, unknown>): TeamPresetValue {
  if (settings?.preset_enabled !== true) return false;
  const preset = settings.preset;
  if (typeof preset === 'string') return preset;
  return Array.isArray(preset) && preset.every((team) => typeof team === 'string') ? preset : false;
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
  accountId?: string;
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
  onChange: (taskKey: string, value: TeamPresetValue) => void;
  onResetTask: (taskKey: string) => void;
  onRunRosterSync: (deviceId: string, accountId?: string) => Promise<void>;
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
  onRunRosterSync, accountId,
}: TeamPresetSettingsProps) {
  const { catalog, status } = useDeviceRosterCatalog(device?.id, accountId);
  const [expandedTask, setExpandedTask] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<PresetFilter>('all');
  const [directoryOpen, setDirectoryOpen] = useState(false);
  const [audit, setAudit] = useState<RosterAudit | null>(null);
  const [auditError, setAuditError] = useState(false);
  const [auditOpen, setAuditOpen] = useState(false);
  const deviceId = device?.id;
  useEffect(() => {
    setAudit(null);
    setAuditError(false);
    setAuditOpen(false);
    if (!deviceId) return;
    const controller = new AbortController();
    consoleApi.getRosterAudit(deviceId, controller.signal, accountId).then((report) => {
      if (!controller.signal.aborted) setAudit(report);
    }).catch(() => { if (!controller.signal.aborted) setAuditError(true); });
    return () => controller.abort();
  }, [deviceId, accountId, catalog?.updated_at, settings]);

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
      const isInvalid = Boolean(teamPresetError(value, task.team_preset_count === 2));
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
        const displayValue = row.value === false
          ? (row.task.team_preset_count === 2 ? '沿用当前御魂' : '沿用当前阵容') : row.value;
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
              <PanelHeader title="队伍预设" level={1} icon={<LayoutList />}
                description={<span role="status">{catalogStatusLine}</span>}
                actions={device && (
                  <Button
                    label="同步游戏队伍预设"
                    size="sm"
                    variant="secondary"
                    icon={<RefreshCw size={16} />}
                    isDisabled={!canSync || rosterSyncBusy}
                    isLoading={rosterSyncBusy}
                    onClick={() => void onRunRosterSync(device.id)}
                  />
                )}
              />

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

              {device && (auditError || (audit && audit.rows.length > 0)) && (
                <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-label="战前阵容体检">
                  <VStack gap={3}>
                    {auditError ? <Banner status="warning" title="暂时无法读取阵容体检" /> : audit && (
                      <>
                        <Banner status={audit.errors ? 'error' : audit.warnings ? 'warning' : 'success'}
                          title={audit.errors ? `阵容体检发现 ${audit.errors} 条异常引用` : audit.warnings ? `阵容体检有 ${audit.warnings} 条提醒` : '阵容体检通过'}
                          description={`已核对 ${audit.rows.length} 条预设引用`}
                          endContent={(audit.errors > 0 || audit.warnings > 0) && (
                            <Button size="sm" variant="secondary" label={auditOpen ? '收起详情' : '查看详情'}
                              aria-expanded={auditOpen} onClick={() => setAuditOpen(!auditOpen)} />
                          )} />
                        {auditOpen && audit.rows.filter((row) => row.issues.length > 0).map((row) => (
                          <div key={`${row.origin}-${row.source}-${row.task}-${row.reference}`}>
                            <HStack gap={2} align="center" wrap="wrap">
                              <Token size="sm" color={row.level === 'error' ? 'red' : 'orange'} label={row.level === 'error' ? '异常' : '提醒'} />
                              <strong>{formatPresetDisplay(row.reference)}</strong>
                            </HStack>
                            <Text type="supporting" display="block">{row.origin === 'plan' ? '方案 · ' : row.origin === 'schedule' ? '定时 · ' : ''}{row.source} · {tasks.find((task) => task.key === row.task)?.name ?? row.task}</Text>
                            {row.issues.map((issue) => <Text key={issue.code} display="block">{issue.message}</Text>)}
                          </div>
                        ))}
                      </>
                    )}
                  </VStack>
                </Section>
              )}

              {device && directoryOpen && groups.length > 0 && (
                <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-label="已同步队伍目录">
                  <VStack gap={3}>
                    <PanelHeader title="已同步队伍目录"
                      description={`${groups.length} 个${groupCount > groups.length ? '有效' : ''}分组 · ${teamCount} 支队伍`} />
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
                  <Section variant="transparent" padding={4}>
                    <EmptyState
                      icon={<LayoutList size={22} aria-hidden="true" />}
                      title="暂无支持队伍预设的任务"
                      description="当前任务目录中没有可配置默认阵容的任务。"
                      isCompact
                    />
                  </Section>
                ) : (
                  <>
                    <Section className="yys-sticky-search" variant="transparent" padding={4} dividers={['bottom']}>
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
                        <HStack gap={1.5} wrap="wrap" role="group" aria-label="筛选队伍预设状态">
                          <ToggleButton label={`全部 ${presetTasks.length}`} size="sm" isPressed={effectiveFilter === 'all'}
                            onPressedChange={() => setFilter('all')} />
                          <ToggleButton label={`已配置 ${configuredCount}`} size="sm" isPressed={effectiveFilter === 'configured'}
                            onPressedChange={() => setFilter('configured')} />
                          <ToggleButton label={`未配置 ${unconfiguredCount}`} size="sm" isPressed={effectiveFilter === 'default'}
                            onPressedChange={() => setFilter('default')} />
                          {dirtyCount > 0 && (
                            <ToggleButton label={`待保存 ${dirtyCount}`} size="sm" isPressed={effectiveFilter === 'dirty'}
                              onPressedChange={() => setFilter('dirty')} />
                          )}
                        </HStack>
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
                            <VStack key={section.key} gap={2}>
                              <Heading level={4} accessibilityLevel={2} color="secondary">{section.label}</Heading>
                              <div className="yys-team-preset-list" role="list" aria-label={section.label}>
                                {section.rows.map(({ task, value, hasDraft, isInvalid, isConfigured }) => {
                                  const isExpanded = expandedTask === task.key;
                                  const displayValue = value === false
                                    ? (task.team_preset_count === 2 ? '沿用当前御魂' : '沿用当前阵容')
                                    : (Array.isArray(value) ? value.map(formatPresetDisplay).filter(Boolean).join(' + ')
                                      : formatPresetDisplay(value)) || (task.team_preset_count === 2 ? '待选择御魂方案' : '待填写阵容');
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
                                          <FormLayout>
                                            {task.team_preset_count === 2 ? <DualTeamPresetFields
                                              key={task.key}
                                              deviceId={device.id}
                                              isPhone={isPhone}
                                              disabled={disabled}
                                              allowDeviceDefault={false}
                                              value={Array.isArray(value) ? value : false}
                                              onChange={(next) => {
                                                if (next !== undefined) onChange(task.key, next);
                                              }}
                                            /> : <TeamPresetField
                                              key={task.key}
                                              deviceId={device.id}
                                              isPhone={isPhone}
                                              disabled={disabled}
                                              label="默认阵容"
                                              allowDeviceDefault={false}
                                              layout="columns"
                                              showCatalogMeta={false}
                                              value={Array.isArray(value) ? undefined : value}
                                              onChange={(next) => {
                                                if (next !== undefined) onChange(task.key, next);
                                              }}
                                            />}
                                            {!disabled && (hasDraft || (isConfigured && task.team_preset_count !== 2)) && (
                                              <div className="yys-footer-actions">
                                                {isConfigured && task.team_preset_count !== 2 && (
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
                                                    icon={<RotateCcw size={16} />}
                                                    onClick={() => onResetTask(task.key)}
                                                  />
                                                )}
                                              </div>
                                            )}
                                          </FormLayout>
                                        </div>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            </VStack>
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
  );
}
