import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react';
import type { DeviceInput, ScreenPoint } from '../api/types';
import { finishScreenGesture, sampleScreenGesture, startScreenGesture, toScreenPoint, type ScreenGesture } from '../utils/screenInput';

export function useScreenGestureInput(enabled: boolean, frame: string, send: (input: DeviceInput) => void) {
  const stage = useRef<HTMLDivElement>(null);
  const active = useRef<{ id: number; frame: string; path: ScreenGesture } | null>(null);
  const [marker, setMarker] = useState<{ point: ScreenPoint; left: number; top: number }>();
  const timer = useRef<number>(undefined);
  const sendRef = useRef(send);
  sendRef.current = send;
  const pointAt = useCallback((event: { clientX: number; clientY: number }, clamp = false) => {
    const image = stage.current?.querySelector<HTMLImageElement>('img:not([hidden])');
    return image && toScreenPoint(event.clientX, event.clientY, image.getBoundingClientRect(),
      image.naturalWidth, image.naturalHeight, clamp);
  }, []);
  useEffect(() => {
    active.current = null;
    setMarker(undefined);
    return () => window.clearTimeout(timer.current);
  }, [enabled, frame]);
  const end = useCallback((event: Pick<PointerEvent, 'pointerId' | 'clientX' | 'clientY' | 'timeStamp'>) => {
    const gesture = active.current;
    if (!gesture || gesture.id !== event.pointerId) return;
    active.current = null;
    const point = pointAt(event, true);
    const rect = stage.current?.getBoundingClientRect();
    if (!enabled || gesture.frame !== frame || !point || !rect) return;
    setMarker({ point, left: (stage.current?.scrollLeft || 0) + Math.max(0, Math.min(rect.width, event.clientX - rect.left)),
      top: (stage.current?.scrollTop || 0) + Math.max(0, Math.min(rect.height, event.clientY - rect.top)) });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setMarker(undefined), 650);
    sendRef.current(finishScreenGesture(gesture.path, point, event.timeStamp));
  }, [enabled, frame, pointAt]);
  useEffect(() => {
    if (!enabled) return;
    window.addEventListener('pointerup', end);
    const cancel = () => { active.current = null; };
    window.addEventListener('blur', cancel);
    return () => { window.removeEventListener('pointerup', end); window.removeEventListener('blur', cancel); };
  }, [enabled, end]);
  return { stage, active, marker, handlers: {
    onPointerDown(event: PointerEvent<HTMLDivElement>) {
      if (!enabled || active.current || !event.isPrimary || event.button !== 0) return;
      const point = pointAt(event);
      if (!point) return;
      event.preventDefault();
      event.currentTarget.setPointerCapture?.(event.pointerId);
      active.current = { id: event.pointerId, frame, path: startScreenGesture(point, event.timeStamp) };
    },
    onPointerMove(event: PointerEvent<HTMLDivElement>) {
      const gesture = active.current;
      if (!gesture || gesture.id !== event.pointerId || gesture.frame !== frame) return;
      const point = pointAt(event);
      if (point) sampleScreenGesture(gesture.path, point);
    },
    onPointerUp: end,
    onPointerCancel(event: PointerEvent<HTMLDivElement>) {
      if (active.current?.id === event.pointerId) active.current = null;
    },
  } };
}
