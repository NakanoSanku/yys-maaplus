import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Selector } from '@astryxdesign/core/Selector';
import { TextArea } from '@astryxdesign/core/TextArea';
import { TextInput } from '@astryxdesign/core/TextInput';
import { TimeInput, type ISOTimeString } from '@astryxdesign/core/TimeInput';
import type { QuietHours, WebhookContentType, WebhookMethod, WebhookTemplate } from '../api/types';

export const DEFAULT_QUIET_HOURS: QuietHours = { enabled: false, start: '23:00', end: '08:00' };
export const DEFAULT_WEBHOOK: WebhookTemplate = {
  method: 'POST',
  content_type: 'application/json',
  body_template: '{"title": "{title}", "content": "{content}"}',
};
const DEFAULT_QUERY = 'title={title}&content={content}';

interface WebhookPreset extends WebhookTemplate {
  label: string;
  urlExample: string;
  hint?: string;
}

const WEBHOOK_PRESETS = {
  feishu: {
    ...DEFAULT_WEBHOOK,
    label: '飞书机器人',
    urlExample: 'https://open.feishu.cn/open-apis/bot/v2/hook/WEBHOOK_KEY',
    body_template: JSON.stringify({ msg_type: 'text', content: { text: '{title}\n{content}' } }, null, 2),
  },
  dingtalk: {
    ...DEFAULT_WEBHOOK,
    label: '钉钉机器人',
    urlExample: 'https://oapi.dingtalk.com/robot/send?access_token=ACCESS_TOKEN',
    body_template: JSON.stringify({ msgtype: 'text', text: { content: '{title}\n{content}' } }, null, 2),
    hint: '适用于已有的群自定义机器人。',
  },
  wecom: {
    ...DEFAULT_WEBHOOK,
    label: '企业微信机器人',
    urlExample: 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=WEBHOOK_KEY',
    body_template: JSON.stringify({ msgtype: 'text', text: { content: '{title}\n{content}' } }, null, 2),
  },
  bark: {
    ...DEFAULT_WEBHOOK,
    label: 'Bark',
    urlExample: 'https://api.day.app/DEVICE_KEY',
    body_template: '{"title": "{title}", "body": "{content}"}',
  },
  ntfy: {
    ...DEFAULT_WEBHOOK,
    label: 'ntfy',
    urlExample: 'https://ntfy.sh/YOUR_TOPIC',
    content_type: 'text/plain',
    body_template: '{title}\n{content}',
  },
  telegram: {
    ...DEFAULT_WEBHOOK,
    label: 'Telegram Bot',
    urlExample: 'https://api.telegram.org/botBOT_TOKEN/sendMessage',
    body_template: '{"chat_id": "CHAT_ID", "text": "{title}\\n{content}"}',
    hint: '在消息模板中替换 CHAT_ID。',
  },
  serverchan: {
    ...DEFAULT_WEBHOOK,
    label: 'ServerChan（Server酱 Turbo）',
    urlExample: 'https://sctapi.ftqq.com/SEND_KEY.send',
    content_type: 'application/x-www-form-urlencoded',
    body_template: 'title={title}&desp={content}',
  },
  custom: {
    ...DEFAULT_WEBHOOK,
    label: '自定义',
    urlExample: 'https://example.com/notify',
  },
} satisfies Record<string, WebhookPreset>;

export type WebhookPresetKey = keyof typeof WEBHOOK_PRESETS;

export function webhookTemplateFor(preset: WebhookPresetKey): WebhookTemplate {
  const { method, content_type, body_template } = WEBHOOK_PRESETS[preset];
  return { method, content_type, body_template };
}

const PRESET_OPTIONS = Object.entries(WEBHOOK_PRESETS).map(([value, { label }]) => ({ value, label }));

export interface WebhookDraft {
  preset: WebhookPresetKey;
  url: string;
  headers: string;
}

export const EMPTY_WEBHOOK_DRAFT: WebhookDraft = { preset: 'custom', url: '', headers: '' };

const ALLOWED_PLACEHOLDERS = new Set(['title', 'content', 'status', 'task', 'device', 'time', 'error_category', 'stuck_class', 'scene', 'phase', 'image_base64', 'severity']);
const HEADER_NAME = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;
const CLOCK_TIME = /^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/;

function hasUnknownPlaceholder(template: string) {
  return Array.from(template.matchAll(/\{([\p{L}\p{N}_.-]+)\}/gu), (match) => match[1])
    .some((name) => !ALLOWED_PLACEHOLDERS.has(name));
}

export function quietHoursError(hours: QuietHours) {
  return CLOCK_TIME.test(hours.start) && CLOCK_TIME.test(hours.end) ? '' : '请填写有效的免打扰开始和结束时间';
}

function validWebhookUrl(value: string) {
  if (!/^https?:\/\//i.test(value) || /[\s#\\]/.test(value)) return false;
  try {
    const parsed = new URL(value);
    return Boolean(parsed.hostname && !parsed.username && !parsed.password && parsed.port !== '0');
  } catch {
    return false;
  }
}

export function readWebhookHeaders(text: string): Record<string, string> | undefined {
  if (!text.trim()) return undefined;
  const parsed: unknown = JSON.parse(text);
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error();
  const names = new Set<string>();
  for (const [name, value] of Object.entries(parsed)) {
    const normalized = name.toLowerCase();
    if (!HEADER_NAME.test(name) || names.has(normalized) || typeof value !== 'string' || /[^\x20-\x7e\xa0-\xff]/.test(value)) {
      throw new Error();
    }
    names.add(normalized);
  }
  return parsed as Record<string, string>;
}

export function webhookFormError(template: WebhookTemplate, draft: WebhookDraft, hasUrl: boolean) {
  if (draft.url.trim() ? !validWebhookUrl(draft.url.trim()) : !hasUrl) {
    return '请填写有效的 HTTP 或 HTTPS Webhook 地址';
  }

  const body = template.body_template;
  const query = body.replace(/^\?/, '');
  let placeholderText = body;
  if (template.method === 'GET' || template.content_type === 'application/x-www-form-urlencoded') {
    try {
      if (query && query.split('&').some((field) => !field.includes('='))) throw new Error();
      placeholderText = decodeURIComponent(query.replace(/\+/g, ' ').replace(/%(?![0-9a-f]{2})/gi, '%25'));
    } catch {
      return '查询串或表单模板必须使用 key=value&key2=value2 格式';
    }
  } else if (template.content_type === 'application/json') {
    try {
      JSON.parse(body);
    } catch {
      return 'JSON 模板格式有误，请将占位符写在 JSON 字符串内';
    }
  }
  if (hasUnknownPlaceholder(body) || hasUnknownPlaceholder(placeholderText)) return '消息模板包含未知占位符';
  try {
    readWebhookHeaders(draft.headers);
  } catch {
    return '请求头必须是 JSON 对象，名称和字符串值需符合 HTTP 格式';
  }
  return '';
}

interface WebhookFieldsProps {
  template: WebhookTemplate;
  draft: WebhookDraft;
  savedOrigin?: string;
  hasHeaders?: boolean;
  disabled: boolean;
  isPhone: boolean;
  onTemplateChange: (template: WebhookTemplate) => void;
  onDraftChange: (draft: WebhookDraft) => void;
}

export function WebhookPresetSelect({ value, disabled, isPhone, onSelect }: {
  value: WebhookPresetKey;
  disabled: boolean;
  isPhone: boolean;
  onSelect: (preset: WebhookPresetKey) => void;
}) {
  return (
    <Selector label="Webhook 预设" options={PRESET_OPTIONS} value={value} width="100%" placement="below"
      presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={disabled}
      onChange={(preset) => onSelect(preset as WebhookPresetKey)} />
  );
}

export function WebhookFields({
  template, draft, savedOrigin, hasHeaders, disabled, isPhone, onTemplateChange, onDraftChange,
}: WebhookFieldsProps) {
  const preset: WebhookPreset = WEBHOOK_PRESETS[draft.preset];
  const presentation = isPhone ? 'bottom-sheet' : undefined;
  const isGet = template.method === 'GET';
  const templateHint = isGet || template.content_type === 'application/x-www-form-urlencoded'
    ? '格式为 key=value&key2=value2。'
    : preset.hint;
  return (
    <FormLayout direction="vertical">
      <TextInput
        label="Webhook 地址"
        description={savedOrigin ? `已保存 · ${savedOrigin}，留空沿用` : undefined}
        placeholder={preset.urlExample}
        value={draft.url}
        autoComplete="off"
        width="100%"
        isDisabled={disabled}
        onChange={(url) => onDraftChange({ ...draft, url })}
      />
      {draft.preset !== 'custom' && !draft.url && (
        <Button label="填入地址示例" size="sm" variant="ghost" isDisabled={disabled}
          onClick={() => onDraftChange({ ...draft, url: preset.urlExample })} />
      )}
      <div className="yys-form-columns">
        <Selector
          label="请求方法"
          options={['POST', 'GET']}
          value={template.method}
          presentation={presentation}
          width="100%"
          isDisabled={disabled}
          onChange={(value) => {
            const method = value as WebhookMethod;
            const body_template = method === 'GET' && template.body_template === DEFAULT_WEBHOOK.body_template
              ? DEFAULT_QUERY : template.body_template;
            onTemplateChange({ ...template, method, body_template });
          }}
        />
        <Selector
          label="内容类型"
          options={['application/json', 'application/x-www-form-urlencoded', 'text/plain', 'multipart/form-data']}
          value={template.content_type}
          presentation={presentation}
          width="100%"
          isDisabled={disabled || isGet}
          onChange={(value) => onTemplateChange({ ...template, content_type: value as WebhookContentType })}
        />
      </div>
      <TextArea
        label={isGet ? '查询串模板' : '消息模板'}
        description={[templateHint, '占位符 {title}、{content}、{status}、{task}、{device}、{time}、{error_category}、{stuck_class}、{scene}、{phase}、{image_base64}、{severity}。'].filter(Boolean).join(' ')}
        rows={4}
        width="100%"
        value={template.body_template}
        isDisabled={disabled}
        onChange={(body_template) => onTemplateChange({ ...template, body_template })}
      />
      <TextArea
        label="请求头（JSON）"
        description={hasHeaders ? '已保存，留空沿用，填入 {} 清除。' : '可选，例如 {"Authorization": "Bearer TOKEN"}。'}
        rows={2}
        width="100%"
        value={draft.headers}
        isDisabled={disabled}
        onChange={(headers) => onDraftChange({ ...draft, headers })}
      />
    </FormLayout>
  );
}

export type QuietTimeErrors = Partial<Record<'start' | 'end', boolean>>;

export function QuietHoursFields({ value, disabled, isPhone, errors, onChange, onErrorChange }: {
  value: QuietHours;
  disabled: boolean;
  isPhone: boolean;
  errors: QuietTimeErrors;
  onChange: (value: QuietHours) => void;
  onErrorChange: (field: 'start' | 'end', invalid: boolean) => void;
}) {
  return (
    <FormLayout direction="vertical">
      <CheckboxInput
        label="启用免打扰时段"
        description="时段内只推送失败和缺货提醒（本机时间）"
        value={value.enabled}
        isDisabled={disabled}
        onChange={(enabled) => onChange({
          enabled, start: value.start || DEFAULT_QUIET_HOURS.start, end: value.end || DEFAULT_QUIET_HOURS.end,
        })}
      />
      {value.enabled && (
        <div className="yys-form-columns">
          <TimeInput
            label="开始时间"
            placeholder="HH:MM"
            hourFormat="24h"
            presentation={isPhone ? 'bottom-sheet' : undefined}
            value={CLOCK_TIME.test(value.start) ? value.start as ISOTimeString : undefined}
            width="100%"
            isDisabled={disabled}
            onChange={(start) => onChange({ ...value, start: start ?? '' })}
            onEntryErrorChange={(error) => onErrorChange('start', Boolean(error))}
            status={errors.start ? { type: 'error', message: '请输入有效的开始时间' } : undefined}
          />
          <TimeInput
            label="结束时间"
            placeholder="HH:MM"
            hourFormat="24h"
            presentation={isPhone ? 'bottom-sheet' : undefined}
            value={CLOCK_TIME.test(value.end) ? value.end as ISOTimeString : undefined}
            width="100%"
            isDisabled={disabled}
            onChange={(end) => onChange({ ...value, end: end ?? '' })}
            onEntryErrorChange={(error) => onErrorChange('end', Boolean(error))}
            status={errors.end ? { type: 'error', message: '请输入有效的结束时间' } : undefined}
          />
        </div>
      )}
    </FormLayout>
  );
}
