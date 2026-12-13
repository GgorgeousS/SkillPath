import importlib
from datetime import date, datetime, timedelta, timezone

from app import config

KRSK_0100 = datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc)


def test_default_time_zone_is_krasnoyarsk():
    assert config.TIME_ZONE.key == "Asia/Krasnoyarsk"
    assert config.TIME_ZONE.utcoffset(KRSK_0100) == timedelta(hours=7)


def test_today_turns_at_krasnoyarsk_midnight():
    assert config.today(KRSK_0100) == date(2026, 12, 14)
    midnight = KRSK_0100 - timedelta(hours=1)
    assert config.today(midnight) == date(2026, 12, 14)
    assert config.today(midnight - timedelta(seconds=1)) == date(2026, 12, 13)


def test_today_from_clock_without_argument(monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return KRSK_0100.astimezone(tz)

    monkeypatch.setattr(config, "datetime", Clock)
    assert config.today() == date(2026, 12, 14)


def test_time_zone_from_environment(monkeypatch):
    try:
        monkeypatch.setenv("TIME_ZONE", "Europe/Moscow")
        assert importlib.reload(config).today(KRSK_0100) == date(2026, 12, 13)
    finally:
        monkeypatch.delenv("TIME_ZONE")
        importlib.reload(config)
    assert config.TIME_ZONE.key == "Asia/Krasnoyarsk"
