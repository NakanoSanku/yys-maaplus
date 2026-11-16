import { requestJson } from './client';

export type Rect = [number, number, number, number];
export interface Definition {
  kind: 'template' | 'ocr' | 'custom';
  params: {
    roi: Rect; threshold?: number | number[]; template?: string[]; expected?: string[];
    custom_recognition?: string;
    custom_recognition_param?: { templates?: string[]; thresholds?: number[]; tolerance?: number; first?: string; points?: Array<[number, number, string]>; [key: string]: unknown };
    [key: string]: unknown;
  };
  click_area: Rect | null;
}
export interface ScreenEntry { id: string; name: string; scenario: string; scenario_name: string; count: number; fixtures: number }
export interface ScreenPage {
  id: string; name: string; source: string; revision: string;
  locators: Record<string, Definition>; aliases: Record<string, string[]>;
  saved_keys: string[]; fixtures: Array<{ id: string; name: string }>;
}
export interface WorkImage { id: string; url: string; width: number; height: number }
export interface RecognitionResult {
  key: string; hit: boolean; box: Rect | null; boxes: Rect[]; score: number | null;
  text: string | null; texts: string[]; elapsed_ms: number;
}
export interface TestResult { image_id: string; results: RecognitionResult[]; elapsed_ms: number }
const base = '/api/developer';
const page = (id: string) => `${base}/screens/${encodeURIComponent(id)}`;
const post = <T>(url: string, body: unknown) => requestJson<T>(url, { method: 'POST', body: JSON.stringify(body) });

export const workbenchApi = {
  screens: () => requestJson<{ screens: ScreenEntry[] }>(`${base}/screens`),
  page: (id: string) => requestJson<ScreenPage>(page(id)),
  upload: (data: string) => post<WorkImage>(`${base}/images`, { data }),
  fixture: (id: string, fixture_id: string) => post<WorkImage>(`${page(id)}/fixture`, { fixture_id }),
  capture: (id: string) => post<WorkImage>(`${base}/devices/${encodeURIComponent(id)}/capture`, {}),
  crop: (id: string, image_id: string, region: Rect) => post<{ template: string }>(`${page(id)}/crop`, { image_id, region }),
  test: (id: string, image_id: string, changes: Record<string, Definition>, keys?: string[]) =>
    post<TestResult>(`${page(id)}/test`, { image_id, changes, keys }),
  save: (id: string, revision: string, changes: Record<string, Definition>) =>
    post<ScreenPage & { restart_required: boolean }>(`${page(id)}/save`, { revision, changes }),
  templateUrl: (path: string) => `${base}/templates?path=${encodeURIComponent(path)}`,
  templates: () => requestJson<{ templates: string[] }>(`${base}/templates/catalog`),
  uploadTemplate: (id: string, data: string) => post<{ template: string }>(`${page(id)}/templates`, { data }),
};
