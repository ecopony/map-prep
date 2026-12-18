"""Blender scene for the 3D water-balance relief. Run by main.py, not directly:

    Blender -b --factory-startup --python scene.py -- --grid ... --out ... [options]

The height of the land is the water balance itself, not terrain.

surface
    terraces  one flat step per class of water_balance_classes (stacked cut paper)
    smooth    the continuous balance, clamped to the outer class values
base
    slab      the ground is below the largest deficit: the country is a solid block,
              thick in the East and thin in the West
    pit       the ground is at zero: surplus stands above the table, deficit is a hole
"""
import argparse
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

# water_balance_classes: breaks (inches) and colors, deficit to surplus.
BREAKS = [-40, -20, -10, -5, 0, 5, 10, 20, 40]
COLORS = ['#543005', '#8c510a', '#bf812d', '#dfc27d', '#f9f0da',
          '#7fcbbd', '#38a493', '#0d8172', '#03604f', '#003c30']
# Step height per class, in inches: class midpoints, with the open tails set to +-50.
LEVELS = [-50, -30, -15, -7.5, -2.5, 2.5, 7.5, 15, 30, 50]
GROUND = '#e9e6dd'
MAP_WIDTH = 10.0        # scene units, west to east
SKY = 0.4               # share of the light on a flat top that is sky fill, not sun


def linear(hex_color):
    """sRGB hex -> linear RGBA, which is what Blender color attributes hold."""
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.append(lin, 1.0).astype('float32')


def build_mesh(grid_path, surface, base, k):
    data = np.load(grid_path)
    classed = data['classed']
    land = np.isfinite(classed)
    cls = np.digitize(np.nan_to_num(classed), BREAKS)       # 0..9
    if surface == 'terraces':
        z = np.array(LEVELS, 'float32')[cls]
    else:
        z = np.clip(np.nan_to_num(data['smooth']), LEVELS[0], LEVELS[-1])
    floor = (LEVELS[0] - 15) if base == 'slab' else 0.0
    z = np.where(land, z, floor).astype('float32') * k

    h, w = z.shape
    cell = MAP_WIDTH / (w - 1)
    xs = (np.arange(w) - (w - 1) / 2) * cell
    ys = ((h - 1) / 2 - np.arange(h)) * cell                # row 0 is north
    co = np.empty((h, w, 3), 'float32')
    co[..., 0] = xs[None, :]
    co[..., 1] = ys[:, None]
    co[..., 2] = z

    idx = np.arange(h * w, dtype=np.int32).reshape(h, w)
    quads = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
    quads = quads.reshape(-1, 4)                            # counter-clockwise from above
    n = len(quads)

    mesh = bpy.data.meshes.new('water_balance')
    mesh.vertices.add(h * w)
    mesh.vertices.foreach_set('co', co.ravel())
    mesh.loops.add(n * 4)
    mesh.loops.foreach_set('vertex_index', quads.ravel())
    mesh.polygons.add(n)
    mesh.polygons.foreach_set('loop_start', np.arange(0, n * 4, 4, dtype=np.int32))
    mesh.update(calc_edges=True)

    # One color per face: that of its highest land vertex, so a step's wall takes the
    # color of the upper class (a cut paper edge) and a coast wall takes the land color.
    palette = np.stack([linear(c) for c in COLORS] + [linear(GROUND)])
    vcls = np.where(land, cls, len(COLORS)).ravel()
    key = (z + np.where(land, 1e3, 0)).ravel()
    best = np.argmax(key[quads], axis=1)
    face_cls = vcls[quads[np.arange(n), best]]
    attr = mesh.attributes.new('col', 'FLOAT_COLOR', 'FACE')
    attr.data.foreach_set('color', palette[face_cls].ravel())

    obj = bpy.data.objects.new('water_balance', mesh)
    bpy.context.collection.objects.link(obj)
    return obj, floor * k, (h - 1) * cell


def material():
    mat = bpy.data.materials.new('paper')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes['Principled BSDF']
    attr = nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'col'
    links.new(attr.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Specular IOR Level'].default_value = 0.15
    return mat


def ground_frame(z, map_height):
    """The ground outside the grid: four planes around it, so that a pit stays open."""
    mat = bpy.data.materials.new('ground')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = linear(GROUND)
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Specular IOR Level'].default_value = 0.15
    x, y, far = MAP_WIDTH / 2, map_height / 2, 100.0
    for x0, x1, y0, y1 in [(-far, -x, -far, far), (x, far, -far, far),
                           (-x, x, y, far), (-x, x, -far, -y)]:
        bpy.ops.mesh.primitive_plane_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, z))
        plane = bpy.context.object
        plane.scale = (x1 - x0, y1 - y0, 1)
        plane.data.materials.append(mat)


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def camera_and_light(scene, map_height, tilt, azimuth, sun_elevation):
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    t = math.radians(tilt)                                  # 90 = straight down
    look = Vector((0, math.cos(t), -math.sin(t)))           # from the south, to the north
    cam.location = -look * 40
    aim(cam, look)
    cam.data.type = 'ORTHO'
    cam.data.clip_end = 200
    aspect = scene.render.resolution_x / scene.render.resolution_y
    cam.data.ortho_scale = max(MAP_WIDTH * 1.06, map_height * math.sin(t) * 1.12 * aspect)

    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    scene.collection.objects.link(sun)
    a, e = math.radians(azimuth), math.radians(sun_elevation)
    aim(sun, (-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e)))
    # Sun and sky together put 1.0 on a flat top, so flat tops show the palette's hexes.
    # Cycles divides a sun's strength by pi for a diffuse surface; the sky it does not.
    sun.data.energy = math.pi * (1.0 - SKY) / math.sin(e)
    sun.data.angle = math.radians(6)                        # soft shadow edges

    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (1, 1, 1, 1)
    bg.inputs['Strength'].default_value = SKY               # fill light in the shadows
    scene.world = world


def render_settings(scene, out, draft):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 24 if draft else 160
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    try:                                                    # GPU if there is one
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    except Exception as err:                                # CPU still renders
        print('GPU not used:', err)
    scene.render.resolution_x = 3300
    scene.render.resolution_y = 2100
    scene.render.resolution_percentage = 50 if draft else 100
    scene.view_settings.view_transform = 'Standard'         # keep the palette's hexes
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grid', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--surface', choices=['terraces', 'smooth'], default='terraces')
    ap.add_argument('--base', choices=['slab', 'pit'], default='slab')
    ap.add_argument('--exaggeration', type=float, default=0.006,
                    help='scene units per inch (the map is 10 units wide)')
    ap.add_argument('--tilt', type=float, default=58)
    ap.add_argument('--azimuth', type=float, default=315, help='sun, degrees from north')
    ap.add_argument('--sun-elevation', type=float, default=38)
    ap.add_argument('--draft', action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])

    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    render_settings(scene, args.out, args.draft)
    obj, floor_z, map_height = build_mesh(args.grid, args.surface, args.base,
                                          args.exaggeration)
    obj.data.materials.append(material())
    ground_frame(floor_z, map_height)
    camera_and_light(scene, map_height, args.tilt, args.azimuth, args.sun_elevation)
    bpy.ops.render.render(write_still=True)


main()
