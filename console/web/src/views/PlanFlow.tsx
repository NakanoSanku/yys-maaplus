import { Badge } from '@astryxdesign/core/Badge';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import type { Device, PresetItemSpec, TaskCatalogEntry } from '../api/types';
const conditions={tickets_full:'仅当探索满券',previous_success:'仅当上步成功',previous_failed:'仅当上步失败'};
export function PlanFlow({items,tasks,accounts,rounds,budget,stamina,failure}:{items:PresetItemSpec[];tasks:TaskCatalogEntry[];accounts?:Device['accounts'];rounds:number;budget?:number;stamina:string;failure:string}) {
  const indexed=new Map(tasks.map(t=>[t.key,t]));
  let unknown=false;
  const total=items.reduce((sum,item)=>{const task=indexed.get(item.task), cost=item.stamina_cost??task?.default_stamina_cost;
    if(cost==null && task?.accepts_stamina_cost)unknown=true;
    return sum+(cost||0)*(item.times??1)*rounds;},0);
  const label=(id?:string)=>id?(accounts?.[id]?.name||id):'设备账号';
  return <VStack gap={2} className="yys-plan-flow"><Text weight="semibold">执行流程</Text><ol>
    {items.map((item,index)=><li key={index}>{index>0&&items[index-1].account_id!==item.account_id&&<Text type="supporting">切号 · {label(items[index-1].account_id)} → {label(item.account_id)}</Text>}
      <HStack gap={2} wrap="wrap"><Text>{indexed.get(item.task)?.name||item.task}</Text>
        {item.only_if&&<Badge variant="info" label={conditions[item.only_if]}/>}</HStack></li>)}
    </ol><Text type="supporting">预计体力 {total}{budget!=null && Number.isFinite(budget)?' / '+budget:''}{unknown?' · 部分步骤按关卡结算':''}</Text>
    {typeof budget==='number'&&budget>0&&<ProgressBar label="体力预算使用量" value={Math.min(total,budget)} max={budget}/>}
    <HStack gap={2} wrap="wrap">{budget!=null&&total>budget&&<Badge variant="warning" label="超出预算"/>}
      {stamina&&<Badge variant="neutral" label={{stop:'体力不足时停止',skip_stamina_tasks:'体力不足时跳过',refill_from_stamina_box:'体力不足时领取食盒'}[stamina]||stamina}/>}
      {failure&&<Badge variant="neutral" label={failure==='continue'?'失败后继续':'失败后停止'}/>}</HStack></VStack>;
}
