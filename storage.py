import json
import os
import time

if os.name == "nt":
    import msvcrt
else:
    import fcntl

LOCK_WAIT = 30


class FileLock:
    def __init__(self, path):
        self.path = path + ".lock"
        self.handle = None

    def try_lock(self):
        try:
            if os.name == "nt":
                os.lseek(self.handle, 0, os.SEEK_SET)
                msvcrt.locking(self.handle, msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def __enter__(self):
        self.handle = os.open(self.path, os.O_RDWR | os.O_CREAT)
        stop = time.time() + LOCK_WAIT
        while not self.try_lock():
            if time.time() > stop:
                os.close(self.handle)
                raise OSError("Another client is using " + self.path)
            time.sleep(0.05)
        return self

    def __exit__(self, kind, value, trace):
        if os.name == "nt":
            os.lseek(self.handle, 0, os.SEEK_SET)
            msvcrt.locking(self.handle, msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(self.handle, fcntl.LOCK_UN)
        os.close(self.handle)


def read_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path, data):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
