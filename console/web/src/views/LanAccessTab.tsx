import { copyText } from '../utils/clipboard';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Selector } from '@astryxdesign/core/Selector';
import { Copy, RefreshCw, Smartphone, Unplug } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { LanInfo } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { encodeQrMatrix, renderQrPathD } from '../utils/qrSvg';

export interface LanAccessTabProps {
  onNotify: (msg: string, isError?: boolean) => void;
}

export function LanAccessTab({ onNotify }: LanAccessTabProps) {
  const [info, setInfo] = useState<LanInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [revoking, setRevoking] = useState(false);
  const [error, setError] = useState('');
  const [selectedUrl, setSelectedUrl] = useState('');
  const [copiedUrl, setCopiedUrl] = useState('');

  const loadInfo = useCallback(async () => {
    if (typeof consoleApi.getLanInfo !== 'function') {
      setInfo({ lan: false, urls: [], session_count: 0 });
      setLoading(false);
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await consoleApi.getLanInfo();
      setInfo(data);
      setSelectedUrl((prev) =>
        data.urls.includes(prev) ? prev : (data.urls[0] ?? ''),
      );
    } catch (err) {
      setError(formatActionableError(err, '获取局域网配对信息失败'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInfo();
  }, [loadInfo]);

  const handleCopy = async (text: string) => {
    try {
      await copyText(text);
      setCopiedUrl(text);
      onNotify('已复制到剪贴板');
      setTimeout(() => setCopiedUrl((curr) => (curr === text ? '' : curr)), 2000);
    } catch {
      onNotify('复制失败，请手动选中文本复制', true);
    }
  };

  const handleRevokeAll = async () => {
    if (typeof consoleApi.revokeAllSessions !== 'function') return;
    setRevoking(true);
    setError('');
    try {
      const next = await consoleApi.revokeAllSessions();
      setInfo(next);
      setSelectedUrl(next.urls[0] ?? '');
      onNotify('已断开所有手机连接，并生成了新的配对链接');
    } catch (err) {
      const msg = formatActionableError(err, '断开所有手机失败');
      setError(msg);
      onNotify(msg, true);
    } finally {
      setRevoking(false);
    }
  };

  const activeUrl = selectedUrl || info?.urls[0] || '';
  const qrMatrix = useMemo(() => (activeUrl ? encodeQrMatrix(activeUrl) : null), [activeUrl]);
  const qrSize = qrMatrix ? qrMatrix.length + 8 : 0;
  const qrPathD = useMemo(() => (qrMatrix ? renderQrPathD(qrMatrix, 4) : ''), [qrMatrix]);

  if (loading && !info) {
    return (
      <Card padding={5} data-testid="lan-access-tab">
        <div className="console-muted">正在加载手机访问状态…</div>
      </Card>
    );
  }

  return (
    <div className="console-col" style={{ gap: 16 }} data-testid="lan-access-tab">
      {error && (
        <Banner
          status="error"
          container="card"
          collapsible={false}
          title="获取手机访问状态失败"
          description={error}
        />
      )}

      {!info?.lan ? (
        <Card padding={5}>
          <div className="console-col" style={{ gap: 14 }}>
            <div className="panel-header-row">
              <div className="console-inline-gap">
                <Smartphone size={20} />
                <h3 className="panel-title">手机访问当前未开启</h3>
              </div>
              <Badge label="仅本机模式" variant="neutral" />
            </div>

            <p className="console-muted" style={{ margin: 0, lineHeight: 1.6 }}>
              默认情况下，控制台只监听本机回环地址（127.0.0.1），局域网中的其他设备无法访问。
              如果需要在同一 Wi-Fi 下用手机查看进度、启停任务或调整队列，请在电脑终端使用以下命令重启控制台：
            </p>

            <div className="lan-command-box">
              <code className="console-mono">yys console --lan</code>
              <Button
                label={copiedUrl === 'yys console --lan' ? '已复制' : '复制命令'}
                size="sm"
                variant="secondary"
                icon={<Copy size={14} />}
                onClick={() => void handleCopy('yys console --lan')}
              />
            </div>

            <Banner
              status="warning"
              container="card"
              collapsible={false}
              title="安全说明"
              description="开启 --lan 后仅用于家庭或个人可信局域网，采用 HTTP 明文传输；手机端可操作队列、计划与启停控制，但设备管理、配置文件修改和安全开关限制仅可在电脑端操作。"
            />
          </div>
        </Card>
      ) : (
        <>
          <Banner
            status="warning"
            container="card"
            collapsible={false}
            title="局域网访问安全提醒"
            description="当前通信为未加密 HTTP，同一 Wi-Fi / 局域网内任何获取配对链接的人都可控制任务队列。请仅在信任的家庭网络中使用，无需继续用手机控制时请点击「断开所有手机」。"
          />

          <Card padding={5}>
            <div className="console-col" style={{ gap: 16 }}>
              <div className="panel-header-row">
                <div className="console-inline-gap">
                  <Smartphone size={20} />
                  <h3 className="panel-title">局域网配对与已连接设备</h3>
                  <Badge label="LAN 模式已开启" variant="success" />
                  <Badge
                    label={`已配对手机：${info.session_count} 台`}
                    variant={info.session_count > 0 ? 'info' : 'neutral'}
                  />
                </div>
                <div className="console-inline-gap">
                  <Button
                    label="刷新状态"
                    size="sm"
                    variant="secondary"
                    icon={<RefreshCw size={14} />}
                    isLoading={loading}
                    onClick={() => void loadInfo()}
                  />
                  <Button
                    label="断开所有手机"
                    size="sm"
                    variant="destructive"
                    icon={<Unplug size={14} />}
                    isLoading={revoking}
                    onClick={() => void handleRevokeAll()}
                  />
                </div>
              </div>

              {info.urls.length === 0 ? (
                <div className="console-muted">
                  当前未检测到私网 IPv4 网卡地址（例如启动时指定了回环地址）。请确认电脑已连接 Wi-Fi 或局域网。
                </div>
              ) : (
                <div className="lan-pairing-grid">
                  {qrMatrix && (
                    <div className="lan-qr-card" data-testid="lan-qr-code">
                      <svg
                        viewBox={`0 0 ${qrSize} ${qrSize}`}
                        width={184}
                        height={184}
                        role="img"
                        aria-label="手机扫码配对二维码"
                        shapeRendering="crispEdges"
                      >
                        <rect width={qrSize} height={qrSize} fill="#ffffff" />
                        <path d={qrPathD} fill="#111827" />
                      </svg>
                      <span className="console-muted">手机相机或浏览器扫码打开</span>
                    </div>
                  )}

                  <div className="console-col" style={{ flex: 1, gap: 12 }}>
                    {info.urls.length > 1 && (
                      <Selector
                        label="选择网卡配对链接（通常选第一项家庭 Wi-Fi 地址）"
                        size="sm"
                        options={info.urls.map((u, i) => ({
                          value: u,
                          label: i === 0 ? `${u}（默认推荐）` : u,
                        }))}
                        value={activeUrl}
                        onChange={setSelectedUrl}
                      />
                    )}

                    <div className="console-col" style={{ gap: 8 }}>
                      <strong style={{ fontSize: '0.875rem' }}>配对访问链接（请勿分享给他人）</strong>
                      {info.urls.map((url) => (
                        <div key={url} className="lan-url-row">
                          <code className="console-mono lan-url-text">{url}</code>
                          <Button
                            label={copiedUrl === url ? '已复制' : '复制链接'}
                            size="sm"
                            variant="secondary"
                            icon={<Copy size={14} />}
                            onClick={() => void handleCopy(url)}
                          />
                        </div>
                      ))}
                    </div>

                    <p className="console-muted" style={{ margin: 0, lineHeight: 1.5 }}>
                      手机通过配对链接打开控制台后会自动完成一次性身份绑定并隐藏网址中的配对令牌。点击「断开所有手机」会立即使所有已配对手机失效并轮换新链接。
                    </p>
                  </div>
                </div>
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

export default LanAccessTab;
