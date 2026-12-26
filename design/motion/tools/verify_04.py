import bpy as b
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import math
s=b.context.scene
pen,hammer=[b.data.objects[n+' • crossing'] for n in ('Pen','Hammer')]
# Check for intersections between visible surfaces before and between sampled poses.
for o in list(pen.children)+list(hammer.children):
 for mod in o.modifiers:
  if mod.type=='SUBSURF':mod.levels=mod.render_levels
def geometry(root,dg):
 out=[]
 for o in root.children:
  if o.hide_render:continue
  v=o.evaluated_get(dg)
  pts=[v.matrix_world @ Vector(c) for c in v.bound_box]
  out.append((o.name,v,pts))
 return out
def tree(o):
 m=o.to_mesh()
 try:
  return BVHTree.FromPolygons([o.matrix_world@v.co for v in m.vertices], [f.vertices[:] for f in m.polygons])
 finally:o.to_mesh_clear()
for i in range(49):
 s.frame_set(1+i//2,subframe=(i%2)/2)
 dg=b.context.evaluated_depsgraph_get()
 a=geometry(pen,dg);d=geometry(hammer,dg)
 cache={}
 for na,oa,pa in a:
  for nb,ob,pb in d:
   if any(max(p[k] for p in pa)<min(p[k] for p in pb) or max(p[k] for p in pb)<min(p[k] for p in pa) for k in range(3)):continue
   for o in (oa,ob):
    if o.name not in cache:cache[o.name]=tree(o)
   assert not cache[na].overlap(cache[nb]),(i,na,nb)
print('49 samples clear',b.data.filepath)
