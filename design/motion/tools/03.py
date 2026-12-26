"""Blender 5.1.1. Run in a fresh folder with -b --factory-startup -P 03.py -- 700 24"""
import bpy as b, math as m, os,sys,bmesh
from mathutils import Vector
args=list(map(int,sys.argv[sys.argv.index('--')+1:])) if '--' in sys.argv else [1254,48]
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=args[1]
s.cycles.use_denoising=True
s.cycles.max_bounces=4
s.cycles.filter_width=1.05
s.cycles.seed=12
s.render.film_transparent=True
s.render.resolution_x=s.render.resolution_y=args[0]
s.render.resolution_percentage=100
s.render.image_settings.color_mode='RGBA'
s.view_settings.view_transform='Standard'
s.world=b.data.worlds.new('Studio fill')
s.world.use_nodes=True
s.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.417,.410,.410,1)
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
clay=material('Chalk porcelain',(.783,.778,.778))[0]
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
 bump.inputs['Strength'].default_value=.21
 bump.inputs['Distance'].default_value=.0022
 link(grain.outputs['Fac'],bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
 ao=node('AmbientOcclusion',-760,440)
 ao.inputs['Distance'].default_value=.115
 ao.samples=8
 mix=node('MixRGB',-470,400)
 mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.59
 mix.inputs[1].default_value=bs.inputs['Base Color'].default_value
 link(ao.outputs['Color'],mix.inputs[2]);pigment=node('MixRGB',-230,420)
 pigment.blend_type='MULTIPLY'
 pigment.inputs[0].default_value=.043
 link(mix.outputs[0],pigment.inputs[1])
 link(grain.outputs['Fac'],pigment.inputs[2])
 link(pigment.outputs[0],bs.inputs['Base Color'])
clay_finish(clay)
orange=material('Tangerine',(1.0,.305,.003))[0]
blue=material('Cobalt enamel',(.0003,.103,.87))[0]
clay_finish(blue)
U=.01
def root(name,ang,x,y,z):
 o=b.data.objects.new(name,None);s.collection.objects.link(o)
 o.location=(.35649,-.38098,z*U);o.rotation_euler.z=m.radians(-ang)
 o.empty_display_size=.28
 return o,x,y
pen=root('Pen • crossing',42.2,552,504.3,115)
hammer=root('Hammer • crossing',-42,501,552.15,0)
def mesh(name,pts,faces,mat,group,sub=0):
 par,cx,cy=group
 me=b.data.meshes.new(name)
 me.from_pydata([((x-cx)*U,(cy-y)*U,z*U) for x,y,z in pts],[],faces)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
 ob=b.data.objects.new(name,me);s.collection.objects.link(ob);ob.parent=par
 me.materials.append(mat)
 if name=="Hammer | grip":
  grip=mat.copy();grip.name="Porcelain | crossing occlusion";me.materials[0]=grip
  ao=next(n for n in grip.node_tree.nodes if n.type=="AMBIENT_OCCLUSION");ao.inputs["Distance"].default_value= .40;ao.samples=12
 if name.startswith("Pen | porcelain"):
  barrel=mat.copy();barrel.name="Porcelain | filtered shadow";me.materials[0]=barrel
  tree=barrel.node_tree;link=tree.links.new;nodes=tree.nodes
  ray=nodes.new('ShaderNodeLightPath');ray.location=(-200,-440)
  transparent=nodes.new('ShaderNodeBsdfTransparent');transparent.location=(140,-360)
  transparent.inputs[0].default_value=(.71,.71,.71,1)
  mix=nodes.new('ShaderNodeMixShader');mix.location=(470,100)
  nodes['Material Output'].location=(710,100)
  link(ray.outputs['Is Shadow Ray'],mix.inputs[0]);link(nodes['Principled BSDF'].outputs[0],mix.inputs[1])
  link(transparent.outputs[0],mix.inputs[2]);link(mix.outputs[0],nodes['Material Output'].inputs['Surface'])
 for f in me.polygons:f.use_smooth=True
 if sub:
  mod=ob.modifiers.new('Soft profile','SUBSURF');mod.levels=2;mod.render_levels=sub
 return ob
def loft(name,rings,mat,g,sub=2):
 n=len(rings[0]);l=(len(rings)-1)*n
 faces=[(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,l,n) for i in range(n)]
 return mesh(name,sum(rings,[]),faces+[tuple(range(n)),tuple(range(l,l+n))],mat,g,sub)
def lathe(name,g,profile,mat=clay,tilt=0,axis=False):
 rings=[]
 for y,r,x in profile:
  ring=[]
  for i in range(64):
   t=i*m.tau/64;u=r*m.cos(t);z=r*m.sin(t)
   ring.append((y+tilt*z,x+u,z) if axis else (x+u,y+tilt*z,z))
  rings.append(ring)
 return loft(name,rings,mat,g)
lathe('Pen | porcelain barrel',pen,[(391,2,560),(391,47,560),(404,47,557),(475,54,554),(570,58,550),(650,56,547),(710,53,546),(738,53,546),(768,52,546),(790,40,546),(805,23,546),(810,9,546),(810,1,546)],tilt=-.09)
def band(name,g,x,y,r,h,t,mat=clay):
 d=min(h*.26,7)
 return lathe(name,g,[(y+a,r-k,x) for a,k in [(0,16),(0,6),(.8,3),(d,0),(h-d,0),(h-.8,3),(h,6),(h,16)]],mat,t)
band('Pen | end trim',pen,546,707,60,27,-.08)
band('Pen | section',pen,559,364,56,37,-.18)
band('Pen | collar',pen,559,394,61,25,-.18)
bead=lathe('Pen | tipping bead',pen,[(146+15.6*m.sin(i*m.pi/24),15.6*m.cos(i*m.pi/24),545) for i in range(-11,12)])
bead.location.z=.177
lathe('Hammer | exposed tang',hammer,[(349,10,512),(350,40,512),(376,40,509),(433,40,505),(457,40,504),(458,8,504)],tilt=-.17)
lathe('Hammer | grip',hammer,[(439,8,504),(439,40,504),(440,47,504),(447,49,504),(529,52,502),(632,57,498),(708,64,496),(754,59,496),(772,58,496),(773,4,496)],tilt=-.155)
# Tight radii and a recessed join between the two moulded rings.
clay_finish(orange)
orange.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.45
def trim(name,x,y,r,h):
 return lathe(name,hammer,[(y+a,r-k,x) for a,k in [(0,20),(0,6),(.4,2.5),(2,1),(5,0),(h-5,0),(h-2,.6),(h-.4,2.5),(h,6),(h,20)]],orange,-.16)
trim('Hammer | ochre 1',497,715.5,67.5,24.3)
trim('Hammer | ochre 2',496,739.5,69.2,22.7)
lathe('Hammer | rounded butt',hammer,[(760,3,496),(761,58,496),(764,68,496),(771,70,496),(804,71,496),(828,56,496),(842,35,496),(846,14,496),(846,2,496)],tilt=-.16)
lathe('Hammer | striking face',hammer,[(342,2,284),(342,53,284),(342,61,284),(344,65,284),(350,66,284),(393,67,284),(400,66,284),(403,63,284),(404,57,284),(404,5,284)],tilt=.443,axis=True)
# One two-sided subdivision cage. Follow each half-section from the
# upper spine, across the polished cheek and down to the underside.
def forged():
 pts=[];faces=[]
 def add(p):
  pts.append(p);return len(pts)-1
 def join(a,b):
  for i in range(len(a)-1):
   faces.append((a[i],a[i+1],b[i+1],b[i]))
 def lerp(a,b,t):
  return tuple(u+(v-u)*t for u,v in zip(a,b))
 # The inner cheek edge is rolled over a short radius, then swept
 # towards the slot over a much broader bevel.
 def side(T,A,C,B):
  def arc(a,b,c,f,g,t):
   return lerp(lerp(lerp(b,a,f),b,t),lerp(b,lerp(b,c,g),t),t)
  H=m.dist(A,C)
  # Broad smoothly rolled shoulders, small convexity on the front.
  k=min(.39,20/H)
  j=min(.21,4.6/H)
  return [T,lerp(T,A,.18),lerp(T,A,.42),lerp(T,A,.59),
          arc(T,A,C,.41,k,.36),arc(T,A,C,.41,k,.71),lerp(A,C,k),
          lerp(A,C,k+(.5-k)*.5),lerp(A,C,.52),lerp(A,C,.72),
          lerp(A,C,1-j),arc(A,C,B,j,.15,.36),arc(A,C,B,j,.15,.75),
          lerp(C,B,.15),lerp(C,B,.54),lerp(C,B,.9),B]
 def cheeks(t,a,c,base,ra,rc,w):
  T=(*t,0);B=(*base,0)
  return [side(T,(*a,w),(*c,w),B),side(T,(*ra,-w),(*rc,-w),B)]
 def round_end(x,r,slope):
  halves=[]
  for sign in [1,-1]:
   arc=[]
   for i in range(17):
    theta=i*m.pi/16;z=sign*r*m.sin(theta)
    arc.append((x+z*(slope if z>=0 else .12),286-r*m.cos(theta),z))
   halves.append(arc)
  return halves
 def section(halves,split=0):
  h1,h2=halves
  if not split:
   a=list(map(add,h1));d=[a[0]]+list(map(add,h2[1:-1]))+[a[-1]]
  else:
   a=[add((x,y,z+split)) for x,y,z in h1]
   d=[add((x,y,z-split)) for x,y,z in h2]
  return [a,d]
 def bridge(old,new):
  for a,b in zip(old,new):join(a,b)
 def ring(pair):return pair[0]+pair[1][-2:0:-1]
 neck=[(374,2,.43),(374,44,.43),(403,44.6,.43),(418,44.2,.43),
       (432,44,.43),(435,44.1,.455),(442,45,.49),(445,48,.52)]
 before=None
 for x,r,sl in neck:
  now=section(round_end(x,r,sl))
  if before:bridge(before,now)
  else:faces.append(ring(now))
  before=now
 # Blend the round neck into the flared elliptic shoulder.
 def shoulder(x,tilt,w,r):
  halves=[]
  for sign in (1,-1):
   half=[]
   for i in range(17):
    t=m.pi*i/16
    z=sign*w*m.sin(t)
    half.append((x+(z*tilt if z>=0 else .055*z)+max(0,m.cos(t))**4*max(0,r-76)*1.4,299-r*m.cos(t)-.19*max(0,z),z))
   halves.append(half)
  return halves
 for sec in [shoulder(446,.54,58,65),shoulder(448,.635,64,75),
             shoulder(451,.676,68,83),shoulder(456,.65,69,86)]:
  now=section(sec);bridge(before,now);before=now
 # Station coordinates are in the hammer's own unrotated drawing plane.
 # Each row sets upper centre, two front corners, lower centre, rear
 # corners, and half thickness. The two tangents vary independently.
 rows=[
 ((481,213),(516,217),(507,359),(480,391),(459,233),(459,378),66),
 ((504,212),(534,214),(530,360),(503,392),(479,222),(479,378),66),
 ((520,213),(546,216),(545,364),(524,393),(501,224),(504,377),65),
 ((541,215),(560,219),(566,370),(551,394),(524,226),(532,380),63),
 ((555,217),(569,225),(570,370),(562,389),(538,229),(548,380),62),
 ((566,220),(578,227),(571,361),(568,371),(550,232),(553,374),61),
 ((578,223),(588,230),(573,333),(574,348),(562,235),(560,363),60),
 ((590,227),(598,234),(578,302),(582,331),(574,239),(569,349),58),
 ((604,232),(611,239),(590,287),(596,324),(588,245),(582,343),56),
 ((620,239),(625,246),(607,282),(611,324),(603,252),(596,344),54),
 ((638,249),(641,257),(625,288),(626,331),(618,264),(613,349),52),
 ((656,265),(657,274),(642,303),(639,345),(634,280),(627,363),49),
 ((670,288),(671,296),(655,320),(646,354),(647,302),(632,370),45),
 ((680,316),(683,323),(665,347),(656,372),(657,330),(640,390),41),
 ]
 # The end sections follow the turning tangent. Each tine closes on
 # a small planar loop, with a generous radius toward the outside.
 ends=[(347,390,687,663,38,0),(374,404,690,668,35,0),
       (394,409,690,673,32,0),(406,413,689,676,29,.07),
       (412,414,687,678,24,.23),(415,415,685,681,14,.45)]
 def toe(k,n):
  u,v,right,left,width,inset=ends[n]
  offset=inset*16
  if k==0:

   T=(right,u,offset);B=(left,v,offset)
   A=(right+[6,7,8,6,4,2][n],u+min(4,(v-u)*.17),width);C=(left+[8,9,10,9,7,4][n],v, width)
  else:
   outer=[(664,361),(670,385),(674,398),(675,409),(673,414),(669,416.5)]
   inner=[(647,403),(652,410),(656,414),(660,416),(663,416.4),(665,416.5)]
   x1,y1=outer[n];x2,y2=inner[n]
   T=(right-[4,7,10,12,13,14][n],u+min(5,(v-u)*.2)+[0,0,0,0,1,1.5][n],-offset)
   B=(left-[4,6,7,8,9,10][n],v+[-6,-3,-1,0,1,1.5][n],-offset)
   A=(x1,y1,-width)
   C=(x2,y2,-width)
  h=side(T,A,C,B)
  if n<3:
   for i in range(13,17):
    x,y,z=h[i]; y+=([0,1.4,2.6,0][i-13] if not k else [0,-3,-2,0][i-13])*(1-n/3)
    h[i]=(x,y,z)
  return h
 for j,row in enumerate(rows+ends):
  gap=max(0,j-7)*.76
  sec=cheeks(*row) if j<14 else [toe(k,j-14) for k in range(2)]
  if j<2:
   mix=[.11,.02][j]
   sh=shoulder([475,498][j],[.56,.44][j],68,87)
   sec=[[lerp(v,w,mix) for v,w in zip(a,d)] for a,d in zip(sec,sh)]
  if 6<=j<14:
   blend=min(1,(j-6)/3)
   for k,h in enumerate(sec):
    for i,(x,y,z) in enumerate(h):
     if not k:
      z+=blend*.72*m.exp(-((i-10.5)/1.25)**2)+blend*2.3*m.sin(m.pi*max(0,min(1,(i-4)/8)))
     if i>=13:
      # The lip catches a narrow highlight as it turns into the split.
      amp=blend*([0,1.5,3.3,1][i-13] if not k else [0,-4,-8,-10][i-13])
      y+=amp
     t=max(0,(j-12)/6)**2
     x+=t*(1 if not k else -5)
     y+=t*(-2.5 if not k else 1.2)
     h[i]=(x,y,z)
  now=section(sec,gap)
  bridge(before,now)
  if j>=8:
   # The two prongs share a root but each has its own inside wall.
   for k in range(2):
    a,d=before[k],now[k]
    def wall(h):
     return [h[-1],add(lerp(pts[h[-1]],pts[h[0]],.035)),
             add(lerp(pts[h[-1]],pts[h[0]],.89)),h[0]]
    if j==8:
     if k==0:common=wall(a);lastwall=[common,common]
    wallrow=wall(d)
    join(lastwall[k],wallrow)
    lastwall[k]=wallrow
  before=now
 for k in range(2):faces.append(before[k]+lastwall[k][1:-1])
 return mesh('Hammer | forged neck, crown and split claw',pts,faces,clay,hammer,3)
head=forged()
# Fine annular clearance provides an inset seat for the handle.
seat=lathe('Handle socket | clearance',hammer,[(358,2,510),(358,40.8,510),(364,40.9,510),(380,40.9,509),(397,41.4,508),(411,42,507),(411,2,507)],tilt=-.17)
mod=head.modifiers.new('Shaft socket','BOOLEAN');mod.operation='DIFFERENCE';mod.object=seat
seat.hide_set(True);seat.hide_render=True
# Nib outline, front and back bevels and physical inlay.
def nib():
 rows=[(145,545,10),(159,545,14),(185,547,25),(222,551,46),(255,554,68),(263,554,71),(270,554,70),(280,553,66),(318,556,52),(350,559,46),(375,559,45)]
 outline=[(x-r,y) for y,x,r in rows]+[(x+r,y) for y,x,r in rows[::-1]]
 rings=[]
 for z,k,shift in [(-24,.88,6),(-22,.96,6),(-15,1,5),(9,1,0),(19,.94,-2),(24,.88,-2),(25,.84,-2)]:
  rings.append([(552+(x-552)*k+shift,y+(265-y)*(1-k)*.23,z) for x,y in outline])
 return loft('Pen | nib',rings,clay,pen,2)
obj=nib()
def bevel(o,d):
 mod=o.modifiers.new('Polished edge','BEVEL');mod.width=d*U;mod.segments=5;mod.use_clamp_overlap=False;mod.harden_normals=True
 o.modifiers.new('Face normals','WEIGHTED_NORMAL')
def slot(name,r,w,lo,hi,mat):
 pts=[(545-w*.68,156),(545+w*.68,156)]
 a=m.asin(w/r)
 pts += [(552+r*m.sin(t),268-r*m.cos(t)) for t in [a+(m.tau-2*a)*i/80 for i in range(81)]]
 return loft(name,[[(x,y,z) for x,y in pts] for z in (lo,hi)],mat,pen,0)
cutter=slot('Reservoir cutter',15.2,4.1,13,39,blue)
mod=obj.modifiers.new('Ink recess','BOOLEAN');mod.object=cutter;mod.operation='DIFFERENCE'
cutter.hide_render=True;cutter.hide_set(True)
bevel(obj,.78)
ink=slot('Pen | blue reservoir',15.8,4.5,12,19,blue)
for f in ink.data.polygons:f.use_smooth=False
b.ops.object.camera_add(location=(0,0,10))
s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=7
for name,pos,power,size in [('Softbox',(-11,29,31),12100,21),('Front',(16,0,24),2360,24),('Rim',(-22,4,-8),1930,16)]:
 b.ops.object.light_add(type='AREA',location=pos)
 o=b.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size
 o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
s.frame_end=1
b.context.preferences.filepaths.save_version=0
s.render.filepath='//Tools-03.png'
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Tools-03.blend'))
b.ops.render.render(write_still=True)
