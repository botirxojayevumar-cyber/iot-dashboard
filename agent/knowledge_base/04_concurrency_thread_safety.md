# Concurrent execution and thread safety in Python

## Threads in an MQTT + Flask application
* paho-mqtt `loop_start()` runs callbacks in its own network thread.
* Flask (`threaded=True`) handles every HTTP request in a separate thread.
Both access the same shared data (the latest sensor values), therefore access must be
synchronised.

## threading.Lock
```python
import threading

class Store:
    def __init__(self):
        self._lock = threading.Lock()
        self._data = {}

    def update(self, key, value):
        with self._lock:              # acquired and always released, even on exceptions
            self._data[key] = value

    def snapshot(self):
        with self._lock:
            return dict(self._data)   # return a COPY, never the internal object
```
* Keep critical sections short; never do network I/O while holding a lock.
* `threading.RLock` can be re-acquired by the same thread (needed when a locked method
  calls another locked method).
* Returning copies (`dict(...)`, `copy.deepcopy`) prevents callers from mutating shared state
  without the lock.

## The GIL
The Global Interpreter Lock makes single bytecode operations atomic, but compound
operations such as `counter += 1` or "check then update" are NOT atomic. Always use a lock
for read-modify-write sequences.

## Other tools
* `collections.deque(maxlen=N)` – bounded history buffer (append is thread-safe, but iterate
  under a lock).
* `queue.Queue` – thread-safe producer/consumer queue.
* `threading.Event` – signal between threads (e.g. stop flag).
* `concurrent.futures.ThreadPoolExecutor` – run tasks in a thread pool.
* Daemon threads (`daemon=True`) do not block interpreter exit.

## Testing thread safety
Start several threads that update the store in a loop, `join()` them, then assert that
no update was lost (the counter equals threads x iterations).
