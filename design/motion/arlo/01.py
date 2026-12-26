"""Static Arlo study. blender -b -P arlo.py -- 1254 48"""
import bpy as b, math as m, sys, os
from mathutils import Vector
args=list(map(int,sys.argv[sys.argv.index('--')+1:])) if '--' in sys.argv else [1254,48]
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=args[1]
s.cycles.use_denoising=True
s.cycles.max_bounces=3
s.cycles.diffuse_bounces=1
s.cycles.filter_width=1.05
s.cycles.seed=12
s.render.film_transparent=True
s.render.resolution_x=s.render.resolution_y=args[0]
s.render.resolution_percentage=100
s.render.image_settings.color_mode='RGBA'
s.view_settings.view_transform='Standard'
s.world=b.data.worlds.new('Studio fill')
s.world.use_nodes=True
s.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.355,.344,.336,1)
s.frame_start=1
s.frame_end=1
s.render.fps=60
def material(name,color):
 mat=b.data.materials.new(name)
 mat.use_nodes=True
 bs=mat.node_tree.nodes.get('Principled BSDF')
 bs.inputs['Base Color'].default_value=(*color,1)
 bs.inputs['Roughness'].default_value=.63
 bs.inputs['Specular IOR Level'].default_value=.008 if "enamel" in name else .26
 return mat,bs.inputs['Base Color']
clay=material('Chalk porcelain',(.759,.75,.746))[0]
def clay_finish(mat):
 tree=mat.node_tree
 nodes=tree.nodes
 link=tree.links.new
 bs=nodes.get('Principled BSDF')
 def node(t,x,y):
  n=nodes.new('ShaderNode'+t);n.location=(x,y);return n
 coords=node('TexCoord',-1300,100)
 grain=node('TexNoise',-1070,100)
 grain.inputs['Scale'].default_value=49
 grain.inputs['Detail'].default_value=4
 link(coords.outputs['Object'],grain.inputs['Vector'])
 bump=node('Bump',-440,-350)
 bump.inputs['Strength'].default_value=.17
 bump.inputs['Distance'].default_value=.0015
 link(grain.outputs['Fac'],bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
 ao=node('AmbientOcclusion',-760,440)
 ao.inputs['Distance'].default_value=.085
 ao.samples=8
 mix=node('MixRGB',-470,400)
 mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.66
 mix.inputs[1].default_value=bs.inputs['Base Color'].default_value
 link(ao.outputs['Color'],mix.inputs[2]);pigment=node('MixRGB',-230,420)
 pigment.blend_type='MULTIPLY'
 pigment.inputs[0].default_value=.043
 link(mix.outputs[0],pigment.inputs[1])
 link(grain.outputs['Fac'],pigment.inputs[2])
 link(pigment.outputs[0],bs.inputs['Base Color'])
clay_finish(clay)
# Coordinates use the 480-unit artwork plane, Y down. Depth increases toward the viewer.
def xyz(x,y,z): return Vector(((x-240)/100,(240-y)/100,z/100))
def mesh(name,rows,mat=clay,closed=False,origin=(240,240,0)):
 print(name,flush=True)
 n=len(rows[0]);pts=[xyz(*p)-xyz(*origin) for row in rows for p in row];faces=[]
 for j in range(len(rows)-int(not closed)):
  for i in range(n):
   h=j*n;k=(j+1)%len(rows)*n;l=(i+1)%n
   faces.append((h+i,h+l,k+l,k+i))
 if name.startswith(('Vent','Lower')):
  # Bridge opposite points to keep the floor on the curved face.
  for start in [0,len(pts)-n]:
   for i in range(-12,77):
    f=list(dict.fromkeys(start+v%n for v in (i,i+1,153-i,154-i)))
    if len(f)>2:faces.append(tuple(f))
 elif not closed:faces.extend([tuple(reversed(range(n))),tuple(range(len(pts)-n,len(pts)))])
 me=b.data.meshes.new(name);me.from_pydata(pts,[],faces);me.update()
 import bmesh
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
 for p in me.polygons:p.use_smooth=True
 ob=b.data.objects.new(name,me);s.collection.objects.link(ob);ob.location=xyz(*origin);me.materials.append(mat)
 return ob
def angles(n):return [m.tau*i/n for i in range(n)]
def bez(seg,t):
 return tuple((1-t)**3*a+3*t*(1-t)**2*b+3*t*t*(1-t)*c+t**3*d for a,b,c,d in zip(*seg))
outline=[(250,137.3),(359,137.3),(401,184),(401,280),(401,294),(401,307),(401,318),(401,414),(386,429),(280,429),(258,429),(246,429),(226,428.5),(116,428),(100,417),(100,305),(100,292),(100,283),(100,272),(100,187),(141,137.3),(250,137.3)]
def contour(points):
 return [bez(points[j:j+4],i/num) for j,num in zip(range(0,len(points)-1,3),[80,16,72,20,72,16,80]) for i in range(num)]
outer=contour(outline)
# A broad back, domed crown, then a tighter shoulder on the front face.
sections=[(.045,-101),(.51,-97),(.76,-87),(.87,-75),(.94,-58),(.983,-34),(.997,-15),(1,0),(.998,16),(.991,34),(.981,49),(.967,62),(.944,73),(.908,82),(.865,88.4),(.818,92.6),(.767,95.5),(.706,97.6),(.54,98.3),(.4,99.05),(.25,99.65),(.1,99.94),(.025,100)]
def shellrow(q,z):
 cx=250+32*max(0,z/100)**2
 out=[]
 for x,y in outer:
  X=cx+q*(x-cx)+max(0,z/100)*(1-m.exp(-10*(1-q)))*15*q
  X+=max(0,(x-250)/151)**2 * (1-m.exp(-7*(1-q)))*max(0,z/100)**3*15*q
  X+=max(0,(250-x)/150)**2 * max(0,z/100)**3*4*q
  Y=284+q*(y-284)+max(0,z/100)**2*max(0,(y-284)/145)**2*(1-m.exp(-8*(1-q)))*3*q
  out.append((X,Y,z-.045*(X-253)*max(0,z/100)))
 return out
head=mesh('01   Shell',[shellrow(*pair) for pair in sections])

b.context.view_layer.update()
from mathutils.bvhtree import BVHTree
surf=BVHTree.FromObject(head,b.context.evaluated_depsgraph_get())
def depth(x,y):
 p,_,hit,_=surf.ray_cast(xyz(x,y,200),Vector((0,0,-1)))
 if hit is None: raise ValueError("Cutter outside face")
 return p.z*100 if hit is not None else 0
# Editable recessed details. Each cutter conforms to the face before the Boolean.
recess=material('Recess interior',(.48,.455,.44))[0]
head.data.materials.append(recess)
def cut(name,curve,r):
 def tangent(t):
  x,y=curve(t-.0001);X,Y=curve(t+.0001);return m.atan2(Y-y,X-x)
 def ring(w,z):
  pts=[]
  def point(t,angle,w=w):
   x,y=curve(t);a=tangent(t)+angle
   if name.startswith("Vent"):
    w*=1-.33*t**8
    y-=1.6*t**10
   x+=w*m.cos(a);y+=w*m.sin(a)
   pts.append((x,y,depth(x,y)+z if z<4 else 135))
  for i in range(65):point(i/65,-m.pi/2)
  for i in range(24):point(1,m.pi*(i/24-.5))
  for i in range(65):point(1-i/65,m.pi/2)
  for i in range(24):point(0,m.pi*(i/24+.5))
  return pts
 obj=mesh(name,[ring(r*w,z) for w,z in [(.48,-7.4),(.8,-7.1),(.96,-6.45),(1,-4.5),(1,-1.6),(1.04,-1),(1.16,-.48),(1.36,-.14),(1.64,.05),(1.75,4)]])
 obj.data.materials.append(recess)
 for poly in obj.data.polygons:
  if max(poly.vertices)<178*5: poly.material_index=1
 obj.display_type='WIRE';obj.hide_render=True;obj.hide_set(True)
 mod=head.modifiers.new(name,'BOOLEAN');mod.operation='DIFFERENCE';mod.object=obj;mod.solver='EXACT'
 b.context.view_layer.update()
 assert len(head.evaluated_get(b.context.evaluated_depsgraph_get()).data.polygons)>7000
for j,(x,y,X,Y) in enumerate([(304,223.5,361,176.5),(315,255,378.8,201),(333,281.5,389.5,233)]):
 cut('Vent %d'%(j+1),lambda t:(x+(X-x)*t,y+(Y-y)*t+1.3*m.sin(m.pi*t)),3.15)
cut('Lower arc',lambda t:bez([(243,352),(266,366.6),(310,367.5),(330,348.7)],t),3.8)
def orb(name,x,y,z,rx,ry,rz):
 b.ops.mesh.primitive_uv_sphere_add(segments=112,ring_count=64,location=xyz(x,y,z))
 ob=b.context.object;ob.name=name;ob.scale=(rx/100,ry/100,rz/100);ob.data.materials.append(clay)
 for p in ob.data.polygons:p.use_smooth=True
 return ob
orb('02   Antenna tip',244.9,71.5,2,32,31.5,32)
stem=mesh('03   Tapered stem',[[(245+r*m.cos(a),y,9+r*m.sin(a)) for a in angles(96)] for y,r in [(85,12),(92,14),(96,15),(134,18.4),(150,19.4),(163,18)]],origin=(245,141,6))
stem.data.materials[0]=material("Stem • porcelain",(.655,.638,.628))[0]
clay_finish(stem.data.materials[0])
# Stepped ear caps are turned around a horizontal axle.
def ear(name,x,y,z,side,profile,tilt):
 def row(h,r):
  return [(x+side*h+-side*tilt*r*m.sin(a),y+r*m.cos(a),z+r*m.sin(a)+tilt*h) for a in angles(144)]
 return mesh(name,[row(*p) for p in profile],origin=(x,y,z))
for side,x,y,z,t in [(-1,118.5,295.7,69,.42),(1,382.2,297,-11,.20)]:
 ear('04   Mount '+str(side),x,y,z,side,[(-12,16),(-10,33),(-7,44),(-4,48),(-2,49),(0,48.5),(3,46.5),(5,44),(5.9,40),(5.7,37),(5.7,2)],t)
 ear('05   Side cap '+str(side),x,y,z,side,[(2,38),(6,40),(7,41.2),(13,41.8),(20,40.8),(25,38.5),(28,34),(29,31),(29.3,28),(30.2,29.8),(32,30.8),(35,29),(39,25),(42,19),(44,12),(45,5),(45.1,1)],t)
orange=material('Tangerine ceramic',(1,.372,.0001))[0]
bs=orange.node_tree.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.28;bs.inputs['Specular IOR Level'].default_value=.34
bs.inputs['Specular Tint'].default_value=(1,.83,.065,1)
# Reduce orange spill inside the optical centre.
nt=orange.node_tree
path=nt.nodes.new('ShaderNodeLightPath');path.location=(-780,230)
mix=nt.nodes.new('ShaderNodeMixRGB');mix.location=(-490,190)
mix.inputs[1].default_value=(1,.341,.0001,1);mix.inputs[2].default_value=(.61,.54,.47,1)
nt.links.new(path.outputs['Is Diffuse Ray'],mix.inputs[0]);edge=nt.nodes.new('ShaderNodeLayerWeight');edge.location=(-740,-60)
edge.inputs['Blend'].default_value=.5
tone=nt.nodes.new('ShaderNodeValToRGB');tone.location=(-480,-130)
tone.color_ramp.elements[0].position=.5
tone.color_ramp.elements[0].color=(1,1,1,1)
tone.color_ramp.elements[1].color=(.48,.32,.22,1)
nt.links.new(edge.outputs['Facing'],tone.inputs[0])
tint=nt.nodes.new('ShaderNodeMixRGB');tint.location=(-180,410);tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.9
nt.links.new(mix.outputs[0],tint.inputs[1]);nt.links.new(tone.outputs[0],tint.inputs[2]);nt.links.new(tint.outputs[0],bs.inputs['Base Color'])
def optic(name,cx,cy,rx,ry,ix,iy,ir,jr,z):
 rows=[]
 for t,h in [(0,-6),(0,1),(.009,4),(.035,6.8),(.095,9.0),(.18,10.4),(.32,11.45),(.54,11.9),(.68,11.5),(.8,10.7),(.91,9.1),(.98,5),(1,1),(1,-6)]:
  row=[]
  for a in angles(200):
   x=cx+(ix-cx)*t+(rx+(ir-rx)*t)*m.cos(a);y=cy+(iy-cy)*t+(ry+(jr-ry)*t)*m.sin(a)
   row.append((x,y,z+h-.05*(x-cx)))
  rows.append(row)
 return mesh(name,rows,orange,True,(cx,cy,z))
optic('06   Outer optic',235.6,278,56.6,58.7,237.65,279.3,36.25,37.7,100.5)
optic('07   Inner optic',237.65,279.3,36,37.38,238.6,280,15.7,16.9,101.2)
b.ops.object.camera_add(location=(0,0,10))
s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=4.8
for name,pos,power,size in [('Strip',(-5,20,13),5300,8),('Rim',(24,1,-6),750,16),('Crown',(-9,19,-14),2300,15),('Softbox',(19,31,26),11300,19),('Front',(0,1,27),2800,24)]:
 b.ops.object.light_add(type='AREA',location=pos)
 o=b.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size
 if name=='Strip':
  o.visible_diffuse=False
  o.data.shape='RECTANGLE';o.data.size=16;o.data.size_y=4
  o.data.specular_factor=1.3
 o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
s.frame_set(1)
b.context.preferences.filepaths.save_version=0
for ob in s.objects:
 if ob.type=='MESH':
  ob.color=(1,.35,.001,1) if 'optic' in ob.name else (.78,.76,.75,1)
for screen in b.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active
   space.region_3d.view_perspective='CAMERA'
   space.overlay.show_overlays=False
   space.shading.color_type='OBJECT'
b.ops.object.select_all(action='DESELECT')
b.context.view_layer.objects.active=head
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Arlo.blend'),compress=True)
s.render.filepath=os.path.abspath('Arlo.png')
b.ops.render.render(write_still=True)
