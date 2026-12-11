import { useId } from 'react';
import { AlertDialog, type AlertDialogProps } from '@astryxdesign/core/AlertDialog';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Button } from '@astryxdesign/core/Button';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Text } from '@astryxdesign/core/Text';
import { useBreakpoint } from '../hooks/useBreakpoint';

export function ResponsiveConfirm(props: AlertDialogProps) {
  const { isPhone } = useBreakpoint();
  const descriptionId = useId();
  const cancelLabel = props.cancelLabel ?? '取消';
  if (!isPhone || props.isInline) {
    return (
      <AlertDialog {...props} cancelLabel={cancelLabel}
        className={['yys-confirm', props.className].filter(Boolean).join(' ')} />
    );
  }
  return (
    <Dialog isOpen={props.isOpen} onOpenChange={props.onOpenChange} variant="fullscreen"
      purpose="form" role="alertdialog" aria-label={props.title} aria-describedby={descriptionId}>
      <Layout
        header={<DialogHeader title={props.title} hasDivider />}
        content={<LayoutContent padding={4}><Text id={descriptionId} display="block" textWrap="pretty">
          <span className="yys-preserve-lines">{props.description}</span>
        </Text></LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider><div className="yys-footer-actions">
          <Button label={cancelLabel} variant="ghost" data-autofocus
            onClick={() => props.onOpenChange(false)} />
          <Button label={props.actionLabel} variant={props.actionVariant ?? 'destructive'}
            isLoading={props.isActionLoading} onClick={props.onAction} />
        </div></LayoutFooter>}
      />
    </Dialog>
  );
}
