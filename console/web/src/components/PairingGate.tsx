import { useState, type FormEvent } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ShieldAlert, Smartphone } from 'lucide-react';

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
  const [tokenInput, setTokenInput] = useState('');

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const cleaned = tokenInput.trim();
    if (!cleaned || busy) return;
    void onSubmitToken(cleaned);
  };

  return (
    <div className="pairing-gate-wrap" data-testid="pairing-gate">
      <Card padding={5} variant="default" elevation="low">
        <div className="console-col" style={{ gap: 16 }}>
          <div className="console-inline-gap">
            {lanEnabled ? <Smartphone size={22} /> : <ShieldAlert size={22} />}
            <h2 className="console-title" style={{ margin: 0 }}>
              {lanEnabled ? '需要手机配对授权' : '未开启局域网手机访问'}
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
                请在电脑端打开「设置 → 手机访问」或查看控制台启动终端，使用手机扫码或直接打开带有配对令牌的链接。
                如果已有令牌文本，也可以在下方粘贴完成配对：
              </p>
              <form className="console-col" style={{ gap: 12 }} onSubmit={handleSubmit}>
                <TextInput
                  label="配对令牌"
                  placeholder="粘贴网址中的 pair 参数令牌"
                  value={tokenInput}
                  onChange={setTokenInput}
                />
                <div className="console-row">
                  <Button
                    type="submit"
                    label={busy ? '配对中…' : '立即配对'}
                    variant="primary"
                    size="lg"
                    isDisabled={busy || !tokenInput.trim()}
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
