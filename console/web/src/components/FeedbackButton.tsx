import { useState } from 'react';
import { Button, type ButtonSize } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextArea } from '@astryxdesign/core/TextArea';
import { MessageSquareWarning } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { FeedbackBundle } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { InlineError } from './Panel';

export function feedbackMailto(bundle: FeedbackBundle): string {
  return `mailto:${bundle.email}?subject=${encodeURIComponent(bundle.subject)}&body=${encodeURIComponent(bundle.body)}`;
}

function formatSize(bytes: number): string {
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export interface FeedbackButtonProps {
  deviceId: string;
  isPhone?: boolean;
  size?: ButtonSize;
  /** Test seam: how the zip download and the mail program are opened. */
  open?: (url: string, filename?: string) => void;
}

function openInBrowser(url: string, filename?: string) {
  const link = document.createElement('a');
  link.href = url;
  if (filename) link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
}

export function FeedbackButton({ deviceId, isPhone = false, size, open = openInBrowser }: FeedbackButtonProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [description, setDescription] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [bundle, setBundle] = useState<FeedbackBundle | null>(null);

  const close = (next: boolean) => {
    setIsOpen(next);
    if (!next) {
      setBundle(null);
      setError('');
    }
  };

  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      const created = await consoleApi.createFeedback(deviceId, description);
      setBundle(created);
      open(created.download_url, created.filename);
      // Give the download a moment to start before the mail program takes focus.
      window.setTimeout(() => open(feedbackMailto(created)), 600);
    } catch (err) {
      setError(formatActionableError(err, '无法生成反馈包'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Button
        label="反馈问题"
        variant="ghost"
        size={size ?? (isPhone ? 'sm' : 'md')}
        icon={<MessageSquareWarning size={16} />}
        onClick={() => setIsOpen(true)}
      />
      <Dialog
        isOpen={isOpen}
        onOpenChange={close}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '520px'}
        purpose="form"
        aria-label="反馈问题"
      >
        <Layout
          header={<DialogHeader title="反馈问题给开发者" hasDivider />}
          content={
            <LayoutContent padding={4} label="反馈内容">
              <VStack gap={3}>
                {bundle ? (
                  <VStack gap={2} data-testid="feedback-result">
                    <Text weight="semibold" display="block">反馈包已生成 · {bundle.filename}（{formatSize(bundle.size)}）</Text>
                    <Text textWrap="pretty" display="block">
                      浏览器已开始下载它，邮件程序也会自动打开。请把下载的压缩包<strong>作为附件</strong>添加到邮件里，再点发送。
                    </Text>
                    <Text type="supporting" display="block" textWrap="pretty">
                      邮件程序没有打开？请手动发送到 <strong>{bundle.email}</strong>，并附上这个压缩包。
                    </Text>
                    {bundle.skipped.length > 0 && (
                      <Text type="supporting">因体积限制，有 {bundle.skipped.length} 个文件没有放进压缩包。</Text>
                    )}
                  </VStack>
                ) : (
                  <>
                    <TextArea label="发生了什么？" rows={5} width="100%"
                      placeholder="例如：领取庭院奖励时一直停在原界面。"
                      value={description} onChange={setDescription} />
                    <VStack gap={1}>
                      <Text type="supporting" display="block" textWrap="balance">
                        反馈包包含配置、队列、计划，以及日志和最近一次运行与失败的记录和截图。
                      </Text>
                      <Text type="supporting" display="block" textWrap="balance">
                        截图可能含角色名、好友和聊天内容。压缩包保存在本机，由你通过邮件发送。
                      </Text>
                    </VStack>
                    {error && <InlineError title={error} />}
                  </>
                )}
              </VStack>
            </LayoutContent>
          }
          footer={
            <LayoutFooter padding={4} hasDivider>
              <div className="yys-footer-actions">
                <Button label={bundle ? '关闭' : '取消'} variant="ghost" onClick={() => close(false)} />
                {bundle ? (
                  <>
                    <Button label="重新下载" variant="secondary" onClick={() => open(bundle.download_url, bundle.filename)} />
                    <Button label="打开邮件" variant="primary" onClick={() => open(feedbackMailto(bundle))} />
                  </>
                ) : (
                  <Button label="打包并打开邮件" variant="primary" isLoading={busy} onClick={() => void submit()} />
                )}
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>
    </>
  );
}

export default FeedbackButton;
