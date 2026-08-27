"""Swappable video-generator backends for the CCNF+ natural ground-truth pipeline.

Import this package to reach the seam; import a submodule only to reach one family::

    import backends
    gen = backends.resolve_backend("magi", args)
    frames = gen.generate(plate, None, caption, "", seed, 96, 720, 720)

The package deliberately imports **nothing heavy** -- no torch, no diffsynth, no
flash-attn.  ``backends.base`` holds the protocol and the arithmetic and is unit-tested in
the local py3.12 venv; the concrete backends defer every model import into their own
methods, and :func:`backends.base.resolve_backend` imports the concrete module lazily.  So
a missing dependency in one family cannot stop the other from being constructed, and the
factory plus the frame/resolution arithmetic can be tested without a GPU.

Scripts here run as files (``python scripts/natural_alt/backends/magi.py``) as well as
being imported, following the ``scripts/natural_alt`` precedent: a file entry point puts
``scripts/natural_alt`` on ``sys.path`` and then imports ``backends.<name>``, so both
routes yield ONE module identity for ``backends.base`` and ``isinstance`` keeps working.
"""

from .base import (
    BACKEND_REGISTRY,
    FAMILIES,
    Backend,
    BackendSpec,
    GenerationStats,
    backend_names,
    require_multiple,
    resolve_backend,
    round_up_to_multiple,
)

__all__ = [
    "BACKEND_REGISTRY",
    "FAMILIES",
    "Backend",
    "BackendSpec",
    "GenerationStats",
    "backend_names",
    "require_multiple",
    "resolve_backend",
    "round_up_to_multiple",
]
