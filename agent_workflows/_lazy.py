"""Lightweight lazy-module proxy to defer heavy imports until first attribute access."""

from __future__ import annotations

import importlib
from typing import Any


class LazyModule:
    """Proxy that imports *name* on first attribute access, mutation, or deletion."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str) -> None:
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self) -> Any:
        mod = object.__getattribute__(self, "_mod")
        if mod is None:
            mod = importlib.import_module(object.__getattribute__(self, "_name"))
            object.__setattr__(self, "_mod", mod)
        return mod

    def __getattr__(self, item: str) -> Any:
        return getattr(self._load(), item)

    def __setattr__(self, item: str, value: Any) -> None:
        setattr(self._load(), item, value)

    def __delattr__(self, item: str) -> None:
        delattr(self._load(), item)

    def __dir__(self) -> list[str]:
        return dir(self._load())

    def __repr__(self) -> str:
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return repr(mod)
        return f"<LazyModule {object.__getattribute__(self, '_name')!r}>"


def lazy_module(name: str) -> Any:
    """Return a lazy proxy for module *name*."""
    return LazyModule(name)
