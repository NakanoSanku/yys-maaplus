import type { ChallengeOptionValue, TaskCatalogEntry } from '../api/types';
import { BarrierCardPriorityField, barrierCardOptions, type BarrierCardPriorityDraft } from './BarrierCardPriorityField';
import { TaskChallengeFields, readChallengeOptions } from './TaskChallengeFields';

type TaskOptions = Record<string, unknown>;
type TaskDefaults = Record<string, ChallengeOptionValue>;

export function readTaskRunOptions(
  task: TaskCatalogEntry,
  options: TaskOptions,
  cardPriority: BarrierCardPriorityDraft,
  defaults?: TaskDefaults,
  legacyOptions = options,
): TaskOptions {
  const result: TaskOptions = {
    ...readChallengeOptions(task, options, defaults),
    ...barrierCardOptions(task.card_types, cardPriority),
  };
  if (task.key === 'weekly_shop' && result.selected_products === undefined) {
    // Older items can use a shelf-scoped selection, or inherit the device default.
    for (const key of ['shelf', 'products']) {
      if (legacyOptions[key] !== undefined) result[key] = legacyOptions[key];
    }
  }
  return result;
}

export function TaskRunOptionsFields({
  task, options, defaults, cardPriority, onOptionsChange, onCardPriorityChange,
  deviceId, isPhone, disabled, inFormLayout,
}: {
  task: TaskCatalogEntry;
  options: TaskOptions;
  defaults?: TaskDefaults;
  cardPriority: BarrierCardPriorityDraft;
  onOptionsChange: (options: TaskOptions) => void;
  onCardPriorityChange: (priority: BarrierCardPriorityDraft) => void;
  deviceId?: string;
  isPhone: boolean;
  disabled: boolean;
  inFormLayout?: boolean;
}) {
  return (
    <>
      <TaskChallengeFields
        task={task}
        options={options}
        defaults={defaults}
        onChange={onOptionsChange}
        deviceId={deviceId}
        isPhone={isPhone}
        disabled={disabled}
        inFormLayout={inFormLayout}
      />
      <BarrierCardPriorityField
        types={task.card_types}
        value={cardPriority}
        onChange={onCardPriorityChange}
        isPhone={isPhone}
        disabled={disabled}
      />
    </>
  );
}
