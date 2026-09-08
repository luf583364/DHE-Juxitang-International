"""Restore only into a NEW private data directory; never replace a running database."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.start import TrialError, checked_data_dir
from tools.backup import database_documents, media_path


def copy_verified(archive, name, path, metadata):
    digest, count = hashlib.sha256(), 0
    with archive.open(name) as source, path.open('xb') as target:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            count += len(chunk)
            if count > metadata['size']:
                raise TrialError('Archive member exceeds its declared size.')
            digest.update(chunk)
            target.write(chunk)
    if count != metadata['size'] or digest.hexdigest() != metadata['sha256']:
        raise TrialError('Archive checksum mismatch; restore cancelled.')


def restore_backup(archive_path, destination=None):
    destination = checked_data_dir(destination or ROOT / 'backups' /
        ('restored-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(4)))
    if destination.exists():
        raise TrialError('Restore requires a new directory. Existing data was not changed.')
    created_files = []
    created_directory = False
    try:
        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            names = [member.filename for member in members]
            if (len(names) != len(set(names)) or any(stat.S_ISLNK(member.external_attr >> 16) for member in members)
                    or 'manifest.json' not in names or archive.getinfo('manifest.json').file_size > 4 * 1024 * 1024):
                raise TrialError('Invalid backup manifest or duplicate/symlink archive member.')
            manifest = json.loads(archive.read('manifest.json'))
            if manifest.get('format') != 'oecn-trial-backup-v1' or not isinstance(manifest.get('documents'), list):
                raise TrialError('Unsupported backup format.')
            documents = manifest['documents']
            expected = {'manifest.json', 'app.sqlite3'}
            for document in documents:
                media_path(destination, document['name'])
                if type(document['size']) is not int or not 0 < document['size'] <= 10 * 1024 * 1024:
                    raise TrialError('Invalid attachment size.')
                expected.add('private-media/' + document['name'])
            if set(names) != expected or len(documents) != len(expected) - 2:
                raise TrialError('Unexpected/missing archive paths; nothing was extracted.')
            destination.mkdir(parents=True, exist_ok=False)
            created_directory = True
            (destination / 'private-media').mkdir()
            database = destination / 'app.sqlite3'
            created_files.append(database)
            copy_verified(archive, 'app.sqlite3', database, manifest['database'])
            if database_documents(database) != documents:
                raise TrialError('Database attachment records do not match the manifest.')
            for document in documents:
                path = media_path(destination, document['name'])
                created_files.append(path)
                copy_verified(archive, 'private-media/' + document['name'], path, document)
            key = destination / 'secret.key'
            created_files.append(key)
            with key.open('x', encoding='ascii') as handle:
                handle.write(secrets.token_urlsafe(64))
        return destination
    except BaseException as error:
        # Only files allocated by this restore are removed, never a recursive tree.
        for path in reversed(created_files):
            path.unlink(missing_ok=True)
        if created_directory:
            (destination / 'private-media').rmdir()
            destination.rmdir()
        if isinstance(error, (ValueError, KeyError, TypeError, zipfile.BadZipFile, sqlite3.Error)):
            raise TrialError('Backup is invalid; no existing data was replaced.') from None
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--destination', type=Path)
    args = parser.parse_args()
    try:
        destination = restore_backup(args.archive, args.destination)
        print('Restored and verified: ' + str(destination))
        print('A new local secret was generated. Existing passwords remain; users must sign in again.')
        print('Run tools/start.py --data-dir with the restored directory to inspect it; original data is untouched.')
        return 0
    except (TrialError, OSError) as error:
        print('Restore failed: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
