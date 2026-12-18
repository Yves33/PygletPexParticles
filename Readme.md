Particle System

A particle system library for displaying / editing particle systems, with
pluggable renderers: pyglet Batch/Sprite (default) or PyOpenGL (e.g. rendering
into an app-owned FBO).

1 - Install:  
============
    pip install .            # core only, no dependencies
    pip install .[pyglet]    # default pyglet renderer (pyglet>=2.0)
    pip install .[gl]        # PyOpenGL renderer (PyOpenGL, numpy, Pillow)
    pip install .[all]

2 - Usage:  
==========
    from Particlesystem import ParticleSystem
    ps = ParticleSystem("resource/particles/galaxy_04.pex")   # pyglet renderer
    ps.runfor()
    # each frame: ps.advance_system(dt); ps.draw()

    # PyOpenGL renderer (draws into whatever framebuffer is bound — to render
    # into your own FBO, bind it before ps.draw()):
    from Particlesystem import ParticleSystem, GLRenderer
    from Particlesystem.gl_renderer import ortho_pixels
    renderer = GLRenderer()
    renderer.set_projection(ortho_pixels(win_w, win_h))  # app owns the projection
    ps = ParticleSystem("galaxy_04.pex", renderer=renderer)

see enclosed demos:
- demo minimal.py   — smallest possible demo (pyglet window, GL renderer)
- demo_pyglet.py    — bouncing earth sprites + emitters, pure pyglet renderer
- demo_glfw.py      — same demo, no pyglet (GLFW window + PyOpenGL for everything)
- editor_pyglet.py  — particle editor (pyglet + pyimgui)
- editor_glfw.py    — same editor, no pyglet (GLFW + imgui-bundle + PyOpenGL)

3 - Requirements:  
=================
- core: none (Python >= 3.9)
- pyglet renderer: pyglet>2.0
- PyOpenGL renderer: PyOpenGL, numpy, Pillow
- editor_pyglet.py: pyglet + imgui (pyimgui)
- editor_glfw.py / demo_glfw.py: no pyglet — need glfw (+ imgui-bundle for the
  editor) + PyOpenGL renderer deps (pip install .[editor-glfw])

4 - Features:  
=============
- Loads particle systems from *.pex, *.json and *.plist (cocos2d-x format,
  including gzip+base64 embedded textureImageData) files
- Pluggable renderers: pyglet Batch/Sprite (default) or PyOpenGL (GLRenderer,
  e.g. render into an app-owned FBO); ParticleSystem(config, renderer=...)
- Callbacks: ParticleSystem(config, on_particle_death=fn, on_emitter_end=fn)
- Call ps.close() when discarding an emitter to release renderer GL resources
- Editor provided

4 - Screenshots:
================
![screenshot_1](screenshot_1.png)
![screenshot_2](screenshot_2.png)
