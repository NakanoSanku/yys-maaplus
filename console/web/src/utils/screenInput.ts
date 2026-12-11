import type { DeviceInput, ScreenPoint } from '../api/types';

const WIDTH = 1280;
const HEIGHT = 720;
const DRAG_DISTANCE = 12;
const MAX_POINTS = 16;

export function toScreenPoint(
  clientX: number,
  clientY: number,
  rect: Pick<DOMRect, 'left' | 'top' | 'width' | 'height'>,
  imageWidth: number,
  imageHeight: number,
  clampToImage = false,
): ScreenPoint | undefined {
  if (rect.width <= 0 || rect.height <= 0 || imageWidth <= 0 || imageHeight <= 0) return;

  // The image is centered inside its box by object-fit: contain.
  const scale = Math.min(rect.width / imageWidth, rect.height / imageHeight);
  const width = imageWidth * scale;
  const height = imageHeight * scale;
  const x = clientX - rect.left - (rect.width - width) / 2;
  const y = clientY - rect.top - (rect.height - height) / 2;
  if (!clampToImage && (x < 0 || x >= width || y < 0 || y >= height)) return;
  return [
    Math.max(0, Math.min(WIDTH - 1, Math.floor(x / width * WIDTH))),
    Math.max(0, Math.min(HEIGHT - 1, Math.floor(y / height * HEIGHT))),
  ];
}

export interface ScreenGesture {
  points: ScreenPoint[];
  startedAt: number;
  dragged: boolean;
  sampleDistance: number;
}

export function startScreenGesture(point: ScreenPoint, startedAt: number): ScreenGesture {
  return { points: [point], startedAt, dragged: false, sampleDistance: DRAG_DISTANCE / 2 };
}

function distance(a: ScreenPoint, b: ScreenPoint) {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

export function sampleScreenGesture(gesture: ScreenGesture, point: ScreenPoint) {
  const points = gesture.points;
  gesture.dragged ||= distance(points[0], point) > DRAG_DISTANCE;
  if (distance(points[points.length - 1], point) < gesture.sampleDistance) return;
  if (points.length === MAX_POINTS - 1) {
    // Keep the start and the most recent sample, making space for a longer path and its endpoint.
    gesture.points = points.filter((_, index) => index % 2 === 0);
    gesture.sampleDistance *= 2;
  }
  gesture.points.push(point);
}

export function finishScreenGesture(gesture: ScreenGesture, point: ScreenPoint, endedAt: number): DeviceInput {
  const { points } = gesture;
  if (!gesture.dragged && distance(points[0], point) <= DRAG_DISTANCE) {
    return { type: 'tap', x: point[0], y: point[1] };
  }
  return {
    type: 'swipe',
    points: distance(points[points.length - 1], point) === 0 ? points : [...points, point],
    duration_ms: Math.min(3000, Math.max(100, Math.round(endedAt - gesture.startedAt))),
  };
}
