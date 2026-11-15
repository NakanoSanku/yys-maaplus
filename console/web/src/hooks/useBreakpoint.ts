import { useEffect, useState } from 'react';

export type BreakpointTier = 'phone' | 'tablet' | 'desktop';

export interface BreakpointState {
  tier: BreakpointTier;
  isPhone: boolean;
  isTablet: boolean;
  isDesktop: boolean;
}

const PHONE_QUERY = '(max-width: 767px)';
const TABLET_OR_SMALLER_QUERY = '(max-width: 1023px)';

function readBreakpointTier(): BreakpointTier {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return 'desktop';
  }
  try {
    if (window.matchMedia(PHONE_QUERY).matches) {
      return 'phone';
    }
    if (window.matchMedia(TABLET_OR_SMALLER_QUERY).matches) {
      return 'tablet';
    }
  } catch {
    return 'desktop';
  }
  return 'desktop';
}

function buildState(tier: BreakpointTier): BreakpointState {
  return {
    tier,
    isPhone: tier === 'phone',
    isTablet: tier === 'tablet',
    isDesktop: tier === 'desktop',
  };
}

function subscribeMediaQuery(
  mql: MediaQueryList,
  listener: () => void,
): () => void {
  if (typeof mql.addEventListener === 'function') {
    mql.addEventListener('change', listener);
    return () => mql.removeEventListener('change', listener);
  }
  if (typeof mql.addListener === 'function') {
    mql.addListener(listener);
    return () => mql.removeListener(listener);
  }
  return () => {};
}

export function useBreakpoint(): BreakpointState {
  const [tier, setTier] = useState<BreakpointTier>(() => readBreakpointTier());

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const phoneMql = window.matchMedia(PHONE_QUERY);
    const tabletMql = window.matchMedia(TABLET_OR_SMALLER_QUERY);

    const update = () => {
      const next = phoneMql.matches ? 'phone' : tabletMql.matches ? 'tablet' : 'desktop';
      setTier((prev) => (prev === next ? prev : next));
    };

    update();
    const unsubPhone = subscribeMediaQuery(phoneMql, update);
    const unsubTablet = subscribeMediaQuery(tabletMql, update);
    return () => {
      unsubPhone();
      unsubTablet();
    };
  }, []);

  return buildState(tier);
}
