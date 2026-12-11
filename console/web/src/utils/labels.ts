import type { BadgeVariant } from '@astryxdesign/core/Badge';
import type { Device, QueueItem, QueueStatus, TaskCatalogEntry, WorkerState } from '../api/types';

export interface StateMeta {
  label: string;
  badgeVariant: BadgeVariant;
  tone: 'idle' | 'running' | 'paused' | 'error';
}

export const STATE_META: Record<WorkerState, StateMeta> = {
  idle: { label: '空闲', badgeVariant: 'neutral', tone: 'idle' },
  maintenance_wait: { label: '维护等待', badgeVariant: 'warning', tone: 'paused' },
  starting: { label: '启动中', badgeVariant: 'success', tone: 'running' },
  running: { label: '运行中', badgeVariant: 'success', tone: 'running' },
  pausing: { label: '暂停中', badgeVariant: 'warning', tone: 'paused' },
  paused: { label: '已暂停', badgeVariant: 'warning', tone: 'paused' },
  stopping: { label: '停止中', badgeVariant: 'warning', tone: 'paused' },
  error: { label: '出错', badgeVariant: 'error', tone: 'error' },
};

export function deviceStateMeta(device: Device, state = device.worker?.state ?? 'idle'): StateMeta {
  if (!device.enabled) return { label: '已停用', badgeVariant: 'neutral', tone: 'idle' };
  if (device.manual_hold) return { label: '等待处理', badgeVariant: 'warning', tone: 'paused' };
  if (state === 'idle' && device.last_error) return { label: '上次异常', badgeVariant: 'error', tone: 'error' };
  return STATE_META[state] ?? STATE_META.idle;
}

export const QUEUE_STATUS_META: Record<QueueStatus, { label: string; badgeVariant: BadgeVariant }> = {
  maintenance_wait: { label: '维护等待', badgeVariant: 'warning' },
  pending: { label: '排队中', badgeVariant: 'neutral' },
  running: { label: '运行中', badgeVariant: 'success' },
  paused: { label: '已暂停', badgeVariant: 'warning' },
  done: { label: '已完成', badgeVariant: 'success' },
  failed: { label: '失败', badgeVariant: 'error' },
  cancelled: { label: '已停止', badgeVariant: 'neutral' },
  skipped: { label: '已跳过', badgeVariant: 'neutral' },
};

export const TASK_PHASE_LABELS: Record<string, string> = {
  LIUDAO_RECOGNIZE_PAGE: '识别月之海画面',
  LIUDAO_PRESET_SOULS: '应用预设御魂',
  LIUDAO_ENTRY: '前往月之海',
  LIUDAO_OPENING: '准备开启试炼',
  LIUDAO_OVERLAY: '处理奖励或提示',
  LIUDAO_MIDWAY: '核对柔风抱暖等级',
  LIUDAO_SELECT_ISLAND: '选择岛屿',
  LIUDAO_BATTLE_ISLAND: '准备岛屿战斗',
  LIUDAO_CHAOS_ISLAND: '处理混沌之屿',
  LIUDAO_MYSTIC_ISLAND: '处理神秘之屿',
  LIUDAO_REST_ISLAND: '查看宁息之屿商店',
  LIUDAO_ISLAND_EXIT: '返回岛屿地图',
  LIUDAO_BATTLE: '岛屿战斗中',
  LIUDAO_REWARD: '选择技能奖励',
  LIUDAO_BOSS: '准备挑战首领',
  LIUDAO_BOSS_BATTLE: '首领战斗中',
  LIUDAO_BOSS_ABANDON: '准备结束本轮试炼',
  LIUDAO_BOSS_WITHDRAWAL: '处理首领战超时',
  LIUDAO_SETTLEMENT: '结算月之海试炼',
  LIUDAO_LEAVE: '离开月之海',
  CONFIGURE: '正在选关',
  PRESET: '正在切换队伍预设',
  LOCK: '确认锁定阵容',
  BUFF: '设置加成',
  START: '准备进入挑战',
  STARTING: '已点击挑战，等待进入战斗',
  BATTLE: '战斗进行中',
  SETTLEMENT: '等待战斗结算',
  FAILED_SETTLEMENT: '战斗失败结算',
  CLEANUP: '正在收尾',
  BOUNTY_DISCOVER: '查看悬赏列表',
  BOUNTY_CLAIM: '领取悬赏奖励',
  BOUNTY_LOCATION: '前往悬赏地点',
  BOUNTY_RETURN: '返回庭院',
  FODDER: '检查狗粮轮换',
  EXPLORATION_DIFFICULTY: '确认章节难度',
  EXPLORATION_MAP_LOADING: '等待章节地图',
  SEARCH: '寻找怪物',
  CHEST: '领取宝箱',
  EXIT: '退出章节',
  LIST_CHEST: '检查地图宝箱',
  FLOWER_TASK_TAB: '查看任务奖励',
  FLOWER_REWARDS_TAB: '查看等级奖励',
  FLOWER_CHECK_PANEL: '检查可领奖励',
  FLOWER_WAIT_RECEIPT: '等待领取完成',
  FLOWER_RETURN_HOME: '返回庭院',
  MAIL_CHECK_MAIL: '检查未领邮件',
  MAIL_WAIT_CONFIRM: '确认领取',
  MAIL_WAIT_REWARD: '等待领取回执',
  MAIL_RETURN_HOME: '返回庭院',
  MAIL_CLEAR_LATE_REWARD: '关闭奖励弹窗',
  SHOP_GIFT_START: '前往商店礼包',
  SHOP_GIFT_INSPECT: '检查免费礼包',
  SHOP_GIFT_CLAIM: '领取免费礼包',
  SHOP_GIFT_VERIFY_CLAIM: '等待领取完成',
  SHOP_GIFT_RETURN_HOME: '返回庭院',
  FREE_ROW_START: '打开庭院事务',
  AGENCY_ENTRY: '打开庭院事务',
  AGENCY_CHECK_COMPLETION: '检查可完成项',
  AGENCY_SETTLEMENT: '等待事务结算',
  AGENCY_RETURN: '返回庭院',
  SHARE_OPEN_ENTRY: '打开绘卷分享',
  SHARE_WAIT_FEEDBACK: '等待分享反馈',
  SHARE_CLOSE_QR: '关闭二维码',
  SHARE_REWARD: '领取分享奖励',
  SHARE_RETURN_HOME: '返回庭院',
  DUEL_PAGE: '进入斗技',
  DUEL_ENTER: '正在匹配对手',
  DUEL_MATCHED: '匹配成功，准备中',
  DUEL_BATTLE: '斗技战斗中',
  DUEL_RESULT: '斗技结算中',
  ILLUSTRATION_CHECK: '检查插画提示',
  ILLUSTRATION_WAIT: '关闭提示',
  ILLUSTRATION_RETURN: '返回庭院',
  FREE_ROW_SELECT_ROW: '选择日常项目',
  FREE_ROW_CONFIRM_CLAIM: '等待领取完成',
  FREE_ROW_RETURN_HOME: '返回庭院',
  INVESTIGATION_PAGE: '进入契灵地图',
  INVESTIGATION_TARGET_CHECK: '检查契灵数量',
  INVESTIGATION_SEARCH_MODE: '确认探查倍率',
  INVESTIGATION_PRESET: '切换探查队伍',
  INVESTIGATION_ENTER: '进入探查战斗',
  INVESTIGATION_REMINDER: '处理提示弹窗',
  INVESTIGATION_BATTLE: '探查战斗中',
  INVESTIGATION_RESULT: '探查结算',
  INVESTIGATION_REVIEW_RESULT: '返回探查页',
  INVESTIGATION_LEAVE: '返回探索',
  QILING_ENTRY: '进入契灵',
  QILING_MAP: '检查契灵目标',
  QILING_SEARCH_PREPARE: '准备探查',
  QILING_SEARCH_ENTER: '进入探查',
  QILING_SEARCH_BATTLE: '探查战斗中',
  QILING_SEARCH_RESULT: '探查结算',
  QILING_CONTRACT_PREPARE: '准备结契',
  QILING_CONTRACT: '结契战斗中',
  HYAKKI_PAGE: '进入百鬼夜行',
  HYAKKI_ADMISSION: '进入选鬼王',
  HYAKKI_PICK: '押注鬼王',
  HYAKKI_ENTER: '进入投豆',
  HYAKKI_VERIFY_BEANS: '调整投豆数',
  HYAKKI_THROW: '投豆进行中',
  HYAKKI_WAIT_SETTLEMENT: '等待百鬼结算',
  HYAKKI_GHOST_RETURN: '返回百鬼入口',
  FOSTER_START: '打开寄养',
  FOSTER_OPEN_STATUS: '查看寄养状态',
  FOSTER_INSPECT_SLOT: '检查寄养空位',
  FOSTER_CONFIRM_EMPTY_LIST: '确认寄养空位',
  FOSTER_READ_COUNTDOWN: '读取寄养剩余时间',
  FOSTER_RECORD_EMPTY: '返回庭院',
  FOSTER_SELECT_CARD: '查找好友结界卡',
  FOSTER_VERIFY_CANDIDATE: '确认结界卡收益',
  FOSTER_CONFIRM_PLACEMENT: '放入寄养式神',
  FOSTER_SETTLEMENT: '确认寄养成功',
  RAID_BOARD: '查看突破棋盘',
  RAID_SELECT: '选择挑战对手',
  RAID_ENTER_BATTLE: '进入突破战斗',
  RAID_RESULT: '突破结算中',
  RAID_REFRESH: '刷新棋盘',
  RAID_REFRESH_RETURN: '等待新棋盘',
  TEAM_WAIT_INVITATION: '请在游戏内接受队友邀请',
  TEAM_VERIFY_ROOM: '检查房间权限',
  TEAM_WAIT_TEAMMATES: '等待队友加入',
  TEAM_RETURN_EXPLORE: '返回探索',
};

export function taskProgressUnit(task?: string) {
  switch (task) {
    case 'exploration': return '章';
    case 'duel':
    case 'hyakki': return '局';
    default: return '次';
  }
}

export function queueProgressText(item: QueueItem) {
  const unit = taskProgressUnit(item.task);
  const target = item.progress_target;
  if (target != null && target > 0) return `${item.completed}/${target}${unit}`;
  return item.completed > 0 ? `${item.completed}${unit}` : '';
}

export type TaskGroupKey = 'routine' | 'battle' | 'activity' | 'other';

export const TASK_GROUP_ORDER: TaskGroupKey[] = ['routine', 'battle', 'activity', 'other'];

export const TASK_GROUP_LABELS: Record<TaskGroupKey, string> = {
  routine: '日常收菜',
  battle: '副本与突破',
  activity: '玩法与活动',
  other: '其他',
};

export function classifyTaskGroup(task: TaskCatalogEntry): TaskGroupKey {
  if (!task.enabled_by_default) return 'other';
  if (task.category === 'routine') return 'routine';
  if (task.category === 'battle') return 'battle';
  if (task.category === 'activity') return 'activity';
  return 'other';
}

export function isConfirmationError(message: string | undefined): boolean {
  if (!message) return false;
  return message.includes('confirmation required') || message.includes('明确确认并保存');
}

const MISSING_ADB = /adb 路径|找不到.*adb|adb.*(?:not found|invalid|path|missing)/i;
const DISCONNECTED_DEVICE = /连接失败|(?:连接|模拟器|设备)离线|adb.*failed|no serial|\boffline\b|cannot connect|failed to connect|connection refused|not connected/i;

export function isDeviceConnectionError(message: string): boolean {
  return MISSING_ADB.test(message) || DISCONNECTED_DEVICE.test(message);
}

export function formatActionableError(error: unknown, fallback = '操作未完成，请稍后重试。'): string {
  const raw = error instanceof Error ? error.message : String(error ?? '').trim();
  if (!raw) return fallback;

  const lower = raw.toLowerCase();
  if (lower === 'tick_busy') return '任务正在操作画面，请稍后再刷新。';
  if (lower === 'task_frame_pending') return '正在获取第一帧画面，请稍候。';
  if (lower === 'worker_idle') return '暂时连不上模拟器画面，请确认模拟器已开启。';
  if (lower === 'capture_failed') return '截屏失败，请确认模拟器正常开启。';
  if (raw.includes('另一个 live') || lower === 'device_busy') {
    return '模拟器正在被其他程序占用，请先关闭其他运行窗口。';
  }
  if (isConfirmationError(raw)) {
    return '当前配置包含自动操作开关，点「一键确认」即可继续运行。';
  }
  if (lower.includes('disabled by default') || lower.includes('page_title')) {
    return '该限时活动需先确认当前活动名称后才能运行。';
  }
  if (lower.includes('--live-check') || lower.includes('safe_mode') || lower.includes('live settings')) {
    return '该设备开启了试运行限制（仅限 1～3 次），可在「设置」中关闭限制。';
  }
  if (MISSING_ADB.test(raw)) {
    return '未找到 ADB 工具，请确认模拟器已安装并在「设置」中检查连接。';
  }
  if (lower.includes('another') && lower.includes('running') || lower.includes('lease') || lower.includes('busy')) {
    return '设备正在运行其他任务，请等待完成或先点击停止。';
  }
  if (DISCONNECTED_DEVICE.test(raw)) {
    return '连不上模拟器，请确认模拟器已启动并开启 ADB 调试。';
  }
  if (lower.includes('non-battle flows execute once') || lower.includes('must be 1 for routine task')) {
    return '该日常任务每次固定执行 1 遍。';
  }
  if (lower.includes('unknown task key')) {
    return '未找到该任务，请刷新页面后重试。';
  }
  if (lower.includes('confirmed') && lower.includes('false')) {
    return '此变更涉及自动操作开关，请在确认框中确认保存。';
  }
  return raw;
}

export function formatTaskError(error: string, taskName?: string): string {
  const singleTask = /^Tasks failed: '([^']+)': \w+: ([^;\r\n]+)$/.exec(error.trim());
  return formatActionableError(singleTask && singleTask[1] === taskName ? singleTask[2] : error);
}

export function formatShortTime(ts?: string): string {
  if (!ts) return '';
  const idx = ts.indexOf('T');
  return idx >= 0 ? ts.slice(idx + 1, idx + 9) : ts.slice(0, 8);
}

export function formatBytes(bytes: number | undefined): string {
  const value = Math.max(0, bytes ?? 0);
  if (value >= 1024 ** 3) return `${(value / 1024 ** 3).toFixed(1)} GB`;
  if (value === 0 || value >= 1024 ** 2) return `${Math.round(value / 1024 ** 2)} MB`;
  if (value >= 1024) return `${Math.round(value / 1024)} KB`;
  return `${value} B`;
}
