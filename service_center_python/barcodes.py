"""Code 128, набор B: автономная SVG-этикетка без сторонних библиотек."""
from html import escape
from database import now
PATTERNS = ('212222', '222122', '222221', '121223', '121322', '131222', '122213', '122312', '132212', '221213', '221312', '231212', '112232', '122132', '122231', '113222', '123122', '123221', '223211', '221132', '221231', '213212', '223112', '312131', '311222', '321122', '321221', '312212', '322112', '322211', '212123', '212321', '232121', '111323', '131123', '131321', '112313', '132113', '132311', '211313', '231113', '231311', '112133', '112331', '132131', '113123', '113321', '133121', '313121', '211331', '231131', '213113', '213311', '213131', '311123', '311321', '331121', '312113', '312311', '332111', '314111', '221411', '431111', '111224', '111422', '121124', '121421', '141122', '141221', '112214', '112412', '122114', '122411', '142112', '142211', '241211', '221114', '413111', '241112', '134111', '111242', '121142', '121241', '114212', '124112', '124211', '411212', '421112', '421211', '212141', '214121', '412121', '111143', '111341', '131141', '114113', '114311', '411113', '411311', '113141', '114131', '311141', '411131', '211412', '211214', '211232', '2331112')


def validate_code(value):
    if not isinstance(value, str):
        raise ValueError('Штрихкод должен быть строкой')
    if not 1 <= len(value) <= 48 or value != value.strip():
        raise ValueError('Нужно от 1 до 48 символов без пробелов по краям')
    if any(ord(c) < 32 or ord(c) > 126 for c in value):
        raise ValueError('Для Code 128 B разрешены латиница, цифры и печатные ASCII-символы')
    return value


def codewords(value):
    data = [104] + [ord(c)-32 for c in validate_code(value)]
    checksum = (104 + sum(i * n for i, n in enumerate(data[1:], 1))) % 103
    return data + [checksum, 106]


def svg_barcode(value):
    words = codewords(value)
    width = 20 + sum(sum(map(int, PATTERNS[w])) for w in words)
    x = 10
    bars = []
    for word in words:
        for i, thickness in enumerate(PATTERNS[word]):
            thickness = int(thickness)
            if i % 2 == 0:
                bars.append(f'<rect x="{x}" y="0" width="{thickness}" height="60"/>')
            x += thickness
    return (f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(value, quote=True)}" '
            f'viewBox="0 0 {width} 60" style="display:block;width:100%;height:20mm" '
            'shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/>'
            '<g fill="black">'+''.join(bars)+'</g></svg>')


def find_order(db, value):
    value = validate_code(value)
    rows = db.c.execute('SELECT * FROM Catalog WHERE Barcode=? ORDER BY id', (value,)).fetchall()
    if not rows:
        raise ValueError('Заказ с таким штрихкодом не найден')
    if len(rows) > 1:
        raise ValueError('В базе несколько заказов с этим штрихкодом. Исправьте дубликаты в карточках.')
    return dict(rows[0])


def ensure_order_code(db, order_id):
    with db.transaction():
        row = db.get('Catalog', order_id)
        value = row.get('Barcode')
        if value:
            value = validate_code(value)
            if db.c.execute('SELECT 1 FROM Catalog WHERE Barcode=? AND id<>?', (value, order_id)).fetchone():
                raise ValueError('Этот штрихкод повторяется у другого заказа. Исправьте поле «Штрихкод».')
            return value
        base = 'SC-' + str(order_id).zfill(8)
        value = base
        suffix = 0
        while db.c.execute('SELECT 1 FROM Catalog WHERE Barcode=?', (value,)).fetchone():
            suffix += 1
            value = base + '-' + str(suffix)
        validate_code(value)
        db.c.execute('UPDATE Catalog SET Barcode=? WHERE id=?', (value, order_id))
        db.audit('Назначение штрихкода', value, order_id)
        return value


def render_label(db, order_id):
    value = ensure_order_code(db, order_id)
    row = db.get('Catalog', order_id)
    device = ' '.join(str(row.get(k) or '') for k in ('WhatRemont', 'brand', 'model')).strip()
    return ('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Этикетка заказа №'
            + str(order_id) + '</title><style>'
            'body{font:12px Arial,sans-serif;margin:16px;color:black;background:white}'
            '.label{width:90mm;border:1px solid #999;padding:3mm;box-sizing:border-box}'
            '.code{text-align:center;overflow-wrap:anywhere;margin:2mm 0}'
            '.device{overflow-wrap:anywhere;margin-bottom:2mm}'
            '@media print{body{margin:0}.label{border:0}button,.hint{display:none}}'
            '</style><body><button onclick="window.print()">Печать / PDF</button>'
            '<p class="hint">Рекомендуется масштаб 100%. Проверьте считывание перед использованием. '
            'Клиентские ФИО и телефон в этикетку не включены.</p><div class="label"><b>Заказ №'
            + str(order_id) + '</b><div class="device">' + escape(device) + '</div>'
            + svg_barcode(value) + '<div class="code">' + escape(value) + '</div></div></body></html>')
