"""Progressive local sound library: SQLite metadata and immutable audio objects.

No album, genre, provider, model, account or network service is required.
Membership is discovery evidence, never sample clearance or listening approval.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sqlite3
import uuid

from .system import load_song_manifest, probe, sha256, utc_now

SCHEMA = """
CREATE TABLE IF NOT EXISTS sounds (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, path TEXT NOT NULL,
 probe TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS provenance (
 sound_id TEXT REFERENCES sounds(id), record TEXT NOT NULL,
 UNIQUE(sound_id, record));
CREATE TABLE IF NOT EXISTS tags (
 sound_id TEXT REFERENCES sounds(id), tag TEXT NOT NULL,
 PRIMARY KEY(sound_id, tag));
CREATE TABLE IF NOT EXISTS links (
 sound_id TEXT REFERENCES sounds(id), song TEXT NOT NULL,
 role TEXT NOT NULL, goal TEXT NOT NULL, note TEXT NOT NULL,
 UNIQUE(sound_id, song, role, goal, note));
CREATE TABLE IF NOT EXISTS needs (
 id INTEGER PRIMARY KEY, description TEXT NOT NULL, song TEXT NOT NULL,
 goal TEXT NOT NULL, sound_id TEXT REFERENCES sounds(id), created_at TEXT NOT NULL);
"""


@contextmanager
def database(root: Path):
    directory = root.resolve() / '.eprs-local' / 'library'
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / 'library.sqlite3', timeout=30)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version not in (0, 1):
            raise ValueError(f'Unsupported library database version: {version}')
        db.executescript(SCHEMA)
        db.execute('PRAGMA user_version=1')
        with db:
            yield db, directory
    except sqlite3.Error as exc:
        raise RuntimeError(f'Library database error: {exc}') from exc
    finally:
        db.close()


def song_key(root: Path, song: str | Path | None) -> str:
    if song is None:
        return ''
    path = (root / song).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Song must be inside the library project root')
    load_song_manifest(path)
    return str(path.relative_to(root.resolve()))


def require_sound(db, sound_id):
    row = db.execute('SELECT * FROM sounds WHERE id=?', (sound_id,)).fetchone()
    if row is None:
        raise ValueError(f'Unknown sound ID: {sound_id}')
    return row


def add(root: Path, source: Path, *, title='', tags=(), provenance=None,
        song=None, role='reference', goal='', note='', need=None, expected_sha256=None) -> dict:
    root = root.resolve()
    source = source.resolve()
    key = song_key(root, song)
    if not source.is_file():
        raise FileNotFoundError(source)
    digest = sha256(source)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f'Source hash mismatch: {source.name}')
    metadata = provenance if provenance is not None else {'license_code': None, 'attribution': None}
    if not isinstance(metadata, dict):
        raise ValueError('Provenance must be a JSON object')
    record = json.dumps(metadata, sort_keys=True, ensure_ascii=False)
    title = title.strip() or source.stem
    with database(root) as (db, directory):
        db.execute('BEGIN IMMEDIATE')
        if need is not None:
            existing = db.execute('SELECT sound_id FROM needs WHERE id=?', (need,)).fetchone()
            if existing is None or existing['sound_id'] not in (None, digest):
                raise ValueError('Need does not exist or already points to a different sound')
        row = db.execute('SELECT * FROM sounds WHERE id=?', (digest,)).fetchone()
        if row:
            target = directory / row['path']
            if not target.is_file() or sha256(target) != digest:
                raise ValueError('Stored library object missing or changed; original was not overwritten')
        else:
            info = probe(source)
            if not any(x.get('codec_type') == 'audio' for x in info.get('streams', [])):
                raise ValueError('Source must contain an audio stream')
            suffix = source.suffix.lower()
            if suffix not in {'.wav', '.flac', '.mp3', '.m4a', '.aac', '.ogg', '.opus', '.aif', '.aiff', '.aifc'}:
                raise ValueError('Use an audio file; extract video audio to a new file first')
            target = directory / 'objects' / digest[:2] / (digest + suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            # Serialize writers before creating bytes; a failed DB commit can leave
            # a harmless orphan object which a later identical add verifies/reuses.
            row = db.execute('SELECT * FROM sounds WHERE id=?', (digest,)).fetchone()
            if row:
                target = directory / row['path']
            if target.exists():
                if sha256(target) != digest:
                    raise ValueError('Stored library object changed; refusing overwrite')
            else:
                partial = target.with_name('.' + uuid.uuid4().hex + '.partial')
                try:
                    shutil.copyfile(source, partial)
                    if sha256(partial) != digest:
                        raise ValueError('Source changed during intake')
                    partial.replace(target)
                finally:
                    partial.unlink(missing_ok=True)
            db.execute('INSERT OR IGNORE INTO sounds VALUES (?,?,?,?,?)',
                       (digest, title, str(target.relative_to(directory)), json.dumps(info), utc_now()))
        db.execute('INSERT OR IGNORE INTO provenance VALUES (?,?)', (digest, record))
        db.executemany('INSERT OR IGNORE INTO tags VALUES (?,?)',
                       [(digest, tag.strip().casefold()) for tag in tags if tag.strip()])
        if key or goal or note:
            db.execute('INSERT OR IGNORE INTO links VALUES (?,?,?,?,?)', (digest, key, role, goal, note))
        if need is not None:
            db.execute('UPDATE needs SET sound_id=? WHERE id=?', (digest, need))
    return show(root, digest)


def show(root: Path, sound_id: str) -> dict:
    with database(root) as (db, directory):
        row = dict(require_sound(db, sound_id))
        row['probe'] = json.loads(row['probe'])
        row['file'] = str(directory / row['path'])
        row['tags'] = [x[0] for x in db.execute('SELECT tag FROM tags WHERE sound_id=? ORDER BY tag', (sound_id,))]
        row['provenance'] = [json.loads(x[0]) for x in db.execute('SELECT record FROM provenance WHERE sound_id=? ORDER BY record', (sound_id,))]
        row['links'] = [dict(x) for x in db.execute('SELECT song,role,goal,note FROM links WHERE sound_id=? ORDER BY song,role,goal,note', (sound_id,))]
        row['source_use_eligible'] = False
        row['boundary'] = 'Catalog membership and need fulfillment are not listening or release approval.'
        return row


def search(root: Path, query='', tag=None, song=None, limit=50) -> list[dict]:
    if not 1 <= limit <= 1000:
        raise ValueError('limit must be between 1 and 1000')
    key = song_key(root, song) if song else None
    with database(root) as (db, _):
        rows = db.execute('''SELECT DISTINCT s.id,s.title,s.path FROM sounds s
            WHERE (?='' OR instr(lower(s.title),lower(?))>0
             OR EXISTS(SELECT 1 FROM provenance p WHERE p.sound_id=s.id AND instr(lower(p.record),lower(?))>0)
             OR EXISTS(SELECT 1 FROM tags t WHERE t.sound_id=s.id AND instr(t.tag,lower(?))>0)
             OR EXISTS(SELECT 1 FROM links l WHERE l.sound_id=s.id AND instr(lower(l.goal||' '||l.role||' '||l.note),lower(?))>0))
            AND (? IS NULL OR EXISTS(SELECT 1 FROM tags t WHERE t.sound_id=s.id AND t.tag=?))
            AND (? IS NULL OR EXISTS(SELECT 1 FROM links l WHERE l.sound_id=s.id AND l.song=?))
            ORDER BY s.title,s.id LIMIT ?''',
            (query,query,query,query,query,tag,tag.casefold() if tag else None,key,key,limit)).fetchall()
        return [dict(row) for row in rows]


def scan(root: Path, workspaces=()) -> dict:
    root = root.resolve()
    paths = [(root / p).resolve() for p in workspaces] if workspaces else [p.parent for p in sorted((root / 'songs').glob('*/song.json'))]
    imported, errors = [], []
    for path in paths:
        key = song_key(root, path)
        files = [p for folder in ('references/inaturalist-audio', 'references/external-audio', 'recordings/raw')
                 for p in (path / folder).glob('**/*.json')]
        for sidecar in sorted(files):
            try:
                if not sidecar.resolve().is_relative_to(path):
                    raise ValueError('Sidecar escapes workspace')
                data = json.loads(sidecar.read_text())
                if not isinstance(data, dict):
                    raise ValueError('Sidecar must be a JSON object')
                if data.get('schema') in {'eprs.inaturalist-audio/v1', 'eprs.external-audio/v1'}:
                    media = (path / data['output']['path']).resolve()
                    expected = data['output']['sha256']
                    title = data.get('role') or media.stem
                elif data.get('schema') == 'eprs.recording/v1':
                    media = sidecar.with_suffix('').resolve()
                    expected = data['sha256']
                    title = data.get('role') or media.stem
                else:
                    continue
                if not media.is_relative_to(path):
                    raise ValueError('Source escapes workspace')
                if not isinstance(expected, str) or len(expected) != 64:
                    raise ValueError('Source sidecar requires SHA-256')
                result = add(root, media, title=title, provenance=data, song=key,
                             role=data.get('role') or 'reference', expected_sha256=expected)
                imported.append(result['id'])
            except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
                errors.append({'sidecar': str(sidecar.relative_to(root)), 'error': str(exc)})
    return {'imported_references': len(imported), 'distinct_sounds': len(set(imported)), 'errors': errors}


def configure_parser(parser):
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='Project containing .eprs-local/library')
    commands = parser.add_subparsers(dest='library_command', required=True)
    intake = commands.add_parser('add', help='Freeze a local audio file and remember why it matters')
    intake.add_argument('source', type=Path)
    intake.add_argument('--title', default='')
    intake.add_argument('--tag', action='append', default=[])
    intake.add_argument('--metadata', type=Path, help='Provenance JSON; otherwise retain explicit license/credit fields')
    intake.add_argument('--license', default=None)
    intake.add_argument('--attribution', default=None)
    intake.add_argument('--url', default=None)
    intake.add_argument('--need', type=int)
    for p in (intake, commands.add_parser('link', help='Record a song/goal reference without moving audio')):
        if p is not intake:
            p.add_argument('id')
        p.add_argument('--song')
        p.add_argument('--role', default='reference')
        p.add_argument('--goal', default='')
        p.add_argument('--note', default='')
    find = commands.add_parser('search', help='Search titles, provenance, tags, roles and goals')
    find.add_argument('query', nargs='?', default='')
    find.add_argument('--tag')
    find.add_argument('--song')
    find.add_argument('--limit', type=int, default=50)
    detail = commands.add_parser('show')
    detail.add_argument('id')
    tag = commands.add_parser('tag')
    tag.add_argument('id')
    tag.add_argument('tags', nargs='+')
    ingest = commands.add_parser('scan', help='Incrementally import EPRS source sidecars; originals stay in place')
    ingest.add_argument('--workspace', type=Path, action='append', default=[])
    need = commands.add_parser('need', help='Remember a sound to find or record later')
    need.add_argument('description')
    need.add_argument('--song')
    need.add_argument('--goal', default='')
    needs = commands.add_parser('needs')
    needs.add_argument('--all', action='store_true')
    fulfill = commands.add_parser('fulfill')
    fulfill.add_argument('need', type=int)
    fulfill.add_argument('id')
    commands.add_parser('export', help='Print all metadata as JSON; includes private provenance')
    commands.add_parser('check', help='Verify all immutable library objects against their IDs')


def run(args):
    root = args.root.resolve()
    command = args.library_command
    if command == 'add':
        metadata = json.loads(args.metadata.read_text()) if args.metadata else {'license_code': args.license, 'attribution': args.attribution, 'url': args.url}
        return add(root, args.source, title=args.title, tags=args.tag, provenance=metadata,
                   song=args.song, role=args.role, goal=args.goal, note=args.note, need=args.need)
    if command == 'search':
        return search(root, args.query, args.tag, args.song, args.limit)
    if command == 'show':
        return show(root, args.id)
    if command == 'scan':
        return scan(root, args.workspace)
    if command == 'export':
        with database(root) as (db, _):
            ids = [x[0] for x in db.execute('SELECT id FROM sounds ORDER BY id')]
            needs = [dict(x) for x in db.execute('SELECT * FROM needs ORDER BY id')]
        sounds = [show(root, sid) for sid in ids]
        for sound in sounds:
            sound.pop('file')  # canonical object paths remain library-relative
        return {'schema': 'eprs.library-export/v1', 'sounds': sounds, 'needs': needs}
    with database(root) as (db, directory):
        if command == 'check':
            errors = []
            rows = db.execute('SELECT id,path FROM sounds').fetchall()
            for row in rows:
                path = directory / row['path']
                if not path.is_file() or sha256(path) != row['id']:
                    errors.append(dict(row))
            return {'checked': len(rows), 'errors': errors}
        if command == 'need':
            if not args.description.strip():
                raise ValueError('Need description cannot be empty')
            key = song_key(root, args.song)
            cursor = db.execute('INSERT INTO needs(description,song,goal,created_at) VALUES (?,?,?,?)',
                                (args.description.strip(), key, args.goal, utc_now()))
            return {'need': cursor.lastrowid, 'status': 'open'}
        if command == 'needs':
            return [dict(x) for x in db.execute('SELECT * FROM needs WHERE sound_id IS NULL OR ? ORDER BY id', (args.all,))]
        require_sound(db, args.id)
        if command == 'fulfill':
            cursor = db.execute('UPDATE needs SET sound_id=? WHERE id=? AND (sound_id IS NULL OR sound_id=?)',
                                (args.id, args.need, args.id))
            if not cursor.rowcount:
                raise ValueError('Need missing or already fulfilled with another sound')
        elif command == 'tag':
            db.executemany('INSERT OR IGNORE INTO tags VALUES (?,?)', [(args.id,t.strip().casefold()) for t in args.tags if t.strip()])
        elif command == 'link':
            key = song_key(root, args.song)
            if not key and not args.goal.strip():
                raise ValueError('Link requires a song or goal')
            db.execute('INSERT OR IGNORE INTO links VALUES (?,?,?,?,?)', (args.id,key,args.role,args.goal,args.note))
        return {'id': args.id, 'action': command}
