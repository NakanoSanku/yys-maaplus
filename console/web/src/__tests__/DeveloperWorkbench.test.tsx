import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { ScreenPage } from '../api/workbench';

const mocks = vi.hoisted(() => ({ screens: vi.fn(), page: vi.fn(), upload: vi.fn(), fixture: vi.fn(), capture: vi.fn(), crop: vi.fn(), test: vi.fn(), save: vi.fn(), templateUrl: vi.fn(), templates: vi.fn(), uploadTemplate: vi.fn() }));
vi.mock('../api/workbench', () => ({ workbenchApi: mocks }));
import DeveloperWorkbench, { imagePoint, dragRect } from '../views/DeveloperWorkbench';

const PAGE: ScreenPage = {
  id: 'mail', name: '邮箱列表', source: 'yys/ui/screens/mail/mail.py', revision: 'original',
  locators: { 领取按钮: { kind: 'template', params: { roi: [10, 20, 100, 50], threshold: [.8], template: ['mail.png'] }, click_area: null } },
  aliases: {}, saved_keys: [], fixtures: [{ id: 'tests/mail/example.png', name: 'example.png' }],
};
const IMAGE = { id: 'screenshot', url: '/api/developer/images/screenshot', width: 1280, height: 720 };
function mount(canAdmin = true) {
  return render(<Theme theme={themes[defaultThemeSlug]} mode="light"><DeveloperWorkbench devices={[]} canAdmin={canAdmin} /></Theme>);
}

describe('开发者工作台', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mocks.screens.mockResolvedValue({ screens: [{ id: 'mail', name: '邮箱列表', scenario: 'mail', scenario_name: '邮箱', count: 1, fixtures: 1 }] });
    mocks.page.mockResolvedValue(structuredClone(PAGE));
    mocks.fixture.mockResolvedValue(IMAGE);
    mocks.templateUrl.mockImplementation((p: string) => `/api/developer/templates?path=${p}`);
    mocks.templates.mockResolvedValue({ templates: ['mail.png', 'buttons/close.png'] });
    mocks.uploadTemplate.mockResolvedValue({ template: 'workbench/mail/new.png' });
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });

  it('maps displayed coordinates and reverse drags to exact screenshot pixels', () => {
    expect(imagePoint(330, 200, { left: 10, top: 20, width: 640, height: 360 })).toEqual([640, 360]);
    expect(imagePoint(-100, 999, { left: 0, top: 0, width: 640, height: 360 })).toEqual([0, 720]);
    expect(dragRect([90, 100], [20, 30])).toEqual([20, 30, 70, 70]);
  });

  it('loads the screen, tests unsaved ROI on a fixture, and displays native results', async () => {
    mocks.test.mockResolvedValue({ image_id: IMAGE.id, elapsed_ms: 20, results: [{ key: '领取按钮', hit: true, box: [30, 20, 10, 10], boxes: [], score: .93, text: null, texts: [], elapsed_ms: 10 }] });
    mount();
    await screen.findByDisplayValue('领取按钮');
    await screen.findByLabelText('游戏截图与识别区域');
    expect(mocks.fixture).toHaveBeenCalledExactlyOnceWith('mail', 'tests/mail/example.png');
    expect(screen.getByLabelText('选择测试截图')).toHaveValue('tests/mail/example.png');
    fireEvent.change(screen.getByLabelText('识别区域 X'), { target: { value: '30' } });
    fireEvent.click(screen.getByRole('button', { name: '测试当前项' }));
    await screen.findByText('0.930');
    expect(mocks.test).toHaveBeenCalledWith('mail', IMAGE.id, expect.objectContaining({ 领取按钮: expect.objectContaining({ params: expect.objectContaining({ roi: [30, 20, 100, 50] }) }) }), ['领取按钮']);
    expect(mocks.save).not.toHaveBeenCalled();
  });

  it('retains a draft on conflicting save and then saves with a revision', async () => {
    mocks.save.mockRejectedValueOnce(new Error('页面文件已被修改'));
    mount(); await screen.findByDisplayValue('领取按钮');
    fireEvent.change(screen.getByLabelText('识别阈值'), { target: { value: '.9' } });
    fireEvent.click(screen.getByRole('button', { name: '保存页面配置' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('页面文件已被修改');
    expect(screen.getByLabelText('识别阈值')).toHaveValue(.9);
    expect(screen.getByText('1 项未保存')).toBeInTheDocument();
    mocks.save.mockResolvedValue({ ...PAGE, revision: 'next', locators: { 领取按钮: { ...PAGE.locators.领取按钮, params: { ...PAGE.locators.领取按钮.params, threshold: [.9] } } }, restart_required: true });
    fireEvent.click(screen.getByRole('button', { name: '保存页面配置' }));
    await screen.findByText(/已保存到页面文件并备份/);
    expect(mocks.save).toHaveBeenLastCalledWith('mail', 'original', expect.any(Object));
    expect(screen.getByText('已同步')).toBeInTheDocument();
  });

  it('creates an OCR draft and allows abandoning it', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    mount(); await screen.findByDisplayValue('领取按钮');
    fireEvent.change(screen.getByLabelText('新识别项名称'), { target: { value: '邮箱标题' } });
    fireEvent.change(screen.getByLabelText('新识别项类型'), { target: { value: 'ocr' } });
    fireEvent.click(screen.getByRole('button', { name: '添加到草稿' }));
    expect(screen.getByLabelText('OCR 文字')).toHaveValue('邮箱标题');
    fireEvent.click(screen.getByRole('button', { name: '放弃本页未保存修改' }));
    expect(screen.queryByLabelText('OCR 文字')).not.toBeInTheDocument();
    expect(mocks.save).not.toHaveBeenCalled();
  });

  it('does not call developer APIs from a remote session', async () => {
    mount(false);
    expect(screen.getByText('请在本机电脑打开工作台。')).toBeInTheDocument();
    expect(mocks.screens).not.toHaveBeenCalled();
  });

  it('selects library files and removes templates in the draft', async () => {
    mocks.save.mockResolvedValue(PAGE);
    mount(); await screen.findByDisplayValue('领取按钮');
    expect(screen.queryByLabelText('模板路径')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '从模板库选择' }));
    await screen.findByRole('button', { name: '添加模板 buttons/close.png' });
    fireEvent.change(screen.getByLabelText('搜索模板文件'), { target: { value: 'close' } });
    expect(screen.queryByRole('button', { name: '添加模板 mail.png' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '添加模板 buttons/close.png' }));
    fireEvent.click(screen.getByRole('button', { name: '移除模板 mail.png' }));
    fireEvent.click(screen.getByRole('button', { name: '保存页面配置' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('mail', 'original', expect.objectContaining({
      领取按钮: expect.objectContaining({ params: expect.objectContaining({ template: ['buttons/close.png'] }) }),
    })));
  });

  it('uploads a local template and uses its managed path without saving automatically', async () => {
    mount(); await screen.findByDisplayValue('领取按钮');
    const file = new File(['picture'], '按钮.png', { type: 'image/png' });
    fireEvent.change(screen.getByLabelText('选择本地模板文件'), { target: { files: [file] } });
    await screen.findByAltText('模板 workbench/mail/new.png');
    expect(mocks.uploadTemplate).toHaveBeenCalledWith('mail', btoa('picture'));
    expect(screen.getByAltText('模板 mail.png')).toBeInTheDocument();
    expect(mocks.save).not.toHaveBeenCalled();
  });

  it('selects templates for color matching without losing color parameters', async () => {
    mocks.page.mockResolvedValue({ ...PAGE, locators: { 颜色按钮: {
      kind: 'custom', click_area: null, params: { roi: [0, 0, 100, 100], custom_recognition: 'LegacyColorTemplate',
        custom_recognition_param: { templates: ['mail.png'], thresholds: [.8], tolerance: 30 } },
    } } });
    mocks.save.mockResolvedValue(PAGE);
    mount(); await screen.findByDisplayValue('颜色按钮');
    fireEvent.click(screen.getByRole('button', { name: '从模板库选择' }));
    fireEvent.click(await screen.findByRole('button', { name: '添加模板 buttons/close.png' }));
    fireEvent.click(screen.getByRole('button', { name: '保存页面配置' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('mail', 'original', expect.objectContaining({
      颜色按钮: expect.objectContaining({ params: expect.objectContaining({ custom_recognition_param: {
        templates: ['mail.png', 'buttons/close.png'], thresholds: [.8], tolerance: 30,
      } }) }),
    })));
  });

  it('loads the next screen default and clears it when returning to a screen without fixtures', async () => {
    mocks.screens.mockResolvedValue({ screens: [
      { id: 'mail', name: '邮箱列表', scenario: 'mail', scenario_name: '邮箱', count: 1, fixtures: 1 },
      { id: 'battle', name: '战斗中', scenario: 'battle', scenario_name: '战斗', count: 1, fixtures: 1 },
    ] });
    mount(); await screen.findByLabelText('游戏截图与识别区域');
    mocks.page.mockResolvedValueOnce({ ...PAGE, id: 'battle', fixtures: [{ id: 'battle.png', name: 'battle.png' }] });
    mocks.fixture.mockResolvedValueOnce({ ...IMAGE, id: 'battle', url: '/battle.png' });
    fireEvent.click(screen.getByRole('button', { name: /战斗中/ }));
    await waitFor(() => expect(screen.getByLabelText('选择测试截图')).toHaveValue('battle.png'));
    expect(screen.getByLabelText('游戏截图与识别区域').querySelector('image')).toHaveAttribute('href', '/battle.png');
    expect(mocks.fixture).toHaveBeenLastCalledWith('battle', 'battle.png');
    mocks.page.mockResolvedValueOnce({ ...PAGE, fixtures: [] });
    fireEvent.click(screen.getByRole('button', { name: /邮箱列表/ }));
    await screen.findByText('尚无关联截图');
    expect(screen.queryByLabelText('游戏截图与识别区域')).not.toBeInTheDocument();
    expect(mocks.fixture).toHaveBeenCalledTimes(2);
  });

  it('allows retrying a default screenshot after loading fails', async () => {
    mocks.fixture.mockRejectedValueOnce(new Error('截图读取失败'));
    mount();
    expect(await screen.findByRole('alert')).toHaveTextContent('截图读取失败');
    expect(screen.queryByLabelText('游戏截图与识别区域')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('选择测试截图'), { target: { value: 'tests/mail/example.png' } });
    await screen.findByLabelText('游戏截图与识别区域');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('filters by scenario without discarding the current screen draft', async () => {
    mocks.screens.mockResolvedValue({ screens: [
      { id: 'mail', name: '邮箱列表', scenario: 'mail', scenario_name: '邮箱', count: 1, fixtures: 1 },
      { id: 'battle', name: '战斗中', scenario: 'battle', scenario_name: '公共战斗与结算', count: 1, fixtures: 0 },
    ] });
    mount(); await screen.findByDisplayValue('领取按钮');
    fireEvent.change(screen.getByLabelText('识别区域 X'), { target: { value: 30 } });
    fireEvent.change(screen.getByLabelText('筛选任务场景'), { target: { value: 'battle' } });
    expect(screen.queryByRole('button', { name: /邮箱列表/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /战斗中/ })).toHaveTextContent('battle/battle.py');
    expect(screen.getByLabelText('识别区域 X')).toHaveValue(30);
    expect(mocks.page).toHaveBeenCalledTimes(1);
  });

  it('loads a new page only after accepting draft discard', async () => {
    mocks.screens.mockResolvedValue({ screens: [{ id: 'mail', name: '邮箱列表', scenario: 'mail', scenario_name: '邮箱', count: 1, fixtures: 1 }, { id: 'battle', name: '战斗中', scenario: 'battle', scenario_name: '公共战斗与结算', count: 1, fixtures: 0 }] });
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    mount(); await screen.findByDisplayValue('领取按钮');
    fireEvent.change(screen.getByLabelText('识别区域 X'), { target: { value: 30 } });
    fireEvent.click(screen.getByRole('button', { name: /战斗中/ }));
    expect(mocks.page).toHaveBeenCalledTimes(1);
    confirm.mockReturnValue(true);
    mocks.page.mockResolvedValue({ ...PAGE, id: 'battle', name: '战斗中' });
    fireEvent.click(screen.getByRole('button', { name: /战斗中/ }));
    await waitFor(() => expect(mocks.page).toHaveBeenLastCalledWith('battle'));
  });
});
