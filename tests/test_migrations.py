import sqlite3
from pathlib import Path

import pytest

from migrate import run_migrations


def old_database(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE photos (id TEXT PRIMARY KEY, family_id TEXT, del_flag INTEGER, photo_year INTEGER)")
        db.execute("INSERT INTO photos VALUES ('old-photo', 'old-family', 0, 1985)")
        db.execute("CREATE TABLE users (id TEXT PRIMARY KEY, nickname TEXT)")
        db.execute("CREATE TABLE drafts (id TEXT PRIMARY KEY, content TEXT)")
        db.execute("CREATE TABLE verification_items (id TEXT PRIMARY KEY, status TEXT)")
        db.execute("INSERT INTO verification_items VALUES ('legacy-resolved','resolved')")
        db.execute("CREATE TABLE new_persons (id TEXT PRIMARY KEY, family_id TEXT, name TEXT, context TEXT, join_tree TEXT)")
        db.execute("INSERT INTO new_persons VALUES ('legacy-suggestion','old-family','Old Name','preserved','pending')")
        db.execute("CREATE TABLE persons (id TEXT PRIMARY KEY, name TEXT, birth_year INTEGER, death_year INTEGER, birth_calendar TEXT, death_calendar TEXT)")
        db.execute("INSERT INTO persons VALUES ('old-person', 'Ancestor', 1940, 2001, 'lunar', 'solar')")
        db.execute("CREATE TABLE interviews (id TEXT PRIMARY KEY, family_id TEXT, author_id TEXT, create_date DATETIME, publish_status TEXT)")
        db.execute("INSERT INTO users VALUES ('old', 'preserved')")
    return path


def test_migration_dry_run_is_read_only_and_repeat_is_safe(tmp_path):
    path = old_database(tmp_path)
    url = "sqlite:///" + str(path)
    before = path.read_bytes()
    run_migrations(url, dry_run=True)
    assert path.read_bytes() == before
    run_migrations(url)
    run_migrations(url)
    with sqlite3.connect(path) as db:
        assert "name" in {r[1] for r in db.execute("PRAGMA table_info(users)")}
        assert db.execute("SELECT nickname FROM users WHERE id='old'").fetchone()[0] == "preserved"
        assert db.execute("SELECT context,source_record_id FROM new_persons WHERE id='legacy-suggestion'").fetchone() == ("preserved",None)
        assert db.execute("SELECT resolved_at FROM verification_items WHERE id='legacy-resolved'").fetchone()[0] is None
        assert db.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == len(list((Path(__file__).resolve().parents[1]/"migrations").glob("*.sql")))


def test_missing_database_does_not_get_created_by_dry_run(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(ValueError):
        run_migrations("sqlite:///" + str(path), dry_run=True)
    assert not path.exists()


def test_failed_migration_not_marked_applied(tmp_path):
    path = old_database(tmp_path)
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "bad.sql").write_text("ALTER TABLE users ADD COLUMN extra TEXT; INVALID SQL;")
    with pytest.raises(Exception):
        run_migrations("sqlite:///" + str(path), migrations_dir=migrations)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0


def test_upgrade_interview_with_no_photo_is_repeatable(tmp_path):
    import shutil
    path = old_database(tmp_path)
    url = "sqlite:///" + str(path)
    prior = tmp_path / "prior"
    prior.mkdir()
    for migration in (Path(__file__).resolve().parents[1]/"migrations").glob("*.sql"):
        if migration.name < '028':
            shutil.copy(migration, prior)
    run_migrations(url, migrations_dir=prior)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO interview_sessions (id,family_id,user_id,question) VALUES ('old','a','me','记得吗')")
    run_migrations(url)
    run_migrations(url)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT question,photo_hint_id FROM interview_sessions WHERE id='old'").fetchone() == ('记得吗',None)
