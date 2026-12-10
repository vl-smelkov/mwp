"""Настройки пользователя: атомарная запись, без изменения старой базы."""
import json, os, tempfile
from pathlib import Path
DEFAULTS = dict(firm_name='', firm_phone='', company_info='', legal_info='',
                intake_terms='', release_terms='', currency='руб.')

def load_config(home):
    path = Path(home) / 'settings.json'
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('Файл settings.json должен содержать объект JSON')
    return data

def save_config(home, data):
    home = Path(home); home.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='settings_', suffix='.tmp', dir=home)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(name, home / 'settings.json')
    finally:
        if os.path.exists(name): os.unlink(name)

def resolve_database(home, config):
    home = Path(home)
    selected = config.get('active_database')
    if not selected:
        return home / 'service.sqlite'
    path = Path(selected).expanduser().resolve()
    if not path.is_file():
        raise ValueError('Сохранённая рабочая база не найдена: ' + str(path) +
                         '. Восстановите файл или исправьте active_database в settings.json. Новая пустая база не создана.')
    return path
