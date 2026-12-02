import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_main_window_module_imports():
    import main

    assert hasattr(main, "Window")
