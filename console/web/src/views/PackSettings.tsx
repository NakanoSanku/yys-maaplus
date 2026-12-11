import { useEffect, useRef, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';
import { InlineError, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

const PACK_KINDS = {quiz: '逢魔密信题库', event: '月度活动', skin: '庭院皮肤', souls: '御魂评分规则'};
const FILE_CHANGES = {added: '新增', changed: '更新', removed: '移除', unchanged: '未改变'};
type Pack = {
  id: string; title: string; version: string; kind: keyof typeof PACK_KINDS;
  sha256: string; fingerprint: string; trusted: boolean; files: Record<string, string>;
};
type Preview = Pack & {
  signer: string; previous_version: string;
  changes: Array<{path: string; state: keyof typeof FILE_CHANGES}>;
};

function upload(url: string, file: File) {
  return requestJson<Preview>(url, {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: file});
}

export function PackSettings({ isPhone }: { isPhone: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [catalog, setCatalog] = useState<Pack[]>([]);
  const [revision, setRevision] = useState(0);
  const [catalogError, setCatalogError] = useState('');
  const [review, setReview] = useState<{file: File; pack: Preview}>();
  const [rollback, setRollback] = useState<Pack>();
  const [allowUntrusted, setAllowUntrusted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setCatalogError('');
    requestJson<{items: Pack[]}>('/api/packs', {signal: controller.signal})
      .then(({items}) => { if (!controller.signal.aborted) setCatalog(items); })
      .catch(err => { if (!controller.signal.aborted) setCatalogError(formatActionableError(err)); });
    return () => controller.abort();
  }, [revision]);
  async function perform(action: () => Promise<void>) {
    setBusy(true); setError(''); setStatus('');
    try { await action(); } catch (err) { setError(formatActionableError(err)); }
    finally { setBusy(false); }
  }
  function choose(file: File) {
    setReview(undefined); setAllowUntrusted(false);
    if (!file.size || file.size > 16 * 1024 * 1024) {
      setError('请选择非空且不超过 16 MiB 的资源包'); setStatus(''); return;
    }
    void perform(async () => setReview({file, pack: await upload('/api/packs/preview', file)}));
  }
  function install() {
    if (!review || (!review.pack.trusted && !allowUntrusted)) return;
    void perform(async () => {
      const params = new URLSearchParams({expected: review.pack.sha256, allow_untrusted: String(!review.pack.trusted && allowUntrusted)});
      await upload('/api/packs/install?' + params, review.file);
      setStatus('已安装 ' + review.pack.title + ' ' + review.pack.version);
      setReview(undefined); setRevision(v => v + 1);
    });
  }
  function undo() {
    if (!rollback) return;
    void perform(async () => {
      try {
        await requestJson('/api/packs/' + encodeURIComponent(rollback.id) + '/rollback', {
          method: 'POST', body: JSON.stringify({expected: rollback.sha256}),
        });
        setStatus('已回滚 ' + rollback.title);
      } finally { setRollback(undefined); setRevision(v => v + 1); }
    });
  }
  const close = () => {
    if (!busy) { setReview(undefined); setAllowUntrusted(false); setError(''); }
  };
  return <Section variant="transparent" padding={4} dividers={['top']}><VStack gap={3}>
    <PanelHeader title="社区资源包" description="导入签名的题库、月度活动、庭院皮肤或御魂评分规则。" />
    <HStack gap={2} wrap="wrap"><Button variant="secondary" label="导入资源包" isDisabled={busy}
      onClick={() => input.current?.click()} /><Button label="刷新已安装资源包" variant="ghost" size="sm"
      isDisabled={busy} onClick={() => setRevision(v => v + 1)} /></HStack>
    <input type="file" ref={input} hidden accept=".yyspack" aria-label="选择社区资源包" disabled={busy} onChange={e => {
      const file = e.currentTarget.files?.[0]; e.currentTarget.value = ''; if (file) choose(file);
    }}/>
    {catalog.map(pack => <VStack key={pack.id} gap={1}><Text weight="semibold">{pack.title} · {pack.version}</Text>
      <Text type="supporting">{PACK_KINDS[pack.kind]} · {pack.trusted ? '受信任的签名' : '本机确认的签名'}</Text>
      <HStack wrap="wrap" gap={2}><Button label={'回滚 ' + pack.title} size="sm" variant="secondary"
        isDisabled={busy} onClick={() => { setError(''); setRollback(pack); }} />
        {Object.keys(pack.files).map(file => <a key={file} download aria-label={'下载 ' + pack.title + ' 的 ' + file} href={'/api/packs/' + encodeURIComponent(pack.id)
          + '/assets/' + encodeURIComponent(file)}>{file}</a>)}
      </HStack></VStack>)}
    {catalogError && <InlineError title="读取已安装资源包失败" description={catalogError} />}
    {error && !review && <InlineError title={error} />}
    {status && <Text role="status">{status}</Text>}
    <Dialog isOpen={Boolean(review)} onOpenChange={open => { if (!open) close(); }} aria-label="资源包安装预览"
      variant={isPhone ? 'fullscreen' : 'standard'} width={580} maxHeight={isPhone ? undefined : '84dvh'} padding={0}
      purpose={busy ? 'required' : 'form'}>
      <Layout header={<DialogHeader title="资源包安装预览" hasDivider />} content={<LayoutContent padding={4}>
        {review && <VStack gap={3}><Text weight="semibold">{review.pack.title} · {review.pack.version}</Text>
          <Text type="supporting">{PACK_KINDS[review.pack.kind]} · {review.pack.previous_version
            ? '当前版本 ' + review.pack.previous_version : '首次安装'}</Text>
          <Text>{review.pack.trusted ? '验签通过 · 受信任的维护者 ' + review.pack.signer : '验签通过 · 本机信任环外的公钥'}</Text>
          <Text type="supporting" style={{overflowWrap: 'anywhere'}}>公钥指纹 · {review.pack.fingerprint}</Text>
          {review.pack.changes.map(({path, state}) => <Text key={path} style={{overflowWrap: 'anywhere'}}>{FILE_CHANGES[state]} · {path}</Text>)}
          {!review.pack.trusted && <Banner status="warning" title="请核对发布者的公钥指纹" collapsible={false}>
            <CheckboxInput label="我已核对指纹，允许安装此资源包" value={allowUntrusted}
              isDisabled={busy} onChange={setAllowUntrusted}/></Banner>}
          {error && <InlineError title={error} />}
        </VStack>}
      </LayoutContent>} footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} justify="end">
        <Button label="取消" variant="ghost" isDisabled={busy} onClick={close}/>
        <Button label="确认安装资源包" variant="primary" isLoading={busy} isDisabled={!review || (!review.pack.trusted && !allowUntrusted)}
          onClick={install}/></HStack></LayoutFooter>} />
    </Dialog>
    <ResponsiveConfirm isOpen={Boolean(rollback)} onOpenChange={open => { if (!open && !busy) setRollback(undefined); }}
      title="回滚已安装的资源包？" description={rollback ? '将还原「' + rollback.title + '」的上一版本。如果这是首次安装，将移除当前版本。' : ''}
      cancelLabel="返回" actionLabel="确认回滚" isActionLoading={busy} onAction={undo} />
  </VStack></Section>;
}
