import type { ComponentProps, ReactNode } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Heading } from '@astryxdesign/core/Heading';
import { Spinner } from '@astryxdesign/core/Spinner';
import { Text } from '@astryxdesign/core/Text';

export function PanelHeader({ title, id, level = 2, icon, meta, description, actions }: {
  title: string;
  id?: string;
  level?: 1 | 2 | 3;
  icon?: ReactNode;
  meta?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="yys-panel-header">
      <div className="yys-panel-copy">
        <div className="yys-panel-title">
          {icon && <span className="yys-panel-icon" aria-hidden="true">{icon}</span>}
          <Heading id={id} level={3} accessibilityLevel={level} weight="semibold" textWrap="balance">{title}</Heading>
          {meta}
        </div>
        {description && <Text type="supporting" display="block" textWrap="pretty">{description}</Text>}
      </div>
      {actions && <div className="yys-panel-actions">{actions}</div>}
    </div>
  );
}

export function InlineError(props: Pick<ComponentProps<typeof Banner>,
  'title' | 'description' | 'endContent' | 'className' | 'isDismissable' | 'dismissLabel' | 'onDismiss'>) {
  return <Banner {...props} status="error" role="alert" />;
}

export function LoadingState({ children }: { children: ReactNode }) {
  return (
    <div className="yys-loading-state" role="status">
      <span aria-hidden="true"><Spinner size="sm" /></span>
      <Text type="supporting">{children}</Text>
    </div>
  );
}
