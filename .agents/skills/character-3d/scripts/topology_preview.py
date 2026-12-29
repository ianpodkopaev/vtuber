"""Draw an editable polygon cage. Triangles serve visibility, never as extra wires."""
from collections import Counter
from itertools import product

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from character_audit import array
from visible_lines import view


def closed_loop(bm, selected, seed):
    """Follow the opposite edge at each regular vertex, including both seed ends."""
    a, b = seed
    if not (0 <= a < len(bm.verts) and 0 <= b < len(bm.verts)) or a == b:
        raise ValueError(f"无效的循环边起点 {seed}")
    edge = bm.edges.get((bm.verts[a], bm.verts[b]))
    if edge is None:
        raise ValueError(f"{seed} 不是编辑网格中的边")
    v = bm.verts[b]
    path = set()
    while True:
        if (not v.is_manifold or len(v.link_edges) != 4 or len(v.link_faces) != 4 or
                any(len(f.verts) != 4 or not selected[f.index] for f in v.link_faces)):
            raise ValueError(f"{seed} 在顶点 {v.index} 遇到极点、非四边面或选区边界，无法确认闭环")
        path.add(edge.index)
        # Of the four incident edges only the opposite one shares no face with the incoming edge.
        opposite = [e for e in v.link_edges if all(e not in f.edges for f in edge.link_faces)]
        if len(opposite) != 1:
            raise ValueError(f"顶点 {v.index} 处的走向不唯一")
        edge = opposite[0]
        v = edge.other_vert(v)
        if edge.index in path:
            if v.index == b and edge.other_vert(v).index == a:
                return path
            raise ValueError(f"{seed} 未沿原方向回到起点")


def trace(mesh, selected, seeds):
    marked = np.zeros(len(mesh.edges), bool)
    loops = []
    if seeds:
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bm.verts.ensure_lookup_table()
            for seed in seeds:
                path = closed_loop(bm, selected, seed)
                if marked[list(path)].all():
                    raise ValueError(f"{seed} 重复指定了同一圈循环边")
                marked[list(path)] = True
                loops.append(dict(seed=seed, edges=len(path)))
        finally:
            bm.free()
    return marked, loops


class Topology:
    def __init__(self, cfg):
        meshes = [o for o in bpy.context.view_layer.objects
                  if o.type == "MESH" and not o.hide_render and o.visible_get()]
        if len(meshes) != 1:
            raise ValueError(f"请用 --only 选一个可见网格，当前选中了 {len(meshes)} 个")
        self.ob = meshes[0]
        mesh = self.ob.data
        self.sizes = array(mesh.polygons, "loop_total", dtype=np.int32)
        self.ids = array(mesh.loops, "vertex_index", dtype=np.int32)
        slots = array(mesh.polygons, "material_index", dtype=np.int32)
        chosen = cfg["mesh_slot"]
        missing = set(chosen) - set(np.unique(slots).tolist())
        if missing:
            raise ValueError(f"{self.ob.name} 的材质槽 {sorted(missing)} 没有面")
        self.selected = np.isin(slots, chosen) if chosen else np.ones(len(slots), bool)
        if not self.selected.any():
            raise ValueError("选中的网格没有面")
        self.used = np.unique(self.ids[np.repeat(self.selected, self.sizes)])
        self.marked, loops = trace(mesh, self.selected, cfg["loop_edge"])
        self.report = dict(object=self.ob.name, mesh_slot=chosen, deformed=cfg["deformed"],
                           vertices=len(self.used), faces=int(self.selected.sum()),
                           face_sizes=dict(Counter(self.sizes[self.selected].tolist())),
                           slots=dict(Counter(slots[self.selected].tolist())), loops=loops)

    def geometry(self):
        obj = self.ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = self.ob.data
        if self.report["deformed"]:
            posed = obj.data
            if (len(mesh.vertices) != len(posed.vertices) or
                    not np.array_equal(self.sizes, array(posed.polygons, "loop_total", dtype=np.int32)) or
                    not np.array_equal(self.ids, array(posed.loops, "vertex_index", dtype=np.int32))):
                raise ValueError("求值后顶点数或面连接顺序已改变。去掉 --deformed 查看基础布线")
            mesh = posed
            points = mesh.vertices
        else:
            points = mesh.shape_keys.reference_key.data if mesh.shape_keys else mesh.vertices
        matrix = np.asarray(obj.matrix_world)
        xyz = array(points, "co", 3) @ matrix[:3, :3].T + matrix[:3, 3]
        if not np.isfinite(xyz[self.used]).all():
            raise ValueError("选区含无效坐标")
        return mesh, xyz, np.sign(np.linalg.det(matrix[:3, :3]))

    def corners(self):
        xyz = self.geometry()[1][self.used]
        return [Vector(p) for p in product(*zip(xyz.min(axis=0), xyz.max(axis=0)))]

    def triangles(self, mesh):
        mesh.calc_loop_triangles()
        tris = mesh.loop_triangles
        faces = array(tris, "polygon_index", dtype=np.int32)
        keep = self.selected[faces]
        if not keep.any():
            raise ValueError("选区没有可显示的三角面")
        loops = array(tris, "loops", 3, np.int32)[keep]
        # Only consecutive corners of the source polygon form a real edge.
        # Mark by source loop, since modifiers can reorder the mesh's edge table.
        nxt = np.roll(loops, -1, axis=1)
        step = nxt - loops
        n = self.sizes[faces[keep], None]
        real = (abs(step) == 1) | (abs(step) == n-1)
        start = np.where((step == 1) | (step == 1-n), loops, nxt)
        edges = array(self.ob.data.loops, "edge_index", dtype=np.int32)[start]
        return self.ids[loops], real, real & self.marked[edges]

    def draw(self, scene, path):
        _, camera, frame, perspective, w, h = view(scene)
        mesh, xyz, orientation = self.geometry()
        matrix = np.asarray(camera.matrix_world.normalized().inverted())
        xyz = xyz @ matrix[:3, :3].T + matrix[:3, 3]
        tris, real, marked = self.triangles(mesh)
        # Keep two-sided occlusion, but don't draw the inside of a skull through empty sockets.
        a, b, c = xyz[tris].transpose(1, 0, 2)
        normal = np.cross(b-a, c-a) * orientation * np.sign(np.linalg.det(matrix[:3, :3]))
        normal /= np.maximum(1e-16, np.linalg.norm(normal, axis=1, keepdims=True))
        front = (normal*a).sum(axis=1) < 0 if perspective else normal[:, 2] > 0
        light = np.clip(.72 + normal @ [-.13, .17, .25], .40, 1.)
        tree = BVHTree.FromPolygons(xyz, tris, all_triangles=True)
        near, far = camera.data.clip_start, camera.data.clip_end
        x0, y0 = frame[:, :2].min(axis=0)
        dx, dy = np.ptp(frame[:, :2], axis=0) / (w, h)
        xs = (x0 + (np.arange(w)+.5)*dx).tolist()
        ys = (y0 + (np.arange(h)+.5)*dy).tolist()
        # Project the edges in homogeneous pixel coordinates. Distance to an
        # edge gives subpixel coverage without drawing through the far wall.
        z = -xyz[:, 2] if perspective else np.ones(len(xyz))
        uv = np.column_stack(((xyz[:, 0]-x0*z)/dx, (xyz[:, 1]-y0*z)/dy, z))[tris]
        lines = np.cross(uv, np.roll(uv, -1, axis=1))
        lines /= np.maximum(1e-16, np.linalg.norm(lines[:, :, :2], axis=2, keepdims=True))
        pixels = np.ones((h, w, 4), dtype=np.float32)
        pixels[:, :, :3] = (.98, .975, .965)
        visible = False
        cast = tree.ray_cast
        for row, y in enumerate(ys):
            if perspective:
                hits = [cast((near*x, near*y, -near), (x,y,-1), (far-near)*(1+x*x+y*y)**.5)[2] for x in xs]
            else:
                hits = [cast((x,y,-near), (0,0,-1), far-near)[2] for x in xs]
            which = np.array([-1 if i is None else i for i in hits], dtype=np.int32)
            col = np.flatnonzero(which >= 0)
            col = col[front[which[col]]]
            if not col.size:
                continue
            visible = True
            ids = which[col]
            u, v, t = lines[ids].transpose(2, 0, 1)
            dist = abs(u*(col[:, None]+.5) + v*(row+.5) + t)
            ink = np.clip(.95 - np.where(real[ids], dist, np.inf).min(axis=1), 0, 1)[:, None]
            accent = np.clip(1.9 - np.where(marked[ids], dist, np.inf).min(axis=1), 0, 1)[:, None]
            gray = light[ids, None] * np.array([.91, .91, .93])
            rgb = gray*(1-ink) + np.array([.15, .19, .26])*ink
            pixels[row, col, :3] = rgb*(1-accent) + np.array([.0, .52, .56])*accent
        if not visible:
            raise ValueError("相机没有看到选区正面，请核对面朝向、材质槽和 --box")
        image = bpy.data.images.new("Topology", width=w, height=h, alpha=False)
        try:
            image.pixels.foreach_set(pixels.ravel())
            image.file_format = "PNG"
            image.filepath_raw = path
            image.save()
        finally:
            bpy.data.images.remove(image)
