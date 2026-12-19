"""Blender scene for the relief style. Run by relief.py, not directly:

    Blender -b --factory-startup --python relief_scene.py -- spec.json

The scene is in page points: x is page x, y is minus page y, z is height. The camera is
orthographic, looks north and frames the page exactly, so relief.py can put vector work
on the image with the same projection. The ground is a shadow catcher: it is transparent
in the image but takes shadows and hides what is behind it.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def linear(hex_color):
    """sRGB hex -> linear RGBA, which is what Blender color attributes hold."""
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.append(lin, 1.0).astype('float32')


def mesh_object(name, co, quads):
    """An object from a subset of the grid's quads. Unused vertices are left out."""
    used, quads = np.unique(quads, return_inverse=True)
    quads = quads.reshape(-1, 4).astype(np.int32)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(used))
    mesh.vertices.foreach_set('co', co[used].ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set('vertex_index', quads.ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def paper(name, color=None):
    """Matte paper. Without a color it takes the 'col' attribute of each face."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Specular IOR Level'].default_value = 0.15
    if color is None:
        attr = nodes.new('ShaderNodeAttribute')
        attr.attribute_name = 'col'
        links.new(attr.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = color
    return mat


def build(spec):
    cls = np.load(spec['grid'])                    # -1 is ground, else the class
    land = cls >= 0
    z = np.append(np.array(spec['heights'], 'float32'), 0.0)[cls]   # -1 -> 0
    h, w = cls.shape
    co = np.empty((h, w, 3), 'float32')
    co[..., 0] = spec['x0'] + np.arange(w)[None, :] * spec['cell']
    co[..., 1] = -(spec['y0'] + np.arange(h)[:, None] * spec['cell'])
    co[..., 2] = z
    co = co.reshape(-1, 3)
    idx = np.arange(h * w, dtype=np.int64).reshape(h, w)
    quads = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
    quads = quads.reshape(-1, 4)                   # counter-clockwise from above
    land, cls, z = land.ravel(), cls.ravel(), z.ravel()
    on_land = land[quads].any(axis=1)

    relief = quads[on_land]
    obj = mesh_object('relief', co, relief)
    # One color per face: that of its highest land vertex, so the wall of a step takes
    # the color of the upper band, like the edge of a cut sheet.
    best = np.argmax((z + np.where(land, 1e4, 0))[relief], axis=1)
    face_cls = cls[relief[np.arange(len(relief)), best]]
    palette = np.stack([linear(c) for c in spec['colors']])
    attr = obj.data.attributes.new('col', 'FLOAT_COLOR', 'FACE')
    attr.data.foreach_set('color', palette[face_cls].ravel())
    obj.data.materials.append(paper('bands'))
    if spec.get('smooth'):
        obj.data.shade_smooth()

    ground = mesh_object('ground', co, quads[~on_land])
    grounds = [ground]
    x0, y0 = spec['x0'], spec['y0']
    x1, y1, far = x0 + (w - 1) * spec['cell'], y0 + (h - 1) * spec['cell'], 5000
    for a, b, c, d in [(x0 - far, x0, y0 - far, y1 + far), (x1, x1 + far, y0 - far, y1 + far),
                       (x0, x1, y0 - far, y0), (x0, x1, y1, y1 + far)]:
        bpy.ops.mesh.primitive_plane_add(size=1, location=((a + b) / 2, -(c + d) / 2, 0))
        bpy.context.object.scale = (b - a, d - c, 1)
        grounds.append(bpy.context.object)
    mat = paper('ground', linear(spec['ground']))
    for g in grounds:
        g.data.materials.append(mat)
        g.is_shadow_catcher = True


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def camera_and_light(scene, spec):
    """The image is the page: page y = height/2 + (y - anchor) sin(tilt) - z cos(tilt)."""
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    t = math.radians(spec['tilt'])                 # 90 = straight down
    look = Vector((0, math.cos(t), -math.sin(t)))
    cam.location = Vector((spec['width'] / 2, -spec['anchor'], 0)) - look * 6000
    aim(cam, look)
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = 10, 20000
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.ortho_scale = spec['width']

    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    scene.collection.objects.link(sun)
    a, e = math.radians(spec['sun_azimuth']), math.radians(spec['sun_elevation'])
    aim(sun, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    # Sun and sky together put 1.0 on a flat top, so flat tops show the band colors.
    # Cycles divides a sun's strength by pi for a diffuse surface; the sky it does not.
    sky = spec['sky']
    sun.data.energy = math.pi * (1.0 - sky) / math.sin(e)
    sun.data.angle = math.radians(spec['sun_softness'])

    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (1, 1, 1, 1)
    bg.inputs['Strength'].default_value = sky
    scene.world = world


def render_settings(scene, spec):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = spec['samples']
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    try:                                           # GPU if there is one
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    except Exception as err:                       # the CPU still renders
        print('GPU not used:', err)
    scale = spec['ppi'] / 72
    scene.render.resolution_x = round(spec['width'] * scale)
    scene.render.resolution_y = round(spec['height'] * scale)
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Standard'   # keep the band colors
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = spec['out']


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    render_settings(scene, spec)
    build(spec)
    camera_and_light(scene, spec)
    bpy.ops.render.render(write_still=True)


main()
