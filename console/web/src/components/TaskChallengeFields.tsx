import { Selector, type SelectorOptionType } from '@astryxdesign/core/Selector';
import { TextInput } from '@astryxdesign/core/TextInput';
import { useMemo, useState } from 'react';
import type { ChallengeField, ChallengeOptionValue, ChallengeValue, QueueItem, TaskCatalogEntry } from '../api/types';
import { useDeviceRosterCatalog } from '../hooks/useDeviceRosterCatalog';
import { describeChoiceList, isValidChoiceList, TaskMultiChoiceField } from './TaskMultiChoiceField';
export { useDeviceTaskDefaults } from '../hooks/useDeviceTaskDefaults';

type ChallengeOptions = Record<string, ChallengeOptionValue>;
const DEVICE_DEFAULT = 'configured';
const TEAM_PRESET_CURRENT = 'current';
const TEAM_PRESET_NAMED = 'named';
const rosterDateFormat = new Intl.DateTimeFormat('zh-CN', {
  month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const TEAM_PRESET_SLOTS = Array.from({ length: 8 }, (_, group) =>
  Array.from({ length: 4 }, (_, team) => ({
    value: `${group + 1}-${team + 1}`,
    label: `${group + 1}-${team + 1} · 第 ${group + 1} 组第 ${team + 1} 队`,
  }))).flat();

function readTeamPreset(value: unknown) {
  return typeof value === 'string' || value === false ? value : undefined;
}

export function isPresetReference(value: string) {
  return /^(?:[1-8]-[1-4]|[^/\s][^/\r\n]*\/[^/\s][^\r\n]*)$/.test(value.trim());
}

function presetPartKey(value: string) {
  return value.replace(/^\s*\p{N}+\s*(?=【)/u, '').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
}

function presetReferenceKey(value: string) {
  const divider = value.indexOf('/');
  if (divider < 0) return '';
  return [value.slice(0, divider), value.slice(divider + 1)].map(presetPartKey).join('/');
}

function deviceDefaultLabel(value?: string) {
  return value ? `按设备配置 · ${value}` : '按设备配置';
}

export function TeamPresetField({
  value,
  onChange,
  isPhone,
  deviceId,
  disabled,
  label = '队伍预设',
  allowDeviceDefault = true,
  defaultPreset,
  layout = 'stacked',
  showCatalogMeta = true,
}: {
  value?: string | false;
  onChange: (value?: string | false) => void;
  isPhone: boolean;
  deviceId?: string;
  disabled?: boolean;
  label?: string;
  allowDeviceDefault?: boolean;
  defaultPreset?: string | false;
  layout?: 'stacked' | 'columns';
  showCatalogMeta?: boolean;
}) {
  const { catalog: deviceCatalog, status } = useDeviceRosterCatalog(deviceId);
  const [manual, setManual] = useState(false);
  const [groupFilter, setGroupFilter] = useState<{ deviceId?: string; value: string }>();
  const groups = useMemo(() => (deviceCatalog?.groups ?? []).filter((group) => group.teams.length > 0).map((group) => ({
    value: `group:${group.name}`,
    label: group.name,
    teams: group.teams.map((team) => ({
      value: `${group.name}/${team}`, label: `${group.name} / ${team}`, updatedAt: group.updated_at,
      key: `${presetPartKey(group.name)}/${presetPartKey(team)}`,
    })),
  })), [deviceCatalog]);
  const teams = useMemo(() => groups.flatMap((group) => group.teams), [groups]);
  const hasGroupFilter = groups.length > 1;
  const scopedGroup = groupFilter?.deviceId === deviceId
    ? groups.find((group) => group.value === groupFilter?.value) : undefined;
  const visibleTeams = scopedGroup?.teams ?? teams;
  const named = typeof value === 'string' && !TEAM_PRESET_SLOTS.some((slot) => slot.value === value);
  const key = named && !manual ? presetReferenceKey(value) : '';
  const matches = key ? teams.filter((team) => team.key === key) : [];
  const known = matches.find((team) => team.value === value) ?? (matches.length === 1 ? matches[0] : undefined);
  const showInput = named && !known;
  const selected = value === undefined ? DEVICE_DEFAULT : value === false ? TEAM_PRESET_CURRENT
    : showInput ? TEAM_PRESET_NAMED : known?.value ?? value;
  const groupRead = Date.parse(known?.updatedAt ?? '');
  const lastRead = Date.parse(deviceCatalog?.updated_at ?? '');
  const lastReadDescription = !showCatalogMeta
    ? (deviceCatalog && !Number.isFinite(lastRead) ? '同步游戏队伍预设后可按名称选择' : undefined)
    : Number.isFinite(groupRead) ? `该分组 · ${rosterDateFormat.format(groupRead)} 读取`
      : Number.isFinite(lastRead) ? `${teams.length} 支预设 · ${rosterDateFormat.format(lastRead)} 最近读取`
        : deviceCatalog ? '运行「读取队伍预设」后可按名称选择' : undefined;
  const description = status === 'error'
    ? lastReadDescription ? `${lastReadDescription} · 刷新失败` : '预设目录暂不可用，可按名称填写或选编号'
    : named && value && !known && !manual && Number.isFinite(lastRead)
      ? '本设备已读目录暂无此队伍，任务运行时会核对名称'
      : lastReadDescription ?? (showCatalogMeta && status === 'loading' ? '正在加载已同步的预设…' : undefined);
  const options = useMemo<SelectorOptionType[]>(() => [
    ...(allowDeviceDefault ? [
      { value: DEVICE_DEFAULT, label: deviceDefaultLabel(defaultPreset === false ? '沿用当前阵容' : defaultPreset) },
    ] : []),
    { value: TEAM_PRESET_CURRENT, label: '沿用当前阵容' },
    { value: TEAM_PRESET_NAMED, label: '按名称填写' },
    ...(known && !visibleTeams.includes(known)
      ? [{ type: 'section' as const, title: '当前已选', options: [known] }] : []),
    ...visibleTeams,
    { type: 'section', title: '预设编号', options: TEAM_PRESET_SLOTS },
  ], [allowDeviceDefault, defaultPreset, known, visibleTeams]);
  const useColumns = !isPhone && layout === 'columns' && hasGroupFilter;
  return (
    <div className={useColumns ? 'team-preset-field team-preset-field-columns' : 'team-preset-field'}>
      {hasGroupFilter && <Selector label="筛选预设分组" value={scopedGroup?.value ?? 'all'} width="100%"
        size={isPhone ? 'lg' : undefined} presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
        hasSearch searchPlaceholder="搜索预设分组"
        options={[{ value: 'all', label: '全部分组' }, ...groups]}
        onChange={(choice) => setGroupFilter({ deviceId, value: choice })} />}
      <Selector label={label} value={selected} width="100%" size={isPhone ? 'lg' : undefined}
        presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
        hasSearch searchPlaceholder="搜索队伍名称或编号"
        description={description}
        options={options}
        onChange={(choice) => {
          setManual(choice === TEAM_PRESET_NAMED);
          if (choice === DEVICE_DEFAULT) onChange(undefined);
          else if (choice === TEAM_PRESET_CURRENT) onChange(false);
          else if (choice === TEAM_PRESET_NAMED) onChange(named ? value : '');
          else onChange(choice);
        }} />
      {showInput && (
        <div className={useColumns ? 'team-preset-manual-row' : undefined}>
          <TextInput label="分组名/队伍名" placeholder="例如 日常/觉醒5s"
            description={value && !isPresetReference(value) ? '请用 / 分隔分组名和队伍名' : undefined}
            value={value} width="100%" size={isPhone ? 'lg' : undefined} isDisabled={disabled}
            onChange={onChange} />
        </div>
      )}
    </div>
  );
}

function RosterGroupField({ value, defaultGroup, onChange, isPhone, deviceId, disabled }: {
  value: string;
  defaultGroup?: string;
  onChange: (value: string) => void;
  isPhone: boolean;
  deviceId?: string;
  disabled?: boolean;
}) {
  const groups = useDeviceRosterCatalog(deviceId).catalog?.groups ?? [];
  const [manual, setManual] = useState(false);
  const key = presetPartKey(value);
  const matches = groups.filter((group) => key && presetPartKey(group.name) === key);
  const known = matches.find((group) => group.name === value) ?? (matches.length === 1 ? matches[0] : undefined);
  const showInput = manual || !groups.length || Boolean(value && !known);

  return (
    <div className="team-preset-field">
      {groups.length > 0 && <Selector label="要读取的分组" width="100%" size={isPhone ? 'lg' : undefined}
        presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
        value={showInput ? 'manual' : known ? `group:${known.name}` : defaultGroup ? DEVICE_DEFAULT : ''}
        placeholder="请选择分组"
        hasSearch searchPlaceholder="搜索分组名称"
        options={[
          ...(defaultGroup ? [{ value: DEVICE_DEFAULT, label: deviceDefaultLabel(defaultGroup) }] : []),
          ...groups.map((group) => ({ value: `group:${group.name}`, label: group.name })),
          { value: 'manual', label: '手动填写' },
        ]}
        onChange={(choice) => {
          setManual(choice === 'manual');
          if (choice !== 'manual') onChange(choice === DEVICE_DEFAULT ? '' : choice.slice('group:'.length));
        }} />}
      {showInput && <TextInput label="分组名" value={value} onChange={(group) => { setManual(true); onChange(group); }}
        placeholder={defaultGroup ? deviceDefaultLabel(defaultGroup) : '例如 日常'}
        width="100%" size={isPhone ? 'lg' : undefined} isDisabled={disabled} />}
    </div>
  );
}

function choiceLabel(value: ChallengeValue, labels?: Record<string, string>) {
  return labels?.[String(value)] ?? (typeof value === 'number' ? `${value} 层` : String(value));
}

type NumberField = Extract<ChallengeField, { kind: 'number' }>;

function challengeNumber(value: ChallengeOptionValue | undefined, field: NumberField) {
  const number = typeof value === 'string' && /^\d+$/.test(value.trim()) ? Number(value) : value;
  return typeof number === 'number' && Number.isSafeInteger(number)
    && number >= field.min_value && (field.max_value === undefined || number <= field.max_value) ? number : undefined;
}

function numberHint(field: NumberField) {
  const range = field.max_value === undefined ? `至少 ${field.min_value}` : `${field.min_value}～${field.max_value}`;
  return `${range} ${field.unit}的整数`;
}

function storedChallengeOptions(task?: TaskCatalogEntry | null, options?: Record<string, unknown>): ChallengeOptions {
  const choices: ChallengeOptions = {};
  for (const [key, field] of Object.entries(task?.challenge_options ?? {})) {
    const stored = options?.[key];
    const value = field.kind === 'text' ? (typeof stored === 'string' ? stored : undefined)
      : field.kind === 'number' ? (typeof stored === 'number' || typeof stored === 'string' ? stored : undefined)
        : field.kind === 'multiple' ? (Array.isArray(stored) && stored.every((entry) => typeof entry === 'string') ? stored : undefined)
          : field.values.find((choice) => choice === stored);
    if (value !== undefined) choices[key] = value;
  }
  // Older regional boss queue entries with just a level already selected ordinary mode.
  if (task?.key === 'digui' && 'normal_level' in choices && !('extreme' in choices)) choices.extreme = false;
  const preset = task?.supports_team_preset ? readTeamPreset(options?.team_preset) : undefined;
  if (preset !== undefined) choices.team_preset = preset;
  return choices;
}

function effectiveChoice(key: string, options?: Record<string, unknown>, defaults?: ChallengeOptions) {
  const choice = options?.[key];
  return (typeof choice === 'string' ? choice.trim() || undefined : choice) ?? defaults?.[key];
}

function conditionClauses(condition: NonNullable<ChallengeField['visible_when']>) {
  return 'all_of' in condition ? condition.all_of : [condition];
}

function matchesCondition(field: ChallengeField, choices: ChallengeOptions, defaults?: ChallengeOptions) {
  const condition = field.visible_when;
  if (!condition) return true;
  let unset = false;
  for (const clause of conditionClauses(condition)) {
    const value = effectiveChoice(clause.field, choices, defaults);
    if (value === undefined) unset = true;
    else if ('equals' in clause ? value !== clause.equals : !clause.one_of.some((choice) => choice === value)) return false;
  }
  return unset ? undefined : true;
}

export function challengeValidationError(task?: TaskCatalogEntry | null, options?: Record<string, unknown>, allowDefault = true,
  defaults?: ChallengeOptions) {
  const preset = options?.team_preset;
  if (usesTeamPreset(task, options, defaults) && preset !== undefined && preset !== false
    && (typeof preset !== 'string' || !isPresetReference(preset))) return '请填写有效的队伍预设';
  const choices = storedChallengeOptions(task, options);
  const mode = effectiveChoice('mode', choices, defaults);
  if (task?.key === 'roster_catalog' && mode === 'group') {
    const group = effectiveChoice('group', choices, choices.mode === 'group' ? undefined : defaults);
    const field = task.challenge_options?.group;
    if (typeof group !== 'string' || !presetPartKey(group) || /[/\r\n]/.test(group)
      || (field?.kind === 'text' && Array.from(group).length > field.max_length)) return '请选择或填写有效的预设分组名';
  }
  for (const [key, field] of Object.entries(task?.challenge_options ?? {})) {
    const value = choices[key];
    if (field.kind === 'multiple' && options?.[key] !== undefined && !isValidChoiceList(options[key], field)) {
      return `请在「${field.label}」中勾选至少一项`;
    }
    if (!allowDefault && field.kind === 'text' && typeof value === 'string' && Array.from(value).length > field.max_length) {
      return `「${field.label}」最多 ${field.max_length} 个字符`;
    }
    if (field.kind !== 'number' || (allowDefault && matchesCondition(field, choices, defaults) === false) || value === undefined
      || (allowDefault && typeof value === 'string' && !value.trim())) continue;
    if (challengeNumber(value, field) === undefined) return `「${field.label}」请填写 ${numberHint(field)}`;
  }
  return '';
}

export function usesTeamPreset(task?: TaskCatalogEntry | null, options?: Record<string, unknown>, defaults?: ChallengeOptions) {
  return Boolean(task?.supports_team_preset)
    && (task?.key !== 'qiling' || effectiveChoice('mode', options, defaults) !== 'member');
}

export function usesTaskTimes(task?: TaskCatalogEntry | null, options?: Record<string, unknown>, defaults?: ChallengeOptions) {
  return Boolean(task?.takes_times)
    && (task?.key !== 'bounty' || effectiveChoice('mode', options, defaults) !== 'claim_only');
}

export function hasTaskCustomization(task?: TaskCatalogEntry) {
  return usesTaskTimes(task) || usesTeamPreset(task)
    || Boolean(task?.card_types?.length) || Object.keys(task?.challenge_options ?? {}).length > 0;
}

export function defaultMultiChoiceOptions(task: TaskCatalogEntry): Record<string, string[]> {
  return Object.fromEntries(Object.entries(task.challenge_options ?? {}).flatMap(([key, field]) =>
    field.kind === 'multiple' ? [[key, Object.values(field.groups).flat()] as const] : []));
}

export function readChallengeOptions(task?: TaskCatalogEntry | null, options?: Record<string, unknown>, defaults?: ChallengeOptions): ChallengeOptions {
  const choices = storedChallengeOptions(task, options);
  const result: ChallengeOptions = {};
  for (const [key, field] of Object.entries(task?.challenge_options ?? {})) {
    const value = choices[key];
    // Plans can inherit their parent option from any device when applied.
    if (value === undefined || matchesCondition(field, choices, defaults) === false) continue;
    if (field.kind === 'text' && typeof value === 'string') {
      if (value.trim()) result[key] = value.trim();
    } else if (field.kind === 'number') {
      const number = challengeNumber(value, field);
      if (number !== undefined) result[key] = number;
    } else if (field.kind === 'multiple') {
      if (isValidChoiceList(value, field)) result[key] = value;
    } else result[key] = value;
  }
  const preset = readTeamPreset(choices.team_preset);
  if (preset !== undefined && usesTeamPreset(task, choices, defaults)) {
    result.team_preset = typeof preset === 'string' ? preset.trim() : preset;
  }
  return result;
}

function legacyShopProductSelection(field: Extract<ChallengeField, { kind: 'multiple' }>,
  options?: Record<string, unknown>, defaults?: ChallengeOptions) {
  const products = options?.products ?? defaults?.products;
  if (!isValidChoiceList(products, field)) return undefined;
  const shelf = options?.shelf ?? defaults?.shelf;
  const pages = typeof shelf === 'string' && shelf !== 'profile_pages' ? [shelf] : defaults?.pages;
  return Object.entries(field.groups).flatMap(([page, choices]) => {
    if (Array.isArray(pages) && !pages.includes(page)) return [];
    return products.includes(field.all_value) ? choices : choices.filter((choice) => products.includes(choice));
  });
}

function describeChallengeValue(task: TaskCatalogEntry | null | undefined, key: string, value: ChallengeOptionValue) {
  if (key === 'team_preset') return value === false ? '沿用当前阵容' : value ? `预设 ${value}` : '';
  const field = task?.challenge_options?.[key];
  if (field?.kind === 'number') return field.value_labels?.[String(value)] ?? `${field.label} ${value} ${field.unit}`;
  if (field?.kind === 'multiple') return Array.isArray(value) ? describeChoiceList(field, value) : '';
  if (Array.isArray(value)) return '';
  if (key === 'stage_limit' && typeof value === 'number' && value > 0) return `最高第 ${value} 关`;
  return choiceLabel(value, field?.kind === 'text' ? undefined : field?.value_labels);
}

export function describeChallengeOptions(task?: TaskCatalogEntry | null, options?: Record<string, unknown>) {
  const choices = readChallengeOptions(task, options);
  const shopField = task?.challenge_options?.selected_products;
  if (task?.key === 'weekly_shop' && shopField?.kind === 'multiple' && choices.selected_products === undefined) {
    const products = legacyShopProductSelection(shopField, options);
    if (products) choices.selected_products = products;
  }
  return Object.entries(choices).map(([key, value]) => describeChallengeValue(task, key, value)).filter(Boolean);
}

export function describeConfirmedChallenge(task: TaskCatalogEntry | undefined, item: QueueItem) {
  if (item.status === 'pending') return [];
  const observed = item.confirmed_challenge ?? undefined;
  if (item.task === 'bounty') {
    if (observed?.route === 'fragment') return ['式神碎片'];
    if (observed?.route === 'secret') return ['秘闻挑战'];
  }
  const labels = describeChallengeOptions(task, observed);
  const stage = observed?.stage;
  if (item.task === 'hero_skill' && typeof stage === 'number' && Number.isInteger(stage) && stage > 0) {
    labels.unshift(`第 ${stage} 关`);
  }
  if (item.task === 'digui' && typeof observed?.location === 'string' && observed.location) {
    labels.unshift(observed.location);
  }
  return labels;
}

export function hasChallengeDefaults(task?: TaskCatalogEntry) {
  return Boolean(task?.challenge_options || task?.supports_team_preset);
}

export function describeEffectiveChallengeOptions(task?: TaskCatalogEntry, options?: Record<string, unknown>, defaults?: ChallengeOptions) {
  if (!defaults) return { overrides: describeChallengeOptions(task, options), inherited: [] };
  const selected = readChallengeOptions(task, options, defaults);
  const effective = readChallengeOptions(task, { ...defaults, ...selected }, defaults);
  const overrides: string[] = [];
  const inherited: string[] = [];
  const teamRole = task?.key === 'team'
    ? defaults.role : task?.key === 'qiling' ? defaults.mode : undefined;
  if (teamRole === 'leader') inherited.push('仅邀请 · 队长');
  if (teamRole === 'member') inherited.push('仅邀请 · 队员');
  for (const [key, value] of Object.entries(effective)) {
    if (task?.key === 'team' && key === 'dungeon' && defaults.create_room === false) continue;
    const labels = key in selected ? overrides : inherited;
    const description = describeChallengeValue(task, key, value);
    if (description) labels.push(description);
  }
  return { overrides, inherited };
}

export function describeRunOptions(task: TaskCatalogEntry | undefined, item: QueueItem) {
  const options = item.run_parameters?.options;
  if (!options || item.status === 'pending') return [];
  if (item.task === 'weekly_shop') return describeChallengeOptions(task, options);
  const { overrides, inherited } = describeEffectiveChallengeOptions(task, options, options);
  return [...inherited, ...overrides];
}

export function InheritedTaskOptions({ values, unavailable = false }: { values: string[]; unavailable?: boolean }) {
  if (values.length) return <span className="console-muted queue-row-options task-defaults-summary">
    <span className="queue-row-option-source">设备默认</span>{values.join(' · ')}
  </span>;
  return unavailable ? <span className="console-muted task-defaults-summary">设备默认值暂不可用</span> : null;
}

export function TaskChallengeFields({
  task, options, defaults, onChange, isPhone, deviceId, disabled, allowDefault = true, inFormLayout = false,
}: {
  task?: TaskCatalogEntry | null;
  options?: Record<string, unknown>;
  defaults?: ChallengeOptions;
  onChange: (options: ChallengeOptions) => void;
  isPhone: boolean;
  deviceId?: string;
  disabled?: boolean;
  allowDefault?: boolean;
  inFormLayout?: boolean;
}) {
  const showTeamPreset = allowDefault && usesTeamPreset(task, options, defaults);
  if (!task?.challenge_options && !showTeamPreset) return null;
  const selected = storedChallengeOptions(task, options);
  const fields = Object.entries(task?.challenge_options ?? {});
  const qilingMode = task?.key === 'qiling' ? defaults?.mode : undefined;
  const controls = (
    <>
      {qilingMode === 'leader' && <span className="console-muted">队长 · 在游戏内邀请指定队友</span>}
      {qilingMode === 'member' && <span className="console-muted">队员 · 在游戏内接受指定队友邀请</span>}
      {fields.filter(([, field]) => matchesCondition(field, selected, defaults) ?? field.visible_when?.show_when_unset).map(([key, field]) => {
        const { label, description } = field;
        const inherited = defaults?.[key];
        if (task?.key === 'roster_catalog' && key === 'group') {
          const defaultGroup = selected.mode === undefined && typeof inherited === 'string' ? inherited : undefined;
          return <RosterGroupField key={key} value={String(selected.group ?? '')} defaultGroup={defaultGroup} deviceId={deviceId}
            isPhone={isPhone} disabled={disabled} onChange={(group) => onChange({ ...selected, group })} />;
        }
        if (field.kind === 'text') {
          const text = selected[key];
          const value = typeof text === 'string' ? text : '';
          const hint = Array.from(value).length > field.max_length ? `最多 ${field.max_length} 个字符` : description;
          return <TextInput key={key} label={label} description={hint} width="100%"
            size={isPhone ? 'lg' : undefined} isDisabled={disabled}
            placeholder={allowDefault ? deviceDefaultLabel(typeof inherited === 'string' ? inherited : undefined) : undefined} value={value}
            onChange={(value) => onChange({ ...selected, [key]: value })} />;
        }
        if (field.kind === 'number') {
          const value = String(selected[key] ?? '');
          const invalid = (value.trim() || !allowDefault) && challengeNumber(value, field) === undefined;
          const defaultLabel = typeof inherited === 'number'
            ? field.value_labels?.[String(inherited)] ?? `${inherited} ${field.unit}` : undefined;
          return <TextInput key={key} label={label} width="100%" inputMode="numeric"
            description={invalid ? undefined : description ?? numberHint(field)}
            controlClassName={isPhone ? 'queue-phone-number-control' : undefined}
            size={isPhone ? 'lg' : undefined} isDisabled={disabled}
            placeholder={allowDefault ? deviceDefaultLabel(defaultLabel) : undefined}
            value={value}
            status={invalid ? { type: 'error', message: `请填写 ${numberHint(field)}` } : undefined}
            onChange={(value) => onChange({ ...selected, [key]: challengeNumber(value, field) ?? value })} />;
        }
        if (field.kind === 'multiple') {
          const value = selected[key];
          const legacySelection = task?.key === 'weekly_shop' && key === 'selected_products' && !Array.isArray(value)
            ? legacyShopProductSelection(field, options, defaults) : undefined;
          const effective = Array.isArray(value) ? value : legacySelection ?? (Array.isArray(inherited) ? inherited : undefined);
          return <TaskMultiChoiceField key={key} field={field} value={effective}
            isPhone={isPhone} disabled={disabled} onChange={(choices) => onChange({ ...selected, [key]: choices })} />;
        }
        const { values, value_labels } = field;
        const defaultChoice = inherited !== undefined && !Array.isArray(inherited) && values.includes(inherited)
          ? choiceLabel(inherited, value_labels) : undefined;
        const configured = options?.[key];
        const currentChoice = !allowDefault && !(key in selected)
          && (typeof configured === 'string' || typeof configured === 'number' || typeof configured === 'boolean')
          ? String(configured) : undefined;
        return <Selector key={key} label={label} description={description} width="100%" size={isPhone ? 'lg' : undefined}
          presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
          hasSearch={values.length > 10} searchPlaceholder={`搜索${label}`}
          options={[...(allowDefault ? [{ value: DEVICE_DEFAULT, label: deviceDefaultLabel(defaultChoice) }] : []),
            ...(currentChoice === undefined ? [] : [{ value: currentChoice, label: `当前配置 · ${currentChoice}` }]),
            ...values.map((choice) => ({ value: String(choice), label: choiceLabel(choice, value_labels) }))]}
          value={key in selected ? String(selected[key]) : allowDefault ? DEVICE_DEFAULT : currentChoice}
          onChange={(value) => {
            const next = { ...selected };
            const choice = values.find((entry) => String(entry) === value);
            if (choice === undefined) {
              delete next[key];
              for (const [dependent, field] of fields) {
                if (field.visible_when && conditionClauses(field.visible_when).some((clause) => clause.field === key)
                  && matchesCondition(field, next, defaults) !== true) delete next[dependent];
              }
            } else {
              next[key] = choice;
              if (!allowDefault) {
                for (const [dependent, dependentField] of fields) {
                  if (dependentField.kind === 'number' && typeof next[dependent] === 'string'
                    && matchesCondition(dependentField, next, defaults) === false) delete next[dependent];
                }
              }
            }
            onChange(next);
          }} />;
      })}
      {showTeamPreset && <TeamPresetField key={`${task?.key}:${deviceId ?? ''}`} deviceId={deviceId}
        value={readTeamPreset(selected.team_preset)} defaultPreset={readTeamPreset(defaults?.team_preset)} isPhone={isPhone} disabled={disabled}
        onChange={(value) => {
          const next = { ...selected };
          if (value === undefined) delete next.team_preset;
          else next.team_preset = value;
          onChange(next);
        }} />}
    </>
  );
  return inFormLayout ? controls : <div className="task-challenge-fields">{controls}</div>;
}
