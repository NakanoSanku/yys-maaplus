import { Button } from '@astryxdesign/core/Button';
import { InlineError, LoadingState } from '../../components/Panel';

export function SettingsLoadNotice({ loading, error, onRetry }: { loading: string; error: string; onRetry: () => void }) {
  if (error) {
    return (
      <InlineError
        title={error}
        endContent={<Button label="重试" variant="secondary" size="sm" onClick={onRetry} />}
      />
    );
  }
  return <LoadingState>{loading}</LoadingState>;
}
