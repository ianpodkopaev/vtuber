"""Local contact, attached trim and pose fitting without fixed body proportions."""
from heapq import heappop, heappush
from math import sqrt

import bpy
import numpy as np
from mathutils import Vector
from character_audit import evaluated_mesh
from skin_tools import fit_weights


def joint(origin, pole, end, upper, lower):
    """Middle joint with fixed link lengths on the side indicated by the previous pivot."""
    a,b,c = map(Vector,(origin,pole,end))
    line = c-a
    d = line.length
    if min(upper,lower)<=0 or not abs(upper-lower)<d<upper+lower:
        raise ValueError("目标不可达或链完全伸直")
    axis = line/d
    along = (upper**2-lower**2+d**2)/(2*d)
    normal = (b-a)-axis*(b-a).dot(axis)
    if normal.length<1e-7:
        raise ValueError("参考关节无法确定弯曲方向")
    return a+axis*along+normal.normalized()*sqrt(max(0.,upper**2-along**2))


def edge_distances(ob, seeds, radius, *, region=None):
    """Multi-source shortest paths along rest edges. No jumping between nearby folds."""
    if radius<=0 or not seeds:
        raise ValueError("需要源点和正半径")
    mesh = ob.data
    group = ob.vertex_groups[region].index if region else None
    pos = {v.index:ob.matrix_world@v.co for v in mesh.vertices
           if group is None or any(w.group==group and w.weight>0 for w in v.groups)}
    edges = {i:[] for i in pos}
    for e in mesh.edges:
        a,b = e.vertices
        if a in pos and b in pos:
            d = (pos[a]-pos[b]).length
            edges[a].append((b,d))
            edges[b].append((a,d))
    dist,queue = {},[]
    for i in seeds:
        if i not in pos:
            raise ValueError(f"源点 {i} 不在可用区域")
        heappush(queue,(0.,i))
    while queue:
        d,i = heappop(queue)
        if i in dist:
            continue
        dist[i] = d
        for j,length in edges[i]:
            if j not in dist and d+length<radius:
                heappush(queue,(d+length,j))
    return dist


def contact(ob, name, seeds, *, radius, shift, keys, region=None):
    """Key a local correction on the rest cage. Shift is in world-space rest units."""
    if ob.data.users>1 or not keys or keys[0][1]!=0 or keys[-1][1]!=0:
        raise ValueError("需独立网格，接触区间两端须回零")
    if any(not 0<=w<=1 for f,w in keys) or any(a[0]>=b[0] for a,b in zip(keys,keys[1:])):
        raise ValueError("接触量范围为 0 到 1，帧号须递增")
    old = ob.data.shape_keys
    if old and (not old.use_relative or name in old.key_blocks):
        raise ValueError("请使用唯一名称和相对形态键")
    distance = edge_distances(ob,seeds,radius,region=region)
    basis = old.reference_key if old else ob.shape_key_add(name="Basis",from_mix=False)
    key = ob.shape_key_add(name=name,from_mix=False)
    delta = ob.matrix_world.inverted().to_3x3()@Vector(shift)
    for i,d in distance.items():
        t = 1-d/radius
        key.data[i].co = basis.data[i].co+delta*(t*t*(3-2*t))
    for frame,w in keys:
        key.value = w
        key.keyframe_insert("value",frame=frame,group="Contact")
    return key


def sample_skin(ob, rig, bones, vertices, frames, *, limit=4):
    """Fit LBS to evaluated poses including correctives. Return candidates for review."""
    if not bones or len(set(bones))!=len(bones) or not vertices or not frames:
        raise ValueError("请指定局部骨组、顶点和姿态帧")
    if ob.find_armature()!=rig or any(not rig.data.bones[n].use_deform for n in bones):
        raise ValueError("骨架或变形骨不匹配")
    if any(i<0 or i>=len(ob.data.vertices) for i in vertices):
        raise ValueError("采样点超出范围")
    scene = bpy.context.scene
    old = scene.frame_current
    rest = [ob.data.vertices[i].co.copy() for i in vertices]
    topology = [p.vertices[:] for p in ob.data.polygons]
    predicted,observed = [],[]
    try:
        for frame in frames:
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            arm = rig.evaluated_get(graph)
            mesh = ob.evaluated_get(graph)
            with evaluated_mesh(mesh,graph) as data:
                if len(data.vertices)!=len(ob.data.vertices) or topology!=[p.vertices[:] for p in data.polygons]:
                    raise ValueError("拟合前请关闭改变拓扑的修改器")
                observed.append([mesh.matrix_world@data.vertices[i].co for i in vertices])
            world = arm.matrix_world
            rel = world.inverted()@mesh.matrix_world
            matrices = [world@arm.pose.bones[n].matrix@arm.data.bones[n].matrix_local.inverted()@rel for n in bones]
            predicted.append([[m@p for m in matrices] for p in rest])
    finally:
        scene.frame_set(old)
    x,y = np.asarray(predicted),np.asarray(observed)
    result = {}
    for j,i in enumerate(vertices):
        fit = fit_weights(x[:,j],y[:,j],limit)
        result[i] = dict(rms=fit["rms"],weights={n:w for n,w in zip(bones,fit["weights"]) if w>1e-8})
    return result
