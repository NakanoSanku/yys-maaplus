import type { Device, PresetItemSpec, QueuePreset, SavePresetRequest, TaskCatalogEntry } from '../api/types';
import { cardTypesFromOptions } from '../components/BarrierCardPriorityField';
import { describeChallengeOptions, usesTaskTimes } from '../components/TaskChallengeFields';
import { STEP_CONDITIONS } from '../components/TaskCustomizeModal';
import { taskProgressUnit } from '../utils/labels';
import { type PlanQueueSource } from '../utils/queuePlans';

export interface PlanDraft extends SavePresetRequest {
  sourceName?: string;
  isCopy?: boolean;
}

export interface DraftStep {
  id: number;
  item: PresetItemSpec;
}

export function cloneItems(items: PresetItemSpec[]): PresetItemSpec[] {
  return items.map((item) => ({
    ...item,
    times: item.times ?? null,
    options: item.options ? (JSON.parse(JSON.stringify(item.options)) as Record<string, unknown>) : {},
  }));
}

export function draftFromQueue(source: PlanQueueSource): PlanDraft {
  return { name: '', items: cloneItems(source.items), sourceName: source.deviceName };
}

export function draftFromPresetCopy(preset: QueuePreset): PlanDraft {
  return {
    max_stamina_budget: preset.max_stamina_budget, on_no_stamina: preset.on_no_stamina, on_task_failed: preset.on_task_failed,
    name: `${preset.name} 副本`,
    description: preset.description ?? '',
    rounds: preset.rounds ?? 1,
    rest: Boolean(preset.rest),
    items: cloneItems(preset.items),
    isCopy: true,
  };
}

export function describePlanSummary(preset: QueuePreset): string {
  const rounds = preset.rounds ?? 1;
  const parts = [`${preset.items.length} 项任务`, rounds > 1 ? `${rounds} 轮` : '1 轮'];
  if (rounds > 1 && preset.rest) parts.push('轮间休息');
  return parts.join(' · ');
}

export function describeStepDetails(item: PresetItemSpec, task?: TaskCatalogEntry, accounts?: Device['accounts']): string[] {
  const details = describeChallengeOptions(task, item.options);
  if (item.account_id) details.push(`账号 ${accounts?.[item.account_id]?.name ?? item.account_id}`);
  if (item.only_if) details.push(STEP_CONDITIONS[item.only_if]);
  if (item.stamina_cost) details.push(`每场 ${item.stamina_cost} 体力`);
  const cards = cardTypesFromOptions(item.options);
  if (cards?.length) details.push(cards.join(' → '));
  if (usesTaskTimes(task, item.options)) {
    details.unshift(item.times != null ? `${item.times} ${taskProgressUnit(item.task)}` : '按设备配置');
  }
  return details;
}

export function stepSecondaryText(item: PresetItemSpec, task?: TaskCatalogEntry, accounts?: Device['accounts']): string | undefined {
  const details = describeStepDetails(item, task, accounts);
  if (details.length > 0) return details.join(' · ');
  if (!task) return '任务已不可用（运行时将跳过）';
  return undefined;
}

export function reorderSteps(steps: DraftStep[], dragId: number, targetId: number, after: boolean): DraftStep[] | null {
  if (dragId === targetId) return null;
  const dragged = steps.find((step) => step.id === dragId);
  if (!dragged || !steps.some((step) => step.id === targetId)) return null;
  const rest = steps.filter((step) => step.id !== dragId);
  const index = rest.findIndex((step) => step.id === targetId) + (after ? 1 : 0);
  const next = [...rest.slice(0, index), dragged, ...rest.slice(index)];
  return next.every((step, i) => step.id === steps[i].id) ? null : next;
}

function normalizeComparableItem(item: PresetItemSpec) {
  return {
    account_id: item.account_id ?? '', only_if: item.only_if ?? '', stamina_cost: item.stamina_cost ?? null,
    task: item.task,
    times: item.times ?? null,
    options: item.options ?? {},
  };
}

export function isDraftModified(
  draft: PlanDraft,
  current: { name: string; description: string; rounds: number; rest: boolean; items: PresetItemSpec[] },
): boolean {
  if (draft.sourceName || draft.isCopy) return true;
  if (current.name.trim() !== draft.name.trim()) return true;
  if (current.description.trim() !== (draft.description ?? '').trim()) return true;
  if (current.rounds !== (draft.rounds ?? 1)) return true;
  const initialRest = (draft.rounds ?? 1) > 1 && Boolean(draft.rest);
  const currentRest = current.rounds > 1 && current.rest;
  if (currentRest !== initialRest) return true;
  return JSON.stringify(current.items.map(normalizeComparableItem))
    !== JSON.stringify(draft.items.map(normalizeComparableItem));
}
