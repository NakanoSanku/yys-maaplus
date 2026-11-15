import { afterEach, describe, expect, it, vi } from 'vitest';
import { connectConsoleWs, consoleApi } from '../api/client';

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('session loss at the transport boundary', () => {
  it('reports any protected API 401, but does not expire a failed pairing attempt', async () => {
    const expired = vi.fn();
    window.addEventListener('console-session-expired', expired);
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({ detail: 'expired' }) }));
    try {
      await expect(consoleApi.controlDevice('fake', 'pause')).rejects.toMatchObject({ status: 401 });
      await expect(consoleApi.saveConfig({ raw_toml: '' })).rejects.toMatchObject({ status: 401 });
      await expect(consoleApi.pair('wrong')).rejects.toMatchObject({ status: 401 });
      expect(expired).toHaveBeenCalledTimes(2);
    } finally { window.removeEventListener('console-session-expired', expired); }
  });

  it('detects an expired cookie when the browser reports a rejected upgrade as 1006', async () => {
    const sockets: Array<{ onclose?: (event: { code: number }) => Promise<void> }> = [];
    vi.stubGlobal('WebSocket', class {
      onclose?: (event: { code: number }) => Promise<void>;
      constructor() { sockets.push(this); }
      close() {}
    });
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ paired: false }) }));
    const unauthorized = vi.fn();
    const disconnect = connectConsoleWs({ onEvent: vi.fn(), onUnauthorized: unauthorized });
    await sockets[0].onclose?.({ code: 1006 });
    expect(unauthorized).toHaveBeenCalledOnce();
    disconnect();
  });
});
