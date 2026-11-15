import { afterEach, expect, it, vi } from 'vitest';
import { copyText } from '../utils/clipboard';

const originalClipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
const originalCommand = Object.getOwnPropertyDescriptor(document, 'execCommand');
afterEach(() => {
  if (originalClipboard) Object.defineProperty(navigator, 'clipboard', originalClipboard);
  else Reflect.deleteProperty(navigator, 'clipboard');
  if (originalCommand) Object.defineProperty(document, 'execCommand', originalCommand);
  else Reflect.deleteProperty(document, 'execCommand');
});

it('copies over plain HTTP without navigator.clipboard and removes its temporary field', async () => {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
  const command = vi.fn(() => {
    expect((document.activeElement as HTMLTextAreaElement).value).toBe('wrapped log\nsecond line');
    return true;
  });
  Object.defineProperty(document, 'execCommand', { configurable: true, value: command });
  await copyText('wrapped log\nsecond line');
  expect(command).toHaveBeenCalledWith('copy');
  expect(document.querySelector('textarea')).toBeNull();
});

it('reports failure rather than claiming a copy when neither API is available', async () => {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
  Object.defineProperty(document, 'execCommand', { configurable: true, value: undefined });
  await expect(copyText('log')).rejects.toThrow('复制失败');
  expect(document.querySelector('textarea')).toBeNull();
});
