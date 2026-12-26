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
# Axial sections (projected centre, radius). Keep the fine shoulder breaks
# separate from the broader dome. The far side shows only the rear barrel.
joint=material('Clay • seam',(.166,.145,.13))[0]
lip=material('Clay • rolled edge',(.806,.79,.78))[0]
plate=material('Clay • cap',(.49,.48,.47))[0]
clay_finish(plate)
capshader=plate.node_tree.nodes.get('Principled BSDF')
capshader.inputs['Emission Color'].default_value=(.295,.282,.273,1)
capshader.inputs['Emission Strength'].default_value=1.0
# Keep the soft fill local to the cap without casting light on its neighbours.
nt=plate.node_tree
path=nt.nodes.new('ShaderNodeLightPath');path.location=(-560,-640)
nt.links.new(path.outputs['Is Camera Ray'],capshader.inputs['Emission Strength'])
# Subtle clay shading towards the contact edges.
edge_clay=clay.copy();edge_clay.name='Porcelain • shoulder'
tree=edge_clay.node_tree
attr=tree.nodes.new('ShaderNodeAttribute');attr.attribute_name='shoulder';attr.location=(-510,760)
bs=tree.nodes.get('Principled BSDF')
tone=tree.nodes.new('ShaderNodeMixRGB');tone.blend_type='MULTIPLY';tone.location=(-220,710)
tone.inputs[0].default_value=1
tree.links.new(bs.inputs['Base Color'].links[0].from_socket,tone.inputs[1])
tree.links.new(attr.outputs['Fac'],tone.inputs[2]);tree.links.new(tone.outputs[0],bs.inputs['Base Color'])
def ear(name,section,cy,z,tilt,axis,seams=(),lips=()):
 rows=[]
 for x,r in section:
  rows.append([(x+tilt*r*m.sin(a),cy+r*m.cos(a),z+r*m.sin(a)+axis*(x-section[0][0])) for a in angles(192)])
 ob=mesh(name,rows,origin=(section[0][0],cy,z))
 ob.data.materials.append(joint);ob.data.materials.append(lip);ob.data.materials.append(plate)
 ob.data.materials[0]=edge_clay
 weights={'04   Near collar':[1]*7+[.58,.62,.70,.83,.97,1.06,1.15,1.21,1.15,1.1],'05   Near dome':[1]*5+[.60,.70,.82,.89,.91,.94,1.07,1.21,1.34,1.4,1.35,1.04],'04   Far collar':[1.35,1.35,1.29,1.1,.99,.94,.97,1.08,1.13],'05   Far dome':[1,1,1,1,1.14,1.1,1.03,.85,.70,.76,1.04,1.05]}
 vals=weights[name]
 att=ob.data.attributes.new('shoulder','FLOAT','POINT')
 for i,v in enumerate(att.data):v.value=vals[i//192] if i//192<len(vals) else 1.
 for face in ob.data.polygons:
  band=face.index//192
  if band in seams:face.material_index=1
  elif band in lips:face.material_index=2
  elif name=='05   Near dome' and band>=16:face.material_index=3
 return ob
ear('04   Near collar',[(115,2),(115,28),(114.5,43),(113.9,46.9),(113.5,47.8),(113.1,48.2),(112.6,48.35),(112.38,48.45),(111.7,48.45),(110.8,48.32),(109.2,48.0),(107.2,47.1),(105.2,45.65),(103.8,44),(103,42.5),(102.7,41.9),(102.6,41.1),(102.8,40.6),(104,39),(104,2)],295.45,67,.446,-.44,(4,5,6),())
ear('05   Near dome',[(105,2),(105,39),(104.6,41),(103.55,41.7),(103.1,41.85),(102.55,41.9),(102,41.9),(99,41.65),(96,40.95),(93,39.9),(90,38.45),(87.9,36.7),(87.35,34.6),(87.25,32.7),(87.35,31.5),(87.45,30.95),(87.45,30.7),(86.5,30.7),(85.4,30.4),(84.15,29.7),(82.8,28.1),(81.3,25.6),(80.1,22),(79.1,17),(78.55,12),(78.2,6),(78.1,1)],295.55,72,.455,-.46,(3,4),())
ear('04   Far collar',[(378,3),(378,39),(385,42),(391,44.4),(395,43.9),(398,42.9),(399.8,41.2),(400.5,39.4),(400.85,38.1),(401.2,36.7),(401.6,32),(401.6,2)],297.3,-25,.40,.1,(),(6,7,8,))
ear('05   Far dome',[(398,2),(398,33),(401,34.9),(404,34.6),(407.5,33.4),(411,31.7),(414,29.5),(417,26),(420,21.5),(422,16),(423.5,10),(424.5,5),(424.8,1)],297.3,-25,.4,.1)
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
