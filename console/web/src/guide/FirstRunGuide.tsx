import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { ClickableCard } from '@astryxdesign/core/ClickableCard';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { SelectableCard } from '@astryxdesign/core/SelectableCard';
import { Step, Stepper } from '@astryxdesign/core/Stepper';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi } from '../api/client';
import type {
  Device,
  DiscoveredAliasGroup,
  GuideSuggestedTask,
  TaskCatalogEntry,
  UiConfig,
} from '../api/types';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';
import {
  GUIDE_EMPTY_DISCOVERY_CHECKLIST,
  GUIDE_FINISH_POINTERS,
  resolveGuideSteps,
} from './defaults';

export interface FirstRunGuideProps {
  isOpen: boolean;
  activeStep: number;
  uiConfig: UiConfig;
  devices: Device[];
  tasks: TaskCatalogEntry[];
  selectedDeviceId: string;
  isPhone?: boolean;
  canAdmin?: boolean;
  onSelectDevice: (deviceId: string) => void;
  onStepChange: (step: number) => void;
  onSkip: (atStep: number) => void;
  onFinish: () => void;
  onRefreshDevices: () => Promise<Device[] | void>;
}

type ModeChoice = 'safe' | 'custom';

function suggestDeviceName(group: DiscoveredAliasGroup): string {
  const model = (group.model || '').trim();
  if (model) return model;
  return '我的模拟器';
}

export function FirstRunGuide({
  isOpen,
  activeStep,
  uiConfig,
  devices,
  tasks,
  selectedDeviceId,
  isPhone: isPhoneProp,
  canAdmin = true,
  onSelectDevice,
  onStepChange,
  onSkip,
  onFinish,
  onRefreshDevices,
}: FirstRunGuideProps) {
  const breakpoint = useBreakpoint();
  const isPhone = isPhoneProp ?? breakpoint.isPhone;
  const steps = useMemo(() => resolveGuideSteps(uiConfig), [uiConfig]);
  const safeStep = Math.max(0, Math.min(steps.length - 1, activeStep));
  const currentStep = steps[safeStep];

  const [groups, setGroups] = useState<DiscoveredAliasGroup[]>([]);
  const [discovering, setDiscovering] = useState(false);
  const [hasScanned, setHasScanned] = useState(false);
  const [manualAddress, setManualAddress] = useState('');
  const [manualName, setManualName] = useState('我的模拟器');
  const [modeChoice, setModeChoice] = useState<ModeChoice>('safe');
  const [customConfigExists, setCustomConfigExists] = useState<boolean | null>(null);
  const [creatingExample, setCreatingExample] = useState(false);
  const [selectedTryOption, setSelectedTryOption] = useState<'primary' | 'secondary'>('primary');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [infoNote, setInfoNote] = useState('');

  const activeDevice = useMemo(
    () => devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null,
    [devices, selectedDeviceId],
  );
  const latestDevice = useRef(activeDevice);
  latestDevice.current = activeDevice;

  const runDiscovery = useCallback(async () => {
    if (!canAdmin) {
      setGroups([]);
      setHasScanned(true);
      return;
    }
    setDiscovering(true);
    setError('');
    try {
      const res = await consoleApi.discoverDevices('adb');
      setGroups(res.groups ?? []);
    } catch (err) {
      setGroups([]);
      setError(formatActionableError(err, '扫描模拟器失败，请检查模拟器是否已开启。'));
    } finally {
      setDiscovering(false);
      setHasScanned(true);
    }
  }, [canAdmin]);

  const checkCustomConfig = useCallback(async () => {
    try {
      const view = await consoleApi.getConfig({ config_file: 'config.toml' });
      setCustomConfigExists(Boolean(view.exists));
    } catch {
      setCustomConfigExists(false);
    }
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    setError('');
    setInfoNote('');
  }, [isOpen, safeStep]);

  useEffect(() => {
    if (!isOpen) return;
    if (safeStep === 1 && !hasScanned && !discovering) {
      void runDiscovery();
    }
  }, [isOpen, safeStep, hasScanned, discovering, runDiscovery]);

  useEffect(() => {
    if (!isOpen || safeStep !== 2) return;
    setModeChoice(activeDevice?.safe_mode ? 'safe' : 'custom');
    void checkCustomConfig();
  }, [isOpen, safeStep, activeDevice?.id, activeDevice?.safe_mode, checkCustomConfig]);

  useEffect(() => {
    if (!isOpen) {
      setHasScanned(false);
    }
  }, [isOpen]);

  const upsertAndPickDevice = async (
    name: string,
    address: string,
    adbPath = 'adb',
    identity = '',
  ) => {
    const trimmed = address.trim();
    if (!trimmed) {
      setError('请输入模拟器的连接地址，例如 127.0.0.1:16384。');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const existing = devices.find((d) => d.serial === trimmed || (identity && d.identity === identity));
      const saved = existing
        ? existing
        : await consoleApi.addDevice({
            name: name.trim() || '我的模拟器',
            serial: trimmed,
            adb_path: adbPath || 'adb',
            config_file: modeChoice === 'safe' ? 'config.live.toml' : 'config.toml',
            enabled: true,
            safe_mode: modeChoice === 'safe',
            ...(identity ? { identity } : {}),
          });
      await onRefreshDevices();
      onSelectDevice(saved.id);
      onStepChange(2);
    } catch (err) {
      setError(formatActionableError(err));
    } finally {
      setBusy(false);
    }
  };

  const handleCreateExampleConfig = async () => {
    setCreatingExample(true);
    setError('');
    try {
      const res = await consoleApi.createConfigFromExample('config.toml');
      setCustomConfigExists(true);
      setInfoNote(
        res.already_exists
          ? '检测到已有 config.toml，已保留原配置未覆盖。'
          : '已从示例模板生成 config.toml，原有安全限制不会丢失。',
      );
    } catch (err) {
      setError(formatActionableError(err));
    } finally {
      setCreatingExample(false);
    }
  };

  const handleConfirmMode = async () => {
    if (!canAdmin) {
      onStepChange(3);
      return;
    }
    if (!activeDevice) {
      setError('请先返回「连接模拟器」选择一台设备。');
      return;
    }
    if (modeChoice === 'custom' && customConfigExists === false) {
      setError('请先点击下方「从示例创建 config.toml」，或切换为「安全试运行」。');
      return;
    }
    if (activeDevice) {
      setBusy(true);
      setError('');
      try {
        await consoleApi.updateDevice(activeDevice.id, {
          config_file: modeChoice === 'safe' ? 'config.live.toml' : 'config.toml',
          safe_mode: modeChoice === 'safe',
        });
        await onRefreshDevices();
      } catch (err) {
        setError(formatActionableError(err));
        setBusy(false);
        return;
      } finally {
        setBusy(false);
      }
    }
    onStepChange(3);
  };

  const tryOptions: Array<{ key: 'primary' | 'secondary'; item: GuideSuggestedTask }> = useMemo(() => {
    const list: Array<{ key: 'primary' | 'secondary'; item: GuideSuggestedTask }> = [
      { key: 'primary', item: uiConfig.guide_try_task },
    ];
    if (uiConfig.guide_try_secondary) {
      list.push({ key: 'secondary', item: uiConfig.guide_try_secondary });
    }
    return list;
  }, [uiConfig.guide_try_secondary, uiConfig.guide_try_task]);

  const chosenTry =
    selectedTryOption === 'secondary' && uiConfig.guide_try_secondary
      ? uiConfig.guide_try_secondary
      : uiConfig.guide_try_task;

  const chosenCatalog = tasks.find((t) => t.key === chosenTry.task_key);

  const handleRunTryTask = async () => {
    if (!activeDevice) {
      setError('还没有连接设备，请先返回第 2 步连接模拟器，或点击「以后再说」。');
      return;
    }
    setBusy(true);
    setError('');
    const wasIdle = activeDevice.worker?.state === 'idle';
    try {
      await consoleApi.enqueue(activeDevice.id, {
        task: chosenTry.task_key,
        times: chosenTry.default_count,
      });
      const current = latestDevice.current;
      const shouldStart = wasIdle && current?.id === activeDevice.id && current.worker?.state === 'idle';
      if (shouldStart) await consoleApi.controlDevice(activeDevice.id, 'start');
      onSelectDevice(activeDevice.id);
      setInfoNote(`已加入${shouldStart ? '并开始' : '排队'}「${chosenTry.label}」。`);
      onStepChange(4);
    } catch (err) {
      setError(formatActionableError(err));
    } finally {
      setBusy(false);
    }
  };

  const stepFooter = [
<div className="guide-step-footer">
              <Button label="跳过" variant="ghost" onClick={() => onSkip(0)} />
              <Button label="开始" variant="primary" onClick={() => onStepChange(1)} />
            </div>,
<div className="guide-step-footer">
              <Button label="上一步" variant="ghost" onClick={() => onStepChange(0)} />
              <div className="console-inline-gap">
                <Button label="跳过" variant="ghost" onClick={() => onSkip(1)} />
                {activeDevice && (
                  <Button
                    label="下一步"
                    variant="primary"
                    onClick={() => onStepChange(2)}
                  />
                )}
              </div>
            </div>,
<div className="guide-step-footer">
              <Button label="上一步" variant="ghost" onClick={() => onStepChange(1)} />
              <div className="console-inline-gap">
                <Button label="跳过" variant="ghost" onClick={() => onSkip(2)} />
                <Button
                  label="继续"
                  variant="primary"
                  isDisabled={busy}
                  onClick={() => void handleConfirmMode()}
                />
              </div>
            </div>,
<div className="guide-step-footer">
              <Button label="上一步" variant="ghost" onClick={() => onStepChange(2)} />
              <div className="console-inline-gap">
                <Button label="跳过" variant="ghost" onClick={() => onSkip(3)} />
                <Button
                  label="以后再说"
                  variant="secondary"
                  isDisabled={busy}
                  onClick={() => onStepChange(4)}
                />
                <Button
                  label={busy ? '启动中…' : '现在运行'}
                  variant="primary"
                  isDisabled={busy || !activeDevice}
                  onClick={() => void handleRunTryTask()}
                />
              </div>
            </div>,
<div className="guide-step-footer">
              <Button label="上一步" variant="ghost" onClick={() => onStepChange(3)} />
              <Button label="知道了" variant="primary" onClick={onFinish} />
            </div>
  ][safeStep];

  return (
    <Dialog
      isOpen={isOpen}
      onOpenChange={(open) => {
        if (!open) onSkip(safeStep);
      }}
      variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : '680px'}
      maxHeight={isPhone ? undefined : '90vh'}
      purpose="info"
      data-testid="first-run-guide-dialog"
    >
      <Layout header={<DialogHeader
        title="新手引导"
        subtitle={`第 ${safeStep + 1} / ${steps.length} 步 · ${currentStep.title}`}
        onOpenChange={(open) => {
          if (!open) onSkip(safeStep);
        }}
        hasDivider
      />} content={<LayoutContent>
      <div className="guide-body">
        <Stepper
          activeStep={safeStep}
          label="新手引导步骤"
          density="compact"
          onStepClick={(idx) => onStepChange(idx)}
        >
          {steps.map((step, index) => (
            <Step key={step.id} step={index} label={step.title} />
          ))}
        </Stepper>

        {!canAdmin && (
          <Banner
            status="info"
            container="card"
            collapsible={false}
            title="当前为手机遥控模式（仅支持查看向导）"
            description="扫描或添加模拟器、更改设备试运行模式与写入本地配置，请在电脑上操作。"
          />
        )}

        {error && (
          <Banner
            status="error"
            container="card"
            collapsible={false}
            title="当前操作需要处理"
            description={error}
          />
        )}

        {infoNote && (
          <Banner
            status="success"
            container="card"
            collapsible={false}
            title={infoNote}
          />
        )}

        {safeStep === 0 && (
          <div className="guide-step-panel" data-testid="guide-step-welcome">
            <h3 className="guide-step-heading">{currentStep.title}</h3>
            <p className="guide-step-desc">{currentStep.description}</p>
            
          </div>
        )}

        {safeStep === 1 && (
          <div className="guide-step-panel" data-testid="guide-step-connect">
            <div className="guide-step-top-row">
              <div>
                <h3 className="guide-step-heading">{currentStep.title}</h3>
                <p className="guide-step-desc">{currentStep.description}</p>
              </div>
              <Button
                label={discovering ? '扫描中…' : '重试'}
                variant="secondary"
                size="sm"
                isDisabled={!canAdmin || discovering || busy}
                onClick={() => void runDiscovery()}
              />
            </div>

            {devices.length > 0 && (
              <div className="guide-section-block">
                <div className="guide-section-label">已保存的设备</div>
                <div className="guide-card-list">
                  {devices.map((dev) => (
                    <ClickableCard
                      key={dev.id}
                      label={`选择 ${dev.name}`}
                      padding={3}
                      onClick={() => {
                        onSelectDevice(dev.id);
                        onStepChange(2);
                      }}
                    >
                      <div className="guide-device-card">
                        <div>
                          <div className="guide-device-name">{dev.name}</div>
                          <div className="console-muted">{dev.serial}</div>
                        </div>
                        <Badge label="使用这台" variant="info" />
                      </div>
                    </ClickableCard>
                  ))}
                </div>
              </div>
            )}

            {groups.length > 0 ? (
              <div className="guide-section-block">
                <div className="guide-section-label">发现本机模拟器</div>
                <div className="guide-card-list">
                  {groups.map((group) => {
                    const addr = group.selected_address || group.addresses[0] || '';
                    const name = suggestDeviceName(group);
                    return (
                      <div key={group.identity || addr} className="guide-discovered-row">
                        <div>
                          <div className="guide-device-name">{name}</div>
                          <div className="console-muted">
                            连接地址：{addr}
                            {group.addresses.length > 1
                              ? `（已合并 ${group.addresses.length} 个重复端口）`
                              : ''}
                          </div>
                        </div>
                        <Button
                          label="使用这台"
                          variant="primary"
                          size="sm"
                          isDisabled={!canAdmin || busy || !addr}
                          onClick={() =>
                            void upsertAndPickDevice(name, addr, group.adb_path, group.identity)
                          }
                        />
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              !discovering && (
                <div className="guide-empty-discovery" data-testid="guide-no-devices-found">
                  <Banner
                    status="warning"
                    container="card"
                    collapsible={false}
                    title="暂未扫描到可用模拟器"
                    description="请逐项核对以下条件，然后点击「重试」或直接在下方输入端口地址："
                  />
                  <ul className="guide-checklist">
                    {GUIDE_EMPTY_DISCOVERY_CHECKLIST.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )
            )}

            <div className="guide-manual-connect">
              <div className="guide-section-label">或手动填写连接地址</div>
              <div className="guide-manual-fields">
                <TextInput
                  label="设备名称"
                  value={manualName}
                  onChange={setManualName}
                  placeholder="我的模拟器"
                />
                <TextInput
                  label="连接地址"
                  value={manualAddress}
                  onChange={setManualAddress}
                  placeholder="127.0.0.1:16384"
                />
                <Button
                  label="连接"
                  variant="secondary"
                  isDisabled={!canAdmin || busy}
                  onClick={() => void upsertAndPickDevice(manualName, manualAddress)}
                />
              </div>
            </div>

            
          </div>
        )}

        {safeStep === 2 && (
          <div className="guide-step-panel" data-testid="guide-step-mode">
            <h3 className="guide-step-heading">{currentStep.title}</h3>
            <p className="guide-step-desc">{currentStep.description}</p>

            <div className="guide-mode-grid">
              <SelectableCard
                label="安全试运行（推荐第一次使用）"
                isSelected={modeChoice === 'safe'}
                onChange={() => setModeChoice('safe')}
                padding={3}
              >
                <div className="guide-mode-card">
                  <div className="guide-mode-head">
                    <strong>安全试运行（推荐第一次使用）</strong>
                    <Badge label="新手推荐" variant="success" />
                  </div>
                  <p className="console-muted">
                    使用默认试运行配置（config.live.toml），限制 1～3 次便于先确认识别与点击位置。
                  </p>
                </div>
              </SelectableCard>

              <SelectableCard
                label="我的配置"
                isSelected={modeChoice === 'custom'}
                onChange={() => setModeChoice('custom')}
                padding={3}
              >
                <div className="guide-mode-card">
                  <div className="guide-mode-head">
                    <strong>我的配置</strong>
                    <Badge
                      label={customConfigExists ? '已就绪' : '需创建'}
                      variant={customConfigExists ? 'info' : 'warning'}
                    />
                  </div>
                  <p className="console-muted">
                    使用你的 config.toml 自定义参数和任务次数，不限制试运行次数。
                  </p>
                </div>
              </SelectableCard>
            </div>

            {modeChoice === 'custom' && customConfigExists === false && (
              <div className="guide-create-example-row">
                <Banner
                  status="warning"
                  container="card"
                  collapsible={false}
                  title="当前工作区还没有 config.toml"
                  description="可以从 config.example.toml 复制一份初始配置（不会覆盖已有文件）。"
                  endContent={
                    <Button
                      label={creatingExample ? '创建中…' : '从示例创建 config.toml'}
                      variant="secondary"
                      size="sm"
                      isDisabled={!canAdmin || creatingExample}
                      onClick={() => void handleCreateExampleConfig()}
                    />
                  }
                />
              </div>
            )}

            
          </div>
        )}

        {safeStep === 3 && (
          <div className="guide-step-panel" data-testid="guide-step-try">
            <h3 className="guide-step-heading">{currentStep.title}</h3>
            <p className="guide-step-desc">{currentStep.description}</p>

            <Banner
              status="info"
              container="card"
              collapsible={false}
              title="运行前请确认游戏画面"
              description={`请先把游戏停在庭院${chosenCatalog?.start_hint ? `（目标界面：${chosenCatalog.start_hint}）` : ''}`}
            />

            <div className="guide-try-choices">
              {tryOptions.map((opt) => (
                <SelectableCard
                  key={opt.key}
                  label={opt.item.label}
                  isSelected={selectedTryOption === opt.key}
                  onChange={() => setSelectedTryOption(opt.key)}
                  padding={3}
                >
                  <div className="guide-try-card">
                    <strong>{opt.item.label}</strong>
                    <span className="console-muted">运行次数：{opt.item.default_count} 次</span>
                  </div>
                </SelectableCard>
              ))}
            </div>

            
          </div>
        )}

        {safeStep === 4 && (
          <div className="guide-step-panel" data-testid="guide-step-finish">
            <h3 className="guide-step-heading">{currentStep.title}</h3>
            <p className="guide-step-desc">{currentStep.description}</p>

            <div className="guide-finish-list">
              {GUIDE_FINISH_POINTERS.map((item) => (
                <div key={item.title} className="guide-finish-item">
                  <strong>{item.title}</strong>
                  <span className="console-muted">{item.detail}</span>
                </div>
              ))}
            </div>

            
          </div>
        )}
      </div>
      </LayoutContent>} footer={<LayoutFooter hasDivider>{stepFooter}</LayoutFooter>} />
    </Dialog>
  );
}

export default FirstRunGuide;
