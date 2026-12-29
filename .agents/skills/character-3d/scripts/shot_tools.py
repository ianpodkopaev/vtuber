"""Shot design for approved models. World Z up, front at -Y."""
import math
from pathlib import Path

import bpy
from mathutils import Vector


def _object(name, data):
    obj = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    return obj


def camera(name, keys, *, focal=60., shift=(0,0), focus=None, fstop=4.):
    """keys: (frame, world center, visible vertical span, yaw degrees, elevation degrees)."""
    scene = bpy.context.scene
    r = scene.render
    aspect = r.resolution_x*r.pixel_aspect_x/(r.resolution_y*r.pixel_aspect_y)
    if not keys or focal<=0 or any(k[0]>=n[0] for k,n in zip(keys,keys[1:])):
        raise ValueError("需要焦距和按时间排序的镜头")
    data = bpy.data.cameras.new(name)
    data.sensor_fit,data.sensor_width,data.lens = "HORIZONTAL",36.,focal
    data.shift_x,data.shift_y = shift
    if focus:
        data.dof.use_dof = True
        data.dof.focus_object,data.dof.aperture_fstop = focus,fstop
    scene.camera = cam = _object(name,data)
    cam.rotation_mode = "QUATERNION"
    prev = None
    for frame,center,span,yaw,elevation in keys:
        if span<=0 or abs(elevation)>=90:
            raise ValueError("画幅高度或仰角无效")
        y,e = map(math.radians,(yaw,elevation))
        radial = Vector((math.sin(y)*math.cos(e),-math.cos(y)*math.cos(e),math.sin(e)))
        distance = span*aspect*data.lens/data.sensor_width
        cam.location = Vector(center)+distance*radial
        q = (-radial).to_track_quat("-Z","Y")
        if prev and prev.dot(q)<0:
            q.negate()
        prev = q
        cam.rotation_quaternion = q
        if len(keys)>1:
            for key in ("location","rotation_quaternion"):
                cam.keyframe_insert(key,frame=frame)
    return cam


def lights(center, span, *, powers=(90,35,110), colors=((1,.89,.8),(.75,.85,1),(1,.9,1))):
    if span<=0 or len(powers)!=3 or len(colors)!=3:
        raise ValueError("检查布光尺寸和三盏灯参数")
    results = []
    for name,off,power,rgb,radius in zip(("Key","Fill","Edge"),((-1,-1.3,1),(1,-1,.35),(.7,1,.85)),
                                        powers,colors,(1.1,1.6,.6)):
        data = bpy.data.lights.new(name,"AREA")
        data.energy,data.color,data.size = power*span**2,rgb,radius*span
        ob = _object(name,data)
        ob.location = Vector(center)+span*Vector(off)
        ob.rotation_euler = (-Vector(off)).to_track_quat("-Z","Y").to_euler()
        results.append(ob)
    return results


def passes(*, crypto_depth=6, transparent=True, composite=False):
    """Enable raw EXR layers. Optional pass-through tree for a fresh Blender 5 scene."""
    scene,layer = bpy.context.scene,bpy.context.view_layer
    if not 2<=crypto_depth<=16 or crypto_depth%2:
        raise ValueError("Crypto 深度需要 2 到 16 的偶数")
    if composite and scene.compositing_node_group:
        raise ValueError("场景已有合成树，请保留原树并接入对应通道")
    for key in ("combined","z","normal","vector","diffuse_color","emit","ambient_occlusion",
                "cryptomatte_object","cryptomatte_material"):
        setattr(layer,"use_pass_"+key,True)
    layer.pass_cryptomatte_depth = crypto_depth
    scene.render.film_transparent = transparent
    image = scene.render.image_settings
    if hasattr(image,"media_type"):
        image.media_type = "MULTI_LAYER_IMAGE"
    image.file_format = "OPEN_EXR_MULTILAYER"
    image.color_mode,image.color_depth,image.exr_codec = "RGBA","32","ZIP"
    if composite:
        group = bpy.data.node_groups.new("Character composite","CompositorNodeTree")
        scene.compositing_node_group = group
        group.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
        src = group.nodes.new("CompositorNodeRLayers")
        src.layer = layer.name
        output = group.nodes.new("NodeGroupOutput")
        output.location = (340,0)
        group.links.new(src.outputs["Image"],output.inputs["Image"])
        scene.render.use_compositing = True
    return layer


def render_exr(project, name, frame):
    """Explicit one-frame render to a new file. Restore output path and frame."""
    from project_paths import leaf
    path = Path(project)/leaf(name)
    scene = bpy.context.scene
    if path.suffix.lower()!=".exr" or scene.render.image_settings.file_format!="OPEN_EXR_MULTILAYER":
        raise ValueError("需要多层 EXR 输出设置和 .exr 文件名")
    if path.exists():
        raise FileExistsError(path)
    old,f = scene.render.filepath,scene.frame_current
    try:
        scene.frame_set(frame)
        scene.render.filepath = str(path)
        if "FINISHED" not in bpy.ops.render.render(write_still=True) or not path.is_file():
            raise RuntimeError("渲染失败")
    finally:
        scene.render.filepath = old
        scene.frame_set(f)
    return path


def channels(path):
    """Read the OpenEXR chlist header without loading the pixel planes."""
    def string(stream):
        buf = bytearray()
        while len(buf)<256:
            b = stream.read(1)
            if b==b"\0":
                return buf.decode("utf-8",errors="replace")
            if not b:
                break
            buf.extend(b)
        raise ValueError("无效的 EXR 名称")
    with path.open("rb") as src:
        if int.from_bytes(src.read(4),"little")!=20000630:
            raise ValueError("缺少 EXR 文件头")
        multipart = int.from_bytes(src.read(4),"little") & 0x1000
        result = []
        while True:
            name = string(src)
            if not name:
                break
            while name:
                kind = string(src)
                size = int.from_bytes(src.read(4),"little")
                end = src.tell()+size
                if name=="channels" and kind=="chlist":
                    while src.tell()<end:
                        key = string(src)
                        if not key:
                            break
                        result.append(key)
                        src.seek(16,1)
                src.seek(end)
                name = string(src)
            if not multipart:
                break
        if result:
            return result
    raise ValueError("无法从文件读取 EXR 通道")
