"""Console HTTP/WebSocket server entrypoint for `yys console`."""
from __future__ import annotations

from pathlib import Path

from .auth import (
    LanAuthManager,
    discover_private_ipv4_addresses,
    format_pairing_urls,
    resolve_bind_host,
)


def _require_console_deps():
    try:
        import fastapi  # noqa: F401
        import uvicorn
    except ImportError as exc:
        raise RuntimeError(
            '控制台可选依赖未安装（缺少 fastapi / uvicorn）；请运行 `uv sync --extra console` 或 `pip install -e ".[console]"`'
        ) from exc
    return uvicorn


def serve(
    *,
    host: str | None = None,
    port: int = 8765,
    config_dir: Path | None = None,
    lan: bool = False,
) -> int:
    resolved_host = resolve_bind_host(host, lan=lan)
    uvicorn = _require_console_deps()
    from .api import create_app

    workspace = (config_dir or Path.cwd()).resolve()
    lan_ips = discover_private_ipv4_addresses(bind_host=resolved_host) if lan else []
    auth_manager = LanAuthManager(lan=lan)
    app = create_app(
        workspace_dir=workspace,
        lan=lan,
        lan_ips=lan_ips if lan else None,
        bind_host=resolved_host,
        port=port,
        auth_manager=auth_manager,
    )

    if lan:
        urls = format_pairing_urls(lan_ips, port, auth_manager.pairing_token)
        print('=' * 60)
        print('[安全警告] 已开启局域网手机访问（HTTP 明文传输，未加密）')
        print('- 同一局域网 / Wi-Fi 下任何看到下方链接的人都可以控制模拟器与任务队列。')
        print('- 涉及设备管理、配置修改和安全开关的操作仍仅限本机电脑端。')
        print('- 请仅在受信任的家庭或个人局域网中使用 `--lan`。')
        if urls:
            print('手机配对访问链接（包含一次性配对令牌，请勿分享给他人）：')
            for url in urls:
                print(f'  {url}')
        else:
            print('未检测到可用的私网 IPv4 地址，目前仅可从本机回环地址访问。')
        print('=' * 60, flush=True)

    # Disable uvicorn access logs in LAN mode so `?pair=<token>` never hits log streams.
    uvicorn.run(app, host=resolved_host, port=port, log_level='info', access_log=not lan,
                proxy_headers=False, forwarded_allow_ips='')
    return 0
