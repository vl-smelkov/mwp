"""Четыре HTML-акта на основе шаблонов исходного C#-проекта."""
import html, re
from pathlib import Path
from database import number, amount
from configuration import DEFAULTS
ROOT = Path(__file__).resolve().parent
KINDS = {'intake':'Акт приёма', 'release':'Акт выдачи',
         'warranty_intake':'Гарантийный приём', 'warranty_release':'Гарантийная выдача'}
TOKEN = re.compile(r'\b[A-Z][A-Z0-9_]*(?:PRINT|PIRNT)\b')

def escape(value):
    return html.escape(str(value if value is not None else '')).replace('\n','<br>')

def render_act(db, order_id, kind, settings=None):
    if kind not in KINDS:
        raise ValueError('Неизвестный тип акта')
    row = db.get('Catalog', order_id)
    opts = dict(DEFAULTS); opts.update(settings or {})
    client = {}
    if row.get('ClientId'):
        try: client = db.get('ClientsMap', row['ClientId'])
        except ValueError: pass
    def field(name): return row.get(name) or ''
    def money(value): return amount(value) + ' ' + str(opts['currency'])
    values = {
        'NUMZAKAZPRINT': str(order_id), 'DATAPRIEMAPRINT': field('Data_priema'),
        'DATAVIDACHIPRINT': field('Data_vidachi'),
        'FIOPRINT': client.get('FIO') or field('surname'),
        'PHONEPRINT': client.get('Phone') or field('phone'),
        'ADRESSCLIENTAIFNOTNULLPRINT': client.get('Adress') or field('Adress') or 'Не указан',
        'TYPEUSTRPRINT': ' '.join(str(field(k)) for k in ('WhatRemont','brand','model') if field(k)),
        'SERIALNPIRNT': field('SerialNumber'), 'KOMPLEKTNOSTPRINT': field('komplektonst'),
        'VNESHVIPRINT': field('sostoyanie'), 'NEISPRAVNOSTPRINT': field('polomka'),
        'GARANTYPRINT': field('Garanty'), 'VIPRABOTPRINT': field('vipolnenie_raboti'),
        'FIRMNAMEPRINT': opts['firm_name'], 'FIRMTELPRINT': opts['firm_phone'],
        'DANNIEOFIRMEPRINT': opts['company_info'], 'URDANNIEPRINT': opts['legal_info'],
        'DOGOVORPRIEMPRINT': opts['intake_terms'], 'DOGOVORVIDACHAPRINT': opts['release_terms'],
    }
    if kind == 'intake':
        values['PREDOPLATAPRINT'] = money(field('Predoplata'))
        values['PREDSTOIMOSTPRINT'] = money(field('predvaritelnaya_stoimost')) if field('predvaritelnaya_stoimost') else 'Не оговорена'
    if kind == 'release':
        advance = number(field('Predoplata'))
        final = number(field('okonchatelnaya_stoimost_remonta'))
        discount = number(field('Skidka'))
        values['SKIDKAPRINT'] = ('Скидка: ' + money(discount)) if discount else ''
        # Как в исходном Printing_AKT_VIDACHI.cs: итог уже учитывает скидку.
        # Вычитается только предоплата. Decimal поддерживает копейки.
        values['PRICEFULLPRINT'] = 'Сумма предоплаты: ' + money(advance) + '\nК оплате: ' + money(final - advance)
    template = (ROOT / 'templates' / (kind + '.html')).read_text(encoding='utf-8')
    missing = set(TOKEN.findall(template)) - set(values)
    if missing:
        raise ValueError('Неизвестные поля шаблона: ' + ', '.join(sorted(missing)))
    return TOKEN.sub(lambda m: escape(values[m.group(0)]), template)
