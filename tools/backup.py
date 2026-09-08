"""Consistent private backup. This archive contains business data; never publish it."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.start import TrialError, checked_data_dir, lifecycle_lock, read_state, stop_service


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def media_path(data_dir, name):
    if not isinstance(name, str) or not re.fullmatch(r'[0-9a-f]{32}\.(pdf|jpg|png)', name):
        raise TrialError('Invalid private attachment name in database or archive.')
    directory = Path(data_dir) / 'private-media'
    root = directory.resolve()
    if directory.is_symlink() or root.parent != Path(data_dir).resolve():
        raise TrialError('Private storage must not point outside the data directory.')
    path = root / name
    if path.is_symlink() or path.resolve().parent != root:
        raise TrialError('Attachment path must not escape private storage.')
    return path


def database_documents(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise TrialError('Database integrity check failed.')
        if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
            raise TrialError('Database contains broken references.')
        return [{'id': row[0], 'name': row[1], 'size': row[2], 'sha256': row[3]}
                for row in db.execute('SELECT id, storage_name, size, sha256 FROM documents_storeddocument ORDER BY id')]


def create_backup(data_dir, destination=None):
    data = checked_data_dir(data_dir)
    destination = Path(destination or ROOT / 'backups' /
                       ('trial-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(4) + '.zip')).resolve()
    checked_data_dir(destination.parent)
    if destination.exists():
        raise TrialError('Backup destination already exists; it was not overwritten.')
    database = data / 'app.sqlite3'
    if not database.is_file() or database.is_symlink():
        raise TrialError('The source database is missing or is a symlink.')
    with lifecycle_lock(data):
        if read_state(data) is not None:
            stop_service(data)
        # Reserve the SQLite writer slot while copying BOTH database and files.
        # File uploads enter atomic before writing, so they cannot race this snapshot.
        with closing(sqlite3.connect(database.as_uri() + '?mode=rw', uri=True, timeout=5, isolation_level=None)) as guard:
            try:
                guard.execute('BEGIN IMMEDIATE')
                with TemporaryDirectory(prefix='backup-stage-', dir=data) as temporary:
                    copied_db = Path(temporary) / 'app.sqlite3'
                    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source:
                        with closing(sqlite3.connect(copied_db)) as target:
                            source.backup(target)
                    documents = database_documents(copied_db)
                    for doc in documents:
                        path = media_path(data, doc['name'])
                        if not path.is_file() or path.stat().st_size != doc['size'] or file_digest(path) != doc['sha256']:
                            raise TrialError('A private attachment is missing or corrupt. No backup was produced.')
                    manifest = {'format': 'oecn-trial-backup-v1', 'created_at': datetime.now(timezone.utc).isoformat(),
                                'database': {'size': copied_db.stat().st_size, 'sha256': file_digest(copied_db)},
                                'documents': documents}
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    created = False
                    try:
                        with destination.open('xb') as archive_file:
                            created = True
                            with zipfile.ZipFile(archive_file, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                                archive.write(copied_db, 'app.sqlite3')
                                for doc in documents:
                                    archive.write(media_path(data, doc['name']), 'private-media/' + doc['name'])
                                archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False))
                    except BaseException:
                        if created:
                            destination.unlink(missing_ok=True)
                        raise
            finally:
                guard.rollback()
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'var')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = create_backup(args.data_dir, args.output)
        print('Backup verified: ' + str(result))
        print('Private business data. Do not upload to the demo site. Trial remains stopped.')
        return 0
    except (TrialError, OSError, sqlite3.Error) as error:
        print('Backup failed: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
