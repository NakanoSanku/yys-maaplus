import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';

interface VersionInfo {
  current: string;
  latest: string;
  update_available: boolean;
  releases_url: string;
}

export function ReleaseInfo({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [info, setInfo] = useState<VersionInfo>();
  const [checked, setChecked] = useState(false);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!open || info) return;
    const controller = new AbortController();
    void requestJson<VersionInfo>('/api/version', { signal: controller.signal }).then(setInfo).catch(() => {
      if (!controller.signal.aborted) setError('无法读取当前版本');
    });
    return () => controller.abort();
  }, [open, info]);
  const check = async () => {
    setError('');
    setChecking(true);
    try {
      setInfo(await requestJson<VersionInfo>('/api/version?check=true'));
      setChecked(true);
    } catch { setError('暂时无法查询 GitHub 发布版本'); }
    finally { setChecking(false); }
  };
  return <Dialog isOpen={open} onOpenChange={onOpenChange} width={400} padding={0}>
    <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="版本更新" onOpenChange={onOpenChange} /></LayoutHeader>}
      content={<LayoutContent padding={3}><VStack gap={3}>
        {info && <Text>当前版本 {info.current}</Text>}
        {error ? <Text role="status">{error}</Text> : checked && info && <Text role="status">
          {info.update_available ? `发现新版本 ${info.latest}` : info.latest ? '当前已是最新稳定版本' : 'GitHub 暂无稳定发布'}
        </Text>}
        <HStack gap={2} wrap="wrap">
          <Button label="检查更新" variant="secondary" isLoading={checking} onClick={() => void check()} />
          {info?.releases_url && <Button label="查看发布记录" variant="ghost"
            onClick={() => window.open(info.releases_url, '_blank', 'noopener,noreferrer')} />}
        </HStack>
      </VStack></LayoutContent>} />
  </Dialog>;
}
