import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from database import Database
from photos import add_photo, list_photos, get_photo, export_photo, remove_photo, image_kind

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j13sAAAAASUVORK5CYII=')
class Stage4Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.home=Path(self.tmp.name)
        self.db=Database(self.home/'test.sqlite');self.order=self.db.save('Catalog',{'surname':'Тест'})
        self.source=self.home/'фото.png';self.source.write_bytes(PNG)
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def add(self):return add_photo(self.db,self.order,self.source)
    def test_add_and_read(self):
        i=self.add();r=get_photo(self.db,self.order,i)
        self.assertEqual(r['content'],PNG);self.assertEqual(r['original_name'],'фото.png')
        self.assertNotIn('content',list_photos(self.db,self.order)[0])
    def test_duplicate_rejected(self):
        self.add()
        with self.assertRaises(ValueError):self.add()
        self.assertEqual(len(list_photos(self.db,self.order)),1)
    def test_different_orders(self):
        self.add();other=self.db.save('Catalog',{'surname':'Другой'})
        add_photo(self.db,other,self.source);self.assertEqual(len(list_photos(self.db,other)),1)
    def test_unknown_order(self):
        with self.assertRaises(ValueError):add_photo(self.db,9999,self.source)
        self.assertEqual(self.db.c.execute('SELECT count(*) FROM PyOrderPhotos').fetchone()[0],0)
    def test_empty_file(self):
        self.source.write_bytes(b'')
        with self.assertRaises(ValueError):self.add()
    def test_wrong_signature(self):
        self.source.write_text('<html>not an image</html>')
        with self.assertRaises(ValueError):self.add()
    def test_limit(self):
        with patch('photos.MAX_IMAGE_BYTES',5):
            with self.assertRaises(ValueError):self.add()
    def test_signature_not_extension(self):
        self.source=self.source.rename(self.home/'photo.dat');i=self.add()
        self.assertEqual(get_photo(self.db,self.order,i)['kind'],'png')
    def test_supported_signatures(self):
        for data,kind in [(PNG,'png'),(b'GIF89a123','gif'),(b'BM123','bmp'),(b'\xff\xd8\xff123','jpg')]:
            self.assertEqual(image_kind(data),kind)
    def test_remove_and_history(self):
        i=self.add();remove_photo(self.db,self.order,i)
        self.assertEqual(list_photos(self.db,self.order),[])
        self.assertIn('Удаление фотографии',[r['WHAT'] for r in self.db.history(self.order)])
    def test_archive_restore_preserves_photo_and_history(self):
        i=self.add();self.db.archive(self.order)
        self.assertEqual(self.db.rows('Catalog'),[])
        self.assertEqual(self.db.rows('Catalog',archived=True)[0]['id'],self.order)
        self.assertEqual(get_photo(self.db,self.order,i)['content'],PNG)
        self.db.restore(self.order)
        self.assertEqual(len(self.db.rows('Catalog')),1)
        self.assertEqual(self.db.rows('Catalog',archived=True),[])
    def test_archive_prevents_add_delete(self):
        i=self.add();self.db.archive(self.order)
        with self.assertRaises(ValueError):remove_photo(self.db,self.order,i)
        other=self.home/'other.png';other.write_bytes(PNG+b'x')
        with self.assertRaises(ValueError):add_photo(self.db,self.order,other)
    def test_other_order_access_rejected(self):
        i=self.add();other=self.db.save('Catalog',{'surname':'Другой'})
        with self.assertRaises(ValueError):get_photo(self.db,other,i)
        with self.assertRaises(ValueError):remove_photo(self.db,other,i)
    def test_export_exact_and_no_overwrite(self):
        i=self.add();target=self.home/'export.png';export_photo(self.db,self.order,i,target)
        self.assertEqual(target.read_bytes(),PNG)
        with self.assertRaises(ValueError):export_photo(self.db,self.order,i,target)
        self.assertEqual(target.read_bytes(),PNG)
    def test_export_database_guard(self):
        i=self.add()
        with self.assertRaises(ValueError):export_photo(self.db,self.order,i,self.db.path,overwrite=True)
        self.assertEqual(self.db.c.execute('PRAGMA quick_check').fetchone()[0],'ok')
    def test_integrity(self):
        i=self.add();self.db.c.execute('UPDATE PyOrderPhotos SET content=? WHERE id=?',(b'bad',i));self.db.c.commit()
        with self.assertRaises(ValueError):get_photo(self.db,self.order,i)
    def test_backup_includes_photos(self):
        i=self.add();target=self.home/'backup.sqlite';self.db.backup(target)
        other=Database(target)
        try:self.assertEqual(get_photo(other,self.order,i)['content'],PNG)
        finally:other.close()
    def test_import_includes_photos_and_source_unchanged(self):
        i=self.add();before=self.db.path.read_bytes();target=self.home/'import.sqlite'
        Database.import_copy(self.db.path,target);other=Database(target)
        try:self.assertEqual(get_photo(other,self.order,i)['content'],PNG)
        finally:other.close()
        self.assertEqual(self.db.path.read_bytes(),before)
    def test_transaction_rollback_on_audit_failure(self):
        with patch.object(self.db,'audit',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):self.add()
        self.assertEqual(list_photos(self.db,self.order),[])
    def test_source_can_be_removed(self):
        i=self.add();self.source.unlink();self.assertEqual(get_photo(self.db,self.order,i)['content'],PNG)
    def test_reopen_migration_idempotent(self):
        i=self.add();self.db.close();self.db=Database(self.home/'test.sqlite')
        self.assertEqual(get_photo(self.db,self.order,i)['content'],PNG)
    def test_archived_search_filter(self):
        self.db.archive(self.order)
        self.assertEqual(len(self.db.rows('Catalog','Тест','Принят',archived=True)),1)
        self.assertEqual(self.db.rows('Catalog','Нет',archived=True),[])
if __name__=='__main__':unittest.main()
