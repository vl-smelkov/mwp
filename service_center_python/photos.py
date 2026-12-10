"""Фотографии заказа: содержимое хранится внутри SQLite, без внешних путей."""
import hashlib
import os
from pathlib import Path
import tempfile
from database import now

MAX_IMAGE_BYTES = 20 * 1024 * 1024


def image_kind(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'jpg'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    if data.startswith(b'BM'):
        return 'bmp'
    raise ValueError('Разрешены изображения PNG, JPEG, GIF и BMP. Формат определяется по сигнатуре файла.')


def initialize(db):
    db.c.execute("""CREATE TABLE IF NOT EXISTS PyOrderPhotos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        original_name TEXT NOT NULL,
        kind TEXT NOT NULL,
        byte_count INTEGER NOT NULL,
        sha256 TEXT NOT NULL,
        created_at TEXT NOT NULL,
        content BLOB NOT NULL,
        UNIQUE(order_id, sha256))""")
    db.c.execute('CREATE INDEX IF NOT EXISTS PyOrderPhotos_order ON PyOrderPhotos(order_id)')
    db.c.commit()


def add_photo(db, order_id, source):
    source = Path(source)
    with source.open('rb') as stream:
        data = stream.read(MAX_IMAGE_BYTES + 1)
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError('Фото должно быть непустым и размером не более 20 МиБ')
    kind = image_kind(data)
    digest = hashlib.sha256(data).hexdigest()
    with db.transaction():
        order = db.get('Catalog', order_id)
        if str(order.get('Deleted') or '') in ('1', 'True', 'true'):
            raise ValueError('Сначала восстановите заказ из архива')
        if db.c.execute('SELECT 1 FROM PyOrderPhotos WHERE order_id=? AND sha256=?', (order_id, digest)).fetchone():
            raise ValueError('Это фото уже прикреплено к заказу')
        ident = db.c.execute('INSERT INTO PyOrderPhotos(order_id,original_name,kind,byte_count,sha256,created_at,content) VALUES(?,?,?,?,?,?,?)',
            (order_id, source.name, kind, len(data), digest, now(), data)).lastrowid
        db.audit('Добавление фотографии', 'Фото №' + str(ident) + ': ' + source.name, order_id)
    return ident


def list_photos(db, order_id):
    db.get('Catalog', order_id)
    return [dict(r) for r in db.c.execute('SELECT id,order_id,original_name,kind,byte_count,sha256,created_at FROM PyOrderPhotos WHERE order_id=? ORDER BY id', (order_id,))]


def get_photo(db, order_id, photo_id):
    db.get('Catalog', order_id)
    row = db.c.execute('SELECT * FROM PyOrderPhotos WHERE id=? AND order_id=?', (photo_id, order_id)).fetchone()
    if row is None:
        raise ValueError('Фото не найдено в этом заказе')
    result = dict(row)
    if len(result['content']) != result['byte_count'] or hashlib.sha256(result['content']).hexdigest() != result['sha256']:
        raise ValueError('Нарушена целостность фотографии; восстановите резервную копию')
    return result


def export_photo(db, order_id, photo_id, target, overwrite=False):
    row = get_photo(db, order_id, photo_id)
    target = Path(target).resolve()
    if target == db.path.resolve():
        raise ValueError('Нельзя заменять рабочую базу фотографией')
    if target.exists() and not overwrite:
        raise ValueError('Файл назначения уже существует')
    fd, tmp = tempfile.mkstemp(prefix='.photo_', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(row['content'])
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(tmp, target)
        else:
            # Режим xb не перезаписывает даже конкурентно созданный файл.
            with target.open('xb') as output:
                try:
                    output.write(row['content']); output.flush(); os.fsync(output.fileno())
                except Exception:
                    output.close(); target.unlink(missing_ok=True); raise
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return target


def remove_photo(db, order_id, photo_id):
    with db.transaction():
        row = get_photo(db, order_id, photo_id)
        order = db.get('Catalog', order_id)
        if str(order.get('Deleted') or '') in ('1', 'True', 'true'):
            raise ValueError('Сначала восстановите заказ из архива')
        db.c.execute('DELETE FROM PyOrderPhotos WHERE id=? AND order_id=?', (photo_id, order_id))
        db.audit('Удаление фотографии', 'Фото №' + str(photo_id) + ': ' + row['original_name'], order_id)
