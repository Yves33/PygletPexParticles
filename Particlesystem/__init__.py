"""Particlesystem — pex/JSON particle engine with pluggable renderers.

Core (this import) has no third-party dependencies. Renderers are optional:

    from Particlesystem import ParticleSystem            # default pyglet renderer
    from Particlesystem import ParticleSystem, GLRenderer
    ps = ParticleSystem("galaxy_04.pex", renderer=GLRenderer(w, h))

Renderer classes are imported lazily so that importing Particlesystem never
requires pyglet, PyOpenGL, numpy or Pillow unless you actually use them.
"""

from .core import (
    Particle,
    ParticleSystem,
    EMITTER_TYPE_GRAVITY,
    EMITTER_TYPE_RADIAL,
    BLEND_FUNC,
    BLEND_FUNC_REV,
)

__version__ = "0.1.0"

__all__ = [
    "Particle",
    "ParticleSystem",
    "EMITTER_TYPE_GRAVITY",
    "EMITTER_TYPE_RADIAL",
    "BLEND_FUNC",
    "BLEND_FUNC_REV",
    "PygletRenderer",
    "GLRenderer",
    "GLHandle",
]


def __getattr__(name):
    # lazy optional dependencies (PEP 562)
    if name == "PygletRenderer":
        from .pyglet_renderer import PygletRenderer
        return PygletRenderer
    if name in ("GLRenderer", "GLHandle"):
        from . import gl_renderer
        return getattr(gl_renderer, name)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
