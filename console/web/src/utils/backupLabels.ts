import type { BackupCategory } from '../api/types';

export const BACKUP_LABELS: Record<BackupCategory, string> = {
  devices: '模拟器', presets: '预设与组合方案', schedules: '定时计划', ui: '界面配置',
  notifications: '消息推送', task_configs: '任务配置', account_state: '账号皮肤标定与日报',
};
