"""Giới hạn thử xác thực và lượng RAM cấp cho Argon2 trong một worker."""
from collections import OrderedDict
from threading import BoundedSemaphore, Lock
from time import monotonic

hash_slots = BoundedSemaphore(2)
_attempts = OrderedDict()
_lock = Lock()
_window = 900
_capacity = 4096


def allow_attempt(mode, address, identity):
    limit = 12 if mode == "register" else 32
    keys = [(mode, address, ""), (mode, address, identity)] if mode in {"login", "password"} else [(mode, address, "")]
    now = monotonic()
    with _lock:
        while _attempts and next(iter(_attempts.values()))[0] <= now:
            _attempts.popitem(last=False)
        for key, permitted in zip(keys, (limit, 8)):
            if key in _attempts and _attempts[key][1] >= permitted:
                return False
        for key in keys:
            ends, count = _attempts.get(key, (now + _window, 0))
            _attempts[key] = (ends, count + 1)
        while len(_attempts) > _capacity:
            _attempts.popitem(last=False)
    return True
