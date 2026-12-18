#!/bin/env python3
import sys
import pyglet
from Particlesystem import ParticleSystem

# default: PyOpenGL renderer (GLRenderer), drawing straight to the window's
# framebuffer. pass --pyglet to use the original pyglet Batch/Sprite renderer.
# (GLRenderer draws into whatever framebuffer is bound, so the app can also
# bind its own FBO before ps.draw() — the demos don't need one.)
USE_PYGLET = "--pyglet" in sys.argv

if not USE_PYGLET:
    from Particlesystem import GLRenderer
    from Particlesystem.gl_renderer import ortho_pixels


class ParticleSystemWindow(pyglet.window.Window):
    def __init__(self):
        super().__init__()
        if USE_PYGLET:
            self.ps = ParticleSystem("resource/particles/galaxy_04.pex")
        else:
            renderer = GLRenderer()
            renderer.set_projection(ortho_pixels(self._width, self.height))
            self.ps = ParticleSystem("resource/particles/galaxy_04.pex",
                                     renderer=renderer)
        self.ps.emitter_x = self._width // 2
        self.ps.emitter_y = self.height // 2
        self.ps.runfor()
        pyglet.clock.schedule_interval(self.ps.advance_system, 0.016)

    def on_draw(self):
        self.clear()
        self.ps.draw()


if __name__ == '__main__':
    window = ParticleSystemWindow()
    pyglet.app.run()
