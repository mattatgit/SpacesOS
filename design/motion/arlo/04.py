"""Arlo hover. blender -b -P arlo.py -- 480 24 1 11 31 44"""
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
s.frame_end=44
s.render.fps=30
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
 if name=='Lower arc':
  obj.shape_key_add(name='Neutral')

 for poly in obj.data.polygons:
  if max(poly.vertices)<178*5: poly.material_index=1
 obj.display_type='WIRE';obj.hide_render=True;obj.hide_set(True)
 mod=head.modifiers.new(name,'BOOLEAN');mod.operation='DIFFERENCE';mod.object=obj;mod.solver='EXACT'
 b.context.view_layer.update()
 assert len(head.evaluated_get(b.context.evaluated_depsgraph_get()).data.polygons)>7000
for j,(x,y,X,Y) in enumerate([(304,223.5,361,176.5),(315,255,378.8,201),(333,281.5,389.5,233)]):
 cut('Vent %d'%(j+1),lambda t:(x+(X-x)*t,y+(Y-y)*t+1.3*m.sin(m.pi*t)),3.15)
# Constant-width engraving. At rest the centre is just over one unit lower than the ends.
cut('Lower arc',lambda t:(243+87*t,356.9-.65*t+1.15*4*t*(1-t)),3.65)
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
plate=material('Clay • cap',(.535,.523,.516))[0]
clay_finish(plate)
capshader=plate.node_tree.nodes.get('Principled BSDF')
capshader.inputs['Emission Color'].default_value=(.235,.223,.216,1)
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
ear('05   Near dome',[(105,2),(105,39),(104.6,41),(103.55,41.7),(103.1,41.85),(102.55,41.9),(102,41.9),(98.5,41.65),(94.5,40.85),(90.8,39.55),(87.4,37.75),(84.9,35.8),(83.5,34.1),(82.8,32.7),(82.6,31.6),(82.65,31.2),(82.55,31),(81.7,30.7),(80.3,30.1),(78.7,28.9),(77.1,27.1),(75.4,24.5),(74.1,21.5),(73,17.6),(72.2,12.6),(71.7,6.5),(71.55,1)],295.55,72,.46,-.46,(3,4),())
ear('04   Far collar',[(378,3),(378,39),(385,42),(391,44.4),(395,43.9),(398,42.9),(399.8,41.2),(400.5,39.4),(400.85,38.1),(401.2,36.7),(401.6,32),(401.6,2)],297.3,-25,.40,.1,(),(6,7,8,))
ear('05   Far dome',[(398,2),(398,33),(401,34.9),(404,34.6),(408,33.6),(412,31.95),(416.3,29.25),(420,25.5),(423.3,21.2),(425.5,16.1),(427,10),(427.8,5),(428,1)],297.3,-25,.4,.1)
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
 ob=mesh(name,rows,orange,True,(cx,cy,z))
 emission=ob.data.attributes.new('opal','FLOAT','POINT')
 for i,v in enumerate(emission.data):v.value=[.08,.25,.34,.58,.84,.97,1,1,1,.95,.8,.48,.13,.04][i//200]
 return ob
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
def pivot(name,pos):
 ob=b.data.objects.new(name,None);s.collection.objects.link(ob);ob.location=xyz(*pos);ob.empty_display_size=.2;return ob
def attach(ob,parent):
 ob.parent=parent;ob.location-=parent.location
turn=pivot('Head • yaw',(250,285,0))
aerial=pivot('Antenna • hinge',(245,141,6))
for ob in list(s.objects):
 if ob.type=='MESH':attach(ob,aerial if ob.name.startswith(('02','03')) else turn)
attach(aerial,turn)
yaw=-18
for f,deg in [(1,0),(11,yaw)]:
 turn.rotation_euler.y=m.radians(deg);turn.keyframe_insert('rotation_euler',index=1,frame=f)
for f,deg in [(1,0),(7,-3.4),(14,.65),(19,0)]:
 aerial.rotation_euler.z=m.radians(deg);aerial.keyframe_insert('rotation_euler',index=2,frame=f)
# The original single-view sculpture has foreshortening built in.
# Pose-space corrections restore matching ear sections and a level front plane.
from mathutils import Matrix
inv=Matrix.Rotation(m.radians(-yaw),3,'Y')
def correct(ob,points):
 if not ob.data.shape_keys: ob.shape_key_add(name='Artwork')
 key=ob.shape_key_add(name='Straight on')
 for v,pt in zip(key.data,points):v.co=inv@(pt-turn.location)-ob.location
 for f,val in [(1,0),(11,1)]:
  key.value=val;key.keyframe_insert('value',frame=f)
def frontrow(q,z):
 return [xyz(250+q*(x-250),284+q*(y-284),z) for x,y in outer]
front=[p for q,z in sections for p in frontrow(q,z)]
correct(head,front)
frontsurf=BVHTree.FromPolygons(front,[list(f.vertices) for f in head.data.polygons])
def facez(x,y):
 p,_,_,_=frontsurf.ray_cast(xyz(x,y,190),Vector((0,0,-1)));return p.z*100
for ob in list(s.objects):
 if ob.name.startswith(('04','05')):
  side=-1 if 'Near' in ob.name else 1
  if ob.name.startswith('04'):
   section=[(133,1),(137,37),(142,44),(146,46),(149,46.5),(151,46.3),(153,45.6),(155,44.5),(157,42.5),(158,40),(158.2,37),(158.2,1)]
  else:
   section=[(152,1),(155,37),(158,39.6),(159,39.8),(162,39.4),(166,38.3),(171,35.8),(175,32.9),(176.1,31),(176.5,30),(177.2,30.1),(179,28.2),(182,24),(184.5,18),(186.2,11),(187,4),(187.1,1)]
  # Resample each collar and dome to its own topology.
  count=len(ob.data.vertices)//192
  def interpolate(j):
   f=j*(len(section)-1)/(count-1);i=min(int(f),len(section)-2)
   return [a+(d-a)*(f-i) for a,d in zip(section[i],section[i+1])]
  target=[]
  for j in range(count):
   h,r=interpolate(j)
   for a in angles(192):target.append(xyz(250+side*h,296+r*m.cos(a),r*m.sin(a)))
  correct(ob,target)
 elif ob.name.startswith(('Vent','Lower')):
  target=[]
  for v in ob.data.vertices:
   x=240+100*v.co.x;y=240-100*v.co.y;z=100*v.co.z
   X=x-(36.5 if ob.name=='Lower arc' else 35)
   Y=y
   if ob.name=='Lower arc':
    # Preserve rounded ends by rotating each section into the new tangent.
    k=v.index%178
    t=k/65 if k<65 else (1 if k<89 else ((154-k)/65 if k<154 else 0))
    u=4*t*(1-t)
    a=m.atan2(8.5*4*(1-2*t),87)-m.atan2(-.65+1.15*4*(1-2*t),87)
    dx=x-(243+87*t);dy=y-(356.9-.65*t+1.15*u)
    X=206.5+87*t+dx*m.cos(a)-dy*m.sin(a)
    Y=352.3+8.5*u+dx*m.sin(a)+dy*m.cos(a)
   Z=135 if z>120 else facez(X,Y)+(z-depth(x,y))
   target.append(xyz(X,Y,Z))
  correct(ob,target)
 elif 'optic' in ob.name:
  target=[]
  for v in ob.data.vertices:
   p=v.co+ob.location+turn.location
   x=240+100*p.x;y=240-100*p.y
   target.append(xyz(x-33,y,p.z*100+.05*(x-236)-1))
  correct(ob,target)
# Keep the recessed profiles at a constant depth as the shell turns.
# Each small corrective key is relative to the neutral mesh.
def fit_grooves():
 keys=head.data.shape_keys.key_blocks
 curves=[o for o in s.objects if o.name.startswith(('Vent','Lower'))]
 offsets={o.name:[v.co.z-depth(v.co.x*100+240,240-v.co.y*100)/100 for v in o.data.vertices] for o in curves}
 faces=[tuple(p.vertices) for p in head.data.polygons]
 for f in range(2,11):
  s.frame_set(f)
  w=keys['Straight on'].value
  surface=BVHTree.FromPolygons([a.co.lerp(b.co,w) for a,b in zip(keys[0].data,keys[1].data)],faces)
  for ob in curves:
   basis,end=ob.data.shape_keys.key_blocks[:2]
   k=ob.shape_key_add(name='Surface fit %02d'%f,from_mix=False)
   for i,v in enumerate(k.data):
    a=basis.data[i].co
    pt=a.lerp(end.data[i].co,w)
    if a.z>1.2: continue
    hit,_,_,_=surface.ray_cast(Vector((pt.x,pt.y,2.5)),Vector((0,0,-1)))
    if hit is not None:v.co.z=a.z+hit.z+offsets[ob.name][i]-pt.z
   for frame,val in [(f-1,0),(f,1),(f+1,0)]:
    k.value=val;k.keyframe_insert('value',frame=frame)
fit_grooves()

for f,x in [(1,245),(11,252)]:
 aerial.location.x=(x-250)/100;aerial.keyframe_insert('location',index=0,frame=f)

for idx,name in enumerate(['06   Outer optic','07   Inner optic']):
 ob=b.data.objects[name];mat=orange.copy();ob.data.materials[0]=mat;mat.name=['Amber • outer','Rose • inner'][idx]
 tree=mat.node_tree;bs=tree.nodes.get('Principled BSDF')
 base=tree.nodes.get(mix.name).inputs[1]
 emit=bs.inputs['Emission Color']; strength=bs.inputs['Emission Strength']
 # Let the emitters illuminate neighbouring surfaces independently of exposure.
 lightpath=tree.nodes.new('ShaderNodeLightPath');lightpath.location=(-650,-810)
 gain=tree.nodes.new('ShaderNodeMapRange');gain.location=(-410,-800)
 gain.inputs['To Min'].default_value=4.1;gain.inputs['To Max'].default_value=1
 tree.links.new(lightpath.outputs['Is Camera Ray'],gain.inputs[0])
 mult=tree.nodes.new('ShaderNodeMath');mult.operation='MULTIPLY';mult.location=(-170,-700)
 tree.links.new(gain.outputs[0],mult.inputs[1]);profile=tree.nodes.new('ShaderNodeAttribute');profile.attribute_name='opal';profile.location=(-390,-1180)
 mask=tree.nodes.new('ShaderNodeMath');mask.operation='MULTIPLY';mask.location=(20,-720)
 tree.links.new(mult.outputs[0],mask.inputs[0]);tree.links.new(profile.outputs['Fac'],mask.inputs[1])
 tree.links.new(mask.outputs[0],strength)
 strength=mult.inputs[0]
 emit.default_value=[(1,.30,.022,1),(1,.062,.278,1)][idx]
 for f,heat in [(1,0),(18,0),(30,1),(32,1),(44,0)]:
  strength.default_value=(.54*(1-heat)) if not idx else .84*heat
  strength.keyframe_insert('default_value',frame=f)
  base.default_value=(.86-.18*heat,.275-.075*heat,.002+.015*heat,1) if not idx else (.82+.03*heat,.198-.125*heat,.006+.168*heat,1)
  base.keyframe_insert('default_value',frame=f)
for f,n in [(1,'Rest'),(11,'Face forward • slight smile'),(18,'Light exchange'),(31,'Rose'),(44,'Hold')]:s.timeline_markers.new(n,frame=f)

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
s.render.filepath='//frames/pose'
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Arlo-Hover.blend'),compress=True)
for f in args[2:] or [1,12,31,44]:
 s.frame_set(f);s.render.filepath=os.path.abspath('frames/pose%02d.png'%f)
 b.ops.render.render(write_still=True)
