"""OS file lock: exactly one core may own a persistent desktop profile."""
from pathlib import Path
import os


class StateOwner:
    def __init__(self, directory):
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        self.file=(directory/'core-owner.lock').open('a+b')
        if self.file.seek(0,2)==0:
            self.file.write(b'\0');self.file.flush()
        self.file.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            raise RuntimeError('Outro núcleo já utiliza este perfil. Nenhuma solicitação foi recuperada ou repetida.') from exc

    def close(self):
        self.file.close()  # OS releases lock even on abnormal process termination.
