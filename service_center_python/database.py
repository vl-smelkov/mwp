"""SQLite-совместимый слой MyWork2. Только локальная работа с копией базы."""
import sqlite3, json, shutil, tempfile, os
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation
from contextlib import contextmanager, closing

ROOT = Path(__file__).resolve().parent

def now():
    return datetime.now().strftime('%d-%m-%Y %H:%M:%S')

def number(value):
    try:
        d = Decimal(str(value or '0').replace(' ', '').replace('\xa0', '').replace(',', '.'))
    except InvalidOperation:
        raise ValueError('Некорректное число: ' + str(value))
    if not d.is_finite():
        raise ValueError('Число должно быть конечным')
    return d

def amount(value):
    return format(number(value), 'f')

class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.c = sqlite3.connect(str(self.path))
        self.c.row_factory = sqlite3.Row
        self.c.execute('PRAGMA busy_timeout=5000')
        schema = (ROOT / 'schema.sql').read_text(encoding='utf-8')
        try:
            for statement in schema.split(';'):
                if statement.strip():
                    self.c.execute(statement.replace('CREATE TABLE ', 'CREATE TABLE IF NOT EXISTS ', 1))
            reference = sqlite3.connect(':memory:')
            reference.executescript(schema)
            for table in ('Catalog','Stock','StockMap','HistoryBD','GroupDostup','ClientsMap','Users','StatesMap'):
                existing = {r[1] for r in self.c.execute('PRAGMA table_info("'+table+'")')}
                for col in reference.execute('PRAGMA table_info("'+table+'")'):
                    if col[1] not in existing:
                        if col[1] == 'id':
                            raise ValueError('Несовместимая таблица ' + table)
                        self.c.execute('ALTER TABLE "'+table+'" ADD COLUMN "'+col[1]+'" TEXT')
            reference.close()
            self.c.commit()
            from photos import initialize
            initialize(self)
        except Exception:
            self.c.rollback(); self.c.close(); raise

    def close(self):
        self.c.close()

    @contextmanager
    def transaction(self):
        self.c.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.c.commit()
        except Exception:
            self.c.rollback()
            raise

    def columns(self, table):
        if table not in ('Catalog', 'Stock', 'ClientsMap'):
            raise ValueError('Недопустимая таблица')
        return [r[1] for r in self.c.execute('PRAGMA table_info("'+table+'")') if r[1] != 'id']

    def get(self, table, ident):
        self.columns(table)
        r = self.c.execute('SELECT * FROM "'+table+'" WHERE id=?', (ident,)).fetchone()
        if not r:
            raise ValueError('Запись не найдена')
        return dict(r)

    def audit(self, what, detail, order_id='', actor='Локальный оператор'):
        self.c.execute('INSERT INTO HistoryBD(WHO,WHAT,FULLWHAT,DATA,IDINCATALOG) VALUES(?,?,?,?,?)',
                       (actor, what, detail, now(), str(order_id)))

    def save(self, table, values, ident=None):
        allowed = set(self.columns(table))
        if set(values) - allowed:
            raise ValueError('Неизвестные поля')
        values = {k: str(v if v is not None else '') for k,v in values.items()}
        money = {'Catalog': ['Predoplata','Zatrati','Skidka','okonchatelnaya_stoimost_remonta','predvaritelnaya_stoimost'],
                 'Stock': ['CountOf','Price']}.get(table, [])
        for k in money:
            if k in values and values[k].strip():
                if number(values[k]) < 0:
                    raise ValueError('Отрицательное значение: '+k)
                values[k] = amount(values[k])
        if table == 'Catalog' and not ident:
            values.setdefault('Data_priema', now())
            values.setdefault('Status_remonta', 'Принят')
            values.setdefault('Deleted', '0')
        with self.transaction():
            old = self.get(table, ident) if ident else {}
            if ident:
                if not values:
                    return ident
                self.c.execute('UPDATE "'+table+'" SET '+','.join('"'+k+'"=?' for k in values)+' WHERE id=?',
                               (*values.values(), ident))
            else:
                if not values:
                    raise ValueError('Нет данных')
                ident = self.c.execute('INSERT INTO "'+table+'" ('+','.join('"'+k+'"' for k in values)+') VALUES ('+
                                       ','.join('?' for _ in values)+')', tuple(values.values())).lastrowid
            self.audit('Сохранение '+table, json.dumps({'id':ident,'before':old,'changes':values}, ensure_ascii=False),
                       ident if table == 'Catalog' else '')
            if table == 'Catalog' and values.get('Status_remonta') and values['Status_remonta'] != old.get('Status_remonta'):
                self.c.execute('INSERT INTO StatesMap(clientId,State,date) VALUES(?,?,?)',
                               (str(ident),values['Status_remonta'],now()))
        return ident

    def rows(self, table, query='', status='', archived=False):
        self.columns(table)
        sql = 'SELECT * FROM "'+table+'" WHERE 1=1'
        args = []
        if table == 'Catalog':
            sql += (" AND COALESCE(CAST(Deleted AS TEXT),'') IN ('1','True','true')" if archived else
                    " AND COALESCE(CAST(Deleted AS TEXT),'') NOT IN ('1','True','true')")
        if status and table == 'Catalog':
            sql += ' AND Status_remonta=?'; args.append(status)
        rows = [dict(r) for r in self.c.execute(sql+' ORDER BY id DESC',args)]
        if query:
            rows = [r for r in rows if query.casefold() in ' '.join(str(v or '') for v in r.values()).casefold()]
        return rows

    def archive(self, order_id):
        self.save('Catalog', {'Deleted':'1'}, order_id)

    def restore(self, order_id):
        self.save('Catalog', {'Deleted':'0'}, order_id)

    def use_part(self, order_id, part_id, qty):
        qty = number(qty)
        if qty <= 0:
            raise ValueError('Количество должно быть больше нуля')
        with self.transaction():
            order = self.get('Catalog', order_id)
            if str(order.get('Deleted') or '') in ('1','True','true'):
                raise ValueError('Заказ находится в архиве')
            part = self.get('Stock', part_id)
            available, price = number(part['CountOf']), number(part['Price'])
            if price < 0 or qty > available:
                raise ValueError('Недостаточно запчастей или некорректная цена')
            self.c.execute('UPDATE Stock SET CountOf=? WHERE id=?', (amount(available-qty),part_id))
            ident = self.c.execute('INSERT INTO StockMap(clientId,ZIPId,countOfZIP,priceOfZIP) VALUES(?,?,?,?)',
                                  (str(order_id),str(part_id),amount(qty),amount(price))).lastrowid
            self.c.execute('UPDATE Catalog SET Zatrati=? WHERE id=?', (amount(number(order['Zatrati'])+qty*price),order_id))
            self.audit('Установка запчасти',json.dumps({'part':part_id,'qty':amount(qty),'price':amount(price)},ensure_ascii=False),order_id)
        return ident

    def return_part(self, map_id):
        with self.transaction():
            link = self.c.execute('SELECT * FROM StockMap WHERE id=?',(map_id,)).fetchone()
            if not link:
                raise ValueError('Установка не найдена или уже отменена')
            part = self.get('Stock',link['ZIPId']); order = self.get('Catalog',link['clientId'])
            qty, price = number(link['countOfZIP']), number(link['priceOfZIP'])
            cost = number(order['Zatrati'])-qty*price
            if qty <= 0 or price < 0 or cost < 0:
                raise ValueError('Несогласованные данные. Проверьте затраты заказа и установку.')
            self.c.execute('UPDATE Stock SET CountOf=? WHERE id=?',(amount(number(part['CountOf'])+qty),part['id']))
            self.c.execute('UPDATE Catalog SET Zatrati=? WHERE id=?',(amount(cost),order['id']))
            self.c.execute('DELETE FROM StockMap WHERE id=?',(map_id,))
            self.audit('Возврат запчасти',json.dumps(dict(link),ensure_ascii=False),order['id'])

    def parts(self, order_id):
        return [dict(r) for r in self.c.execute('SELECT m.*,s.Naimenovanie FROM StockMap m LEFT JOIN Stock s ON CAST(s.id AS TEXT)=m.ZIPId WHERE m.clientId=? ORDER BY m.id DESC',(str(order_id),))]

    def history(self, order_id):
        return [dict(r) for r in self.c.execute('SELECT * FROM HistoryBD WHERE IDINCATALOG=? ORDER BY id DESC',(str(order_id),))]

    def states(self, order_id):
        return [dict(r) for r in self.c.execute('SELECT * FROM StatesMap WHERE clientId=? ORDER BY id DESC',(str(order_id),))]

    def backup(self, target):
        target = Path(target)
        if target.resolve() == self.path.resolve():
            raise ValueError('Нельзя перезаписать открытую базу')
        if target.exists():
            raise ValueError('Файл уже существует. Выберите новое имя')
        with closing(sqlite3.connect(str(target))) as dest:
            self.c.backup(dest)

    @staticmethod
    def import_copy(source, target):
        source, target = Path(source).resolve(), Path(target).resolve()
        if source == target or target.exists():
            raise ValueError('Выберите новый файл назначения; оригинал не изменяется')
        target.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src:
            if src.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Повреждённая SQLite-база')
            cols = {r[1] for r in src.execute('PRAGMA table_info(Catalog)')}
            if not {'id','surname','phone','Status_remonta'}.issubset(cols):
                raise ValueError('Это не база MyWork2')
            fd, tmp = tempfile.mkstemp(suffix='.sqlite',dir=str(target.parent)); os.close(fd)
            try:
                with closing(sqlite3.connect(tmp)) as dest:
                    src.backup(dest)
                test = Database(tmp); test.close()
                os.replace(tmp,target)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        return target
