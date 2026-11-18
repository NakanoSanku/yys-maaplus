import { useState, type FormEvent } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ShieldAlert, Smartphone } from 'lucide-react';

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
    <div className="pairing-gate-wrap" data-testid="pairing-gate">
      <Card padding={5} variant="default" elevation="low">
        <div className="console-col" style={{ gap: 16 }}>
          <div className="console-inline-gap">
            {lanEnabled ? <Smartphone size={22} /> : <ShieldAlert size={22} />}
            <h2 className="console-title" style={{ margin: 0 }}>
              {lanEnabled ? '手机配对' : '未开启局域网手机访问'}
            </h2>
          </div>

          {error && (
            <Banner
              status="error"
              container="card"
              collapsible={false}
              title="配对或会话提示"
              description={error}
            />
          )}

          {lanEnabled ? (
            <>
              <p className="console-muted" style={{ margin: 0, lineHeight: 1.6 }}>
                在电脑端的「设置 → 手机访问」或启动终端找到配对链接。可扫码访问，也可将链接粘贴到下方。
              </p>
              <form className="pairing-gate-form" onSubmit={handleSubmit}>
                <TextInput
                  label="配对链接或令牌"
                  type="password"
                  controlClassName="pairing-gate-control"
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
                <div className="pairing-gate-actions">
                  <Button
                    type="submit"
                    label={busy ? '配对中…' : '立即配对'}
                    variant="primary"
                    size="lg"
                    isDisabled={busy || !token}
                  />
                  <Button
                    label="重新检查状态"
                    variant="secondary"
                    size="md"
                    isDisabled={busy}
                    onClick={() => void onRetryStatus()}
                  />
                </div>
              </form>
            </>
          ) : (
            <div className="console-col" style={{ gap: 12 }}>
              <p className="console-muted" style={{ margin: 0, lineHeight: 1.6 }}>
                当前服务端未启用局域网访问，因此仅允许本机浏览器（127.0.0.1）访问控制台。
                请在电脑终端使用 <code>yys console --lan</code> 重启后再从手机配对连接。
              </p>
              <div>
                <Button
                  label="重新检查连接"
                  variant="secondary"
                  size="md"
                  isDisabled={busy}
                  onClick={() => void onRetryStatus()}
                />
              </div>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}

export default PairingGate;
