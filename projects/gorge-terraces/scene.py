"""Blender scene for the 3D relative elevation model. Run by main.py, not directly:

    Blender -b --factory-startup --python scene.py -- spec.json

The model is a plate: its top is the height above the river, with a color for each
point, and it has walls down to a base. An optional level water surface fills the
channel and the low ground. A warm lamp near the plate and outside the frame lights it.
The camera is orthographic: straight down for a map, or tilted for a view of the object.

Units are cells of the model grid: x is the column, y is minus the row, z is height.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def new_mesh(name, co, quads):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(co))
    mesh.vertices.foreach_set('co', np.asarray(co, 'float32').ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set('vertex_index', quads.astype(np.int32).ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def matte(name, color=None):
    """A matte surface. Without a color it takes the 'col' attribute of each point."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.85
    bsdf.inputs['Specular IOR Level'].default_value = 0.1
    if color is None:
        attr = nodes.new('ShaderNodeAttribute')
        attr.attribute_name = 'col'
        links.new(attr.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = (*color, 1)
    return mat


def panel(width, height, metal):
    """A panel of bright stripes high above the plate. Only glossy rays see it, so it is
    the reflection in the metal letters and does not light the sheets."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=(width / 2, -height / 2, 2 * width))
    obj = bpy.context.object
    obj.scale = (3 * width, 3 * width, 1)
    obj.visible_camera = obj.visible_diffuse = obj.visible_shadow = False
    mat = bpy.data.materials.new('panel')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.remove(nodes['Principled BSDF'])
    # Stripes: sin of the distance across the panel, made narrow with a power.
    coords = nodes.new('ShaderNodeTexCoord')
    turn = nodes.new('ShaderNodeMapping')
    turn.inputs['Rotation'].default_value = (0, 0, math.radians(metal['angle']))
    split = nodes.new('ShaderNodeSeparateXYZ')

    def math_node(operation, value):
        node = nodes.new('ShaderNodeMath')
        node.operation = operation
        node.inputs[1].default_value = value
        return node

    chain = [math_node('MULTIPLY', 2 * math.pi * 3 * width / metal['stripe']),
             math_node('SINE', 0), math_node('MULTIPLY', 0.5), math_node('ADD', 0.5),
             math_node('POWER', metal['sharp'])]
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*metal['dark'], 1)
    mix.inputs['B'].default_value = (*metal['bright'], 1)
    glow = nodes.new('ShaderNodeEmission')
    glow.inputs['Strength'].default_value = metal['strength']
    links.new(coords.outputs['Object'], turn.inputs['Vector'])   # -0.5 to 0.5 on the panel
    links.new(turn.outputs['Vector'], split.inputs['Vector'])
    links.new(split.outputs['X'], chain[0].inputs[0])
    for before, after in zip(chain, chain[1:]):
        links.new(before.outputs[0], after.inputs[0])
    links.new(chain[-1].outputs[0], mix.inputs['Factor'])
    links.new(mix.outputs['Result'], glow.inputs['Color'])
    links.new(glow.outputs['Emission'], nodes['Material Output'].inputs['Surface'])
    obj.data.materials.append(mat)


def sprinkles(iced, donut):
    """Small sticks on the top of each icing letter, at random places and angles."""
    rng = np.random.default_rng(7)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    length, wide = donut['sprinkle']
    co, colors = [], []
    box = np.array([[x, y, z] for z in (0, wide) for x, y in
                    ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]) * (length, wide, 1)
    for obj in iced:
        mesh = obj.evaluated_get(graph).to_mesh()
        mesh.calc_loop_triangles()
        verts = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
        tris = [(t.vertices[:], t.area) for t in mesh.loop_triangles if t.normal.z > 0.8]
        if not tris:
            continue
        area = np.array([a for _, a in tris])
        count = max(4, int(area.sum() * donut['density']))
        for k in rng.choice(len(tris), count, p=area / area.sum()):
            a, b, c = verts[list(tris[k][0])]
            u, v = rng.random(2)
            if u + v > 1:
                u, v = 1 - u, 1 - v
            at = a + u * (b - a) + v * (c - a)
            t = rng.random() * math.pi
            turn = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0],
                             [0, 0, 1]])
            co.append(box @ turn.T + at)
            colors.append(np.tile(donut['sprinkle_colors'][rng.integers(
                len(donut['sprinkle_colors']))], (8, 1)))
    co = np.concatenate(co)
    n = np.arange(len(co) // 8)[:, None] * 8
    faces = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6],
                      [3, 0, 4, 7]])
    quads = (n[:, None, :] + faces[None, :, :]).reshape(-1, 4)
    obj = new_mesh('sprinkles', co, quads)
    rgba = np.concatenate([np.concatenate(colors), np.ones((len(co), 1))], axis=1)
    obj.data.attributes.new('col', 'FLOAT_COLOR', 'POINT').data.foreach_set(
        'color', rgba.astype('float32').ravel())
    obj.data.materials.append(matte('sprinkles'))


def build(spec):
    z = np.load(spec['heights'])                   # rows from the north
    color = np.load(spec['colors'])                # linear RGB for each point
    h, w = z.shape
    step, base = spec['step'], -spec['base']
    co = np.empty((h, w, 3), 'float32')
    co[..., 0] = (np.arange(w)[None, :] + 0.5) * step
    co[..., 1] = -(np.arange(h)[:, None] + 0.5) * step
    co[..., 2] = z
    idx = np.arange(h * w, dtype=np.int64).reshape(h, w)
    quads = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
    top = new_mesh('plate', co.reshape(-1, 3), quads.reshape(-1, 4))
    rgba = np.concatenate([color.reshape(-1, 3), np.ones((h * w, 1), 'float32')], axis=1)
    top.data.attributes.new('col', 'FLOAT_COLOR', 'POINT').data.foreach_set(
        'color', rgba.astype('float32').ravel())
    top.data.polygons.foreach_set('use_smooth', np.ones(len(top.data.polygons), bool))
    top.data.materials.append(matte('land'))

    # Walls from the edge of the top down to the base, in one color.
    ring = np.concatenate([idx[0, :], idx[1:, -1], idx[-1, -2::-1], idx[-2:0:-1, 0]])
    upper = co.reshape(-1, 3)[ring]
    lower = upper.copy()
    lower[:, 2] = base
    n = len(ring)
    i = np.arange(n)
    walls = np.stack([i, (i + 1) % n, (i + 1) % n + n, i + n], -1)
    new_mesh('walls', np.concatenate([upper, lower]), walls).data.materials.append(
        matte('wall', spec['wall']))

    if spec.get('water') is not None:              # a level surface: the flood
        x0, x1, y0, y1 = co[0, 0, 0], co[0, -1, 0], co[-1, 0, 1], co[0, 0, 1]
        bpy.ops.mesh.primitive_plane_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2,
                                                           spec['water']))
        water = bpy.context.object
        water.scale = (x1 - x0, y1 - y0, 1)
        mat = bpy.data.materials.new('water')
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes['Principled BSDF']
        bsdf.inputs['Base Color'].default_value = (*spec['water_color'], 1)
        bsdf.inputs['Roughness'].default_value = 0.12
        bsdf.inputs['Specular IOR Level'].default_value = 0.6
        water.data.materials.append(mat)

    if spec['tilt'] < 90:                          # the table below the plate
        far = 20 * max(w, h) * step
        bpy.ops.mesh.primitive_plane_add(size=far, location=(w * step / 2, -h * step / 2,
                                                             base))
        bpy.context.object.is_shadow_catcher = True
    top_z = float(z.max())
    if spec.get('letters'):                        # letters that float above the plate
        text = spec['letters']
        font = bpy.data.fonts.load(text['font'])
        metal, donut = text.get('metal'), text.get('donut')
        if metal or donut:                         # glossy things need a panel to reflect
            panel(w * step, h * step, metal or donut)

        def letter(item, extrude, bevel, offset, z, surface):
            curve = bpy.data.curves.new('letter', 'FONT')
            curve.body, curve.font = item['char'], font
            curve.size = text['size'] * item.get('scale', 1)
            curve.extrude, curve.offset = extrude, offset
            curve.bevel_depth, curve.bevel_resolution = bevel, 6
            curve.align_x, curve.align_y = 'CENTER', 'CENTER'
            curve.materials.append(surface)
            obj = bpy.data.objects.new('letter', curve)
            bpy.context.collection.objects.link(obj)
            obj.location = (item['x'], item['y'], z)
            obj.rotation_euler = (0, 0, item['angle'])
            return obj

        iced = []
        for item in text['items']:
            if donut:                              # dough, and icing on top of it
                dough = matte('dough', donut['dough'])
                icing = matte('icing', item.get('color', donut['icing']))
                bsdf = icing.node_tree.nodes['Principled BSDF']
                bsdf.inputs['Roughness'].default_value = 0.18
                bsdf.inputs['Specular IOR Level'].default_value = 0.8
                bsdf.inputs['Coat Weight'].default_value = 1.0
                bsdf.inputs['Coat Roughness'].default_value = 0.08
                letter(item, donut['thick'] / 2, donut['round'], donut['fat'], text['z'], dough)
                top = letter(item, donut['icing_thick'] / 2 * 4, donut['icing_round'],
                             donut['fat'] - donut['inset'],
                             # top of the icing: 1.5 cells above the top of the dough
                             text['z'] + donut['thick'] / 2 + donut['round'] + 1.5
                             - donut['icing_thick'] / 2 - donut['icing_round'] / 4, icing)
                # Untidy icing: an even skin of small faces, pushed in and out by noise.
                # The object is 4 times taller and scaled back, so the noise moves the
                # sides 4 times more than the top.
                top.scale = (1, 1, 0.25)
                # A text object does not take a displace modifier: change it into a mesh.
                bpy.context.view_layer.update()
                graph = bpy.context.evaluated_depsgraph_get()
                solid = bpy.data.objects.new('icing', bpy.data.meshes.new_from_object(
                    top.evaluated_get(graph)))
                solid.matrix_world = top.matrix_world
                bpy.context.collection.objects.link(solid)
                bpy.data.objects.remove(top)
                top = solid
                skin = top.modifiers.new('skin', 'REMESH')
                skin.mode, skin.voxel_size, skin.use_smooth_shade = 'VOXEL', donut['voxel'], True
                for name, (scale, strength) in donut['lumps'].items():
                    noise = bpy.data.textures.new(name, 'CLOUDS')
                    noise.noise_scale = scale
                    push = top.modifiers.new(name, 'DISPLACE')
                    push.texture, push.texture_coords = noise, 'GLOBAL'
                    push.strength, push.mid_level = strength, 0.42
                iced.append(top)
                continue
            surface = matte('letter', item.get('color', text['color']))
            if metal:
                bsdf = surface.node_tree.nodes['Principled BSDF']
                bsdf.inputs['Metallic'].default_value = 1.0
                bsdf.inputs['Roughness'].default_value = metal['roughness']
            letter(item, text['thick'] / 2, metal['bevel'] if metal else 0, 0, text['z'],
                   surface)
        top_z = max(top_z, text['z'] + text['thick'] + 20)
        if donut:
            sprinkles(iced, donut)
    return w * step, h * step, top_z, base


def aim(obj, direction):
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()


def camera(scene, spec, width, height, top, base):
    """Orthographic, at `tilt` degrees from the horizon (90 is straight down), looking
    toward the compass direction `heading`. The frame fits the plate."""
    t, a = math.radians(spec['tilt']), math.radians(spec['heading'])
    look = Vector((math.sin(a) * math.cos(t), math.cos(a) * math.cos(t), -math.sin(t)))
    right = Vector((math.cos(a), -math.sin(a), 0))
    up = right.cross(look)
    corners = [Vector((x, y, z)) for x in (0, width) for y in (0, -height)
               for z in (base, top)]
    u = [p.dot(right) for p in corners]
    v = [p.dot(up) for p in corners]
    margin = 1.0 if spec['tilt'] == 90 else 1.06
    span_u, span_v = (max(u) - min(u)) * margin, (max(v) - min(v)) * margin
    center = right * (max(u) + min(u)) / 2 + up * (max(v) + min(v)) / 2
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    reach = 4 * max(width, height)
    cam.location = center + look * (Vector((width / 2, -height / 2, 0)).dot(look)) - look * reach
    cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
    if spec['tilt'] == 90:                         # north up
        cam.rotation_euler = (0, 0, 0)
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = 10, 3 * reach
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.ortho_scale = span_u
    scene.render.resolution_x = spec['pixels']
    scene.render.resolution_y = round(spec['pixels'] * span_v / span_u)


def lights(scene, spec, width, height):
    """A warm spot light near the plate, and a weak cool light from all directions."""
    lamp_spec = spec['lamp']
    x, y, z = (v * width for v in lamp_spec['at'])     # from the top left, in widths
    place = Vector((x, -y, z))
    lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'SPOT'))
    scene.collection.objects.link(lamp)
    lamp.location = place
    aim(lamp, Vector((width / 2, -height / 2, 0)) - place)
    lamp.data.spot_size = math.radians(lamp_spec['cone'])
    lamp.data.spot_blend = 0.6
    lamp.data.shadow_soft_size = lamp_spec['radius'] * width
    r, g, b = lamp_spec['color']
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    lamp.data.color = (r / luma, g / luma, b / luma)
    # A point light of P watts puts P cos / (4 pi d^2) on a surface, and Cycles divides
    # by pi again for a diffuse surface. This power puts `gain` on the plate nearest to
    # the lamp.
    near = Vector((min(max(x, 0), width), -min(max(y, 0), height), 0))
    d = (place - near).length
    lamp.data.energy = lamp_spec['gain'] * 4 * math.pi ** 2 * d ** 3 / z
    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (*lamp_spec['room_color'], 1)
    bg.inputs['Strength'].default_value = lamp_spec['gain'] * lamp_spec['room']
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
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = spec['tilt'] < 90
    scene.view_settings.view_transform = 'Standard'    # keep the colors of the ramp
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA' if spec['tilt'] < 90 else 'RGB'
    scene.render.filepath = spec['out']


def main():
    with open(sys.argv[sys.argv.index('--') + 1]) as f:
        spec = json.load(f)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    render_settings(scene, spec)
    width, height, top, base = build(spec)
    camera(scene, spec, width, height, top, base)
    lights(scene, spec, width, height)
    bpy.ops.render.render(write_still=True)


main()
