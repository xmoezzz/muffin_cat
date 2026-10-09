# Helper: aim a preview camera. Usage: cam(eye=(x,y,z), at=(x,y,z), lens=50)
import bpy
from mathutils import Vector

def cam(eye, at, lens=50):
    scene = bpy.context.scene
    c = bpy.data.objects.get("PreviewCam")
    if c is None:
        c = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        scene.collection.objects.link(c)
    c.data.lens = lens
    c.data.clip_start = 0.005
    c.location = eye
    d = Vector(at) - Vector(eye)
    c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = c
    return c

HEAD = (0, -0.205, 0.335)
