import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from database import Database
from barcodes import validate_code, codewords, svg_barcode, ensure_order_code, find_order, render_label, PATTERNS

class BarcodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Database(Path(self.tmp.name)/'db.sqlite')
        self.order=self.db.save('Catalog',{'surname':'Секретное ФИО','phone':'PRIVATE_PHONE','brand':'Brand','model':'X'})
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def test_known_checksum(self):
        self.assertEqual(codewords('ABC'),[104,33,34,35,1,106])
    def test_numeric_checksum(self):
        self.assertEqual(codewords('123456'),[104,17,18,19,20,21,22,16,106])
    def test_pattern_widths(self):
        self.assertEqual(len(PATTERNS),107)
        self.assertTrue(all(sum(map(int,p))==11 for p in PATTERNS[:-1]))
        self.assertEqual(sum(map(int,PATTERNS[-1])),13)
    def test_invalid_inputs(self):
        for v in ('','A'*49,' ABC','ABC ','Я','A\nB','A\x7f',None,12):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):validate_code(v)
    def test_printable_ascii(self):
        self.assertEqual(validate_code('A !~09'),'A !~09')
    def test_max_length(self):
        self.assertEqual(len(codewords('A'*48)),51)
    def test_svg_parse(self):
        doc=ET.fromstring(svg_barcode('ABC'))
        self.assertEqual(doc.attrib['viewBox'],'0 0 88 60')
        self.assertEqual(len(doc.findall('.//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect')),19)
    def test_svg_escaping(self):
        doc=ET.fromstring(svg_barcode('<&"'))
        self.assertEqual(doc.attrib['aria-label'],'<&"')
    def test_assign(self):
        value=ensure_order_code(self.db,self.order)
        self.assertEqual(value,'SC-00000001')
        self.assertEqual(self.db.get('Catalog',self.order)['Barcode'],value)
        self.assertEqual(find_order(self.db,value)['id'],self.order)
    def test_idempotent(self):
        a=ensure_order_code(self.db,self.order);count=len(self.db.history(self.order))
        self.assertEqual(ensure_order_code(self.db,self.order),a)
        self.assertEqual(len(self.db.history(self.order)),count)
    def test_existing_preserved(self):
        self.db.save('Catalog',{'Barcode':'CUSTOM-17'},self.order)
        self.assertEqual(ensure_order_code(self.db,self.order),'CUSTOM-17')
    def test_collision(self):
        self.db.save('Catalog',{'Barcode':'SC-00000001'})
        self.assertEqual(ensure_order_code(self.db,self.order),'SC-00000001-1')
    def test_duplicate_detection(self):
        self.db.save('Catalog',{'Barcode':'DUP'},self.order)
        self.db.save('Catalog',{'Barcode':'DUP'})
        with self.assertRaises(ValueError):ensure_order_code(self.db,self.order)
        with self.assertRaises(ValueError):find_order(self.db,'DUP')
    def test_find_missing(self):
        with self.assertRaises(ValueError):find_order(self.db,'MISSING')
    def test_lookup_exact(self):
        self.db.save('Catalog',{'Barcode':'Exact'},self.order)
        with self.assertRaises(ValueError):find_order(self.db,'exact')
    def test_archived_lookup(self):
        value=ensure_order_code(self.db,self.order);self.db.archive(self.order)
        self.assertEqual(find_order(self.db,value)['id'],self.order)
    def test_invalid_legacy_not_overwritten(self):
        self.db.save('Catalog',{'Barcode':'КОД'},self.order)
        with self.assertRaises(ValueError):ensure_order_code(self.db,self.order)
        self.assertEqual(self.db.get('Catalog',self.order)['Barcode'],'КОД')
    def test_rollback(self):
        with patch.object(self.db,'audit',side_effect=RuntimeError('fail')):
            with self.assertRaises(RuntimeError):ensure_order_code(self.db,self.order)
        self.assertFalse(self.db.get('Catalog',self.order)['Barcode'])
    def test_missing_order(self):
        with self.assertRaises(ValueError):ensure_order_code(self.db,9999)
    def test_label_private_and_escaped(self):
        self.db.save('Catalog',{'model':'<script>alert(1)</script>'},self.order)
        content=render_label(self.db,self.order)
        self.assertNotIn('Секретное ФИО',content);self.assertNotIn('PRIVATE_PHONE',content)
        self.assertNotIn('<script>',content);self.assertIn('&lt;script&gt;',content)
        self.assertIn('<svg',content);self.assertNotIn('src="http',content)
    def test_backup_and_import(self):
        value=ensure_order_code(self.db,self.order)
        backup=Path(self.tmp.name)/'backup.sqlite';self.db.backup(backup)
        target=Path(self.tmp.name)/'import.sqlite';Database.import_copy(backup,target)
        copied=Database(target)
        try:self.assertEqual(find_order(copied,value)['id'],self.order)
        finally:copied.close()
    def test_audit_written(self):
        value=ensure_order_code(self.db,self.order)
        rows=self.db.history(self.order)
        self.assertTrue(any(r['WHAT']=='Назначение штрихкода' and r['FULLWHAT']==value for r in rows))

if __name__=='__main__':unittest.main()
