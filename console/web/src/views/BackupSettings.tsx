import { useEffect, useRef, useState } from 'react';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { RadioList, RadioListItem } from '@astryxdesign/core/RadioList';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Download, Upload } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { BackupCategory, BackupCategoryChanges, BackupImportResult, BackupMode } from '../api/types';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';
import { CloudBackupSettings } from './CloudBackupSettings';
import { BACKUP_LABELS as LABELS } from '../utils/backupLabels';

const CATEGORIES = Object.keys(LABELS) as BackupCategory[];
const IMPORT_BLOCKED = '有任务正在运行或暂停，请先停止任务再导入配置。';

type Draft = { file: File; mode: BackupMode; categories?: BackupCategory[]; password?: string };

function isEncrypted(file: File) { return file.name.toLowerCase().endsWith('.yysbak'); }

function describeCounts({ added, overwritten, skipped, removed }: BackupCategoryChanges) {
  return `新增 ${added} · 覆盖 ${overwritten} · 跳过 ${skipped}${removed ? ` · 移除 ${removed}` : ''}`;
}

function Issues({ result }: { result: BackupImportResult }) {
  return (
    <>
      {result.warnings.length > 0 && (
        <Banner status="warning" title="导入提醒" collapsible={false}>
          <ul className="yys-backup-issues">
            {result.warnings.map((issue, index) => <li key={index}>{issue}</li>)}
          </ul>
        </Banner>
      )}
      {result.conflicts.length > 0 && (
        <Banner status="info" title="配置冲突" collapsible={false}>
          <ul className="yys-backup-issues">
            {result.conflicts.map((issue, index) => <li key={index}>{issue}</li>)}
          </ul>
        </Banner>
      )}
    </>
  );
}

export function BackupSettings({ isPhone, importBlocked, onRefresh }: {
  isPhone: boolean;
  importBlocked: boolean;
  onRefresh: () => Promise<void>;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [includeSecrets, setIncludeSecrets] = useState(false);
  const [confirmSecrets, setConfirmSecrets] = useState(false);
  const [exportPassword, setExportPassword] = useState('');
  const [importPassword, setImportPassword] = useState('');
  const [confirmWebhook, setConfirmWebhook] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');
  const [draft, setDraft] = useState<Draft>();
  const [review, setReview] = useState<{ draft: Draft; result: BackupImportResult }>();
  const [result, setResult] = useState<BackupImportResult>();
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState('');
  const isReviewing = Boolean(draft && (!isEncrypted(draft.file) || draft.password) && review?.draft !== draft && !importError);
  const available = CATEGORIES.filter((category) => review?.result.categories[category]?.present);
  const webhookRequired = review?.draft === draft && review?.result.requires_webhook_confirmation === true;
  const selected = draft?.categories ?? available;
  const title = result ? '导入完成' : '导入预览';
  const actionSize = isPhone ? 'lg' : 'md';

  useEffect(() => {
    if (!draft || (isEncrypted(draft.file) && !draft.password)) return;
    const request = new AbortController();
    void consoleApi.importBackup(draft.file, { ...draft, dryRun: true }, request.signal)
      .then((preview) => {
        if (!request.signal.aborted) setReview({ draft, result: preview });
      })
      .catch((error) => {
        if (!request.signal.aborted) setImportError(formatActionableError(error, '无法预览备份'));
      });
    return () => request.abort();
  }, [draft]);

  const exportConfig = async () => {
    setExporting(true);
    setExportError('');
    try {
      const { archive, filename } = await (includeSecrets ? consoleApi.exportBackup(true, exportPassword) : consoleApi.exportBackup(false));
      const url = URL.createObjectURL(archive);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setExportError(formatActionableError(error, '无法导出配置'));
    } finally {
      setIncludeSecrets(false);
      setExportPassword('');
      setExporting(false);
    }
  };

  const chooseDraft = (next?: Draft) => {
    setImportError('');
    setDraft(next);
  };

  const importConfig = async () => {
    if (!draft || review?.draft !== draft || !selected.length || importBlocked || importing || (webhookRequired && !confirmWebhook)) return;
    setImporting(true);
    setImportError('');
    try {
      setResult(await consoleApi.importBackup(draft.file, { ...draft, dryRun: false, confirmWebhook }));
      setDraft(undefined);
      setImportPassword('');
      void onRefresh();
    } catch (error) {
      setImportError(formatActionableError(error, '无法导入配置'));
    } finally {
      setImporting(false);
    }
  };

  const closeImport = (isOpen: boolean) => {
    if (isOpen || importing) return;
    chooseDraft();
    setReview(undefined);
    setResult(undefined);
    setImportPassword('');
    setConfirmWebhook(false);
  };

  return (
    <>
      <Section variant="transparent" padding={4} dividers={['top']}>
        <VStack gap={3}>
          <PanelHeader title="备份与迁移" description="迁移模拟器、方案、定时计划和设置。" />
          <FormLayout>
            <CheckboxInput label="包含推送凭证" value={includeSecrets} isDisabled={exporting}
              onChange={(checked) => {
                if (checked) setConfirmSecrets(true);
                else { setIncludeSecrets(false); setExportPassword(''); }
              }} />
            {includeSecrets && <TextInput label="备份口令" type="password" autoComplete="new-password"
              description="8 至 200 个字符，恢复备份时使用" value={exportPassword} onChange={setExportPassword} />}
          </FormLayout>
          <HStack gap={2} wrap="wrap">
            <Button label="导出配置" variant="secondary" size={actionSize} icon={<Download size={16} />}
              isLoading={exporting} isDisabled={includeSecrets && (exportPassword.length < 8 || exportPassword.length > 200)}
              onClick={() => void exportConfig()} />
            <Button label="导入配置" variant="secondary" size={actionSize} icon={<Upload size={16} />}
              isDisabled={importBlocked} onClick={() => fileInput.current?.click()} />
          </HStack>
          <input ref={fileInput} hidden type="file" accept=".zip,.yysbak,application/zip,application/octet-stream" aria-label="选择备份文件"
            disabled={importBlocked} onChange={(event) => {
              const file = event.currentTarget.files?.[0];
              event.currentTarget.value = '';
              if (file && !importBlocked) chooseDraft({ file, mode: 'merge' });
            }} />
          {importBlocked && <Text type="supporting">{IMPORT_BLOCKED}</Text>}
          {exportError && <InlineError title={exportError} />}
        </VStack>
      </Section>
      <CloudBackupSettings importBlocked={importBlocked} onRefresh={onRefresh} />

      <ResponsiveConfirm isOpen={confirmSecrets} onOpenChange={setConfirmSecrets} cancelLabel="取消"
        title="包含推送凭证？" description="备份将用口令加密成 .yysbak 文件。恢复通知凭证时需要同一口令。"
        actionLabel="确认包含" actionVariant="primary" onAction={() => {
          setIncludeSecrets(true);
          setConfirmSecrets(false);
        }} />

      <Dialog isOpen={Boolean(draft || result)} onOpenChange={closeImport} purpose={importing ? 'required' : 'form'}
        variant={isPhone ? 'fullscreen' : 'standard'} width={640} maxHeight={isPhone ? undefined : '84dvh'}
        aria-label={title}>
        <Layout
          header={<DialogHeader title={title} hasDivider />}
          content={(
            <LayoutContent padding={4} label={title}>
              <VStack gap={4}>
                {result ? (
                  <>
                    <List density="compact" hasDividers>
                      {CATEGORIES.filter((category) => result.categories[category]?.selected).map((category) => (
                        <ListItem key={category} label={LABELS[category]}
                          description={describeCounts(result.categories[category]!)} />
                      ))}
                    </List>
                    {result.backup_dir && <Text type="supporting" className="yys-backup-filename">
                      原配置已备份到 .maaplus/console/{result.backup_dir}/
                    </Text>}
                    <Issues result={result} />
                  </>
                ) : draft && (
                  <>
                    <Text type="supporting" className="yys-backup-filename">{draft.file.name}</Text>
                    {isEncrypted(draft.file) && <FormLayout>
                      <TextInput label="解密口令" type="password" autoComplete="off" value={importPassword}
                        onChange={setImportPassword} isDisabled={importing} />
                      <Button label="解锁并预览" variant="secondary" isDisabled={importPassword.length < 8 || importing}
                        onClick={() => { setConfirmWebhook(false); chooseDraft({ ...draft, password: importPassword }); }} />
                    </FormLayout>}
                    {review && available.length > 0 && (
                      <FormLayout>
                        <RadioList label="导入方式" value={draft.mode}
                          orientation={isPhone ? 'vertical' : 'horizontal'} isDisabled={importing}
                          onChange={(value) => chooseDraft({ ...draft, mode: value === 'replace' ? 'replace' : 'merge' })}>
                          <RadioListItem value="merge" label="合并，保留本机同 ID 配置" />
                          <RadioListItem value="replace" label="替换所选类别" />
                        </RadioList>
                        {draft.mode === 'replace' && <Text type="supporting">
                          替换会移除所选类别中备份未收录的本机配置。
                        </Text>}
                        <CheckboxList label="选择导入类别" value={selected} density="compact" hasDividers
                          isDisabled={importing} onChange={(values) => chooseDraft({ ...draft, categories: values as BackupCategory[] })}>
                          {available.map((category) => (
                            <CheckboxListItem key={category} value={category} label={LABELS[category]}
                              description={selected.includes(category) ? describeCounts(review.result.categories[category]!) : '已取消选择'} />
                          ))}
                        </CheckboxList>
                      </FormLayout>
                    )}
                    {review && available.length === 0 && <Text type="supporting">此备份没有可导入的类别。</Text>}
                    {isReviewing && <LoadingState>{review ? '正在更新预览…' : '正在校验备份…'}</LoadingState>}
                    {review?.draft === draft && <Issues result={review.result} />}
                    {webhookRequired && <CheckboxInput label="确认恢复备份中的 Webhook 目标和凭证" value={confirmWebhook}
                      onChange={setConfirmWebhook} isDisabled={importing} />}
                    {importBlocked && <Banner status="warning" title={IMPORT_BLOCKED} />}
                    {importError && <InlineError title={importError} />}
                  </>
                )}
              </VStack>
            </LayoutContent>
          )}
          footer={(
            <LayoutFooter padding={4} hasDivider>
              <div className="yys-footer-actions">
                {result ? (
                  <Button label="完成" variant="primary" size={actionSize} onClick={() => closeImport(false)} />
                ) : (
                  <>
                    <Button label="取消" variant="ghost" size={actionSize} isDisabled={importing} onClick={() => closeImport(false)} />
                    <Button label="确认导入" variant={draft?.mode === 'replace' ? 'destructive' : 'primary'}
                      size={actionSize}
                      isDisabled={importBlocked || review?.draft !== draft || !selected.length || (webhookRequired && !confirmWebhook)} isLoading={importing}
                      onClick={() => void importConfig()} />
                  </>
                )}
              </div>
            </LayoutFooter>
          )}
        />
      </Dialog>
    </>
  );
}
