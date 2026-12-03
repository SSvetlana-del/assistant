from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from advisor.storage import Store
from advisor.usage import browser_context, limited_turn, today

VISITOR = 'a' * 64
NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


def test_atomic_allowance_and_persistence(tmp_path):
    path = tmp_path / 'quota.db'
    store = Store(path)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: store.change_daily_usage(VISITOR, today(NOW), 20), range(30)))
    assert sum(results) == 20
    assert Store(path).daily_usage(VISITOR, today(NOW)) == 20
    assert store.change_daily_usage('b'*64, today(NOW), 20)
    assert store.change_daily_usage(VISITOR, '2026-12-04', 20)


def test_quota_stops_model_even_for_new_chat(tmp_path):
    store = Store(tmp_path / 'quota.db')
    calls = []
    service = SimpleNamespace(turn=lambda sid, text: calls.append(sid) or {'history': []})
    for i in range(21):
        result = limited_turn(service, store, f'chat-{i}', VISITOR, 'Курс', NOW)
    assert len(calls) == 20
    assert 'Лимит исчерпан' in result['history'][-1]['content']
    assert store.load('chat-20')['history'] == []


def test_exception_refunds_and_invalid_input_is_free(tmp_path):
    store = Store(tmp_path / 'quota.db')
    def fail(*args):
        raise RuntimeError('upstream')
    service = SimpleNamespace(turn=fail)
    with pytest.raises(RuntimeError):
        limited_turn(service, store, 'chat', VISITOR, 'Курс', NOW)
    limited_turn(service, store, 'chat', VISITOR, '', NOW)
    with pytest.raises(ValueError):
        limited_turn(service, store, 'chat', VISITOR, 'x'*4001, NOW)
    assert store.daily_usage(VISITOR, today(NOW)) == 0


def test_browser_migration_and_moscow_midnight():
    context = browser_context(VISITOR)
    assert context == {'visitor': VISITOR, 'session': VISITOR}
    context['session'] = 'b'*64
    assert browser_context(context)['visitor'] == VISITOR
    assert today(datetime(2026, 12, 3, 20, 59, tzinfo=timezone.utc)) == '2026-12-03'
    assert today(datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc)) == '2026-12-04'
