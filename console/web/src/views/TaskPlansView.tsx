import { useEffect, useMemo, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader, LayoutPanel } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import { PanelHeader } from '../components/Panel';
import { BookmarkPlus, CalendarClock, ChevronRight, Layers, Plus, Search } from 'lucide-react';
import type { Device, QueueItem, QueuePreset, SavePresetRequest, ScheduleRule, TaskCatalogEntry } from '../api/types';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { SquadLaunch } from './SquadLaunch';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';
import { formatScheduleRuleName, presetItemsFromQueue, type PlanQueueSource } from '../utils/queuePlans';
import { type PlanDraft, draftFromQueue, draftFromPresetCopy, describePlanSummary } from './planDraft';
import { PlanEditorPane } from './PlanEditorPane';
import { PlanDetailPane } from './PlanDetailPane';

interface TaskPlansViewProps {
  device: Device | null;
  squadDevices?: Device[];
  onSquadLaunched?: () => void;
  queue: QueueItem[];
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  rules: ScheduleRule[];
  queueSource?: PlanQueueSource;
  isPhone: boolean;
  deviceBusy: boolean;
  onSave: (draft: SavePresetRequest) => Promise<QueuePreset | void>;
  onDelete: (presetId: string) => Promise<void>;
  onApply: (deviceId: string, presetId: string, accountId?: string) => Promise<boolean | void>;
  onSchedulePreset?: (presetId: string) => void;
  onEditSchedule?: (ruleId: string) => void;
  onNavigationDirty?: (dirty: boolean) => void;
  onQueueSourceConsumed?: () => void;
  onNotify: (message: string, isError?: boolean) => void;
}

export default function TaskPlansView({
  device,
  squadDevices,
  onSquadLaunched,
  queue,
  tasks,
  presets,
  rules,
  queueSource,
  isPhone,
  deviceBusy,
  onSave,
  onDelete,
  onApply,
  onEditSchedule,
  onSchedulePreset,
  onQueueSourceConsumed, onNavigationDirty,
  onNotify,
}: TaskPlansViewProps) {
  const { isDesktop } = useBreakpoint();
  const [selectedId, setSelectedId] = useState<string>(() => presets[0]?.id ?? '');
  const [mobileView, setMobileView] = useState<'list' | 'detail'>('list');
  const [search, setSearch] = useState('');
  const [draftState, setDraftState] = useState<{ nonce: number; draft: PlanDraft } | null>(() =>
    queueSource ? { nonce: 1, draft: draftFromQueue(queueSource) } : null,
  );
  const draftNonce = useRef(1);
  const lastConsumedSource = useRef<PlanQueueSource | undefined>(queueSource);
  const [editorDirty, setEditorDirty] = useState(false);
  useEffect(() => { onNavigationDirty?.(editorDirty); return () => onNavigationDirty?.(false); }, [editorDirty, onNavigationDirty]);
  const [pendingTransition, setPendingTransition] = useState<{ run: () => void } | null>(null);
  const [deleteCandidate, setDeleteCandidate] = useState<QueuePreset>();
  const [deleting, setDeleting] = useState(false);

  const tasksByKey = useMemo(() => new Map(tasks.map((task) => [task.key, task])), [tasks]);
  const queueItems = useMemo(() => presetItemsFromQueue(queue, tasks), [queue, tasks]);

  useEffect(() => {
    if (!queueSource) return;
    if (queueSource !== lastConsumedSource.current) {
      lastConsumedSource.current = queueSource;
      draftNonce.current += 1;
      setDraftState({ nonce: draftNonce.current, draft: draftFromQueue(queueSource) });
      setEditorDirty(false);
    }
    onQueueSourceConsumed?.();
  }, [queueSource, onQueueSourceConsumed]);

  const rulesByPresetId = useMemo(() => {
    const map = new Map<string, ScheduleRule[]>();
    for (const rule of rules) {
      if (rule.target_type !== 'preset') continue;
      const list = map.get(rule.target_key);
      if (list) list.push(rule);
      else map.set(rule.target_key, [rule]);
    }
    return map;
  }, [rules]);

  const activePreset = useMemo(
    () => presets.find((preset) => preset.id === selectedId) ?? presets[0] ?? null,
    [presets, selectedId],
  );

  const normalizedQuery = search.trim().toLowerCase();
  const filteredPresets = useMemo(() => {
    if (!normalizedQuery) return presets;
    return presets.filter((preset) => {
      const taskNames = preset.items.map((item) => tasksByKey.get(item.task)?.name ?? item.task).join(' ');
      return `${preset.name} ${preset.description ?? ''} ${taskNames}`.toLowerCase().includes(normalizedQuery);
    });
  }, [presets, normalizedQuery, tasksByKey]);

  const openDraft = (nextDraft: PlanDraft) => {
    draftNonce.current += 1;
    setEditorDirty(false);
    setDraftState({ nonce: draftNonce.current, draft: nextDraft });
  };

  const closeDraft = () => {
    setEditorDirty(false);
    setDraftState(null);
  };

  const runWithDirtyCheck = (action: () => void) => {
    if (draftState && editorDirty) {
      setPendingTransition({ run: action });
      return;
    }
    action();
  };

  const startNewPlan = () => runWithDirtyCheck(() => openDraft({ name: '', items: [] }));
  const startFromQueue = () => {
    if (!device || !queueItems.length) return;
    runWithDirtyCheck(() => openDraft(draftFromQueue({ deviceName: device.name, items: queueItems })));
  };
  const selectPreset = (presetId: string) => {
    runWithDirtyCheck(() => {
      closeDraft();
      setSelectedId(presetId);
      if (!isDesktop) setMobileView('detail');
    });
  };

  const handleSave = async (payload: SavePresetRequest) => {
    const saved = await onSave(payload);
    if (saved?.id) setSelectedId(saved.id);
    else if (payload.id) setSelectedId(payload.id);
    if (!isDesktop) setMobileView('detail');
    closeDraft();
  };

  const remove = async () => {
    if (!deleteCandidate || deleting) return;
    if ((rulesByPresetId.get(deleteCandidate.id)?.length ?? 0) > 0) {
      onNotify('请先修改或删除引用此方案的定时', true);
      return;
    }
    setDeleting(true);
    try {
      await onDelete(deleteCandidate.id);
      if (selectedId === deleteCandidate.id) {
        const remaining = presets.filter((preset) => preset.id !== deleteCandidate.id);
        setSelectedId(remaining[0]?.id ?? '');
        if (!isDesktop) setMobileView('list');
      }
      setDeleteCandidate(undefined);
    } catch (err) {
      onNotify(formatActionableError(err, '删除方案失败'), true);
    } finally {
      setDeleting(false);
    }
  };

  const queueButtonTooltip = !device
    ? '请先连接模拟器'
    : queueItems.length === 0
      ? `「${device.name}」当前队列暂无可保存的任务`
      : `复制「${device.name}」当前队列中的 ${queueItems.length} 项任务`;
  const squadTrigger = squadDevices && onSquadLaunched
    ? <SquadLaunch devices={squadDevices} isPhone={isPhone} onLaunched={onSquadLaunched} />
    : null;

  const renderPlanList = (compactFooter: boolean) => (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      defaultHasDividers
      header={
        <LayoutHeader padding={4}>
          <VStack gap={2}>
            <PanelHeader title="任务方案" level={1} meta={<Badge label={presets.length} variant="neutral" />}
              actions={<Button
                label="新建方案"
                variant={isDesktop ? 'secondary' : 'primary'}
                size="sm"
                icon={<Plus size={16} />}
                onClick={startNewPlan}
              />}
            />

            {squadTrigger && <HStack>{squadTrigger}</HStack>}

            {presets.length >= 4 && (
              <TextInput
                label="搜索方案"
                isLabelHidden
                size="sm"
                placeholder="搜索方案或任务…"
                startIcon={<Search size={14} aria-hidden="true" />}
                value={search}
                hasClear
                onChange={setSearch}
              />
            )}
          </VStack>
        </LayoutHeader>
      }
      content={
        <LayoutContent padding={4} isScrollable={isDesktop} label="方案列表">
          {filteredPresets.length === 0 ? (
            <EmptyState
              title="没有匹配的方案"
              description="换个关键词试试。"
              icon={<Search size={18} aria-hidden="true" />}
              isCompact
            />
          ) : (
            <List density="balanced" edge="flush" aria-label="已保存的任务方案" data-testid="task-plan-list">
              {filteredPresets.map((preset) => {
                const refs = rulesByPresetId.get(preset.id) ?? [];
                const isSelected = isDesktop && !draftState && activePreset?.id === preset.id;
                return (
                  <ListItem
                    key={preset.id}
                    label={preset.name}
                    description={describePlanSummary(preset)}
                    className={`yys-plan-nav-item${isSelected ? ' is-active' : ''}`}
                    aria-current={isSelected ? 'true' : undefined}
                    data-testid="task-plan-card"
                    onClick={() => selectPreset(preset.id)}
                    endContent={
                      (refs.length > 0 || !isDesktop) ? (
                        <HStack gap={1} align="center">
                          {refs.length > 0 && (
                            <Tooltip content={`定时引用：${refs.map((rule) => formatScheduleRuleName(rule, preset.name)).join('、')}`}>
                              <span className="yys-plan-ref-icon" aria-label={`被 ${refs.length} 条定时引用`}>
                                <CalendarClock size={14} aria-hidden="true" />
                              </span>
                            </Tooltip>
                          )}
                          {!isDesktop && <ChevronRight size={15} className="yys-muted" aria-hidden="true" />}
                        </HStack>
                      ) : undefined
                    }
                  />
                );
              })}
            </List>
          )}
        </LayoutContent>
      }
      footer={
        compactFooter ? (
        <LayoutFooter padding={4}>
            <Button
              label="从当前队列创建"
              variant="secondary"
              size="sm"
              width="100%"
              icon={<BookmarkPlus size={14} />}
              endContent={queueItems.length > 0 ? <Badge label={queueItems.length} variant="neutral" /> : undefined}
              isDisabled={!device || !queueItems.length}
              tooltip={queueButtonTooltip}
              onClick={startFromQueue}
            />
          </LayoutFooter>
        ) : undefined
      }
    />
  );

  // Empty state: no plans exist and not creating one.
  if (presets.length === 0 && !draftState) {
    return (
      <div className="yys-plans-empty-wrap" data-testid="task-plans-view">
        <Card padding={6}>
          <EmptyState
            title="还没有任务方案"
            description="将常用的多任务组合保存为可复用方案，支持多轮循环与轮间随机休息，随时一键加入队列或绑定定时任务。"
            icon={<Layers size={28} aria-hidden="true" />}
            headingLevel={2}
            actions={
              <HStack gap={2} wrap="wrap" justify="center">
                <Button
                  label="新建方案"
                  variant="primary"
                  icon={<Plus size={15} />}
                  onClick={startNewPlan}
                />
                <Button
                  label="从当前队列创建"
                  variant="secondary"
                  icon={<BookmarkPlus size={15} />}
                  endContent={queueItems.length > 0 ? <Badge label={queueItems.length} variant="neutral" /> : undefined}
                  isDisabled={!device || !queueItems.length}
                  tooltip={queueButtonTooltip}
                  onClick={startFromQueue}
                />
                {squadTrigger}
              </HStack>
            }
          />
        </Card>
      </div>
    );
  }

  // Solo editor when no plans exist yet (avoids an empty left sidebar).
  const isSoloEditor = presets.length === 0 && Boolean(draftState);

  const rightPane = draftState ? (
    <PlanEditorPane
      key={draftState.nonce}
      draft={draftState.draft}
      deviceId={device?.id ?? ''}
      accounts={device?.accounts}
      tasks={tasks}
      presets={presets}
      isPhone={isPhone}
      isDesktop={isDesktop}
      onDirtyChange={setEditorDirty}
      onSave={handleSave}
      onRequestClose={() => runWithDirtyCheck(closeDraft)}
    />
  ) : activePreset ? (
    <PlanDetailPane
      preset={activePreset}
      device={device}
      deviceBusy={deviceBusy}
      tasksByKey={tasksByKey}
      references={rulesByPresetId.get(activePreset.id) ?? []}
      isDesktop={isDesktop}
      onBack={!isDesktop ? () => setMobileView('list') : undefined}
      onApply={(accountId) => {
        if (device) void (accountId ? onApply(device.id, activePreset.id, accountId) : onApply(device.id, activePreset.id));
      }}
      onEdit={() => openDraft(activePreset)}
      onDuplicate={() => openDraft(draftFromPresetCopy(activePreset))}
      onDelete={() => setDeleteCandidate(activePreset)}
      onEditSchedule={onEditSchedule} onSchedulePreset={onSchedulePreset}
    />
  ) : (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      content={
        <LayoutContent padding={6} isScrollable={false}>
          <EmptyState
            title="选择一个任务方案"
            description="在左侧点击任意方案查看执行步骤，或点击「新建方案」开始编排。"
            icon={<Layers size={24} aria-hidden="true" />}
          />
        </LayoutContent>
      }
    />
  );

  return (
    <div className="yys-plans-workspace" data-testid="task-plans-view">
      <Card
        padding={0}
        height={isDesktop ? '100%' : undefined}
        className={`yys-plans-shell${isSoloEditor ? ' is-solo-editor' : ''}`}
      >
        {isDesktop && !isSoloEditor ? (
          <Layout
            height="fill"
            start={
              <LayoutPanel width={312} hasDivider isScrollable={false} padding={0} label="方案列表">
                {renderPlanList(true)}
              </LayoutPanel>
            }
            content={rightPane}
          />
        ) : draftState || mobileView === 'detail' ? (
          rightPane
        ) : (
          renderPlanList(true)
        )}
      </Card>

      {deleteCandidate && (
        <ResponsiveConfirm
          isOpen
          title={`删除「${deleteCandidate.name}」？`}
          description="删除后不可恢复，已加入队列的任务不受影响。"
          cancelLabel="取消"
          actionLabel="删除方案"
          isActionLoading={deleting}
          onOpenChange={(open) => {
            if (!open && !deleting) setDeleteCandidate(undefined);
          }}
          onAction={() => void remove()}
        />
      )}

      {pendingTransition && (
        <ResponsiveConfirm
          isOpen
          title="放弃未保存的修改？"
          description="当前方案的更改尚未保存，离开后将丢失。"
          cancelLabel="继续编辑"
          actionLabel="放弃修改"
          actionVariant="destructive"
          onOpenChange={(open) => {
            if (!open) setPendingTransition(null);
          }}
          onAction={() => {
            const next = pendingTransition.run;
            setPendingTransition(null);
            next();
          }}
        />
      )}
    </div>
  );
}
