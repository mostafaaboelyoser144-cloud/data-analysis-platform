"""A minimal stand-in for the `streamlit` module used to smoke-test app.py without a browser.

Widgets return their defaults (or values from `Stub.values`), buttons are "clicked" when their key / label is in
`Stub.pressed`, and `st.rerun()` raises Rerun so the driver can run the script again - like Streamlit does.
"""
import sys
import types


class Rerun(Exception):
    pass


class Ctx:
    """Context manager / container: widget calls on it are delegated to the stub (like st.columns items)."""

    def __init__(self, owner=None):
        self._owner = owner

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __getattr__(self, name):
        if name.startswith("__") or self._owner is None:
            raise AttributeError(name)
        return getattr(self._owner, name)


class SessionState(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name, value):
        self[name] = value


class FakeUpload:
    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


class Stub:
    def __init__(self):
        self.reset()

    def reset(self):
        self.session_state = SessionState()
        self.values, self.pressed, self.upload = {}, set(), None
        self.calls, self.errors, self.downloads = [], [], []
        self.sidebar = self

    # -- helpers
    def _val(self, key, default):
        return self.values.get(key, default)

    # -- page level
    def set_page_config(self, *a, **k):
        pass

    def cache_data(self, *a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

    def rerun(self):
        raise Rerun()

    experimental_rerun = rerun

    # -- widgets
    def file_uploader(self, *a, **k):
        return self.upload

    def selectbox(self, label, options, index=0, key=None, **k):
        options = list(options)
        value = self._val(key, None)
        if value is not None and value in options:
            return value
        return options[index] if options else None

    def radio(self, label, options, index=0, key=None, **k):
        return self._val(key, list(options)[index])

    def multiselect(self, label, options, default=None, key=None, **k):
        return self._val(key, list(default) if default else [])

    def slider(self, label, low, high, value=None, step=None, key=None, **k):
        return self._val(key, value if value is not None else low)

    def number_input(self, label, *args, key=None, **k):
        value = k.get("value", args[2] if len(args) >= 3 else (args[0] if args else 0))
        return self._val(key, value)

    def checkbox(self, label, value=False, key=None, **k):
        return self._val(key, value)

    def text_input(self, label, value="", key=None, **k):
        return self._val(key, value)

    def text_area(self, label, value="", key=None, **k):
        return self._val(key, value)

    def button(self, label, key=None, **k):
        return (key or label) in self.pressed

    def download_button(self, label, data, *a, **k):
        self.downloads.append((label, len(data)))
        return False

    # -- layout
    def tabs(self, names):
        return [Ctx(self) for _ in names]

    def columns(self, spec):
        count = spec if isinstance(spec, int) else len(spec)
        return [Ctx(self) for _ in range(count)]

    def expander(self, *a, **k):
        return Ctx(self)

    def spinner(self, *a, **k):
        return Ctx(self)

    # -- output
    def error(self, message, *a, **k):
        self.errors.append(str(message))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        def record(*args, **kwargs):
            self.calls.append(name)
        return record


def install():
    stub = Stub()
    module = types.ModuleType("streamlit")
    module.__getattr__ = lambda name: getattr(stub, name)
    sys.modules["streamlit"] = module
    return stub
