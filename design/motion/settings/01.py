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
 bs.inputs['Specular IOR Level'].default_value=.035 if "enamel" in name else .26
 return mat,bs.inputs['Base Color']
clay=material('Chalk porcelain',(.755,.746,.746))[0]
def make(name,profile,span,mat,x,y,sy=1,flutes=0,loop=False):
 # Cross-section follows a capsule. Profile runs up the outside and back down the inside.
 pts=[]; faces=[]; N=flutes*10 if flutes else 160
 for r,h,*amp in profile:
  for i in range(N):
   a=2*m.pi*i/N
   if span: a=m.pi*((i%(N//2))/(N//2-1)-.5+(i>=N//2))
   rad=r+(amp[0] if amp else 0)*m.cos(flutes*a)
   pts.append(((rad*m.cos(a)+(span if i<N//2 else -span))/100,(sy*rad*m.sin(a)+h*.142)/100,h/100))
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
rim=[(87,-18),(91,-16),(93,-12),(94,-5),(94,1),(93,6),(91,10),(85,18),(83,20),(82,20.6),(81,21),(79,21),(68,21),(66,21),(65,20.8),(64,20),(59,12),(58,10),(56,7),(55,3),(55,-5),(58,-18)]
knob=[(49,.3),(53,1,.4),(55,3,.8),(56,6,1),(56.6,13,1.05),(55.8,17,.85),(53,19,.62),(51,19,.25),(50,17),(49.5,17),(49,20),(48.5,22),(47,23),(45,23.5),(39,24),(33,24),(29,23.3),(26,21.5),(23,19),(19,16),(14,14),(8,13.5),(3,13.4)]
for idx,(name,y,scale) in enumerate([('Upper',164,1),('Lower',352,.957)]):
 make(name+' • housing',rim,85,clay,239,y,scale,loop=True)
 track,color=material(name+' • enamel',(1,1,1))
 make(name+' • bed',[(62,-11),(62,0)],85,track,239,y,scale)
 cap=make(name+' • fluted dial',knob,0,clay,239,y,scale,56)
 for f in (1,11):
  right=bool(idx)^(f==11)
  cap.location.x=.82 if right else -.84
  cap.keyframe_insert('location',index=0,frame=f)
  color.default_value=(*((.0001,.05,.70) if right else (.715,.715,.73)),1)
  color.keyframe_insert('default_value',frame=f)
b.ops.object.camera_add(location=(0,0,10))
s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=4.8
for name,pos,power,size in [('Softbox',(-3,7,7),660,6),('Front',(4,-1,6),124,6)]:
 b.ops.object.light_add(type='AREA',location=pos)
 o=b.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size
 o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
s.frame_set(1)
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Settings.blend'))
for f in args[2:]:
 s.frame_set(f);s.render.filepath=os.path.abspath('pose%02d.png'%f)
 b.ops.render.render(write_still=True)
