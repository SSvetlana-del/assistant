"""Persistent daily demo allowance, independent of chat history."""
import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

DAILY_LIMIT = 20
LIMIT_MESSAGE = 'Вы использовали 20 сообщений учебной демоверсии за сегодня. Лимит исчерпан. Возвращайтесь завтра: он обновится в 00:00 по Москве.'


def identity(value):
    return value if isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) else secrets.token_hex(32)


def browser_context(value):
    if isinstance(value, dict):
        return {'visitor': identity(value.get('visitor')), 'session': identity(value.get('session'))}
    legacy = identity(value)
    return {'visitor': legacy, 'session': legacy}


def today(now=None):
    return (now or datetime.now(ZoneInfo('Europe/Moscow'))).astimezone(ZoneInfo('Europe/Moscow')).date().isoformat()


def usage_text(store, visitor):
    remaining = max(0, DAILY_LIMIT - store.daily_usage(visitor, today()))
    return f'Учебная демоверсия: до {DAILY_LIMIT} сообщений в сутки. Сегодня осталось: {remaining}. Обновление — в 00:00 по Москве.'


def limited_turn(service, store, sid, visitor, text, now=None):
    if not re.fullmatch(r'[a-f0-9]{64}', visitor or ''):
        raise ValueError('Visitor identity is missing')
    if not text.strip():
        return store.load(sid)
    if len(text) > 4000:
        raise ValueError('Message is too long')
    day = today(now)
    if not store.change_daily_usage(visitor, day, DAILY_LIMIT):
        saved = dict(store.load(sid))
        saved['history'] = list(saved.get('history', [])) + [{'role': 'assistant', 'content': LIMIT_MESSAGE}]
        return saved
    try:
        return service.turn(sid, text)
    except Exception:
        store.change_daily_usage(visitor, day, DAILY_LIMIT, -1)
        raise
