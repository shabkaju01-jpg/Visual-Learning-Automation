# conftest.py — disable broken third-party pytest plugins in this environment
# The global Python 3.11 install has corrupt hypothesis and pytest-asyncio packages.
# These collect_ignore entries prevent them from loading during test discovery.

collect_ignore_glob = []


def pytest_configure(config):
    """Disable plugins that are broken in this environment."""
    # Unregister _hypothesis_pytestplugin if it was registered
    try:
        import _hypothesis_pytestplugin
        config.pluginmanager.unregister(_hypothesis_pytestplugin)
    except (ImportError, Exception):
        pass
