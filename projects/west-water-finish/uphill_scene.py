"""Blender scene for map 8. Run by uphill_3d.py, not directly:

    Blender -b --factory-startup --python uphill_scene.py -- spec.json

Units are page points: x is page x, y is minus the depth s, z is height. The camera gives the
projection of central-arizona-project/page.py, so uphill.py can put its labels on the image.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def linear(hex_color):
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return (*lin.tolist(), 1.0)


def add_mesh(name, co, quads, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(co))
    mesh.vertices.foreach_set('co', np.asarray(co, 'float32').ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set('vertex_index', quads.astype(np.int32).ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    if smooth:
        mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def material(name, color, rough, specular=.3, coat=0.0, glow=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = specular
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = .2
    b.inputs['Emission Color'].default_value = color
    b.inputs['Emission Strength'].default_value = glow
    return mat


def land(m, spec):
    z, c = m['z'], float(m['cell'])
    rows, cols = z.shape
    co = np.empty((rows, cols, 3), 'float32')
    co[..., 0] = float(m['x0']) + np.arange(cols)[None] * c
    co[..., 1] = -(float(m['s0']) + np.arange(rows)[:, None] * c)
    co[..., 2] = z
    flat = co.reshape(-1, 3)
    i = np.arange(rows * cols, dtype=np.int64).reshape(rows, cols)
    quads = np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1).reshape(-1, 4)
    obj = add_mesh('land', flat, quads)
    # The texture is the flat page: rivers, lakes and borders on the color of the ground.
    uv = np.column_stack((flat[:, 0] / spec['width'],
                          1 + flat[:, 1] * float(m['tilt']) / spec['height']))
    layer = obj.data.uv_layers.new(name='page')
    layer.data.foreach_set('uv', uv[quads.ravel()].astype('float32').ravel())
    mat = material('land', (1, 1, 1, 1), .95, .1)
    image = mat.node_tree.nodes.new('ShaderNodeTexImage')
    image.image = bpy.data.images.load(spec['texture'])
    image.extension = 'EXTEND'
    b = mat.node_tree.nodes['Principled BSDF']
    mat.node_tree.links.new(image.outputs['Color'], b.inputs['Base Color'])
    obj.data.materials.append(mat)


def clear_ground(spec):
    """A plane that takes the shadow and hides what is below it, and is clear in the image."""
    bpy.ops.mesh.primitive_plane_add(size=9000, location=(spec['width'] / 2, -spec['height'], 0))
    bpy.context.object.data.materials.append(material('ground', linear('#38393A'), .95, .1))
    bpy.context.object.is_shadow_catcher = True


def calm(foot, size=4.0, step=.25):
    """The canal without its small bends, which would make the wall look corrugated.

    Evened out by distance (points), not by row: rows are far apart in the tunnels, and some lie
    on the same point. Returns the canal at each row, the canal at even steps, and the row that
    each step belongs to, whole and with its fraction.
    """
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(foot, axis=0).T))]
    even = np.arange(0, far[-1] + step, step)
    pad = int(3 * size / step)
    bell = np.exp(-.5 * (np.arange(-pad, pad + 1) * step / size) ** 2)
    out, clean = foot.copy(), np.empty((len(even), 2))
    for j in (0, 1):
        v = np.interp(even, far, foot[:, j])
        v = np.r_[2 * v[0] - v[pad:0:-1], v, 2 * v[-1] - v[-2:-pad - 2:-1]]
        clean[:, j] = np.convolve(v, bell / bell.sum(), 'valid')
        out[:, j] = np.interp(far, even, clean[:, j])
    row = np.clip(np.searchsorted(far, even, 'right') - 1, 0, len(foot) - 1)
    return out, clean, row, np.interp(even, far, np.arange(len(foot)))


def wall(m, spec):
    """A slab along the canal, from below the land to the water level."""
    _, even, row, part = calm(m['foot'])
    n = len(even)
    # The slab ends at the center of the pipe that lies on it.
    wide = dict(spec['pipes'])
    plant = m['plant'][row]
    after = np.minimum(row + 1, len(m['level']) - 1)
    level = m['level'][row]
    run = m['plant'][after] == plant               # between two plants the level is a slope
    level = np.where(run, level + (m['level'][after] - level) * (part - row), level)
    level = level - np.array([wide[p] / 2 for p in plant]) / float(m['up'])
    way = np.gradient(even, axis=0)
    way /= np.maximum(np.hypot(*way.T), 1e-6)[:, None]
    side = np.column_stack((-way[:, 1], way[:, 0])) * spec['thick'] / 2
    low = np.full(n, -40.0)
    parts = []
    for edge, z in ((even + side, low), (even + side, level), (even - side, level),
                    (even - side, low)):
        parts.append(np.column_stack((edge[:, 0], -edge[:, 1], z)))
    co = np.concatenate(parts)
    a = np.arange(n - 1)
    quads = [np.column_stack((a + p * n, a + 1 + p * n, a + 1 + q * n, a + q * n))
             for p, q in ((0, 1), (1, 2), (2, 3))]
    for e in (0, n - 1):
        quads.append(np.array([[e, e + n, e + 2 * n, e + 3 * n]]))
    obj = add_mesh('wall', co, np.concatenate(quads), smooth=False)
    obj.data.materials.append(material('wall', linear(spec['wall']), .6, .3, glow=.05))
    return obj


def pipe(points, r, mat, name):
    """A round pipe; from every side it is 2 r wide, so the width stays true."""
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = r, 12, True
    line = curve.splines.new('POLY')
    line.points.add(len(points) - 1)
    line.points.foreach_set('co', np.column_stack((points, np.ones(len(points)))).ravel())
    line.use_smooth = True
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat)
    return obj


def ball(at, r, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=at, segments=48, ring_count=24)
    obj = bpy.context.object
    obj.data.shade_smooth()
    obj.data.materials.append(mat)
    return obj


STYLES = {   # straight: sections and elbows; rings: joints; the rest is the surface
    'soft': dict(straight=False, rings=False, rough=.22, coat=.6, glow=.25, metal=0),
    'rings': dict(straight=False, rings=True, rough=.42, coat=0, glow=.10, metal=0),
    'sections': dict(straight=True, rings=True, rough=.42, coat=0, glow=.10, metal=0),
    'satin': dict(straight=True, rings=True, rough=.38, coat=0, glow=.10, metal=.28),
    'metal': dict(straight=True, rings=True, rough=.34, coat=0, glow=.10, metal=.55),
}


def simple(p, slack):
    """The corners of a path that stays within `slack` of p (Douglas and Peucker)."""
    keep, todo = {0, len(p) - 1}, [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        way = p[b] - p[a]
        way = way / max(np.linalg.norm(way), 1e-9)
        off = p[a + 1:b] - p[a]
        gap = np.linalg.norm(off - np.outer(off @ way, way), axis=1)
        k = int(gap.argmax())
        if gap[k] > slack:
            k += a + 1
            keep.add(k)
            todo += [(a, k), (k, b)]
    return p[sorted(keep)]


def cylinder(a, b, r, mat, name):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=(b - a).length,
                                        location=(a + b) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (b - a).to_track_quat('Z', 'Y').to_euler()
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))   # round side, flat ends
    obj.data.materials.append(mat)
    return obj


def joints(p, r, mat, every):
    """Rings on a path: near each end and at even distances between."""
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    first, last = 1.15 * r, far[-1] - 1.15 * r
    if last <= first:
        return []
    count = max(int(round((last - first) / every)), 1)
    places = np.linspace(first, last, count + 1)
    if last - first < 2 * r:                       # a short lift has room for one ring
        places = [far[-1] / 2]
    out = []
    for d in places:
        a, b = (np.array([np.interp(d + e, far, p[:, j]) for j in range(3)])
                for e in (-.13 * r, .13 * r))
        out.append(cylinder(a, b, 1.09 * r, mat, 'joint'))
    return out


def water(m, spec, style):
    look = STYLES[style]
    mat = material('water', linear(spec['water']), look['rough'], .4, look['coat'], look['glow'])
    mat.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = look['metal']
    ring = material('joint', linear(spec['joint']), look['rough'], .4, 0, .04)
    foot, level, plant = calm(m['foot'])[0], m['level'], m['plant']
    tilt, up = float(m['tilt']), float(m['up'])
    out, before = [], None
    for number, wide in spec['pipes']:
        r = wide / 2
        on = np.flatnonzero(plant == number)
        on = np.r_[on, min(on[-1] + 1, len(plant) - 1)]
        z = level[on].copy()
        z[-1] = z[-2]
        # The top edge of the pipe on the page is the true height.
        # A thin pipe goes to the front of the slab, along the line of sight, so it does not hide.
        near = max(spec['thick'] * .75 - r + .3, 0)
        p = np.column_stack((foot[on, 0], -foot[on, 1] - near, z - r / up + near * tilt / up))
        gap = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        step = max(r * .25, .4)
        at = np.linspace(0, gap[-1], max(int(gap[-1] / step), 2))
        p = np.column_stack([np.interp(at, gap, p[:, j]) for j in range(3)])
        size = max(int(r * 1.8 / step), 1)         # bends smaller than the pipe go away
        if len(p) > size + 1:
            for j in (0, 1):
                v = np.r_[2 * p[0, j] - p[size:0:-1, j], p[:, j],
                          2 * p[-1, j] - p[-2:-size - 2:-1, j]]
                p[:, j] = np.convolve(v, np.ones(2 * size + 1) / (2 * size + 1), 'valid')
        start = p[0].copy()
        start[2] = 0 if before is None else before[2]
        lift = before is not None or spec.get('first_lift', True)   # map 9 starts high
        if look['straight']:
            p = simple(p, max(.16 * r, .25))
            for a, b in zip(p[:-1], p[1:]):
                out.append(cylinder(a, b, r, mat, f'run {number}'))
            out += [ball(q, r * .999, mat) for q in p[1:-1]]
        else:
            out.append(pipe(p, r, mat, f'run {number}'))
        riser = np.array([start, p[0]])
        out += [ball(p[0], r, mat), ball(p[-1], r, mat)]
        if lift:
            out += [pipe(riser, r, mat, f'lift {number}'), ball(start, r * .98, mat)]
        if look['rings'] and r > 2:                # on a thinner pipe a ring is only a dot
            out += joints(p, r, ring, 5.5 * r) + (joints(riser, r, ring, 5.5 * r) if lift else [])
        before = p[-1]
    return out


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def sun(name, azimuth, elevation, energy, soft):
    """azimuth: where the light comes from, in degrees from the top of the page, clockwise."""
    obj = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
    bpy.context.collection.objects.link(obj)
    a, e = math.radians(azimuth), math.radians(elevation)
    aim(obj, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    obj.data.energy, obj.data.angle = energy, math.radians(soft)
    return obj


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    m = np.load(spec['model'])
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    scene = bpy.context.scene
    if spec['mix']:
        clear_ground(spec)
    else:
        land(m, spec)
    slab = wall(m, spec)

    tilt, up = float(m['tilt']), float(m['up'])
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    look = Vector((0, up, -tilt))
    cam.location = Vector((spec['width'] / 2, -spec['height'] / 2 / tilt, 0)) - look * 6000
    aim(cam, look)
    cam.data.type, cam.data.sensor_fit = 'ORTHO', 'HORIZONTAL'
    cam.data.clip_start, cam.data.clip_end = 10, 20000
    cam.data.ortho_scale = spec['width']

    light = spec['light']
    sun('sun', light['azimuth'], light['elevation'],
        math.pi * (1 - light['sky']) / math.sin(math.radians(light['elevation'])), light['soft'])
    # The sun is behind the wall, so the land reads right; this light is for the blue parts only.
    fill = sun('front', light['front_azimuth'], 30, light['front'], 20)
    group = bpy.data.collections.new('blue')
    group.objects.link(slab)
    fill.light_linking.receiver_collection = group
    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (1, 1, 1, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = light['sky']
    scene.world = world

    scene.render.engine = 'CYCLES'
    scene.cycles.samples = spec['samples']
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == 'METAL'    # with the CPU too, it is slower
        scene.cycles.device = 'GPU'
        print('GPU:', [d.name for d in prefs.devices if d.use])
    except Exception as err:                       # the CPU still renders
        print('GPU not used:', err)
    scene.render.resolution_x = round(spec['width'] * spec['ppi'] / 72)
    scene.render.resolution_y = round(spec['height'] * spec['ppi'] / 72)
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = spec['mix']
    scene.render.image_settings.color_mode = 'RGBA' if spec['mix'] else 'RGB'
    if spec['crop']:                               # page points: left, top, right, bottom
        x0, y0, x1, y1 = spec['crop']
        scene.render.use_border = scene.render.use_crop_to_border = True
        scene.render.border_min_x, scene.render.border_max_x = x0 / spec['width'], x1 / spec['width']
        scene.render.border_min_y = 1 - y1 / spec['height']
        scene.render.border_max_y = 1 - y0 / spec['height']
    for style, out in spec['styles'].items():
        parts = water(m, spec, style)
        for obj in parts:
            group.objects.link(obj)
        scene.render.filepath = out
        if spec['blend']:
            bpy.ops.wm.save_as_mainfile(filepath=spec['blend'])
        bpy.ops.render.render(write_still=True)
        for obj in parts:
            bpy.data.objects.remove(obj)


main()
