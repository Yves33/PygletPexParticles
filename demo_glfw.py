#!/bin/env python3
"""demo_pyglet.py with NO pyglet dependency: GLFW window + PyOpenGL for
everything — earth sprites as textured quads (QuadBatch below), particle
emitters via Particlesystem.GLRenderer.

Run:  python3 demo_glfw.py
Headless test:  DEMO_FRAMES=120 python3 demo_glfw.py   (exits after N frames)
"""
import ctypes
import math
import os
import random
import time

import glfw
import numpy as np
from PIL import Image
from OpenGL.GL import *

from Particlesystem import ParticleSystem, GLRenderer
from Particlesystem.gl_renderer import ortho_pixels

W, H = 640, 480

QUAD_VERT = """
#version 330 core
layout(location=0) in vec2 a_pos;
layout(location=1) in vec2 a_uv;
uniform mat4 u_projection;
out vec2 v_uv;
void main(){ gl_Position = u_projection * vec4(a_pos, 0.0, 1.0); v_uv = a_uv; }
"""
QUAD_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
out vec4 frag_color;
void main(){ frag_color = texture(u_tex, v_uv); }
"""


def compile_program(vsrc, fsrc):
    def compile(src, stype):
        s = glCreateShader(stype)
        glShaderSource(s, src)
        glCompileShader(s)
        if glGetShaderiv(s, GL_COMPILE_STATUS) != GL_TRUE:
            raise RuntimeError(glGetShaderInfoLog(s).decode())
        return s
    vs = compile(vsrc, GL_VERTEX_SHADER)
    fs = compile(fsrc, GL_FRAGMENT_SHADER)
    p = glCreateProgram()
    glAttachShader(p, vs)
    glAttachShader(p, fs)
    glLinkProgram(p)
    if glGetProgramiv(p, GL_LINK_STATUS) != GL_TRUE:
        raise RuntimeError(glGetProgramInfoLog(p).decode())
    return p


class QuadBatch(object):
    """Minimal textured-quad renderer (replaces pyglet sprites for earth.png)."""

    def __init__(self, texture_path):
        img = Image.open(texture_path).convert("RGBA")
        img = img.transpose(Image.FLIP_TOP_BOTTOM)   # GL origin is bottom-left
        self.tex_w, self.tex_h = img.size
        self.tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self.tex)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.tex_w, self.tex_h, 0,
                     GL_RGBA, GL_UNSIGNED_BYTE, img.tobytes())
        glGenerateMipmap(GL_TEXTURE_2D)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glBindTexture(GL_TEXTURE_2D, 0)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 4)
        self.prog = compile_program(QUAD_VERT, QUAD_FRAG)
        self.loc_proj = glGetUniformLocation(self.prog, "u_projection")
        self.loc_tex = glGetUniformLocation(self.prog, "u_tex")
        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, 4096 * 6 * 4 * 4, None, GL_STREAM_DRAW)
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(0))
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(8))
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def draw(self, quads, projection):
        # quads: (cx, cy, half_w, half_h, u0, v0, u1, v1)
        if not quads:
            return
        buf = np.empty((len(quads) * 6, 4), dtype=np.float32)
        corners = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0),
                   (-1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))
        i = 0
        for cx, cy, hw, hh, u0, v0, u1, v1 in quads:
            for ox, oy in corners:
                buf[i] = (cx + ox * hw, cy + oy * hh,
                          u0 + (ox + 1.0) * 0.5 * (u1 - u0),
                          v0 + (oy + 1.0) * 0.5 * (v1 - v0))
                i += 1
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glUseProgram(self.prog)
        glUniformMatrix4fv(self.loc_proj, 1, GL_FALSE, projection)
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.tex)
        glUniform1i(self.loc_tex, 0)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, buf.nbytes, buf, GL_STREAM_DRAW)
        glDrawArrays(GL_TRIANGLES, 0, len(quads) * 6)
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindTexture(GL_TEXTURE_2D, 0)
        glUseProgram(0)
        glDisable(GL_BLEND)


class Vec2(object):
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y

    def __sub__(self, o):
        return Vec2(self.x - o.x, self.y - o.y)

    def distance(self, o):
        return math.hypot(self.x - o.x, self.y - o.y)

    def normalize(self):
        d = math.hypot(self.x, self.y) or 1.0
        return Vec2(self.x / d, self.y / d)

    def reflect(self, n):
        d = 2.0 * (self.x * n.x + self.y * n.y)
        return Vec2(self.x - d * n.x, self.y - d * n.y)


window = None
state = {"proj": None}


def new_ps(config):
    r = GLRenderer()
    r.set_projection(state["proj"])
    return ParticleSystem(config, renderer=r)


def on_framebuffer_resize(win, w, h):
    fbw, fbh = glfw.get_framebuffer_size(win)
    state["proj"] = ortho_pixels(fbw, fbh)
    for ps in emitters:
        ps.renderer.set_projection(state["proj"])


emitters = []


def physics(dt, sprites):
    ## very inaccurate physics, but avoids pymunk dependency.
    for idx, s1 in enumerate(sprites[:-1]):
        for s2 in sprites[idx + 1:]:
            if s1["pos"].distance(s2["pos"]) <= 64:
                v = (s1["pos"] - s2["pos"]).normalize()
                s1["speed"] = s1["speed"].reflect(v)
                s2["speed"] = s2["speed"].reflect(v)
                ## add particle emitter
                ps = new_ps("resource/particles/treasure.pex")
                ps.emitter_x = (s1["pos"].x + s2["pos"].x) // 2
                ps.emitter_y = (s1["pos"].y + s2["pos"].y) // 2
                ps.runfor()
                emitters.append(ps)
    for s in sprites:
        s["speed"] = Vec2(s["speed"].x, s["speed"].y - 0.005)
        if s["pos"].x < 64 or s["pos"].x > W - 64:
            s["speed"] = Vec2(-s["speed"].x, s["speed"].y)
            s["pos"] = Vec2(s["pos"].x + s["speed"].x, s["pos"].y)
        if s["pos"].y < 64 or s["pos"].y > H - 64:
            s["speed"] = Vec2(s["speed"].x, -s["speed"].y)
        s["pos"] = Vec2(s["pos"].x + s["speed"].x, s["pos"].y + s["speed"].y)


def main():
    global window
    if not glfw.init():
        raise SystemExit("glfw.init() failed")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    window = glfw.create_window(W, H, "Particlesystem demo (GLFW + PyOpenGL)", None, None)
    if not window:
        glfw.terminate()
        raise SystemExit("glfw.create_window() failed")
    glfw.make_context_current(window)
    glfw.swap_interval(1)
    glfw.set_framebuffer_size_callback(window, on_framebuffer_resize)

    state["proj"] = ortho_pixels(*glfw.get_framebuffer_size(window))
    quads = QuadBatch("./earth.png")

    # earth.png is an 8x8 grid of 128x128 frames; pyglet's get_region uses a
    # bottom-left origin, same as our flipped GL texture
    rects = []
    for row in range(7, -1, -1):
        for col in range(8):
            rects.append((col * 128, row * 128))

    sprites = []
    for _ in range(2):
        sprites.append({"pos": Vec2(random.randint(64, W), random.randint(128, H - 64)),
                        "speed": Vec2(random.random() * 4 - 2, 0.0)})

    ps = new_ps("resource/particles/galaxy_04.pex")
    ps.emitter_x = W // 2
    ps.emitter_y = H // 2
    ps.runfor()
    emitters.append(ps)

    max_frames = int(os.environ.get("DEMO_FRAMES", "0"))  # >0: headless test mode
    prev = time.perf_counter()
    phys_acc = 0.0
    t = 0.0
    frames = 0
    while not glfw.window_should_close(window):
        glfw.poll_events()
        now = time.perf_counter()
        dt = min(now - prev, 0.1)
        prev = now
        t += dt

        for ps in emitters:
            ps.advance_system(dt)
        for i in range(len(emitters) - 1, -1, -1):  # backward: we delete
            if not emitters[i].running and len(emitters[i].particles) < 1:
                print("removing particle generator")
                emitters[i].close()
                del emitters[i]

        phys_acc += dt
        while phys_acc >= 0.002:
            phys_acc -= 0.002
            physics(0.002, sprites)

        fbw, fbh = glfw.get_framebuffer_size(window)
        glViewport(0, 0, fbw, fbh)
        glClearColor(0.0, 0.0, 0.0, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)
        frame = int(t / 0.025) % 64
        px, py = rects[frame]
        u0, v0 = px / quads.tex_w, py / quads.tex_h
        u1, v1 = (px + 128) / quads.tex_w, (py + 128) / quads.tex_h
        quads.draw([(s["pos"].x, s["pos"].y, 32.0, 32.0, u0, v0, u1, v1) for s in sprites],
                   state["proj"])
        for ps in emitters:
            ps.draw()
        glfw.swap_buffers(window)

        frames += 1
        if max_frames and frames >= max_frames:
            break

    for ps in emitters:
        ps.close()
    glfw.terminate()
    print("demo_glfw exited cleanly after", frames, "frames")


if __name__ == '__main__':
    main()
