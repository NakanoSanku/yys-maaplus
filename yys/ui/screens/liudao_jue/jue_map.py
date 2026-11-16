"""孔雀国·岛屿选择地图。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_map'
SCREEN_NAME = '孔雀国·岛屿选择地图'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueMapUI(UI):
    神秘岛屿_图片 = JTemplateMatch(template=['六道觉/神秘岛屿.png'], roi=(26, 234, 1236, 339), threshold=[0.8])
    绽放岛屿_图片 = JTemplateMatch(template=['六道觉/绽放岛屿.png'], roi=(26, 234, 1236, 339), threshold=[0.8])
    宁息岛屿_图片 = JTemplateMatch(template=['六道觉/宁息岛屿.png'], roi=(26, 234, 1236, 339), threshold=[0.8])
    鏖战岛屿_图色 = JCustomRecognition(roi=(26, 234, 1236, 339), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#eeeeee', 'points': [[0, 20, '#ffffd7'], [0, 30, '#fefefe'], [-9, 40, '#dce6e6'], [4, 43, '#fefefe'], [9, 47, '#fdfdfe'], [5, 57, '#2c7489'], [-9, 75, '#e8f3fe'], [-4, 79, '#d7f2f2'], [5, 78, '#dbf5f6'], [10, 85, '#b9e3e5']], 'tolerance': 15})
    神秘岛屿_图色 = JCustomRecognition(roi=(26, 234, 1236, 339), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fefefe', 'points': [[-2, 1, '#fafcfc'], [-2, 7, '#f9fbfb'], [-7, 8, '#fcfcfc'], [1, 6, '#c8d6d5'], [0, 9, '#005454'], [13, 3, '#ffffff'], [8, 12, '#e2fefe'], [16, 11, '#def9f8'], [13, 20, '#c1e2e3'], [8, 18, '#c2e6e7']], 'tolerance': 20})
    混沌岛屿_图色 = JCustomRecognition(roi=(26, 234, 1236, 339), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ffffff', 'points': [[-10, 0, '#ffffff'], [-11, 7, '#f5f6f7'], [0, 0, '#ffffff'], [2, 2, '#ffffff'], [6, 8, '#fdfefe'], [-1, 12, '#ffffff'], [11, 20, '#d0f1f1'], [5, 21, '#d1f5f7'], [3, 8, '#0e5c63'], [2, 6, '#005050']], 'tolerance': 15})
    宁息岛屿_图色 = JCustomRecognition(roi=(26, 234, 1236, 339), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f6f9f9', 'points': [[3, 2, '#095a5b'], [0, 5, '#b3c6cd'], [5, 7, '#fffefe'], [9, 7, '#ffffff'], [10, 13, '#eff2f2'], [8, 19, '#f3f7f7'], [8, 28, '#f2f6f6'], [4, 30, '#fff4f4'], [4, 37, '#e7f2f2'], [3, 40, '#eeffff']], 'tolerance': 20})
    绽放岛屿_图色 = JCustomRecognition(roi=(26, 234, 1236, 339), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ffffff', 'points': [[2, 2, '#cadedd'], [-6, 5, '#ffffff'], [-5, 8, '#258e93'], [-1, 8, '#abcdcf'], [-8, 13, '#ffffff'], [-4, 13, '#cfddde'], [0, 17, '#f8fbfb'], [5, 17, '#ffffff'], [10, 18, '#ffffff'], [9, 19, '#fefefe']], 'tolerance': 20})
    唤息_图色 = JCustomRecognition(roi=(1066, 567, 159, 144), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fbf3cb', 'points': [[7, 4, '#bcb68b'], [17, 4, '#ded9b3'], [28, 2, '#f9f0c7'], [36, 33, '#f7efc7'], [31, 18, '#f4efc6'], [2, 16, '#f8f4cd'], [-1, 27, '#f3edc8'], [7, 40, '#f5edc6'], [24, 39, '#f9f2cb'], [8, 41, '#f5edc6']], 'tolerance': 15})
    岛屿选择界面 = JTemplateMatch(template=['六道觉/岛屿选择界面.png'], roi=(1111, 664, 87, 47), threshold=[0.8])
    左上角返回 = JTemplateMatch(template=['六道觉/左上角返回.png'], roi=(0, 6, 79, 73), threshold=[0.8])

LOCATORS = JueMapUI.locators()

LEGACY = {('六道觉', '唤息_图色'): '唤息_图色',
 ('六道觉', '宁息岛屿_图片'): '宁息岛屿_图片',
 ('六道觉', '宁息岛屿_图色'): '宁息岛屿_图色',
 ('六道觉', '岛屿选择界面'): '岛屿选择界面',
 ('六道觉', '左上角返回'): '左上角返回',
 ('六道觉', '混沌岛屿_图色'): '混沌岛屿_图色',
 ('六道觉', '神秘岛屿_图片'): '神秘岛屿_图片',
 ('六道觉', '神秘岛屿_图色'): '神秘岛屿_图色',
 ('六道觉', '绽放岛屿_图片'): '绽放岛屿_图片',
 ('六道觉', '绽放岛屿_图色'): '绽放岛屿_图色',
 ('六道觉', '鏖战岛屿_图色'): '鏖战岛屿_图色'}

CLICK_AREAS = {}

METADATA = {'唤息_图色': {'colorS': [[7, 4, '#bcb68b'],
                      [17, 4, '#ded9b3'],
                      [28, 2, '#f9f0c7'],
                      [36, 33, '#f7efc7'],
                      [31, 18, '#f4efc6'],
                      [2, 16, '#f8f4cd'],
                      [-1, 27, '#f3edc8'],
                      [7, 40, '#f5edc6'],
                      [24, 39, '#f9f2cb'],
                      [8, 41, '#f5edc6']],
           'firstColor': '#fbf3cb',
           'region': [1066, 567, 1225, 711],
           'template': '唤息',
           'threshold': 15},
 '宁息岛屿_图片': {'region': [26, 234, 1262, 573], 'template': './img/六道觉/宁息岛屿.bmp', 'threshold': 0.8},
 '宁息岛屿_图色': {'colorS': [[3, 2, '#095a5b'],
                        [0, 5, '#b3c6cd'],
                        [5, 7, '#fffefe'],
                        [9, 7, '#ffffff'],
                        [10, 13, '#eff2f2'],
                        [8, 19, '#f3f7f7'],
                        [8, 28, '#f2f6f6'],
                        [4, 30, '#fff4f4'],
                        [4, 37, '#e7f2f2'],
                        [3, 40, '#eeffff']],
             'firstColor': '#f6f9f9',
             'region': [26, 234, 1262, 573],
             'template': '宁息岛屿',
             'threshold': 20},
 '岛屿选择界面': {'region': [1111, 664, 1198, 711], 'template': './img/六道觉/岛屿选择界面.bmp', 'threshold': 0.8},
 '左上角返回': {'region': [0, 6, 79, 79], 'template': './img/六道觉/左上角返回.bmp', 'threshold': 0.8},
 '混沌岛屿_图色': {'colorS': [[-10, 0, '#ffffff'],
                        [-11, 7, '#f5f6f7'],
                        [0, 0, '#ffffff'],
                        [2, 2, '#ffffff'],
                        [6, 8, '#fdfefe'],
                        [-1, 12, '#ffffff'],
                        [11, 20, '#d0f1f1'],
                        [5, 21, '#d1f5f7'],
                        [3, 8, '#0e5c63'],
                        [2, 6, '#005050']],
             'firstColor': '#ffffff',
             'region': [26, 234, 1262, 573],
             'template': '混沌岛屿',
             'threshold': 15},
 '神秘岛屿_图片': {'region': [26, 234, 1262, 573], 'template': './img/六道觉/神秘岛屿.bmp', 'threshold': 0.8},
 '神秘岛屿_图色': {'colorS': [[-2, 1, '#fafcfc'],
                        [-2, 7, '#f9fbfb'],
                        [-7, 8, '#fcfcfc'],
                        [1, 6, '#c8d6d5'],
                        [0, 9, '#005454'],
                        [13, 3, '#ffffff'],
                        [8, 12, '#e2fefe'],
                        [16, 11, '#def9f8'],
                        [13, 20, '#c1e2e3'],
                        [8, 18, '#c2e6e7']],
             'firstColor': '#fefefe',
             'region': [26, 234, 1262, 573],
             'template': '神秘岛屿',
             'threshold': 20},
 '绽放岛屿_图片': {'region': [26, 234, 1262, 573], 'template': './img/六道觉/绽放岛屿.bmp', 'threshold': 0.8},
 '绽放岛屿_图色': {'colorS': [[2, 2, '#cadedd'],
                        [-6, 5, '#ffffff'],
                        [-5, 8, '#258e93'],
                        [-1, 8, '#abcdcf'],
                        [-8, 13, '#ffffff'],
                        [-4, 13, '#cfddde'],
                        [0, 17, '#f8fbfb'],
                        [5, 17, '#ffffff'],
                        [10, 18, '#ffffff'],
                        [9, 19, '#fefefe']],
             'firstColor': '#ffffff',
             'region': [26, 234, 1262, 573],
             'template': '绽放岛屿',
             'threshold': 20},
 '鏖战岛屿_图色': {'colorS': [[0, 20, '#ffffd7'],
                        [0, 30, '#fefefe'],
                        [-9, 40, '#dce6e6'],
                        [4, 43, '#fefefe'],
                        [9, 47, '#fdfdfe'],
                        [5, 57, '#2c7489'],
                        [-9, 75, '#e8f3fe'],
                        [-4, 79, '#d7f2f2'],
                        [5, 78, '#dbf5f6'],
                        [10, 85, '#b9e3e5']],
             'firstColor': '#eeeeee',
             'region': [26, 234, 1262, 573],
             'template': '鏖战岛屿',
             'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
