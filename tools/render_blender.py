"""Render the glTF example with Blender's background mode.

blender --background --factory-startup --python-exit-code 1 --python tools/render_blender.py
"""
from pathlib import Path
import sys
import struct
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(ROOT / "examples/outdoor-samples.glb"))
samples = [o for o in scene.objects if o.type == "MESH"]
if {o.name for o in samples} != {"M-009","M-012","M-024"}:
    raise ValueError("Expected three named, imported material samples")
for obj in samples:
    material = obj.data.materials[0]
    bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if not all(bsdf.inputs[s].is_linked for s in ("Normal","Roughness")):
        raise ValueError(f"{obj.name}: missing normal or roughness map after import")

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z","Y").to_euler()

bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-.018))
floor = bpy.context.object
ground = bpy.data.materials.new("Matte studio floor")
ground.diffuse_color = (.67,.67,.63,1)
ground.use_nodes = True
ground_shader = next(n for n in ground.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
ground_shader.inputs["Base Color"].default_value = (.67,.67,.63,1)
ground_shader.inputs["Roughness"].default_value = .9
floor.data.materials.append(ground)

bpy.ops.object.camera_add(location=(2.6,-10,7.8))
camera = bpy.context.object
camera.data.type = "ORTHO"
camera.data.ortho_scale = 8.2
aim(camera, (0,0,.04))
scene.camera = camera

bpy.ops.object.light_add(type="AREA", location=(-4,-3,5))
key = bpy.context.object
key.data.energy = 620
key.data.shape = "DISK"
key.data.size = 4
aim(key, (0,0,0))
world = bpy.data.worlds.new("Studio fill")
world.use_nodes = True
world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.8,.85,.91,1)
world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .43
scene.world = world

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 900
scene.render.resolution_y = 380
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
scene.render.filepath = str(Path(args[0]).resolve() if args else ROOT/"examples/studio.png")
bpy.ops.render.render(write_still=True)
# Keep color-management chunks. Strip software, clock and workstation metadata.
frame = Path(scene.render.filepath)
data = frame.read_bytes()
clean = bytearray(data[:8])
offset = 8
while offset < len(data):
    count, tag = struct.unpack_from(">I4s", data, offset)
    end = offset + 12 + count
    if tag not in (b"iTXt",b"tEXt",b"zTXt",b"eXIf",b"tIME"):
        clean.extend(data[offset:end])
    offset = end
frame.write_bytes(clean)
print("Verified Blender glTF import: 3 meshes with normal and roughness, rendered",scene.render.filepath)
