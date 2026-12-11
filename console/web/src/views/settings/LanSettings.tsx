import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Code } from '@astryxdesign/core/Code';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Copy, Smartphone, Unplug } from 'lucide-react';
import { consoleApi } from '../../api/client';
import type { LanInfo } from '../../api/types';
import { PanelHeader } from '../../components/Panel';
import { copyText } from '../../utils/clipboard';
import { formatActionableError } from '../../utils/labels';
import { encodeQrMatrix, renderQrPathD } from '../../utils/qrSvg';
import { ShortcutSettings } from '../ShortcutSettings';
import type { SettingsViewProps } from '../SettingsView';
import { SettingsLoadNotice } from './SettingsLoadNotice';

type LanOptions = Pick<SettingsViewProps, 'onNotify'> & { canManageLocalSettings: boolean };

export function useLanPairing({ onNotify, canManageLocalSettings }: LanOptions) {
  const [lanInfo, setLanInfo] = useState<LanInfo | null>(null);
  const [lanHost, setLanHost] = useState('');
  const [lanError, setLanError] = useState('');
  const [revokingLan, setRevokingLan] = useState(false);

  const loadLanInfo = useCallback(async () => {
    setLanError('');
    try {
      setLanInfo(await consoleApi.getLanInfo());
    } catch (error) {
      setLanError(formatActionableError(error, '读取手机遥控设置失败'));
    }
  }, []);

  useEffect(() => {
    if (canManageLocalSettings) void loadLanInfo();
  }, [canManageLocalSettings, loadLanInfo]);

  const handleCopy = async (text: string) => {
    try {
      await copyText(text);
      onNotify('已复制到剪贴板');
    } catch {
      onNotify('复制失败，请手动复制', true);
    }
  };

  const handleRevokeLan = async () => {
    setRevokingLan(true);
    try {
      setLanInfo(await consoleApi.revokeAllSessions());
      onNotify('已断开所有手机连接，并更新配对码');
    } catch (err) {
      onNotify(formatActionableError(err), true);
    } finally {
      setRevokingLan(false);
    }
  };

  const lanAddresses = useMemo(() => (lanInfo?.urls ?? []).map((url) => new URL(url))
    .sort((a, b) => Number(b.hostname.startsWith('192.168.')) - Number(a.hostname.startsWith('192.168.'))), [lanInfo]);
  const selectedAddress = lanAddresses.find((url) => url.host === lanHost) ?? lanAddresses[0];
  const lanUrl = selectedAddress?.href ?? '';
  const pairingToken = useMemo(() => {
    if (!lanUrl) return '';
    try {
      return new URL(lanUrl).searchParams.get('pair')?.trim() ?? '';
    } catch {
      return '';
    }
  }, [lanUrl]);
  const qrMatrix = useMemo(() => (lanUrl ? encodeQrMatrix(lanUrl) : null), [lanUrl]);
  const qrSize = qrMatrix ? qrMatrix.length + 8 : 0;
  const qrPathD = useMemo(() => (qrMatrix ? renderQrPathD(qrMatrix, 4) : ''), [qrMatrix]);

  return {
    lanInfo, lanError, revokingLan, loadLanInfo, handleCopy, handleRevokeLan, lanAddresses,
    selectedAddress, setLanHost, lanUrl, pairingToken, qrMatrix, qrSize, qrPathD,
  };
}

type LanPageProps = Pick<SettingsViewProps, 'devices' | 'isPhone'> & { model: ReturnType<typeof useLanPairing> };

export function LanSettings({ devices, isPhone, model }: LanPageProps) {
  const {
    lanInfo, lanError, revokingLan, loadLanInfo, handleCopy, handleRevokeLan, lanAddresses,
    selectedAddress, setLanHost, lanUrl, pairingToken, qrMatrix, qrSize, qrPathD,
  } = model;

  const lanQrBox = qrMatrix ? (
    <div className="yys-lan-qr-box" data-testid="lan-qr-code">
      <svg
        viewBox={`0 0 ${qrSize} ${qrSize}`}
        width={144}
        height={144}
        role="img"
        aria-label="手机扫码配对二维码"
        shapeRendering="crispEdges"
      >
        <rect width={qrSize} height={qrSize} fill="#ffffff" />
        <path d={qrPathD} fill="#000000" />
      </svg>
    </div>
  ) : null;

  const lanLinksBlock = (
    <VStack gap={2} className="yys-lan-links-stack">
      <Text type="supporting">同一 Wi-Fi 下，手机扫码即可远程启停、看画面和日志。</Text>
      {lanAddresses.length > 1 && (
        <Selector label="配对网卡地址" width="100%" value={selectedAddress?.host}
          presentation={isPhone ? 'bottom-sheet' : undefined}
          options={lanAddresses.map(({ host, hostname }) => ({ value: host, label: hostname }))}
          onChange={setLanHost} />
      )}
      <HStack gap={2} align="center" justify="between" wrap="wrap">
        <Code color="primary" className="yys-lan-code">{lanUrl}</Code>
        <Button
          label="复制链接"
          size="sm"
          variant="secondary"
          icon={<Copy size={14} />}
          onClick={() => void handleCopy(lanUrl)}
        />
      </HStack>
      {pairingToken && (
        <HStack gap={2} align="center" justify="between" wrap="wrap">
          <HStack gap={1.5} align="center" wrap="wrap">
            <Text type="supporting">配对令牌：</Text>
            <Code color="secondary">{pairingToken}</Code>
          </HStack>
          <Button
            label="复制令牌"
            size="sm"
            variant="secondary"
            icon={<Copy size={14} />}
            onClick={() => void handleCopy(pairingToken)}
          />
        </HStack>
      )}
    </VStack>
  );

  return (
    <Card padding={0} className="yys-settings-card-shell" data-testid="lan-section">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="手机遥控" level={1} icon={<Smartphone />}
              meta={lanInfo?.lan && <Badge label={`已连 ${lanInfo.session_count} 台`} variant="success" />}
              actions={lanInfo?.lan && (
                <Button
                  label="断开所有手机"
                  size="sm"
                  variant="destructive"
                  icon={<Unplug size={14} />}
                  isLoading={revokingLan}
                  onClick={() => void handleRevokeLan()}
                />
              )}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section variant="transparent" padding={4}>
                {!lanInfo ? (
                  <SettingsLoadNotice
                    loading="正在读取手机遥控设置…"
                    error={lanError}
                    onRetry={() => void loadLanInfo()}
                  />
                ) : lanInfo.lan && lanUrl ? (
                  isPhone ? (
                    <VStack gap={3} align="stretch">
                      {lanQrBox && <HStack justify="center">{lanQrBox}</HStack>}
                      {lanLinksBlock}
                    </VStack>
                  ) : (
                    <HStack gap={4} align="center" wrap="wrap">
                      {lanQrBox}
                      {lanLinksBlock}
                    </HStack>
                  )
                ) : (
                  <HStack gap={2} align="center" justify="between" wrap="wrap">
                    <HStack gap={2} align="center" wrap="wrap">
                      <Text type="supporting">想用手机控制？在电脑终端用此命令启动：</Text>
                      <Code>yys console --lan</Code>
                    </HStack>
                    <Button
                      label="复制命令"
                      size="sm"
                      variant="secondary"
                      icon={<Copy size={14} />}
                      onClick={() => void handleCopy('yys console --lan')}
                    />
                  </HStack>
                )}
              </Section>
              <Section variant="transparent" padding={4} dividers={['top']}>
                <ShortcutSettings devices={devices} lanUrl={lanUrl} isPhone={isPhone} />
              </Section>
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  );
}
