"""Display helpers only: no database writes or status normalization."""
from datetime import datetime

STATUS_GROUPS = (
    ('Текущие', None), ('Диагностика', ('Диагностика',)),
    ('Согласование с клиентом', ('Согласование с клиентом',)),
    ('Согласовано', ('Согласовано',)),
    ('Принят в работу', ('Принят в работу', 'В работе', 'Принят')),
    ('Ждёт запчасть', ('Ждёт запчасть', 'Ждет запчасть', 'Ожидает запчасти')),
    ('Готов', ('Готов', 'Готово')),
    ('Принят по гарантии', ('Принят по гарантии',)), ('Выдан', ('Выдан',)),
)
ORDER_COLUMNS = (
    ('id', '№', 60), ('Data_priema', 'Дата приёма', 80),
    ('surname', 'ФИО', 152), ('phone', 'Телефон', 90),
    ('AboutUs', 'Узнали о нас', 80), ('WhatRemont', 'Тип устройства', 170),
    ('model', 'Модель', 175), ('polomka', 'Неисправность', 385),
    ('Data_vidachi', 'Дата выдачи', 80), ('SerialNumber', 'Серийный номер', 65),
    ('sostoyanie', 'Состояние', 70), ('komplektonst', 'Комплектность', 65),
    ('brand', 'Бренд', 60), ('kommentarij', 'Комментарий', 80),
    ('predvaritelnaya_stoimost', 'Предв. стоимость', 60),
    ('Data_predoplaty', 'Дата предоплаты', 80), ('Predoplata', 'Предоплата', 60),
    ('Zatrati', 'Затраты', 60), ('okonchatelnaya_stoimost_remonta', 'Цена', 70),
    ('Status_remonta', 'Статус заказа', 150), ('master', 'Мастер', 120),
    ('vipolnenie_raboti', 'Выполненные работы', 250), ('Garanty', 'Гарантия', 110),
    ('Skidka', 'Скидка', 65), ('Adress', 'Адрес клиента', 160),
    ('AdressSC', 'Адрес СЦ', 140), ('DeviceColour', 'Цвет устройства', 100),
)


def text(value):
    return '' if value is None else str(value)


def filter_orders(rows, surname='', group='Текущие', exact_status='', ready=False):
    query = surname.strip().casefold()
    aliases = dict(STATUS_GROUPS).get(group)
    result = []
    for row in rows:
        status = text(row.get('Status_remonta')).strip()
        if query and query not in text(row.get('surname')).casefold():
            continue
        if aliases is not None and status not in aliases:
            continue
        if exact_status and status != exact_status:
            continue
        if ready and status not in ('Готов', 'Готово'):
            continue
        result.append(row)
    return result


def overdue_diagnostics(row, days=7, at=None):
    if text(row.get('Status_remonta')).strip() != 'Диагностика':
        return False
    for fmt in ('%d-%m-%Y %H:%M:%S', '%d-%m-%Y %H:%M', '%d-%m-%Y',
                '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            accepted = datetime.strptime(text(row.get('Data_priema')).strip(), fmt)
        except ValueError:
            continue
        return ((at or datetime.now()) - accepted).total_seconds() > days * 86400
    return False
