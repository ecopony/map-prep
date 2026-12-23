"""Blender scene for the lake of map 9. Run by owens.py, not directly:

    Blender -b --factory-startup --python owens_scene.py -- spec.json

Units are page points, as in uphill_scene.py: x is page x, y is minus the depth, z is height.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def linear(c):
    c = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def material(name, color=None, rough=.9, alpha=1.0, glow=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = .2
    b.inputs['Alpha'].default_value = alpha
    if color is not None:
        b.inputs['Base Color'].default_value = (*color, 1)
        b.inputs['Emission Color'].default_value = (*color, 1)
        b.inputs['Emission Strength'].default_value = glow
    return mat


def mesh(name, co, faces, mat, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    me.materials.append(mat)
    return obj


def aim(obj, way):
    obj.rotation_euler = Vector(way).to_track_quat('-Z', 'Y').to_euler()


def sun(name, azimuth, elevation, energy, soft):
    obj = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
    bpy.context.collection.objects.link(obj)
    a, e = math.radians(azimuth), math.radians(elevation)
    aim(obj, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    obj.data.energy, obj.data.angle = energy, math.radians(soft)


def by_height(mat, base, top, lines=None, fade=False):
    """Fine level lines on a cut side, or a side that goes clear toward its foot."""
    tree = mat.node_tree
    shader = tree.nodes['Principled BSDF']

    def node(kind, *values, **props):
        n = tree.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in enumerate(values):
            if isinstance(v, bpy.types.NodeSocket):
                tree.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n.outputs[0]
    place = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tree.nodes.new('ShaderNodeNewGeometry').outputs['Position'], place.inputs[0])
    z = place.outputs['Z']
    if fade:
        tree.links.new(node('ShaderNodeMapRange', z, base, top, 0, 1), shader.inputs['Alpha'])
    if lines:
        step = node('ShaderNodeMath', z, lines['every'], operation='DIVIDE')
        part = node('ShaderNodeMath', step, operation='FRACT')
        on = node('ShaderNodeMath', part, lines['width'] / lines['every'], operation='LESS_THAN')
        plain = (*shader.inputs['Base Color'].default_value,)
        color = node('ShaderNodeMixRGB', on, plain, (*linear(lines['color']), 1))
        tree.links.new(color, shader.inputs['Base Color'])


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    m = np.load(spec['model'])
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    xyz, salt = m['xyz'], np.clip(m['salt'], 0, 1)
    rows, cols, _ = xyz.shape
    i = np.arange(rows * cols).reshape(rows, cols)
    quads = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    top = material('land', rough=.95)
    land = mesh('land', xyz.reshape(-1, 3).tolist(), quads.tolist(), top, True)
    s = np.clip((salt.ravel() - .4) / .2, 0, 1)[:, None]
    color = linear(spec['ground']) * (1 - s) + linear(spec['salt']) * s
    layer = land.data.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT')
    layer.data.foreach_set('color', np.column_stack((color, np.ones(len(color)))).ravel())
    tint = top.node_tree.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'tint'
    top.node_tree.links.new(tint.outputs['Color'],
                            top.node_tree.nodes['Principled BSDF'].inputs['Base Color'])

    base = spec['base']
    cut = spec['cut']
    side = material('cut side', linear(cut['color']))
    if cut.get('lines') or cut.get('fade'):
        by_height(side, base, 0, cut.get('lines'), cut.get('fade'))
    for k, edge in enumerate((xyz[0], xyz[-1], xyz[:, 0], xyz[:, -1])):
        n = len(edge)
        low = edge.copy()
        low[:, 2] = edge[:, 2] - cut['skin'] if cut.get('skin') else base
        if cut.get('fade') and k in (1, 2):      # the far sides would show through
            continue
        a = np.arange(n - 1)
        mesh(f'side {k}', np.vstack((edge, low)).tolist(),
             np.column_stack((a, a + 1, a + 1 + n, a + n)).tolist(), side)

    if spec['water']:
        shore = np.array(spec['shore'])
        mat = material('water', linear(spec['water']), .15, spec['clear'])
        mesh('water', np.column_stack((shore, np.zeros(len(shore)))).tolist(),
             [list(range(len(shore)))], mat).visible_shadow = False

    curve = bpy.data.curves.new('aqueduct', 'CURVE')
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = '3D', spec['pipe'] / 2, 8
    line, p = curve.splines.new('POLY'), m['pipe'] + [0, 0, spec['pipe'] / 2]
    line.points.add(len(p) - 1)
    line.points.foreach_set('co', np.column_stack((p, np.ones(len(p)))).ravel())
    bpy.context.collection.objects.link(bpy.data.objects.new('aqueduct', curve))
    curve.materials.append(material('pipe', linear(spec['pipe color']), .35, glow=.2))

    bpy.ops.mesh.primitive_plane_add(size=9000, location=(600, -3000, base - spec['gap']))
    bpy.context.object.is_shadow_catcher = True

    tilt, up = float(m['tilt']), float(m['up'])
    scene = bpy.context.scene
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    look = Vector((0, up, -tilt))
    cam.location = Vector((spec['width'] / 2, -spec['height'] / 2 / tilt, 0)) - look * 6000
    aim(cam, look)
    cam.data.type, cam.data.sensor_fit = 'ORTHO', 'HORIZONTAL'
    cam.data.clip_start, cam.data.clip_end = 10, 20000
    cam.data.ortho_scale = spec['width']
    sun('sun', 300, spec['sun'], 2.7, 9)
    sun('front', 200, 35, .7, 20)
    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (1, 1, 1, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .5
    scene.world = world
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = spec['samples'], True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == 'METAL'
        scene.cycles.device = 'GPU'
    except Exception as err:
        print('GPU not used:', err)
    scene.render.resolution_x = round(spec['width'] * spec['ppi'] / 72)
    scene.render.resolution_y = round(spec['height'] * spec['ppi'] / 72)
    # Only the block and its shadow. The rest of the picture stays clear.
    px, py = xyz[..., 0], -xyz[..., 1] * tilt
    scene.render.use_border = True
    scene.render.border_min_x = max(px.min() - 20, 0) / spec['width']
    scene.render.border_max_x = min(px.max() + 260, spec['width']) / spec['width']
    scene.render.border_min_y = max(1 - (py.max() + 260) / spec['height'], 0)
    scene.render.border_max_y = 1 - (py.min() - 80) / spec['height']
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = spec['out']
    bpy.ops.render.render(write_still=True)


main()
