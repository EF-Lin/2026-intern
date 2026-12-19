import logging

import pytest

from midas.utils import start_log, timer


@pytest.fixture(autouse=True)
def restore_logging():
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for h in root.handlers:
        if h not in handlers:
            h.close()
    root.handlers[:] = handlers
    root.setLevel(level)


def test_level_and_noisy_loggers():
    start_log(logging.DEBUG)
    assert logging.getLogger().level == logging.DEBUG
    assert logging.getLogger("matplotlib").level == logging.WARNING


def test_file_appends(tmp_path):
    log = tmp_path / "sub" / "run.log"
    start_log(filename=log)
    logging.getLogger("x").info("first")
    start_log(filename=log)  # second call replaces handlers, keeps the file
    logging.getLogger("x").info("second")
    logging.getLogger("x").debug("hidden")
    for h in logging.getLogger().handlers:
        h.flush()
    text = log.read_text(encoding="utf-8")
    assert "INFO x: first" in text and "INFO x: second" in text and "hidden" not in text


def test_timer_logs(caplog):
    @timer
    def f():
        return 3

    with caplog.at_level(logging.INFO, logger="midas.utils.timing"):
        assert f() == 3
    assert "f run time:" in caplog.text
