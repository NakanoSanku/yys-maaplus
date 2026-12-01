import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import type { ChallengeField } from '../api/types';

type MultipleField = Extract<ChallengeField, { kind: 'multiple' }>;

export function isValidChoiceList(value: unknown, field: MultipleField): value is string[] {
  if (!Array.isArray(value) || !value.length || new Set(value).size !== value.length) return false;
  if (value.includes(field.all_value)) return value.length === 1;
  const allowed = new Set(Object.values(field.groups).flat());
  return value.every((choice) => typeof choice === 'string' && allowed.has(choice));
}

export function describeChoiceList(field: MultipleField, value: string[]) {
  if (value[0] === field.all_value || Object.values(field.groups).flat().every((choice) => value.includes(choice))) {
    return field.value_labels[field.all_value];
  }
  return Object.entries(field.groups).flatMap(([group, choices]) => {
    const labels = choices.filter((choice) => value.includes(choice)).map((choice) => field.value_labels[choice]);
    const groupLabel = field.group_labels?.[group] ?? group;
    return labels.length ? [`${groupLabel} ${labels.join('、')}`] : [];
  }).join('，');
}

export function TaskMultiChoiceField({ field, value, isPhone, disabled, onChange }: {
  field: MultipleField;
  value?: string[];
  isPhone: boolean;
  disabled?: boolean;
  onChange: (value: string[]) => void;
}) {
  const groups = Object.entries(field.groups);
  const allChoices = groups.flatMap(([, choices]) => choices);
  const selected = value === undefined || value.includes(field.all_value) ? allChoices
    : allChoices.filter((choice) => value.includes(choice));
  const allChecked = selected.length === allChoices.length;
  const density = isPhone ? 'balanced' : 'compact';

  return <div className="task-choice-list">
    <CheckboxList label={field.label} description={field.description} density={density} width="100%" isDisabled={disabled}>
      <CheckboxListItem label="全选商品" isChecked={allChecked || (selected.length ? 'indeterminate' : false)}
        onCheck={(checked) => onChange(checked ? allChoices : [])} />
    </CheckboxList>
    <div className={isPhone ? 'task-choice-groups' : 'task-choice-groups task-choice-groups-columns'}>
      {groups.map(([group, choices]) => (
        <CheckboxList key={group} label={field.group_labels?.[group] ?? group}
          density={density} width="100%" isDisabled={disabled}
          value={selected.filter((choice) => choices.includes(choice))}
          onChange={(checked) => onChange(allChoices.filter((choice) =>
            choices.includes(choice) ? checked.includes(choice) : selected.includes(choice)))}>
          {choices.map((choice) => <CheckboxListItem key={choice} value={choice} label={field.value_labels[choice]} />)}
        </CheckboxList>
      ))}
    </div>
  </div>;
}
