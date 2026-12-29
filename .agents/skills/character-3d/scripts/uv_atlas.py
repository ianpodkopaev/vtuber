"""UV islands by continuous mesh edges. Measure overlap in pixel space, not AABBs."""
from collections import defaultdict
from itertools import combinations, islice
import math
import numpy as np


def islands(uv, vertices):
    parent = list(range(len(uv)))
    edges = {}
    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i,(tri,ids) in enumerate(zip(uv.tolist(),vertices.tolist())):
        points = [(v,*p) for v,p in zip(ids,tri)]
        for j in range(3):
            edge = tuple(sorted((points[j-1],points[j])))
            parent[find(i)] = find(edges.setdefault(edge,i))
    labels = {}
    return [labels.setdefault(find(i), len(labels)+1) for i in range(len(uv))]


def candidates(t, padding):
    # Each pair belongs to the first shared grid cell, even for long thin triangles.
    low, high = t.min(1)-padding/2, t.max(1)+padding/2
    step = max(1., float(np.median(np.max(high-low,axis=1)))*2,
               float(np.ptp(t,axis=(0,1)).max())/256)
    cells = defaultdict(list)
    corner = np.floor(low/step).astype(int).tolist()
    for i,((x,y),(u,v)) in enumerate(zip(corner,np.floor(high/step).astype(int).tolist())):
        for a in range(x,u+1):
            for b in range(y,v+1):
                cells[a,b].append(i)
    for (a,b),indices in cells.items():
        for i,j in combinations(indices,2):
            if max(corner[i][0],corner[j][0])==a and max(corner[i][1],corner[j][1])==b:
                yield i,j


def compare(a,b):
    # Strict separating-axis test excludes point and edge contacts.
    # For disjoint triangles the closest pair includes at least one vertex.
    hit = np.ones(len(a),bool)
    gap = np.full(len(a),np.inf)
    for x,y in ((a,b),(b,a)):
        for k in range(3):
            edge = x[:,k]-x[:,k-1]
            d = y-x[:,k-1,None,:]
            perp = np.stack([-edge[:,1],edge[:,0]],axis=1)
            h = np.einsum("nij,nj->ni",d,perp)
            other = np.sum((x[:,k-2]-x[:,k-1])*perp,axis=1)
            hit &= (h.max(1)>np.minimum(0,other)+1e-10) & (h.min(1)<np.maximum(0,other)-1e-10)
            u = np.einsum("nij,nj->ni",d,edge)/np.sum(edge*edge,axis=1)[:,None]
            e = d-u.clip(0,1)[:,:,None]*edge[:,None,:]
            gap = np.minimum(gap,np.sum(e*e,axis=2).min(1))
    return hit, np.sqrt(gap)


def coverage(t, side=256):
    grid = np.zeros((side,side),bool)
    for tri in t*side-.5:
        lo,hi = np.ceil(tri.min(0)).astype(int),np.floor(tri.max(0)).astype(int)
        x,y = np.maximum(lo,0)
        u,v = np.minimum(hi,side-1)
        if x>u or y>v:
            continue
        Y,X = np.ogrid[y:v+1,x:u+1]
        a,b,c = tri
        def cross(p,q):
            return (X-p[0])*(q[1]-p[1])-(Y-p[1])*(q[0]-p[0])
        h = np.array([cross(a,b),cross(b,c),cross(c,a)])
        grid[y:v+1,x:u+1] |= (h.min(0)>=0)|(h.max(0)<=0)
    return float(grid.mean())


def report(group, cfg, scale):
    labels, objects, faces, chunks, density = [], [], [], [], {}
    width,height = cfg["pixels"]
    padding = cfg["padding"]
    for name,(uv,ids,polys,area,det) in group.items():
        if not len(uv):
            continue
        labels.extend(f"{name}#{i}" for i in islands(uv,ids))
        objects.extend([name]*len(uv))
        faces.extend(polys.tolist())
        chunks.append(uv)
        d = np.sqrt(width*height*det/area)/scale
        density[name] = dict(p10_median_p90=np.percentile(d,[10,50,90]).tolist(),
                             area_rms=math.sqrt(width*height*det.sum()/area.sum())/scale)
    result = dict(objects=list(group),pixels=cfg["pixels"],texels_per_m=density,
                  islands=len(set(labels)), tiles={},padding=padding,overlap=0,reuse=0,too_close=0,
                  examples={})
    if not chunks:
        return result
    uv = np.concatenate(chunks)
    size = np.array([width,height])
    # Only compare within a single valid tile. Cross-tile triangles are reported by uv_stats.
    for tile in cfg["tiles"]:
        y,x = divmod(tile-1001,10)
        p = uv-(x,y)
        ids = np.flatnonzero(((p>=-1e-6)&(p<=1+1e-6)).all(axis=(1,2)))
        if not len(ids):
            continue
        t = p[ids]*size
        margin = np.minimum(t,size-t).min(axis=(1,2))
        result["tiles"][tile] = dict(coverage_256=coverage(p[ids]),edge_px=float(margin.min()),
                                     edge_violations=int((margin<padding-1e-6).sum()))
        it = candidates(t,padding)
        tile_labels = np.array([labels[i] for i in ids])
        while batch := list(islice(it,16384)):
            a,b = np.array(batch).T
            hit,gap = compare(t[a],t[b])
            for k in np.flatnonzero(hit | ((gap<padding-1e-6)&(tile_labels[a]!=tile_labels[b]))):
                i,j = ids[a[k]],ids[b[k]]
                allow = any({u,v}=={left,right} and left!=right
                            for u,v in cfg["reuse"] for left in (objects[i],labels[i])
                            for right in (objects[j],labels[j]))
                key = "reuse" if allow else "overlap" if hit[k] else "too_close"
                result[key] += 1
                items = result["examples"].setdefault(key,[])
                if len(items)<8:
                    items.append(dict(tile=tile,a=[labels[i],faces[i]],b=[labels[j],faces[j]],
                                      gap_px=0 if hit[k] else float(gap[k])))
    return result


def reports(atlas, cfg, scale):
    groups = [atlas] if cfg["atlas"] else [{n:g} for n,g in atlas.items()]
    return [report(g,cfg,scale) for g in groups]
