import { Banner } from '@astryxdesign/core/Banner';
import type { UiConfig } from '../api/types';
import { resolveContextualTip, type TipId } from './defaults';

export interface ContextualTipProps {
  tipId: TipId;
  uiConfig: UiConfig;
  dismissedTips: Set<TipId>;
  onDismiss: (tipId: TipId) => void;
}

export function ContextualTip({
  tipId,
  uiConfig,
  dismissedTips,
  onDismiss,
}: ContextualTipProps) {
  if (!uiConfig.tips_enabled || dismissedTips.has(tipId)) {
    return null;
  }

  const tip = resolveContextualTip(tipId, uiConfig);

  return (
    <div data-testid={`contextual-tip-${tipId}`} className="console-tip-wrap">
      <Banner
        status="info"
        container="card"
        collapsible={false}
        isDismissable
        dismissLabel={`不再提示：${tip.title}`}
        title={tip.title}
        description={tip.body}
        onDismiss={() => onDismiss(tipId)}
      />
    </div>
  );
}
