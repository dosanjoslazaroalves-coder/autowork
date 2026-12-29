from contextlib import closing
import sqlite3
from uuid import uuid4

import pytest

from profile_migration import DATABASES, import_profile
from state_owner import StateOwner


def test_copies_databases_once_preserving_existing_data(tmp_path):
    source = tmp_path / "previous"
    source.mkdir()
    first_user = source / "profiles" / "example" / str(uuid4())
    second_user = first_user.parent / str(uuid4())
    for name in DATABASES:
        with closing(sqlite3.connect(source / name)) as database:
            database.execute("CREATE TABLE example (value TEXT)")
            database.execute("INSERT INTO example VALUES (?)", (name,))
            database.commit()

    import_profile(source, first_user)
    import_profile(source, first_user)
    with pytest.raises(ValueError, match="já foi feita"):
        import_profile(source, second_user)

    for name in DATABASES:
        assert (source / name).is_file()
        with closing(sqlite3.connect(first_user / name)) as database:
            assert database.execute("SELECT value FROM example").fetchone() == (name,)
    assert not second_user.exists()


def test_does_not_import_while_source_is_in_use(tmp_path):
    target = tmp_path / "profiles" / "example" / str(uuid4())
    lease = StateOwner(tmp_path)
    try:
        with pytest.raises(RuntimeError, match="Outro núcleo"):
            import_profile(tmp_path, target)
    finally:
        lease.close()
    assert not target.exists()
