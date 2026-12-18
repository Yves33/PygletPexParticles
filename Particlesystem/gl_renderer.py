import ctypes
import io
import os
import numpy as np
from PIL import Image
from OpenGL.GL import *

# ---------------------------------------------------------------------------
# Shaders (GLSL 330 core; pyglet 2 already requires a >=3.3 context)
# ---------------------------------------------------------------------------

# One quad per particle = 6 vertices. Per-vertex attributes:
#   a_corner(2) a_center(2) a_scale(1) a_rotation(1, degrees) a_color(4)
# The projection matrix is supplied by the app (see set_projection).
PARTICLE_VERT = """
#version 330 core
layout(location=0) in vec2 a_corner;
layout(location=1) in vec2 a_center;
layout(location=2) in float a_scale;
layout(location=3) in float a_rotation;
layout(location=4) in vec4 a_color;
uniform mat4 u_projection;
uniform vec2 u_tex_size;
out vec2 v_uv;
out vec4 v_color;
void main(){
    float rad = radians(a_rotation);
    float c = cos(rad);
    float s = sin(rad);
    vec2 half_ext = a_scale * u_tex_size * 0.5;
    vec2 p = a_corner * half_ext;
    vec2 r = vec2(c * p.x - s * p.y, s * p.x + c * p.y);
    vec2 world = a_center + r;
    gl_Position = u_projection * vec4(world, 0.0, 1.0);
    v_uv = a_corner * 0.5 + 0.5;
    v_color = a_color;
}
"""

PARTICLE_FRAG = """
#version 330 core
in vec2 v_uv;
in vec4 v_color;
uniform sampler2D u_tex;
out vec4 frag_color;
void main(){
    frag_color = texture(u_tex, v_uv) * v_color;
}
"""


def ortho(left, right, bottom, top, near=-1.0, far=1.0):
    """Column-major 4x4 orthographic projection matrix, equivalent to glOrtho."""
    rl = float(right - left)
    tb = float(top - bottom)
    fn = float(far - near)
    return np.array([
        2.0 / rl, 0.0, 0.0, 0.0,
        0.0, 2.0 / tb, 0.0, 0.0,
        0.0, 0.0, -2.0 / fn, 0.0,
        -(right + left) / rl, -(top + bottom) / tb, -(far + near) / fn, 1.0,
    ], dtype=np.float32)


def ortho_pixels(width, height):
    """Projection for 2D pixel coordinates, origin bottom-left, y up."""
    return ortho(0.0, float(width), 0.0, float(height))


def _compile_shader(src, stype):
    s = glCreateShader(stype)
    glShaderSource(s, src)
    glCompileShader(s)
    if glGetShaderiv(s, GL_COMPILE_STATUS) != GL_TRUE:
        log = glGetShaderInfoLog(s)
        if isinstance(log, bytes):
            log = log.decode()
        raise RuntimeError("shader compile error: %s" % log)
    return s


def _link_program(vsrc, fsrc):
    vs = _compile_shader(vsrc, GL_VERTEX_SHADER)
    fs = _compile_shader(fsrc, GL_FRAGMENT_SHADER)
    p = glCreateProgram()
    glAttachShader(p, vs)
    glAttachShader(p, fs)
    glLinkProgram(p)
    if glGetProgramiv(p, GL_LINK_STATUS) != GL_TRUE:
        log = glGetProgramInfoLog(p)
        if isinstance(log, bytes):
            log = log.decode()
        raise RuntimeError("program link error: %s" % log)
    glDeleteShader(vs)
    glDeleteShader(fs)
    return p


class GLHandle(object):
    """Drop-in replacement for the pyglet Sprite handle: same attributes that
    ParticleSystem.advance_particle writes (x, y, scale, rotation, color,
    opacity) plus delete()."""
    __slots__ = ("x", "y", "scale", "rotation", "color", "opacity", "dead")

    def __init__(self):
        self.x = -1000.0
        self.y = -1000.0
        self.scale = 1.0
        self.rotation = 0.0
        self.color = (255, 255, 255)
        self.opacity = 255
        self.dead = False

    def delete(self):
        self.dead = True


class GLRenderer(object):
    """PyOpenGL particle renderer. draw() issues a single glDrawArrays into
    whatever framebuffer is currently bound — this class never creates, binds
    or releases an FBO and never touches the viewport; render-target and
    viewport management belong to the caller (the app). The projection matrix
    is also owned by the app: build it once (e.g. ortho_pixels(w, h)) and call
    set_projection(mat); draw() pushes it with glUniformMatrix4fv. If no
    matrix was set, draw() falls back to an ortho matrix derived from the
    current GL viewport."""

    VERT_FLOATS = 10
    CORNERS = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0),
               (-1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))

    def __init__(self, max_particles=65536):
        self.max_particles = max_particles
        self.projection = None    # 16-float column-major mat4; see set_projection
        self.tex_id = None
        self.tex_width = 1
        self.tex_height = 1
        self.blend_src = 0x0302   # GL_SRC_ALPHA
        self.blend_dst = 0x0303   # GL_ONE_MINUS_SRC_ALPHA
        self.handles = []
        self._gl_ready = False
        self._prog = None
        self._vao = None
        self._vbo = None
        self._loc_tex = None
        self._loc_proj = None
        self._loc_texsize = None

    def set_projection(self, matrix):
        """Set the projection matrix computed by the app (16 floats,
        column-major, e.g. from ortho_pixels(w, h)); draw() pushes it to the
        shader via glUniformMatrix4fv. Call again when the render target
        changes size. If never called, draw() falls back to an ortho matrix
        built from the current GL viewport."""
        self.projection = np.asarray(matrix, dtype=np.float32).reshape(16)

    def _ensure_gl(self):
        if self._gl_ready:
            return
        self._prog = _link_program(PARTICLE_VERT, PARTICLE_FRAG)
        self._loc_tex = glGetUniformLocation(self._prog, "u_tex")
        self._loc_proj = glGetUniformLocation(self._prog, "u_projection")
        self._loc_texsize = glGetUniformLocation(self._prog, "u_tex_size")
        self._vao = glGenVertexArrays(1)
        self._vbo = glGenBuffers(1)
        glBindVertexArray(self._vao)
        glBindBuffer(GL_ARRAY_BUFFER, self._vbo)
        glBufferData(GL_ARRAY_BUFFER,
                     self.max_particles * 6 * self.VERT_FLOATS * 4,
                     None, GL_STREAM_DRAW)
        stride = self.VERT_FLOATS * 4
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(0))
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(8))
        glEnableVertexAttribArray(2)
        glVertexAttribPointer(2, 1, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(16))
        glEnableVertexAttribArray(3)
        glVertexAttribPointer(3, 1, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(20))
        glEnableVertexAttribArray(4)
        glVertexAttribPointer(4, 4, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(24))
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        self._gl_ready = True

    def load_texture(self, source):
        """Load a particle image, pyglet-independently. `source` is a file
        path (any format Pillow reads: png/jpg/...), a PIL.Image, or raw
        image file bytes (e.g. base64-decoded textureImageData from a .plist).
        The image is decoded to RGBA and uploaded to a GL texture;
        tex_width/tex_height are updated for ParticleSystem's size calculus."""
        self._ensure_gl()
        if isinstance(source, bytes):
            img = Image.open(io.BytesIO(source))
        elif isinstance(source, (str, os.PathLike)):
            img = Image.open(source)
        else:
            img = source
        img = img.convert("RGBA")
        # GL texture origin is bottom-left (like pyglet), Pillow's is top-left
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
        self.tex_width, self.tex_height = img.size
        data = img.tobytes()
        if self.tex_id is None:
            self.tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self.tex_id)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.tex_width, self.tex_height,
                     0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        glGenerateMipmap(GL_TEXTURE_2D)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glBindTexture(GL_TEXTURE_2D, 0)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 4)   # restore default for other uploaders

    def create_particle(self, blend_src, blend_dst):
        self.blend_src = blend_src
        self.blend_dst = blend_dst
        h = GLHandle()
        self.handles.append(h)
        return h

    def draw(self):
        # draws into the currently bound framebuffer; caller owns FBO/viewport
        self._ensure_gl()
        self.handles = [h for h in self.handles if not h.dead]
        n = min(len(self.handles), self.max_particles)
        if n == 0 or self.tex_id is None:
            return
        if self.projection is not None:
            proj = self.projection
        else:
            # fallback: derive an ortho matrix from the current viewport
            vp = glGetIntegerv(GL_VIEWPORT)
            res_w, res_h = int(vp[2]), int(vp[3])
            if res_w <= 0 or res_h <= 0:
                return
            proj = ortho_pixels(res_w, res_h)
        buf = np.empty((n * 6, self.VERT_FLOATS), dtype=np.float32)
        i = 0
        for h in self.handles[:n]:
            r, g, b = h.color
            cr, cg, cb, ca = r / 255.0, g / 255.0, b / 255.0, h.opacity / 255.0
            for ox, oy in self.CORNERS:
                buf[i] = (ox, oy, h.x, h.y, h.scale, h.rotation, cr, cg, cb, ca)
                i += 1
        glEnable(GL_BLEND)
        glBlendFunc(self.blend_src, self.blend_dst)
        glUseProgram(self._prog)
        glUniformMatrix4fv(self._loc_proj, 1, GL_FALSE, proj)
        glUniform2f(self._loc_texsize, self.tex_width, self.tex_height)
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.tex_id)
        glUniform1i(self._loc_tex, 0)
        glBindVertexArray(self._vao)
        glBindBuffer(GL_ARRAY_BUFFER, self._vbo)
        glBufferData(GL_ARRAY_BUFFER, buf.nbytes, buf, GL_STREAM_DRAW)
        glDrawArrays(GL_TRIANGLES, 0, n * 6)
        # reset state so other drawing in the same frame keeps working
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindTexture(GL_TEXTURE_2D, 0)
        glUseProgram(0)
        glDisable(GL_BLEND)

    def close(self):
        """Release GL objects (VBO, VAO, program, texture). Call when the
        emitter is discarded — demo code that spawns many emitters would
        otherwise leak one program + buffer per emitter."""
        if not self._gl_ready:
            return
        if self._vbo is not None:
            glDeleteBuffers(1, [self._vbo])
        if self._vao is not None:
            glDeleteVertexArrays(1, [self._vao])
        if self._prog is not None:
            glDeleteProgram(self._prog)
        if self.tex_id is not None:
            glDeleteTextures([self.tex_id])
        self._vbo = None
        self._vao = None
        self._prog = None
        self.tex_id = None
        self.handles = []
        self._gl_ready = False
