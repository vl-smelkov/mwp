import unittest,tempfile,sqlite3,hashlib
from pathlib import Path
from database import Database,number

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.db=Database(self.base/'test.sqlite')
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def order(self,**kw):
        return self.db.save('Catalog',dict(surname='Иванов',phone='+70000000000',Status_remonta='Принят',Zatrati='0',**kw))
    def part(self):
        return self.db.save('Stock',{'Naimenovanie':'Экран','CountOf':'5','Price':'10,50'})
    def test_schema(self):
        for t in ('Catalog','Stock','StockMap','ClientsMap','StatesMap','HistoryBD','Users','GroupDostup'):
            self.assertTrue(self.db.c.execute('PRAGMA table_info('+t+')').fetchall())
    def test_save_and_search(self):
        i=self.order();self.assertEqual(self.db.rows('Catalog','ИВАНОВ')[0]['id'],i)
        self.db.save('Catalog',{'model':"O'Brien"},i);self.assertEqual(self.db.get('Catalog',i)['model'],"O'Brien")
    def test_client(self):
        i=self.db.save('ClientsMap',{'FIO':'Тест','Phone':'123'});self.assertEqual(self.db.get('ClientsMap',i)['Phone'],'123')
    def test_status_history(self):
        i=self.order();self.db.save('Catalog',{'Status_remonta':'Выдан'},i)
        self.assertEqual(self.db.states(i)[0]['State'],'Выдан');self.assertGreaterEqual(len(self.db.history(i)),2)
    def test_parts(self):
        i=self.order();p=self.part();link=self.db.use_part(i,p,'2')
        self.assertEqual(number(self.db.get('Stock',p)['CountOf']),3)
        self.assertEqual(number(self.db.get('Catalog',i)['Zatrati']),21)
        self.db.return_part(link)
        self.assertEqual(number(self.db.get('Stock',p)['CountOf']),5)
        self.assertEqual(number(self.db.get('Catalog',i)['Zatrati']),0)
        self.assertEqual(self.db.parts(i),[])
    def test_overdraw_rollback(self):
        i=self.order();p=self.part()
        with self.assertRaises(ValueError):self.db.use_part(i,p,'6')
        self.assertEqual(number(self.db.get('Stock',p)['CountOf']),5)
        self.assertEqual(self.db.parts(i),[])
    def test_invalid_qty(self):
        i=self.order();p=self.part()
        for q in ('0','-1','NaN','Infinity','abc'):
            with self.assertRaises(ValueError):self.db.use_part(i,p,q)
    def test_archive(self):
        i=self.order();self.db.archive(i);self.assertEqual(self.db.rows('Catalog'),[])
        self.assertEqual(self.db.get('Catalog',i)['surname'],'Иванов')
    def test_backup(self):
        self.order();p=self.base/'backup.sqlite';self.db.backup(p)
        with sqlite3.connect(p) as c:self.assertEqual(c.execute('select count(*) from Catalog').fetchone()[0],1)
        with self.assertRaises(ValueError):self.db.backup(p)
    def test_import_does_not_touch_original(self):
        i=self.order();self.db.c.execute('ALTER TABLE Catalog ADD COLUMN CustomExtra TEXT');self.db.c.execute('UPDATE Catalog SET CustomExtra=? WHERE id=?',('extra',i));self.db.c.commit()
        before=hashlib.sha256(self.db.path.read_bytes()).hexdigest()
        target=self.base/'import.sqlite';Database.import_copy(self.db.path,target)
        self.assertEqual(before,hashlib.sha256(self.db.path.read_bytes()).hexdigest())
        imported=Database(target)
        self.assertEqual(imported.get('Catalog',i)['CustomExtra'],'extra');imported.close()
    def test_reject_wrong_database(self):
        src=self.base/'wrong.sqlite'
        with sqlite3.connect(src) as c:c.execute('create table example(id integer)')
        with self.assertRaises(ValueError):Database.import_copy(src,self.base/'bad.sqlite')
        self.assertFalse((self.base/'bad.sqlite').exists())
    def test_no_overwrite_import(self):
        self.order()
        with self.assertRaises(ValueError):Database.import_copy(self.db.path,self.db.path)

if __name__=='__main__':unittest.main(verbosity=2)
