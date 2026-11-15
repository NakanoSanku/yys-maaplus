"""Small serialization helpers for lifecycle requests (never hold them while joining)."""
from functools import wraps


def serialized_control(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        wait = kwargs.get('wait', False)
        if wait:
            kwargs = {**kwargs, 'wait': False}
        with self._control_lock:
            result = method(self, *args, **kwargs)
        if wait:
            self.join(kwargs.get('timeout'))
            return self.status_snapshot()['state']
        return result
    return call


def serialized_lifecycle(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._lifecycle_lock:
            if self._closed:
                raise RuntimeError('Console service is closed')
            return method(self, *args, **kwargs)
    return call


def serialized_config(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._config_lock:
            return method(self, *args, **kwargs)
    return call
