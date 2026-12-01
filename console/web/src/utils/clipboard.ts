/** Clipboard API needs a secure context; the opt-in LAN console uses HTTP. */
export async function copyText(text: string, trigger?: HTMLElement): Promise<void> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch {
      // A browser permission denial can still allow a user-initiated copy.
    }
  }
  const previousFocus = document.activeElement;
  const dialog = (trigger?.isConnected ? trigger : previousFocus)?.closest('dialog, [role="dialog"]');
  const input = document.createElement('textarea');
  input.value = text;
  input.readOnly = true;
  input.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px';
  (dialog ?? document.body).appendChild(input);
  try {
    input.focus({ preventScroll: true });
    input.select();
    input.setSelectionRange(0, text.length);
    if (document.activeElement !== input || !document.execCommand?.('copy')) {
      throw new Error('复制失败，请手动选择文本复制');
    }
  } finally {
    input.remove();
    if (previousFocus instanceof HTMLElement) previousFocus.focus({ preventScroll: true });
  }
}
