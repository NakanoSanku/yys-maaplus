import type { SafetyWarning } from '../api/types';

const fields: Record<string, string> = {
  auto_summon: '自动召唤', auto_invite: '自动邀请', dispatch_missions: '派发委派', invite_friends: '邀请好友',
  shop_buy: '商店购买', mystery_allow_jade: '允许勾玉购买', summon_shop: '召唤商店', double_chest: '双倍宝箱',
  create_room: '创建房间', preset_enabled: '切换阵容预设', intermediate_compass: '使用中级罗盘', upgrade_skill: '升级技能',
  suppress_boost_reminder: '记住加成选择', share_reward: '分享奖励', auto_login: '自动登录', auto_confirm_kicked: '确认重新登录',
  auto_repair_display: '修复显示设置', auto_start_emulator: '启动模拟器', restart_on_disconnect: '断线重启', enabled: '启用自动操作',
  accept_invites: '接受受信任邀请', visibility: '组队可见范围', boss_floor_preset: '首领层阵容', invite_friend: '邀请好友',
  low_rank_preset: '低段位阵容', collaborators: '协作者名单', login_id: '切换登录账号', on_no_stamina: '体力不足时领取体力',
  auto_cleanup_on_soul_full: '御魂满仓时整理', auto_preemptive_soul_cleanup: '御魂达到预警阈值时整理',
  dry_run: '执行御魂整理', join_boss: '加入首领战斗', challenge_discovered: '挑战发现的首领',
  weekday_presets: '分日阵容', wish_name: '祈愿碎片', gift_scope: '赠送范围', donate_materials: '捐献材料',
  donate_medals: '捐献勋章', donate_jade: '捐献勾玉', mode: '战斗模式', match_mode: '匹配方式',
  stamina_budget: '体力预算', boss_budget: '首领战预算', stop_after_floor_10: '继续挑战高层', collect_stamina: '领取体力',
  collect_experience: '领取经验', owned_only: '使用未拥有的目标', invitations: '协作邀请', strategy: '自动选择策略',
  fodder: '自动替换素材式神', buffs: '启用加成', score_tiers: '按积分区间快速退出', experience_mode: '经验模式', search_mode: '搜索模式',
};
const sections: Record<string, string> = {
  device: '模拟器', guards: '全局保护', bet: '对弈竞猜', barrier_synth: '结界卡合成', guild_daily: '阴阳寮日课',
  duel: '斗技', team: '组队', solo: '单刷', event_tower: '活动爬塔', account_switch: '切换账号', kirin: '鬼王麒麟',
  personal: '个人突破', exploration: '探索', qiling: '契灵', hero_experience: '英杰经验本', hero_skill: '英杰技能本',
  liudao: '六道椒图', liudao_jue: '六道觉', six_paths_realms: '六道进阶试炼', ultra: '超鬼王', dojo: '自动道馆',
  lbs: '现世鬼王', monthly: '每月活动', weekly_shop: '每周商店购买', hyakki: '百鬼夜行', guild_boss: '首领退治',
  guild_feast: '阴阳寮宴会', plugins: '活动包',
  true_orochi: '真蛇', yokai_seal: '妖气封印', demon_encounter: '逢魔之时', otherworld_demon: '彼世逢魔',
  delegation: '式神委派', soul_cleanup: '御魂整理',
};
export function safetyLabel(warning: SafetyWarning) {
  if (warning.label && /[\u3400-\u9fff]/.test(warning.label) && !/[a-z_]{2,}/i.test(warning.label)) return warning.label;
  const [section, field] = warning.key.split('.');
  const action = fields[field] ?? (field?.endsWith('_preset') ? '选择阵容预设' : '启用自动操作');
  return [sections[section], action].filter(Boolean).join(' · ');
}
