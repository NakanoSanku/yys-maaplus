import { useEffect, useState } from 'react';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { PanelHeader } from '../components/Panel';
import type { ConfigView } from '../api/types';

const sections:Record<string,string> = {guards:'资源保护',engine:'识别引擎',device:'模拟器恢复',soul_cleanup:'御魂整理',demon_encounter:'逢魔之时',otherworld_demon:'彼世逢魔',kirin:'鬼王麒麟',flower:'花合战',guild_boss:'首领退治',guild_feast:'阴阳寮宴会',guild_daily:'阴阳寮日课',delegation:'式神委派',barrier_synth:'结界卡合成',bet:'对弈竞猜',event_tower:'活动爬塔',true_orochi:'真·八岐大蛇',yokai_seal:'妖气封印',six_paths_realms:'六道进阶试炼'};
const included:Record<string,string[]>={device:['auto_repair_display','auto_start_emulator'],guards:[
  'on_no_stamina','auto_cleanup_on_soul_full','auto_preemptive_soul_cleanup','soul_cleanup_threshold_ratio','bounty_trusted_friends',
],otherworld_demon:['timeout_ms','wait_timeout_ms','battle_timeout_ms','prepare_stable_ms']};
const fields:Record<string,string>={enabled:'启用玩法',times:'执行次数',timeout_ms:'总时限（毫秒）',wait_timeout_ms:'等待时限（毫秒）',battle_timeout_ms:'战斗时限（毫秒）',prepare_stable_ms:'准备稳定时间（毫秒）',lock_team:'锁定阵容',buffs:'启用的加成',difficulty:'难度',formation:'阵法',kirin:'麒麟',preset_enabled:'启用阵容预设',preset:'阵容预设',mark:'启用标记',mark_position:'标记位置',share_reward:'分享奖励',page_title:'活动页面标题',timed_exit:'限时退出',timed_exit_ms:'退出时间（毫秒）',ticket_budget:'门票预算',stamina_budget:'体力预算',boss_budget:'首领战预算',climb_preset:'爬塔阵容',ticket_preset:'门票阵容',stamina_preset:'体力阵容',boss_preset:'首领阵容',mode:'执行模式',solo_roster:'单人阵容',duo_roster:'双人阵容',mark_boss:'标记首领',target:'目标',shikigami:'式神',match_mode:'组队方式',realm:'试炼领域',trial_shikigami:'试炼式神',skills:'技能顺序',double_chest:'开启双倍宝箱',boss_timeout_ms:'首领时限（毫秒）',low_rating_limit:'低评级停止次数',inference_ep:'推理设备',ocr_threads:'文字识别线程数',failure_image_format:'故障截图格式',auto_repair_display:'自动修复分辨率',auto_start_emulator:'自动启动模拟器',on_no_stamina:'体力不足时',auto_cleanup_on_soul_full:'御魂满仓时整理',bounty_trusted_friends:'受信任的悬赏好友',priorities:'委派优先顺序',dispatch_missions:'派发委派',max_missions:'最多派发任务数',max_stamina_per_mission:'每项体力上限',side:'下注方',stake:'单次金币投入',strategy:'合成策略',max_batches:'最大批数',gift_choice:'礼包偏好',dry_run:'仅预览整理',max_stars:'最高星级',main_stats:'主属性',sub_stats:'副属性',max_items:'单次处理上限',weekday_presets:'每日阵容预设',ally_name:'友方式神',targets:'首领顺序',claim_rewards:'领取奖励',priority:'奖励优先顺序',stay_until_end:'停留至宴会结束',max_stay_ms:'最长停留（毫秒）',wish_name:'祈愿碎片',wish_rarity:'祈愿稀有度',gift_scope:'赠送范围',gift_names:'允许赠送名单',reserve_shards:'保留碎片数量',donate_materials:'捐献材料预算',donate_medals:'捐献勋章预算',donate_jade:'捐献勾玉预算',min_participants:'最少参与人数',join_boss:'参加首领战',challenge_discovered:'挑战发现的首领',on_unknown_quiz:'陌生题目处理',assembly_wait_ms:'集结等待时限（毫秒）'};
const choices:Record<string,string[]>={on_no_stamina:['stop','skip_stamina_tasks','refill_from_stamina_box'],inference_ep:['auto','cpu','directml'],failure_image_format:['webp','png'],side:['left','right'],strategy:['high_taiyin','three_low_mutants'],'soul_cleanup.mode':['feed','offer','discard'],'demon_encounter.mode':['normal','extreme'],'true_orochi.mode':['solo','duo'],'delegation.shikigami':['recommended','max_star','recommended_or_max_star'],gift_choice:['御魂养成','货币','玩法体力'],on_unknown_quiz:['skip','manual_hold'],wish_rarity:['SSR','SP'],gift_scope:['off','friends','guild'],match_mode:['match','join'],'yokai_seal.target':['妖气封印','经验妖怪','金币妖怪','年兽','石距'],realm:['香行域','净佛刹','错季森']};
const names:Record<string,string>={stop:'停止',skip_stamina_tasks:'跳过消耗体力的任务',refill_from_stamina_box:'领取体力食盒',auto:'自动',cpu:'中央处理器',directml:'DirectML',left:'左方',right:'右方',high_taiyin:'高星太阴符咒',three_low_mutants:'三张低星变异卡',feed:'作为强化素材',offer:'奉纳',discard:'弃置',normal:'普通',extreme:'极限',solo:'单人',duo:'双人',recommended:'推荐式神',max_star:'最高星级',recommended_or_max_star:'优先推荐，其次最高星级',skip:'跳过',manual_hold:'挂起等候处理',off:'关闭',friends:'好友',guild:'寮友',match:'自动匹配',join:'加入队伍'};
Object.assign(fields, {
  auto_preemptive_soul_cleanup: '达到预警时在任务间隙整理',
  soul_cleanup_threshold_ratio: '御魂库容预警阈值',
  batch_mode: '候选筛选方式', native_filters: '原生筛选条件', native_scheme: '游戏内方案名',
  collect_permanent_jade: '领取永久勾玉卡', inspect_pet_house: '查看宠物小屋', inspect_pet_backyard: '查看宠物后院',
  inspect_slacking_rewards: '核对摸鱼周奖和福运御守', boss_join_until: '加入首领截止（北京时间）',
  normal_weekday_presets: '普通首领每日阵容预设', extreme_weekday_presets: '极首领每日阵容预设',
});
sections.courtyard_sweep = '庭院免费奖励';
choices['soul_cleanup.batch_mode'] = ['legacy', 'native'];
choices['demon_encounter.mode'] = ['normal', 'extreme', 'both'];
Object.assign(names, { legacy: '逐件核对', native: '游戏内筛选或方案', both: '极与普通各一次' });

const bounds: Record<string, [number, number?]> = {
  timeout_ms:[1], wait_timeout_ms:[1], battle_timeout_ms:[1], boss_timeout_ms:[1],
  prepare_stable_ms:[0], timed_exit_ms:[1], max_stay_ms:[1], assembly_wait_ms:[1],
  ocr_threads:[1,32], max_stars:[1,5], max_items:[1,300], min_participants:[1,300],
  max_missions:[1,12], max_stamina_per_mission:[0,300], max_batches:[1,100], mark_position:[0,5],
  stake:[1], reserve_shards:[1], times:[1],
};

function ListField({label, value, disabled, onChange, keepEmpty, optional}: {label:string;value:unknown[];disabled:boolean;onChange:(v:string[])=>void;keepEmpty:boolean;optional:boolean}) {
  const rendered=value.map(String).join('，');
  const [draft,setDraft]=useState(rendered);
  useEffect(()=>{setDraft(rendered);},[rendered]);
  const commit=()=>{
    if(draft===rendered)return;
    const parts=draft.split(/[,，]/).map(x=>x.trim());
    onChange(optional&&!draft.trim()?[]:keepEmpty?parts:parts.filter(Boolean));
  };
  return <TextInput label={label} value={draft} description="多项之间用逗号分隔" isDisabled={disabled} onChange={setDraft} onBlur={commit}
    onKeyDown={event=>{if(event.key==='Enter'&&!event.nativeEvent.isComposing){event.preventDefault();commit();}}}/>;
}
export function AdvancedPreferences({settings,isPhone,disabled,onChange}:{settings:ConfigView['settings'];isPhone:boolean;disabled:boolean;onChange:(section:string,key:string,value:unknown)=>void}) {
  const [section,setSection]=useState('guards');
  const available=Object.keys(sections).filter(key=>settings[key]);
  if(!available.length)return null;
  const active=available.includes(section)?section:available[0];
  return <Section variant="transparent" padding={4} dividers={['bottom']}><VStack gap={3}><PanelHeader title="玩法与运行参数"/>
    <Selector label="配置项目" value={active} options={available.map(value=>({value,label:sections[value]}))} onChange={setSection} presentation={isPhone?'bottom-sheet':undefined}/>
    <FormLayout><div className="yys-form-columns">{Object.entries(settings[active]).filter(([key])=>fields[key]&&(!included[active]||included[active].includes(key))).map(([key,value])=>{
      const label=fields[key], id=active+'.'+key, opts=choices[id]||choices[key];
      const choose=(v:unknown)=>{
        onChange(active,key,v);
        if(id==='soul_cleanup.batch_mode'&&v==='legacy'){
          onChange(active,'native_filters',[]);
          onChange(active,'native_scheme','');
        }
      };
      if (key === 'soul_cleanup_threshold_ratio' && typeof value === 'number') {
        return <NumberInput key={id} label={label} value={Number((value * 100).toFixed(4))} units="%" min={0.01}
          max={100} step={0.01} isWheelEnabled={false} onChange={percent=>{if(percent!=null)choose(percent/100);}}
          isDisabled={disabled}/>;
      }
      if ((key === 'native_filters' || key === 'native_scheme') && settings.soul_cleanup?.batch_mode !== 'native') return null;
      if(typeof value==='boolean')return <CheckboxInput key={id} label={label} value={value} onChange={choose} isDisabled={disabled}/>;
      if(typeof value==='number'){
        const [min,max=Number.MAX_SAFE_INTEGER]=bounds[id]??bounds[key]??[0];
        return <NumberInput key={id} label={label} isIntegerOnly value={value} min={min} max={max} isWheelEnabled={false}
          onChange={v=>{if(v!=null&&v>=min&&v<=max)choose(v);}} isDisabled={disabled}/>;
      }
      if(Array.isArray(value))return <ListField key={id} label={label} value={value} onChange={choose} disabled={disabled}
        keepEmpty={key.endsWith('weekday_presets')} optional={key==='normal_weekday_presets'||key==='extreme_weekday_presets'}/>;
      if(opts)return <Selector key={id} label={label} value={String(value)} options={opts.map(v=>({value:v,label:names[v]||v}))} onChange={choose} presentation={isPhone?'bottom-sheet':undefined} isDisabled={disabled}/>;
      return <TextInput key={id} label={label} value={String(value??'')} onChange={choose} isDisabled={disabled}/>;
    })}</div></FormLayout></VStack></Section>;
}
