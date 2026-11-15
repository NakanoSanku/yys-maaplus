import { AlertDialog, type AlertDialogProps } from '@astryxdesign/core/AlertDialog';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Button } from '@astryxdesign/core/Button';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { useBreakpoint } from '../hooks/useBreakpoint';

export function ResponsiveConfirm(props: AlertDialogProps) {
  const { isPhone } = useBreakpoint();
  if (!isPhone) return <AlertDialog {...props} />;
  return (
    <Dialog isOpen={props.isOpen} onOpenChange={props.onOpenChange} variant="fullscreen"
      purpose="form" role="alertdialog" aria-label={props.title}>
      <Layout
        header={<DialogHeader title={props.title} onOpenChange={props.onOpenChange} hasDivider />}
        content={<LayoutContent><p style={{ whiteSpace: 'pre-wrap' }}>{props.description}</p></LayoutContent>}
        footer={<LayoutFooter hasDivider><div className="dialog-footer-actions">
          <Button label={props.cancelLabel ?? '取消'} variant="ghost" data-autofocus
            onClick={() => props.onOpenChange(false)} />
          <Button label={props.actionLabel} variant={props.actionVariant ?? 'destructive'}
            isLoading={props.isActionLoading} onClick={props.onAction} />
        </div></LayoutFooter>}
      />
    </Dialog>
  );
}
