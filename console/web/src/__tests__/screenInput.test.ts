import { describe, expect, it } from 'vitest';
import { finishScreenGesture, sampleScreenGesture, startScreenGesture, toScreenPoint } from '../utils/screenInput';

describe('preview coordinates', () => {
  it('maps the image inside horizontal letterboxing and rejects its padding', () => {
    const rect = { left: 20, top: 40, width: 640, height: 480 };
    expect(toScreenPoint(340, 280, rect, 1920, 1080)).toEqual([640, 360]);
    expect(toScreenPoint(20, 100, rect, 1920, 1080)).toEqual([0, 0]);
    expect(toScreenPoint(659.9, 459.9, rect, 1920, 1080)).toEqual([1279, 719]);
    expect(toScreenPoint(340, 99, rect, 1920, 1080)).toBeUndefined();
    expect(toScreenPoint(340, 460, rect, 1920, 1080)).toBeUndefined();
    expect(toScreenPoint(-20, 850, rect, 1920, 1080, true)).toEqual([0, 719]);
    expect(toScreenPoint(980, -40, rect, 1920, 1080, true)).toEqual([1279, 0]);
  });

  it('maps the image inside vertical side bars and rejects their padding', () => {
    const rect = { left: 20, top: 40, width: 640, height: 360 };
    expect(toScreenPoint(100, 40, rect, 800, 600)).toEqual([0, 0]);
    expect(toScreenPoint(340, 220, rect, 800, 600)).toEqual([640, 360]);
    expect(toScreenPoint(99, 220, rect, 800, 600)).toBeUndefined();
    expect(toScreenPoint(580, 220, rect, 800, 600)).toBeUndefined();
  });
});

describe('preview gestures', () => {
  it('treats small movement as a tap', () => {
    const gesture = startScreenGesture([100, 100], 0);
    sampleScreenGesture(gesture, [102, 105]);
    expect(finishScreenGesture(gesture, [110, 100], 360)).toEqual({ type: 'tap', x: 110, y: 100 });
  });

  it('treats a drag returning to its start as a swipe', () => {
    const gesture = startScreenGesture([100, 100], 0);
    sampleScreenGesture(gesture, [130, 130]);
    expect(finishScreenGesture(gesture, [100, 100], 350)).toEqual({
      type: 'swipe', points: [[100, 100], [130, 130], [100, 100]], duration_ms: 350,
    });
  });

  it('retains both endpoints while limiting samples and duration', () => {
    const gesture = startScreenGesture([0, 0], 0);
    for (let x = 10; x < 1200; x += 10) sampleScreenGesture(gesture, [x, x % 37]);
    const input = finishScreenGesture(gesture, [1279, 719], 4000);
    if (input.type !== 'swipe') throw new Error('Expected swipe input');
    expect(input.points.length).toBeGreaterThan(2);
    expect(input.points.length).toBeLessThanOrEqual(16);
    expect(input.points[0]).toEqual([0, 0]);
    expect(input.points.at(-1)).toEqual([1279, 719]);
    expect(input.duration_ms).toBe(3000);
  });
});
