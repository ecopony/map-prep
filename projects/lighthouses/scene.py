"""Blender scene for the lighthouse map. Run by main.py, not directly:

    Blender -b --factory-startup --python scene.py -- spec.json

The model is the terrain at night. Each lighthouse is a real lamp, so hills facing a
light are bright and the land behind them is in shadow. Two images are rendered with the
same camera: the lamps only, and a weak moon only. main.py puts them together, so the
balance can change without a new render.

Units are kilometres: x is east, y is north, z is height, from the lower left corner.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def build(spec):
    z = np.load(spec['heights'])                   # rows from the north, in km
    h, w = z.shape
    step = spec['step']
    co = np.empty((h, w, 3), 'float32')
    co[..., 0] = (np.arange(w)[None, :] + 0.5) * step + spec['x0']
    co[..., 1] = spec['height'] - spec['y0'] - (np.arange(h)[:, None] + 0.5) * step
    co[..., 2] = z
    idx = np.arange(h * w, dtype=np.int32).reshape(h, w)
    quads = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
    quads = quads.reshape(-1, 4)                   # counter-clockwise from above

    mesh = bpy.data.meshes.new('land')
    mesh.vertices.add(h * w)
    mesh.vertices.foreach_set('co', co.ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set('vertex_index', quads.ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(quads), dtype=bool))
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new('land', mesh)
    bpy.context.collection.objects.link(obj)

    mat = bpy.data.materials.new('clay')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.8, 0.8, 0.8, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    bsdf.inputs['Specular IOR Level'].default_value = 0.0
    obj.data.materials.append(mat)


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def camera(scene, spec):
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (spec['width'] / 2, spec['height'] / 2, 200)
    aim(cam, (0, 0, -1))
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = 1, 400
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.ortho_scale = spec['width']


def lamp(scene, light):
    """A lamp that ends at the range of the lighthouse.

    A lamp at height h puts I h / d on flat water at distance d (with constant falloff),
    so a low lamp leaves the sea black. The strength is multiplied by (d / h) ** 0.55,
    which gives back part of that loss, and by a curve that is 0 at the range.
    """
    data = bpy.data.lights.new(light['name'], 'POINT')
    obj = bpy.data.objects.new(light['name'], data)
    scene.collection.objects.link(obj)
    obj.location = (light['x'], light['y'], light['z'])
    data.shadow_soft_size = light['radius']
    data.energy = 1.0
    data.color = light['color']
    data.use_nodes = True
    nodes, links = data.node_tree.nodes, data.node_tree.links

    def math_node(op, a, b=None, clamp=False):
        n = nodes.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                links.new(v, n.inputs[i])
        return n.outputs[0]

    d = nodes.new('ShaderNodeLightPath').outputs['Ray Length']
    edge = math_node('SUBTRACT', 1.0, math_node('DIVIDE', d, light['range']), clamp=True)
    edge = math_node('POWER', edge, 1.4)
    lift = math_node('POWER', math_node('DIVIDE', d, light['lift']), 0.55)
    falloff = nodes.new('ShaderNodeLightFalloff')
    falloff.inputs['Strength'].default_value = light['power']
    strength = math_node('MULTIPLY', math_node('MULTIPLY', edge, lift),
                         falloff.outputs['Constant'])
    if light['beam'] is not None:
        strength = math_node('MULTIPLY', strength, beam(nodes, links, math_node, light))
    links.new(strength, nodes['Emission'].inputs['Strength'])
    return obj


def beam(nodes, links, math_node, light):
    """1 inside the beam, 0.03 outside it (0 for a sector), with a soft edge. Only the compass direction
    counts, so the beam lights the ground below the lamp and high slopes far away."""
    split = nodes.new('ShaderNodeSeparateXYZ')     # from the lamp to the ground
    links.new(nodes.new('ShaderNodeNewGeometry').outputs['Incoming'], split.inputs[0])
    x, y = split.outputs[0], split.outputs[1]
    a, half, soft = (math.radians(light[k]) for k in ('beam', 'half', 'soft'))
    along = math_node('ADD', math_node('MULTIPLY', x, math.sin(a)),
                      math_node('MULTIPLY', y, math.cos(a)))
    flat = math_node('SQRT', math_node('ADD', math_node('MULTIPLY', x, x),
                                       math_node('MULTIPLY', y, y)))
    off = math_node('ARCCOSINE', math_node('MINIMUM', math_node('DIVIDE', along, flat), 0.999999))
    ramp = nodes.new('ShaderNodeMapRange')
    ramp.interpolation_type = 'SMOOTHSTEP'
    links.new(off, ramp.inputs['Value'])
    ramp.inputs['From Min'].default_value = half - soft
    ramp.inputs['From Max'].default_value = half + soft
    ramp.inputs['To Min'].default_value = 1.0
    ramp.inputs['To Max'].default_value = 0.03 if light['air'] else 0.0
    return ramp.outputs['Result']


def moon(scene, spec):
    sun = bpy.data.objects.new('moon', bpy.data.lights.new('moon', 'SUN'))
    scene.collection.objects.link(sun)
    a, e = math.radians(spec['azimuth']), math.radians(spec['elevation'])
    aim(sun, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    sun.data.energy = math.pi * (1 - spec['sky']) / math.sin(e)
    sun.data.angle = math.radians(spec['softness'])
    return sun


def world(scene, strength):
    if scene.world is None:
        scene.world = bpy.data.worlds.new('world')
        scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (1, 1, 1, 1)
    bg.inputs['Strength'].default_value = strength


def render_settings(scene, spec):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = spec['samples']
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 2
    scene.cycles.use_light_tree = False            # it guesses wrong with this falloff
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:                                           # GPU if there is one
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    except Exception as err:                       # the CPU still renders
        print('GPU not used:', err)
    scene.render.resolution_x, scene.render.resolution_y = spec['pixels']
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'OPEN_EXR'   # linear, no view transform
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '32'


def shoot(scene, stem):
    scene.render.filepath = stem + '.exr'
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(stem + '.exr')
    w, h = image.size
    px = np.empty(w * h * image.channels, 'float32')
    image.pixels.foreach_get(px)
    np.save(stem + '.npy', px.reshape(h, w, image.channels)[::-1, :, :3])


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    scene.world = None
    render_settings(scene, spec)
    build(spec)
    camera(scene, spec)
    world(scene, 0.0)
    lamps = [lamp(scene, light) for light in spec['lights']]
    shoot(scene, spec['lamps'])
    for obj in lamps:
        obj.hide_render = True
    if spec.get('moonlight'):
        moon(scene, spec['moon'])
        world(scene, spec['moon']['sky'])
        shoot(scene, spec['moonlight'])


main()
