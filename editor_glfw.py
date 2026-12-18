#!/bin/env python3
"""Particle system editor with NO pyglet dependency.

GLFW window + Dear ImGui (imgui-bundle, GLFW backend) + Particlesystem
GLRenderer (PyOpenGL). Same features as editor.py: load/save .pex/.json/.plist
models, tweak every emitter parameter live, move the emitter with the mouse.

Run:  python3 editor_glfw.py
Headless test:  EDITOR_FRAMES=120 python3 editor_glfw.py   (exits after N frames)
"""
import os
import sys
import math
import pathlib
import time

import glfw
from OpenGL.GL import *
from imgui_bundle import imgui
from imgui_bundle.python_backends.glfw_backend import GlfwRenderer

from Particlesystem import ParticleSystem, GLRenderer
from Particlesystem.gl_renderer import ortho_pixels

W, H = 1024, 768

# values for interface
textures = sorted([str(p.name) for p in pathlib.Path("./resource/particles/pixmaps").glob("*.png")])
emittertypes = {'Gravity': 0, 'Radial': 1}
blendfunckeys = ['GL_ZERO', 'GL_ONE', 'GL_SRC_COLOR', 'GL_ONE_MINUS_SRC_COLOR',
                 'GL_SRC_ALPHA', 'GL_ONE_MINUS_SRC_ALPHA', 'GL_DST_ALPHA',
                 'GL_ONE_MINUS_DST_ALPHA', 'GL_DST_COLOR', 'GL_ONE_MINUS_DST_COLOR']
blendfuncvalues = [GL_ZERO, GL_ONE, GL_SRC_COLOR, GL_ONE_MINUS_SRC_COLOR,
                   GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_DST_ALPHA,
                   GL_ONE_MINUS_DST_ALPHA, GL_DST_COLOR, GL_ONE_MINUS_DST_COLOR]

models = []
for ext in ["*.pex", "*.json", "*.plist"]:
    models.extend([str(s.name) for s in pathlib.Path("resource/particles/").glob(ext)])
models = sorted(models)

window = None
impl = None
ps = None
model = 0
text_val = 'new.pex'
use_sliders = True


def new_ps(config):
    r = GLRenderer()
    fbw, fbh = glfw.get_framebuffer_size(window)
    r.set_projection(ortho_pixels(fbw, fbh))
    return ParticleSystem("resource/particles/" + config, renderer=r)


def on_framebuffer_resize(win, w, h):
    fbw, fbh = glfw.get_framebuffer_size(win)
    ps.renderer.set_projection(ortho_pixels(fbw, fbh))


def getfloat(lbl, value, mini, maxi):
    if use_sliders:
        return imgui.slider_float(lbl, value, mini, maxi)
    return imgui.input_float(lbl, value)


def renderinterface():
    global model, ps, text_val, use_sliders

    imgui.new_frame()
    imgui.text("fps: %.1f" % imgui.get_io().framerate)

    use_sliders = imgui.checkbox("Use sliders", use_sliders)[1]
    if imgui.collapsing_header("Emitter & world"):
        changed, ps.emitter_x_variance = getfloat("emitter_x_v", ps.emitter_x_variance, 0.0, 1500.0)
        changed, ps.emitter_y_variance = getfloat("emitter_y_v", ps.emitter_y_variance, 0.0, 1500.0)
        changed, ps.emitter_type = imgui.combo("emitter_type", ps.emitter_type, list(emittertypes.keys()))
        changed, ps.max_num_particles = imgui.slider_int("max_num_particles", ps.max_num_particles, -2, +999)
        changed, ps.emit_angle = getfloat("emit_angle", ps.emit_angle, -3.14159, 3.14159)
        changed, ps.emit_angle_variance = getfloat("emit_angle_variance", ps.emit_angle_variance, -3.14159, 3.14159)
        changed, ps.gravity_x = getfloat("gravity_x", ps.gravity_x, -3000, 3000)
        changed, ps.gravity_y = getfloat("gravity_y", ps.gravity_y, -3000, +3000)
        changed, ps.duration = getfloat("duration", ps.duration, 0, 10.0)
        if ps.duration >= 9.999:
            ps.duration = -1
    if imgui.collapsing_header("Particle"):
        changed, t = imgui.combo("texture", textures.index(ps.texture_name), textures)
        if changed:
            ps.set_texture(os.path.join("resource/particles", "pixmaps", textures[t]))
        changed, ps.life_span = getfloat("lifespan", ps.life_span, 0.0, 10.0)
        changed, ps.life_span_variance = getfloat("lifespan_v", ps.life_span_variance, 0.0, 1.0)
        changed, ps.start_size = getfloat("start_size", ps.start_size, 0, 70)
        changed, ps.start_size_variance = getfloat("start_size_variance", ps.start_size_variance, 0, 70)
        changed, ps.end_size = getfloat("end_size", ps.end_size, 0, 70)
        changed, ps.end_size_variance = getfloat("end_size_variance", ps.end_size_variance, 0, 70)
        changed, ps.start_rotation = getfloat("start_rotation", ps.start_rotation, 0, 3.14159)
        changed, ps.start_rotation_variance = getfloat("start_rotation_variance", ps.start_rotation_variance, -3.14159, 3.14159)
        changed, ps.end_rotation = getfloat("end_rotation", ps.end_rotation, 0, 3.14159)
        changed, ps.end_rotation_variance = getfloat("end_rotation_variance", ps.end_rotation_variance, -3.14159, 3.14159)
        changed, ps.speed = getfloat("speed", ps.speed, -500, 500)
        changed, ps.speed_variance = getfloat("speed_variance", ps.speed_variance, -500, 500)
        changed, ps.radial_acceleration = getfloat("radial_acceleration", ps.radial_acceleration, -500, 500)
        changed, ps.radial_acceleration_variance = getfloat("radial_acceleration_variance", ps.radial_acceleration_variance, -500, 500)
        changed, ps.tangential_acceleration = getfloat("tangential_acceleration", ps.tangential_acceleration, -500, 500)
        changed, ps.tangential_acceleration_variance = getfloat("tangential_acceleration_variance", ps.tangential_acceleration_variance, -500, 500)
        changed, ps.max_radius = getfloat("max_radius", ps.max_radius, 0, 500)
        changed, ps.max_radius_variance = getfloat("max_radius_variance", ps.max_radius_variance, 0, 500)
        changed, ps.min_radius = getfloat("min_radius", ps.min_radius, 0, 500)
        changed, ps.rotate_per_second = getfloat("rotate_per_second", ps.rotate_per_second, -3.14159, 3.14159)
        changed, ps.rotate_per_second_variance = getfloat("rotate_per_second_variance", ps.rotate_per_second_variance, -3.14159, 3.14159)
    if imgui.collapsing_header("Colors & Blending"):
        changed, ps.start_color = imgui.color_edit4("start_color", *ps.start_color)
        changed, ps.start_color_variance = imgui.color_edit4("start_color_variance", *ps.start_color_variance)
        changed, ps.end_color = imgui.color_edit4("end_color", *ps.end_color)
        changed, ps.end_color_variance = imgui.color_edit4("end_color_variance", *ps.end_color_variance)
        changed, idx = imgui.combo("blend_factor_source",
                                   blendfuncvalues.index(ps.blend_factor_source), blendfunckeys)
        if changed:
            ps.blend_factor_source = blendfuncvalues[idx]
        changed, idx = imgui.combo("blend_factor_dest",
                                   blendfuncvalues.index(ps.blend_factor_dest), blendfunckeys)
        if changed:
            ps.blend_factor_dest = blendfuncvalues[idx]
    if imgui.collapsing_header("Load model"):
        changed, model = imgui.combo("load model", model, models)
        if changed:
            ps.stop()
            ps.close()
            ps = new_ps(models[model])
            ps.emitter_x = W // 2
            ps.emitter_y = H // 2
            ps.runfor()
        changed, text_val = imgui.input_text('Save as...', text_val, 256)
        if imgui.button("save"):
            print(text_val)
            ps._dump_xml_config("resource/particles/" + text_val)
            if text_val not in models:
                models.append(text_val)
            model = models.index(text_val)
    imgui.render()
    impl.render(imgui.get_draw_data())


def main():
    global window, impl, ps
    if not glfw.init():
        sys.exit("glfw.init() failed")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    window = glfw.create_window(W, H, "Particlesystem editor (GLFW + PyOpenGL)", None, None)
    if not window:
        glfw.terminate()
        sys.exit("glfw.create_window() failed")
    glfw.make_context_current(window)
    glfw.swap_interval(1)
    glfw.set_framebuffer_size_callback(window, on_framebuffer_resize)

    imgui.create_context()
    impl = GlfwRenderer(window)

    ps = new_ps(models[0])
    ps.emitter_x = W // 2
    ps.emitter_y = H // 2
    ps.runfor()

    max_frames = int(os.environ.get("EDITOR_FRAMES", "0"))  # >0: headless test mode
    prev = time.perf_counter()
    left_down = False
    frames = 0
    while not glfw.window_should_close(window):
        glfw.poll_events()
        impl.process_inputs()
        now = time.perf_counter()
        dt = min(now - prev, 0.1)
        prev = now

        ps.advance_system(dt)

        # left click moves the emitter (polled, so we never steal imgui's callbacks)
        left = glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
        if left and not left_down and not imgui.get_io().want_capture_mouse:
            x, y = glfw.get_cursor_pos(window)
            fbw, fbh = glfw.get_framebuffer_size(window)
            ps.emitter_x = x
            ps.emitter_y = fbh - y    # GLFW cursor y is top-down; particle coords are y-up
            ps.runfor()
        left_down = left

        fbw, fbh = glfw.get_framebuffer_size(window)
        glViewport(0, 0, fbw, fbh)
        glClearColor(0.08, 0.08, 0.10, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)
        ps.draw()
        renderinterface()
        glfw.swap_buffers(window)

        frames += 1
        if max_frames and frames >= max_frames:
            break

    ps.close()
    impl.shutdown()
    glfw.terminate()
    print("editor_glfw exited cleanly after", frames, "frames,",
          len(ps.particles), "particles alive")


if __name__ == '__main__':
    main()
