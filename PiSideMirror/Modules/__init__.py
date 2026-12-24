import traceback
from importlib import import_module
from pkgutil import iter_modules

__all__ = []

for _info in iter_modules(__path__):
    # One broken module shouldn't keep the rest off the mirror
    try:
        _module = import_module(f"{__name__}.{_info.name}")

        for _name in getattr(_module, "__all__", []):
            globals()[_name] = getattr(_module, _name)
            __all__.append(_name)
    except Exception:
        print(f"Skipped {_info.name}, it couldn't be imported:\n{traceback.format_exc()}", flush=True)
