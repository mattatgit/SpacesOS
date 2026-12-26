"""Run with blender -b -t 8 -P settings.py -- 480 16 1 11 (size, samples, frames)."""
import bpy as b, math as m, sys, os
from mathutils import Vector
args=list(map(int,sys.argv[sys.argv.index('--')+1:])) if '--' in sys.argv else [480,32,1,11]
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
s.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.425,.425,.425,1)
s.frame_start=1
s.frame_end=11
s.render.fps=60
def material(name,color):
 mat=b.data.materials.new(name)
 mat.use_nodes=True
 bs=mat.node_tree.nodes.get('Principled BSDF')
 bs.inputs['Base Color'].default_value=(*color,1)
 bs.inputs['Roughness'].default_value=.63
 bs.inputs['Specular IOR Level'].default_value=.008 if "enamel" in name else .26
 return mat,bs.inputs['Base Color']
clay=material('Chalk porcelain',(.751,.744,.744))[0]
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
 ao.inputs['Distance'].default_value=.06
 ao.samples=8
 mix=node('MixRGB',-470,400)
 mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.44
 mix.inputs[1].default_value=bs.inputs['Base Color'].default_value
 link(ao.outputs['Color'],mix.inputs[2]);pigment=node('MixRGB',-230,420)
 pigment.blend_type='MULTIPLY'
 pigment.inputs[0].default_value=.043
 link(mix.outputs[0],pigment.inputs[1])
 link(grain.outputs['Fac'],pigment.inputs[2])
 link(pigment.outputs[0],bs.inputs['Base Color'])
clay_finish(clay)
def make(name,profile,span,mat,x,y,sy=1,flutes=0,loop=False):
 # Cross-section follows a capsule. Profile runs up the outside and back down the inside.
 pts=[]; faces=[]; N=flutes*16 if flutes else 160
 for r,h,*amp in profile:
  for i in range(N):
   a=2*m.pi*i/N
   if span: a=m.pi*((i%(N//2))/(N//2-1)-.5+(i>=N//2))
   rad=r+(amp[0] if amp else 0)*((.5+.5*m.cos(flutes*a+.022*h))**.33-1)
   pts.append(((rad*m.cos(a)+(span if i<N//2 else -span))/100,(sy*rad*m.sin(a)+h*(.18 if flutes else .192))/100,h/100))
 for j in range(len(profile)-int(not loop)):
  for i in range(N):
   k=(i+1)%N;u=j*N;v=(u+N)%len(pts)
   faces.append((u+i,u+k,v+k,v+i))
 if not loop:
  faces.extend([tuple(reversed(range(N))),tuple(range(len(pts)-N,len(pts)))])
 mesh=b.data.meshes.new(name);mesh.from_pydata(pts,[],faces);mesh.update()
 for p in mesh.polygons:p.use_smooth=len(p.vertices)==4
 ob=b.data.objects.new(name,mesh);s.collection.objects.link(ob);ob.data.materials.append(mat)
 ob.location=((x-240)/100,(240-y)/100,0)
 return ob

rim=[(88,-14),(91,-12),(93,-8),(94,-3),(94,0),(93.3,4),(92,7),(85,16.8),(83.5,18),(82,18.4),(80,18.5),(77,18.5),(71,18.5),(68,18.5),(66,18.4),(64,17.8),(62,15.5),(60,12),(59,10),(58,9.4),(57.3,9),(56.4,6),(55.5,2),(55.4,-5),(58,-14)]
knob=[(51,.12),(54,.2,.6),(55.7,1,.95),(56.55,2.5,1.2),(57.35,4,1.2),(57,6,1.4),(56.1,9,1.7),(53,16,1.82),(52,18,1.48),(51,19,.85),(50.4,19.4,.25),(50,19.5),(49.6,19.6),(49.2,19.56),(49,19.42),(48.7,19.26),(48.4,19.32),(47.6,19.8),(46,20.65),(44,21.2),(41,21.5),(36,21.5),(31,21.5),(29,21.4),(27,21.05),(25,19.7),(23,18.15),(20,16.1),(16,14.15),(12,12.65),(8,11.6),(4,10.95),(1,10.75)]
for idx,(name,y,scale) in enumerate([('Upper',164,1),('Lower',352,.957)]):
 make(name+' • housing',rim,85,clay,239,y-.55,scale-.008,loop=True)
 track,color=material(name+' • enamel',(1,1,1))
 tree=track.node_tree
 ao=tree.nodes.new('ShaderNodeAmbientOcclusion');ao.location=(-530,390)
 ao.inputs['Distance'].default_value=.023
 ao.samples=12
 tree.links.new(ao.outputs['Color'],color)
 color=ao.inputs['Color']
 make(name+' • bed' ,[(62,-11),(62,0)],85,track,239,y,scale)
 cap=make(name+' • fluted dial',knob,0,clay,239,y-.30+idx*.9,scale+.007,56)
 for f in (1,11):
  right=bool(idx)^(f==11)
  cap.location.x=.82 if right else -.834
  cap.keyframe_insert('location',index=0,frame=f)
  color.default_value=(*((0,.048,.74) if right else (.696,.696,.717)),1)
  color.keyframe_insert('default_value',frame=f)
b.ops.object.camera_add(location=(0,0,10))
s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=4.8
for name,pos,power,size in [('Softbox',(-12,32,28),12000,21),('Front',(16,0,24),2600,24)]:
 b.ops.object.light_add(type='AREA',location=pos)
 o=b.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size
 o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
s.frame_set(1)
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Settings.blend'))
for f in args[2:]:
 s.frame_set(f);s.render.filepath=os.path.abspath('pose%02d.png'%f)
 b.ops.render.render(write_still=True)
