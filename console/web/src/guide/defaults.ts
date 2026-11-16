import type { QuickActionConfig, UiConfig } from '../api/types';

export type GuideStepId = 'welcome' | 'connect' | 'mode' | 'try_task' | 'finish';
export type TipId = 'quick_actions' | 'start_button' | 'safe_mode' | 'logs' | 'schedules';

export interface GuideStepDefinition {
  id: GuideStepId;
  title: string;
  description: string;
}

export interface ContextualTipDefinition {
  id: TipId;
  title: string;
  body: string;
}

export const GUIDE_FINISH_POINTERS: ReadonlyArray<{ title: string; detail: string }> = [
  { title: '任务队列', detail: '在首页队列点「添加任务」或「应用方案」，再点开始即可运行。' },
  { title: '计划', detail: '在首页下方的「定时计划」里可设置每天几点、每隔多久或寄养到期提醒/重开。' },
  { title: '设置', detail: '在「设置」里可更换设备、调整参数，或调整操作提示。' },
];

export const GUIDE_EMPTY_DISCOVERY_CHECKLIST: ReadonlyArray<string> = [
  '确认电脑上的模拟器窗口已经启动并进入桌面或游戏画面。',
  '打开模拟器的 ADB 调试开关（通常在「模拟器设置 → 其他/网络」中）。',
  '如果是 MuMu / 雷电 / 夜神，多开时请确认要连接的端口已开启。',
];

export const DEFAULT_GUIDE_STEPS: ReadonlyArray<GuideStepDefinition> = [
  {
    id: 'welcome',
    title: '欢迎使用',
    description:
      '只需几步就能连上模拟器并跑通第一个日常任务。首次建议先用「安全试运行」小步尝试，确认点击无误后再放心挂机。',
  },
  {
    id: 'connect',
    title: '连接模拟器',
    description: '自动扫描本机正在运行的模拟器，选中一台即可使用；也可以手动输入连接地址。',
  },
  {
    id: 'mode',
    title: '选择运行方式',
    description: '选择先用预设好的试运行配置验证画面，还是使用你自己的配置文件。',
  },
  {
    id: 'try_task',
    title: '试一下',
    description: '挑一个安全且很快的任务试跑一次，看看模拟器响应和画面截图是否正常。',
  },
  {
    id: 'finish',
    title: '完成',
    description: '已经准备好了，下面几个地方会最常用到：',
  },
];

export const DEFAULT_CONTEXTUAL_TIPS: ReadonlyArray<ContextualTipDefinition> = [
  {
    id: 'quick_actions',
    title: '常用任务',
    body: '点一下卡片就能添加默认次数；若当前没有运行中的任务，会自动开始执行。',
  },
  {
    id: 'start_button',
    title: '运行控制',
    body: '右侧主按钮会随当前状态在「开始 / 暂停 / 继续」之间切换，展开更多可跳过当前任务。',
  },
  {
    id: 'safe_mode',
    title: '安全试运行',
    body: '安全试运行会限制只用默认本地端口及少数次数（1～3 次），适合第一次验证画面与配置；熟练后可在设置或顶部开关中关闭。',
  },
  {
    id: 'logs',
    title: '日志面板',
    body: '平时可保持折叠不占屏幕；需要排查为什么卡住或跳过时再展开查看。',
  },
  {
    id: 'schedules',
    title: '定时计划',
    body: '设置好「每天几点」或「每隔多久」后，只要控制台与模拟器开着，到点会自动加入队列。',
  },
];

export const DEFAULT_QUICK_ACTIONS: QuickActionConfig[] = [
  { task_key: 'daily', label: '一键日常', default_count: 1 },
  { task_key: 'exploration', label: '探索', default_count: 1 },
  { task_key: 'personal', label: '个人突破', default_count: 1 },
  { task_key: 'foster', label: '寄养', default_count: 1 },
  { task_key: 'awakening', label: '单人觉醒', default_count: 1 },
  { task_key: 'liudao', label: '六道椒图', default_count: 1 },
];

export const DEFAULT_UI_CONFIG: UiConfig = {
  guide_enabled: true,
  tips_enabled: true,
  quick_actions: DEFAULT_QUICK_ACTIONS,
  guide_try_task: { task_key: 'mail', label: '领取邮箱', default_count: 1 },
  guide_try_secondary: { task_key: 'awakening', label: '单人觉醒', default_count: 1 },
  guide_steps: [],
  tips: [],
};

export function resolveGuideSteps(uiConfig?: UiConfig | null): GuideStepDefinition[] {
  const overrides = new Map(
    (uiConfig?.guide_steps ?? []).map((item) => [item.id, item]),
  );
  return DEFAULT_GUIDE_STEPS.map((base) => {
    const custom = overrides.get(base.id);
    if (!custom) return base;
    return {
      id: base.id,
      title: custom.title || base.title,
      description: custom.description || base.description,
    };
  });
}

export function resolveContextualTip(
  id: TipId,
  uiConfig?: UiConfig | null,
): ContextualTipDefinition {
  const base = DEFAULT_CONTEXTUAL_TIPS.find((item) => item.id === id) ?? DEFAULT_CONTEXTUAL_TIPS[0];
  const custom = (uiConfig?.tips ?? []).find((item) => item.id === id);
  if (!custom) return base;
  return {
    id: base.id,
    title: custom.title || base.title,
    body: custom.body || base.body,
  };
}
