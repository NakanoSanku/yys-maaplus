"""Run with the installed interpreter, from outside the source checkout."""
from contextlib import closing
from pathlib import Path
from socket import socket
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from urllib.request import ProxyHandler, build_opener

import uvicorn
from PIL import Image

from yys.assets import example_config, resource_directory, web_directory
from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.diagnostics import image_runtime
from yys.navigation import Scene
from yys.smoke import reviewed_frame


def main():
    for path in (example_config(), resource_directory(), web_directory()):
        assert '_assets' in path.parts, path
    assert example_config().is_file()
    for scene in (Scene.COURTYARD, Scene.EXPLORE):
        sample = reviewed_frame(scene)
        assert '_assets' in sample.parts, sample
        with Image.open(sample) as image:
            assert image.size == (1280, 720), sample
    with image_runtime():
        pass
    with TemporaryDirectory(prefix='yys-wheel-smoke-') as workspace, closing(socket()) as server_socket:
        server_socket.bind(('127.0.0.1', 0))
        port = server_socket.getsockname()[1]
        service = ConsoleService(Path(workspace))
        server = uvicorn.Server(uvicorn.Config(create_app(service, owns_service=True), log_level='error'))
        worker = Thread(target=lambda: server.run(sockets=[server_socket]), daemon=True)
        worker.start()
        try:
            until = monotonic() + 15
            while worker.is_alive() and not server.started and monotonic() < until:
                sleep(.02)
            assert server.started
            opener = build_opener(ProxyHandler({}))
            with opener.open(f'http://127.0.0.1:{port}/api/tasks', timeout=5) as response:
                assert b'yinjie' in response.read()
            with opener.open(f'http://127.0.0.1:{port}/', timeout=5) as response:
                assert b'id="root"' in response.read()
        finally:
            server.should_exit = True
            worker.join(timeout=15)
        assert not worker.is_alive()


if __name__ == '__main__':
    main()
