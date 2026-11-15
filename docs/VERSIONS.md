# 版本选择依据

2026-11-12 先查询官方来源后选用：

| 组件 | 开发验证版本 | 来源与约束 |
|---|---|---|
| CPython | 3.15.2 | [Python 官方稳定版本](https://www.python.org/downloads/release/python-3152/)；项目最低仍为 3.10，没有提高最低要求。 |
| uv | 环境自带 0.11.23；安装 Python 时临时使用当前 uv 分发 | [uv Python 文档](https://docs.astral.sh/uv/concepts/python-versions/)；旧 uv 的下载清单不认识 3.15.2，使用 `uv tool run --from uv uv python install 3.15.2 --no-bin`，所有缓存/安装目录留在本项目。日常 sync/run 使用现有 uv。 |
| MaaPlus | 工作树自报 1.4.0 | 用户指定 `../MaaPlus` 当前工作树优先，editable 引用；不检查更新、不回退到 GitHub 版本。 |
| MaaFramework | 5.16.0 | [官方 PyPI 分发](https://pypi.org/project/maafw/5.16.0/)；使用原生 custom 多结果及 context recognition API，显式最低 5.16。 |
| Pillow | 13.0.0（当前 Python） | [官方 PyPI 分发](https://pypi.org/project/pillow/13.0.0/)；由 maaplus[dev] 引入，Python 3.10 的兼容分支由 uv 锁定。 |
| NumPy | 2.5.4（当前 Python） | [官方 PyPI 分发](https://pypi.org/project/numpy/2.5.4/)；由 maafw 引入，旧 Python 选择兼容版本。 |
| pytest | 9.2.0 | [官方 PyPI 分发](https://pypi.org/project/pytest/9.2.0/)；开发依赖。 |
| hatchling | 1.33.0 | [官方 PyPI 分发](https://pypi.org/project/hatchling/1.33.0/)；构建后端。 |
| tomli | 2.5.0，仅 Python <3.11 | [官方 PyPI 分发](https://pypi.org/project/tomli/2.5.0/)；3.10 没有 tomllib，唯一额外兼容依赖。 |

Python 没有官方 LTS 标记，这里选择当前稳定版并保留 3.10+ 源码/解析兼容。依赖具体版本及不同 Python 的 marker 分支以 `uv.lock` 为准。版本查询网络仅用于安装准备；测试本身不访问网络。

兼容下限额外使用 [Python 3.10.22 官方版本](https://www.python.org/downloads/release/python-31022/) 测试。它只用于最低版本兼容检查，不替代默认开发版本。测试结果见 [VERIFICATION](VERIFICATION.md)。
