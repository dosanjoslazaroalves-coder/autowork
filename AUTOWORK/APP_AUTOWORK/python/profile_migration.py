"""Copy the pre-account SQLite databases into one verified local profile."""

from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile
from uuid import UUID

from state_owner import StateOwner


DATABASES = ("desktop.sqlite3", "agenda.sqlite3", "requests.sqlite3")
IMPORT_MARKER = ".legacy-imported"


def import_profile(directory: Path, target: Path) -> None:
    directory, target = directory.resolve(), target.resolve()
    if target.parent.parent != directory / "profiles" or UUID(target.name).int == 0:
        raise ValueError("Destino de importação inválido.")
    lease = StateOwner(directory)
    try:
        marker = directory / "legacy-profile-imported"
        if (target / IMPORT_MARKER).is_file():
            return
        if target.exists() or marker.exists() or any((directory / "profiles").glob(f"*/*/{IMPORT_MARKER}")):
            raise ValueError("A importação já foi feita ou o perfil já tem dados.")
        sources = [directory / name for name in DATABASES if (directory / name).is_file()]
        if not sources:
            raise ValueError("Nenhuma base anterior para importar.")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".import-", dir=target.parent))
        try:
            for source in sources:
                with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as original:
                    with closing(sqlite3.connect(temporary / source.name)) as destination:
                        original.backup(destination)
            (temporary / IMPORT_MARKER).touch()
            temporary.rename(target)
            marker.touch(exist_ok=True)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
    finally:
        lease.close()
