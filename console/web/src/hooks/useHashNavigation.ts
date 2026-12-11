import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
import type { Device } from '../api/types';
import { NAV_ITEMS, type PageKey } from '../components/ConsoleNavigation';
import type { LogSelection } from './consoleAppState';

export function readConsoleRoute() {
  const value = window.location.hash.slice(1);
  const linkedDevice = /^\/device\/([^?/#]+)(?:\?(.*))?$/.exec(value);
  if (linkedDevice) {
    try {
      return { page: 'home' as PageKey, device: decodeURIComponent(linkedDevice[1]), fleet: false,
        run: new URLSearchParams(linkedDevice[2]).get('run') ?? '' };
    } catch { /* An incomplete link falls back to the home page. */ }
  }
  const hash = new URLSearchParams(value);
  const page = NAV_ITEMS.find((item) => item.key === hash.get('page'))?.key ?? 'home';
  return { page, device: hash.get('device') ?? '', fleet: page === 'home' && hash.get('fleet') === '1', run: hash.get('run') ?? '' };
}

export function useHashNavigation(deviceCount: number, latestDevices: RefObject<Device[]>) {
  const [page, setPage] = useState<PageKey>(() => readConsoleRoute().page);
  const navigationDirty = useRef(false);
  const updateNavigationDirty = useCallback((dirty: boolean) => { navigationDirty.current = dirty; }, []);
  const [pendingNavigation, setPendingNavigation] = useState<(() => void) | null>(null);
  const guardNavigation = useCallback((change: () => void) => {
    if (navigationDirty.current) setPendingNavigation(() => change);
    else change();
  }, []);
  const [logSelection, setLogSelection] = useState<LogSelection | undefined>(() => {
    const route = readConsoleRoute();
    return route.run ? { deviceId: route.device, focus: { task: '', runId: route.run, problemsOnly: false } } : undefined;
  });
  const [selectedDeviceId, setSelectedDeviceId] = useState(() => readConsoleRoute().device);
  const [fleetSelected, setFleetSelected] = useState(() => readConsoleRoute().fleet);
  const routeInitialized = useRef(false);
  const activeHash = useRef(window.location.hash);
  useEffect(() => {
    if (!selectedDeviceId && !deviceCount) return;
    const hash = new URLSearchParams({ page });
    if (selectedDeviceId) hash.set('device', selectedDeviceId);
    if (fleetSelected && page === 'home') hash.set('fleet', '1');
    const previous = readConsoleRoute();
    if (page === 'home' && previous.device === selectedDeviceId && previous.run) hash.set('run', previous.run);
    if (window.location.hash.slice(1) !== hash.toString()) {
      window.history[routeInitialized.current ? 'pushState' : 'replaceState'](null, '', `#${hash}`);
    }
    activeHash.current = window.location.hash;
    routeInitialized.current = true;
  }, [page, selectedDeviceId, fleetSelected, deviceCount]);
  useEffect(() => {
    const restore = () => {
      const route = readConsoleRoute();
      const targetHash = window.location.hash;
      const dirty = navigationDirty.current;
      if (dirty) window.history.replaceState(null, '', activeHash.current);
      guardNavigation(() => {
        if (dirty) window.history.pushState(null, '', targetHash);
        setPage(route.page);
        setSelectedDeviceId(route.device || latestDevices.current[0]?.id || '');
        setFleetSelected(route.fleet);
        setLogSelection(route.run ? { deviceId: route.device, focus: { task: '', runId: route.run, problemsOnly: false } } : undefined);
      });
    };
    const beforeUnload = (event: BeforeUnloadEvent) => {
      if (navigationDirty.current) event.preventDefault();
    };
    window.addEventListener('popstate', restore);
    window.addEventListener('beforeunload', beforeUnload);
    return () => {
      window.removeEventListener('popstate', restore);
      window.removeEventListener('beforeunload', beforeUnload);
    };
  }, [guardNavigation]);
  return {
    page, setPage, navigationDirty, updateNavigationDirty, pendingNavigation, setPendingNavigation, guardNavigation,
    activeHash, selectedDeviceId, setSelectedDeviceId, fleetSelected, setFleetSelected, logSelection, setLogSelection,
  };
}
