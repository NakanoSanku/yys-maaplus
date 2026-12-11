import { useState, type FormEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ShieldAlert, Smartphone } from 'lucide-react';
import { InlineError, PanelHeader } from './Panel';

const TOKEN_PATTERN = /^[A-Za-z0-9_-]+$/;

function readPairingToken(value: string) {
  const input = value.trim();
  if (!input || TOKEN_PATTERN.test(input)) return input;
  try {
    const link = new URL(input);
    if (link.protocol !== 'http:' && link.protocol !== 'https:') return '';
    const tokens = link.searchParams.getAll('pair');
    const token = tokens[0]?.trim();
    return tokens.length === 1 && token && TOKEN_PATTERN.test(token) ? token : '';
  } catch {
    return '';
  }
}

export interface PairingGateProps {
  lanEnabled: boolean;
  error: string;
  busy: boolean;
  onSubmitToken: (token: string) => Promise<void> | void;
  onRetryStatus: () => Promise<void> | void;
}

export function PairingGate({
  lanEnabled,
  error,
  busy,
  onSubmitToken,
  onRetryStatus,
}: PairingGateProps) {
  const [pairingInput, setPairingInput] = useState('');
  const token = readPairingToken(pairingInput);
  const invalidInput = Boolean(pairingInput.trim() && !token);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!token || busy) return;
    void onSubmitToken(token);
  };

  return (
    <main className="yys-pairing" data-testid="pairing-gate">
      <Card padding={4}>
        <VStack gap={3}>
          <PanelHeader title={lanEnabled ? '手机配对' : '未开启局域网手机访问'} level={1}
            icon={lanEnabled ? <Smartphone /> : <ShieldAlert />} />
          {error && <InlineError title="连接或配对失败" description={error} />}

          {lanEnabled ? (
            <>
              <Text type="supporting" display="block" textWrap="pretty">
                在电脑端的「设置 → 手机遥控」或启动终端找到配对链接。可扫码访问，也可将链接粘贴到下方。
              </Text>
              <form onSubmit={handleSubmit}>
                <FormLayout>
                  <TextInput
                    label="配对链接或令牌"
                    type="password"
                    hasClear
                    autoComplete="off"
                    autoCapitalize="none"
                    hasAutoCorrect={false}
                    hasSpellCheck={false}
                    enterKeyHint="go"
                    isDisabled={busy}
                    status={invalidInput ? { type: 'error', message: '请粘贴包含令牌的配对链接，或输入令牌。' } : undefined}
                    value={pairingInput}
                    onChange={setPairingInput}
                  />
                  <div className="yys-footer-actions">
                    <Button label="重新检查状态" variant="secondary" isDisabled={busy} onClick={() => void onRetryStatus()} />
                    <Button type="submit" label="立即配对" variant="primary" isLoading={busy} isDisabled={!token} />
                  </div>
                </FormLayout>
              </form>
            </>
          ) : (
            <>
              <Text type="supporting" display="block" textWrap="pretty">
                当前服务端未启用局域网访问，因此仅允许本机浏览器（127.0.0.1）访问控制台。
                请在电脑终端使用 <code>yys console --lan</code> 重启后再从手机配对连接。
              </Text>
              <div className="yys-footer-actions">
                <Button
                  label="重新检查连接"
                  variant="secondary"
                  isDisabled={busy}
                  onClick={() => void onRetryStatus()}
                />
              </div>
            </>
          )}
        </VStack>
      </Card>
    </main>
  );
}

export default PairingGate;
