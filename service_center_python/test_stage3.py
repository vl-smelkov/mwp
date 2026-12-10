import unittest,tempfile,json,re
from pathlib import Path
from database import Database
from configuration import load_config,save_config,resolve_database
from printing import render_act,KINDS,TOKEN

class Stage3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.home=Path(self.tmp.name)
        self.db=Database(self.home/'work.sqlite')
        self.order=self.db.save('Catalog',dict(surname='Тестовый клиент',phone='123',
            WhatRemont='Телефон',brand='Тест',model='Модель',polomka='Не включается',
            Data_priema='10-12-2026',Data_vidachi='11-12-2026',Predoplata='100,25',
            okonchatelnaya_stoimost_remonta='500,75',Skidka='50',predvaritelnaya_stoimost='600',
            vipolnenie_raboti='Замена дисплея',Garanty='30 дней',Status_remonta='Готов'))
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def test_all_four_templates(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                text=render_act(self.db,self.order,kind,{'firm_name':'Мастерская'})
                self.assertIn('Тестовый клиент',text);self.assertIn('Мастерская',text)
                self.assertFalse(TOKEN.findall(text));self.assertIn('window.print()',text)
    def test_decimal_amount_and_no_second_discount(self):
        text=render_act(self.db,self.order,'release')
        self.assertIn('К оплате: 400.50',text);self.assertNotIn('К оплате: 350.50',text)
    def test_html_escape(self):
        self.db.save('Catalog',{'polomka':'<script>alert(1)</script>'},self.order)
        text=render_act(self.db,self.order,'intake',{'firm_name':'<img src=x onerror=1>'})
        self.assertNotIn('<script>',text);self.assertNotIn('<img src=x',text)
        self.assertIn('&lt;script&gt;',text)
    def test_user_text_not_treated_as_template(self):
        self.db.save('Catalog',{'polomka':'FIOPRINT'},self.order)
        self.assertIn('FIOPRINT',render_act(self.db,self.order,'intake'))
    def test_linked_client(self):
        client=self.db.save('ClientsMap',{'FIO':'Клиент из справочника','Phone':'999','Adress':'Адрес'})
        self.db.save('Catalog',{'ClientId':str(client)},self.order)
        self.assertIn('Клиент из справочника',render_act(self.db,self.order,'intake'))
    def test_missing_client_fallback(self):
        self.db.save('Catalog',{'ClientId':'9999'},self.order)
        self.assertIn('Тестовый клиент',render_act(self.db,self.order,'intake'))
    def test_print_is_read_only(self):
        before=self.db.c.total_changes
        for kind in KINDS:render_act(self.db,self.order,kind)
        self.assertEqual(before,self.db.c.total_changes)
    def test_config_roundtrip(self):
        data={'active_database':str(self.db.path),'firm_name':'Мастерская','intake_terms':'Две\nстроки'}
        save_config(self.home,data);self.assertEqual(load_config(self.home),data)
        self.assertEqual(resolve_database(self.home,load_config(self.home)),self.db.path.resolve())
        self.assertEqual(list(self.home.glob('settings_*.tmp')),[])
    def test_missing_saved_database_not_created(self):
        missing=self.home/'missing.sqlite'
        with self.assertRaises(ValueError):resolve_database(self.home,{'active_database':str(missing)})
        self.assertFalse(missing.exists())
    def test_invalid_config(self):
        (self.home/'settings.json').write_text('[]')
        with self.assertRaises(ValueError):load_config(self.home)
    def test_default_config(self):
        self.assertEqual(load_config(self.home),{})
        self.assertEqual(resolve_database(self.home,{}),self.home/'service.sqlite')
    def test_unknown_kind(self):
        with self.assertRaises(ValueError):render_act(self.db,self.order,'../other')
    def test_invalid_money_rejected(self):
        self.db.c.execute('UPDATE Catalog SET Predoplata=? WHERE id=?',('NaN',self.order));self.db.c.commit()
        with self.assertRaises(ValueError):render_act(self.db,self.order,'release')

if __name__=='__main__':unittest.main()

class OfflineTemplateTests(unittest.TestCase):
    def test_templates_have_embedded_css_and_no_external_resources(self):
        from pathlib import Path
        import re
        for path in (Path(__file__).parent / 'templates').glob('*.html'):
            text = path.read_text(encoding='utf-8')
            self.assertNotRegex(text, r'(?:src|href)\s*=')
            self.assertIn('border-collapse', text)
