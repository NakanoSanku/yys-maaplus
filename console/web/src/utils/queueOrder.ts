import type { QueueItem } from '../api/types';

/** New queue order after moving one waiting item up or down among the waiting items. */
export function computePendingSwapOrder(
  items: QueueItem[],
  itemId: string,
  direction: -1 | 1,
): string[] | null {
  const pendingIndices: number[] = [];
  items.forEach((item, idx) => {
    if (item.status === 'pending') pendingIndices.push(idx);
  });
  const targetIndex = items.findIndex((item) => item.id === itemId);
  const posInPending = pendingIndices.indexOf(targetIndex);
  if (posInPending === -1) return null;
  const swapPos = posInPending + direction;
  if (swapPos < 0 || swapPos >= pendingIndices.length) return null;
  const a = pendingIndices[posInPending];
  const b = pendingIndices[swapPos];
  const next = [...items];
  const tmp = next[a];
  next[a] = next[b];
  next[b] = tmp;
  return next.map((it) => it.id);
}
