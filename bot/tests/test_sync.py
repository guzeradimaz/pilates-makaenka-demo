from app.sync_public import TARGET, render


def test_public_config_in_sync():
    """Сайт и веб-эмулятор читают public/data/config.js - он должен совпадать с bot/config.json."""
    assert TARGET.read_text(encoding="utf-8") == render(), "запустите: python -m app.sync_public"
