import { useEffect, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';
import type { WorkerState } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { formatActionableError, STATE_META } from '../utils/labels';

const squadStates = { joining: '会合中', ready: '已就绪', hold: '等待核对', finished: '已结束', aborted: '已中止' };
type ClusterFleet = {
  enabled: boolean;
  hosts: { node_id: string; reachable: boolean; devices: { id: string; name: string; state: WorkerState; pending_count: number }[] }[];
  sessions: { id: string; state: keyof typeof squadStates; local_device_id: string; peer_nodes: string[] }[];
};

export function ClusterFleetPanel() {
  const [fleet, setFleet] = useState<ClusterFleet>();
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    void requestJson<ClusterFleet>('/api/cluster/fleet', {signal:controller.signal}).then(reply=>{
      if(!controller.signal.aborted)setFleet(reply);
    }).catch(reason=>{
      if(!controller.signal.aborted)setError(formatActionableError(reason, '读取跨机舰队失败'));
    }).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  }, [refresh]);
  if (!fleet?.enabled) return null;
  return <Card padding={3}><VStack gap={3}>
    <PanelHeader title="跨机舰队" level={2} actions={<Button label="刷新舰队" size="sm" variant="secondary"
      isLoading={loading} onClick={()=>setRefresh(value=>value+1)}/>}/>
    {error&&<InlineError title={error}/>}
    {fleet.hosts.map((host,index)=><VStack gap={1} key={host.node_id}>
      <HStack gap={2} align="center" wrap="wrap"><Text weight="semibold">{index===0?'本机':host.node_id}</Text>
        <Badge label={host.reachable?'在线':'未连接'} variant={host.reachable?'success':'neutral'}/></HStack>
      {host.devices.map(device=><HStack key={device.id} gap={2} align="center" wrap="wrap">
        <Text>{device.name}</Text><Badge label={STATE_META[device.state]?.label??'状态未知'} variant={STATE_META[device.state]?.badgeVariant??'neutral'}/>
        <Text type="supporting">{device.pending_count} 项待执行</Text></HStack>)}
    </VStack>)}
    {!!fleet.sessions.length&&<VStack gap={1}><Text weight="semibold">跨机小队</Text>
      {fleet.sessions.map(session=><Text key={session.id} type="supporting">
        {fleet.hosts[0]?.devices.find(device=>device.id===session.local_device_id)?.name??session.local_device_id}
        {' · '+session.peer_nodes.join('、')+' · '+(squadStates[session.state]??'状态未知')}
      </Text>)}
    </VStack>}
  </VStack></Card>;
}
