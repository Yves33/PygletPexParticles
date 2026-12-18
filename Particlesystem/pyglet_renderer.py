import io
import pyglet


class PygletRenderer(object):
    """Original pyglet rendering backend: one Sprite per particle, drawn
    through a single pyglet.graphics.Batch. Kept as the default renderer."""

    def __init__(self):
        self.batch=pyglet.graphics.Batch()
        self.texture=None
        self.tex_width=1
        self.tex_height=1

    def load_texture(self,source):
        # source: file path, or raw image file bytes (embedded plist texture)
        if isinstance(source, bytes):
            self.texture = pyglet.image.load("texture.png", file=io.BytesIO(source))
        else:
            self.texture = pyglet.image.load(source)
        self.texture.anchor_x = self.texture.width // 2           ## center picture
        self.texture.anchor_y = self.texture.height // 2
        self.tex_width=self.texture.width
        self.tex_height=self.texture.height

    def create_particle(self,blend_src,blend_dst):
        return pyglet.sprite.Sprite(self.texture,x=-1000,y=-1000,batch=self.batch,blend_src=blend_src,blend_dest=blend_dst)

    def draw(self):
        self.batch.draw()

    def close(self):
        self.batch=None
        self.texture=None
