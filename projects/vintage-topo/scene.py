"""Blender scene for a vintage sheet with relief. Run by main.py, not directly:

    Blender -b --factory-startup --python scene.py -- spec.json

The model is the whole sheet as one white surface: the paper is flat at zero and the
terrain stands on it inside the neatline, so the terrain throws real shadows on the
margin. The camera is orthographic and looks straight down at the full sheet. The result
is light only (no map colors), saved as a linear RGB float grid; main.py multiplies it
onto the scan. The light is a distant sun, or a warm lamp near the sheet and outside
the frame.

Units are scan pixels: x is the column, y is minus the row, z is height.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

ALBEDO = 0.8


def build(spec):
    z = np.load(spec['heights'])                   # rows from the north, in scan pixels
    h, w = z.shape
    step = spec['step']
    co = np.empty((h, w, 3), 'float32')
    co[..., 0] = (np.arange(w)[None, :] + 0.5) * step
    co[..., 1] = -(np.arange(h)[:, None] + 0.5) * step
    co[..., 2] = z
    idx = np.arange(h * w, dtype=np.int32).reshape(h, w)
    quads = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
    quads = quads.reshape(-1, 4)                   # counter-clockwise from above

    mesh = bpy.data.meshes.new('sheet')
    mesh.vertices.add(h * w)
    mesh.vertices.foreach_set('co', co.ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set('vertex_index', quads.ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    # Smooth terrain, but the wall at the neatline stays flat: a smooth wall would bend
    # the normals of the terrain and the paper next to it and draw a false rim.
    inside = np.load(spec['inside']).ravel()[quads]
    wall = inside.any(axis=1) & ~inside.all(axis=1)
    mesh.polygons.foreach_set('use_smooth', ~wall)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new('sheet', mesh)
    bpy.context.collection.objects.link(obj)

    mat = bpy.data.materials.new('clay')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (ALBEDO, ALBEDO, ALBEDO, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    bsdf.inputs['Specular IOR Level'].default_value = 0.0
    obj.data.materials.append(mat)


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def camera(scene, spec):
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    top = spec['top'] + 1000
    cam.location = (spec['width'] / 2, -spec['height'] / 2, top)
    aim(cam, (0, 0, -1))                           # straight down, north up
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = 10, top + 1000
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.ortho_scale = spec['width']


def room(scene, color, strength):
    """Light from all directions. A valley sees less of it and is darker."""
    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (*color, 1)
    bg.inputs['Strength'].default_value = strength
    scene.world = world


def sun_light(scene, spec, light):
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    scene.collection.objects.link(sun)
    a, e = math.radians(light['sun_azimuth']), math.radians(light['sun_elevation'])
    aim(sun, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    # Sun and sky together put 1.0 on flat ground; `gain` then brings a face that looks
    # straight at the sun under 1.0. main.py divides by the flat value it measures.
    # Cycles divides a sun's strength by pi for a diffuse surface; the sky it does not.
    sky = light['sky']
    gain = 0.9 / ((1.0 - sky) / math.sin(e) + sky)
    sun.data.energy = gain * math.pi * (1.0 - sky) / math.sin(e)
    sun.data.angle = math.radians(light['sun_softness'])  # wide sun: soft shadow edges
    # A sun with a color gets a sky of the opposite color, so the two together stay
    # white on flat ground: the paper keeps its color, lit slopes go to the color of
    # the sun and shade goes to the color of the sky.
    r, g, b = light.get('sun_color', (1, 1, 1))
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    color = (r / luma, g / luma, b / luma)
    sun.data.color = color
    room(scene, tuple(max((1 - (1 - sky) * c) / sky, 0) for c in color), gain * sky)


def lamp_light(scene, spec, light):
    """A spot light near the sheet. Its rays are not parallel: the paper is brightest
    below the lamp, and the shadows point away from it and get longer with distance."""
    w, h = spec['width'], spec['height']
    x, y, z = (v * w for v in light['at'])         # page x and y from the top left
    place = Vector((x, -y, z))
    lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'SPOT'))
    scene.collection.objects.link(lamp)
    lamp.location = place
    aim(lamp, Vector((w / 2, -h / 2, 0)) - place)
    lamp.data.spot_size = math.radians(light['cone'])
    lamp.data.spot_blend = 0.6
    lamp.data.shadow_soft_size = light['radius'] * w      # a large lamp: soft shadows
    r, g, b = light['color']
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    lamp.data.color = (r / luma, g / luma, b / luma)
    # A point light of P watts puts P cos / (4 pi d^2) on a surface, and Cycles divides
    # by pi again for a diffuse surface. This power puts about 1.0 on the paper nearest
    # to the lamp, so `room` is a part of the lamp light there.
    near = Vector((min(max(x, 0), w), -min(max(y, 0), h), 0))
    d = (place - near).length
    lamp.data.energy = 0.9 * 4 * math.pi ** 2 * d ** 3 / z
    room(scene, light['room_color'], 0.9 * light['room'])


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
    scene.render.resolution_x = round(spec['width'] * spec['render_scale'])
    scene.render.resolution_y = round(spec['height'] * spec['render_scale'])
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'OPEN_EXR'   # linear, no view transform
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '32'
    scene.render.filepath = spec['exr']


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    render_settings(scene, spec)
    build(spec)
    camera(scene, spec)
    {'sun': sun_light, 'lamp': lamp_light}[spec['light']['kind']](scene, spec, spec['light'])
    bpy.ops.render.render(write_still=True)

    # The file comes back as scene-linear floats, rows from the bottom.
    image = bpy.data.images.load(spec['exr'])
    w, h = image.size
    px = np.empty(w * h * image.channels, 'float32')
    image.pixels.foreach_get(px)
    np.save(spec['out'], px.reshape(h, w, image.channels)[::-1, :, :3])


main()
