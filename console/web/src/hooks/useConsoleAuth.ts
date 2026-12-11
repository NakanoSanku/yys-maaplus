import { useCallback, useEffect, useRef, useState } from 'react';
import { consoleApi } from '../api/client';
import type { AuthStatus } from '../api/types';
import { formatActionableError } from '../utils/labels';
import type { Setter } from './consoleAppState';

export function useConsoleAuth(setLoading: Setter<boolean>) {
  const [authState, setAuthState] = useState<AuthStatus | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [pairError, setPairError] = useState('');
  const [pairBusy, setPairBusy] = useState(false);
  const authBootstrap = useRef<Promise<AuthStatus> | null>(null);

  useEffect(() => {
    const expireSession = () => {
      setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
      setPairError('访问会话已失效，请重新配对。');
    };
    window.addEventListener('console-session-expired', expireSession);
    return () => window.removeEventListener('console-session-expired', expireSession);
  }, []);

  // Auth & ?pair= bootstrap
  useEffect(() => {
    let active = true;
    authBootstrap.current ??= (async (): Promise<AuthStatus> => {
      const params = new URLSearchParams(window.location.search);
      const pairToken = params.get('pair');
      if (pairToken !== null) {
        params.delete('pair');
        const rest = params.toString();
        window.history.replaceState(
          null,
          '',
          `${window.location.pathname}${rest ? `?${rest}` : ''}${window.location.hash}`,
        );
      }
      if (pairToken?.trim()) {
        return await consoleApi.pair(pairToken.trim());
      }
      return await consoleApi.getAuthStatus();
    })();
    void authBootstrap.current
      .then((status) => {
        if (active) {
          setAuthState(status);
          setAuthChecked(true);
        }
      })
      .catch((err) => {
        if (!active) return;
        setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
        setPairError(formatActionableError(err, '无法确认访问权限，请重新配对。'));
        setAuthChecked(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const isRemote = Boolean(authState?.remote);
  const isPaired = authState ? authState.paired : false;
  const canAdmin = authState ? authState.can_admin : true;

  const handleSubmitPairToken = useCallback(async (token: string) => {
    setPairBusy(true);
    setPairError('');
    try {
      await consoleApi.pair(token);
      const st = await consoleApi.getAuthStatus();
      setAuthState(st);
      setLoading(true);
    } catch (err) {
      setPairError(formatActionableError(err, '配对口令无效，请重新扫码获取。'));
    } finally {
      setPairBusy(false);
    }
  }, []);

  const handleRetryAuth = useCallback(async () => {
    setPairBusy(true);
    try {
      const st = await consoleApi.getAuthStatus();
      setAuthState(st);
      if (st.paired) {
        setPairError('');
        setLoading(true);
      }
    } catch {
      setPairError('暂时连不上电脑端，请检查网络。');
    } finally {
      setPairBusy(false);
    }
  }, []);

  return {
    authState, setAuthState, authChecked, pairError, setPairError, pairBusy,
    isRemote, isPaired, canAdmin, handleSubmitPairToken, handleRetryAuth,
  };
}
