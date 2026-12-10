"""Validate appearance preferences without Tk or changes to database records."""

DEFAULT_APPEARANCE = {
    'original_ui_highlight': True,
    'original_ui_stripes': True,
    'original_ui_days': 7,
}


def appearance_update(settings, *, highlight, stripes, days):
    """Return a new config; preserve unrelated keys and reject invalid input."""
    if not isinstance(highlight, bool) or not isinstance(stripes, bool):
        raise ValueError('Параметры подсветки должны быть логическими значениями')
    if isinstance(days, bool) or not isinstance(days, (str, int)):
        raise ValueError('Укажите целое число дней от 1 до 3650')
    try:
        days = int(days)
    except (ValueError, TypeError):
        raise ValueError('Укажите целое число дней от 1 до 3650') from None
    if not 1 <= days <= 3650:
        raise ValueError('Укажите целое число дней от 1 до 3650')
    return dict(settings, original_ui_highlight=highlight,
                original_ui_stripes=stripes, original_ui_days=days)
