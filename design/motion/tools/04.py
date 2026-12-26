"""Blender 5.1.1 background script. Run with the Tools 03 scene loaded."""
import bpy as b, math as m, os,sys
from pathlib import Path
from mathutils import Vector
s=b.context.scene
pen,hammer=[b.data.objects[n+' • crossing'] for n in ('Pen','Hammer')]
def pairs_head(n):
 # Paired front and back edges of the Tools 03 subdivision cage.
 assert n==1098
 order=list(range(n))
 def swap(a,b):order[a]=b;order[b]=a
 for i in range(0,640,32):
  for j in range(1,16):swap(i+j,i+16+j)
 pos=640
 for row in range(12):
  for j in range(17):swap(pos+j,pos+17+j)
  pos+=34
  if row==0:pos+=2
  swap(pos,pos+2);swap(pos+1,pos+3);pos+=4
 assert pos==n
 return order
def shape(ob,front):
 n=len(ob.data.vertices)
 if 'forged' in ob.name:order=pairs_head(n)
 elif ob.name=='Pen | nib':order=[22*(i//22)+21-i%22 for i in range(n)]
 elif 'reservoir' in ob.name.lower():
  assert n==166
  order=[83*(i//83)+(1-i%83 if i%83<2 else 84-i%83) for i in range(n)]
 else:
  assert n%64==0
  order=[i//64*64+((32 if front else 0)-i)%64 for i in range(n)]
 basis=ob.shape_key_add(name='Tools 03')
 k=ob.shape_key_add(name='Nib perspective' if front else 'Back view correction')
 for i,j in enumerate(order):
  v=basis.data[j].co.copy()
  if front:v.x=-v.x-2*ob.location.x
  else:v.z=-v.z-2*ob.location.z
  k.data[i].co=v
 return k
def ease(t):
 t=min(1,max(0,t));return t*t*(3-2*t)
def key(ob,attr,frame):
 ob.keyframe_insert(data_path=attr,frame=frame)
def rig(roll):
 s.frame_start=1;s.frame_end=25;s.render.fps=60
 # Both variants share the same in-plane motion, without depth sorting tricks.
 penkeys=[shape(ob,True) for ob in pen.children]
 hammerkeys=[shape(ob,False) for ob in hammer.children] if roll else []
 for i in range(25):
  f=i+1;t=i/24;p=ease(t);h=m.sin(m.pi*p)
  r=ease((t-.155)/.845) if roll else 0
  pen.rotation_euler.z=m.radians(-42.2+84.4*p)
  hammer.rotation_euler.z=m.radians(42-84*p)
  hammer.rotation_euler.y=m.pi*r
  for root in [pen,hammer]:
   root.location.x=.35649*(1-2*p)
   root.location.y=-.38098+.041*h*h
  hammer.location.z=-1.58*m.sin(m.pi*r)
  pen.location.z=1.15+.21*h
  for root in [pen,hammer]:
   key(root,'location',f);key(root,'rotation_euler',f)
  for k in penkeys:
   k.value=p;key(k,'value',f)
  for k in hammerkeys:
   k.value=ease((r-.13)/.74);key(k,'value',f)
 for i,name in [(1,'Rest'),(13,'Crossing'),(25,'Hold')]:s.timeline_markers.new(name,frame=i)
 s.frame_set(1)
 s.render.filepath='//renders/pose-##'
 b.context.preferences.filepaths.save_version=0
def render(name,size,samples,poses):
 s.render.resolution_x=s.render.resolution_y=size
 s.cycles.samples=samples;s.render.use_persistent_data=True
 for f in poses:
  s.frame_set(f);s.render.filepath=os.path.abspath(f'{name}/{f:02}.png')
  b.ops.render.render(write_still=True)
if __name__=='__main__':
 v,out,px,samples,*poses=sys.argv[sys.argv.index('--')+1:]
 assert v in ('roll','swing')
 rig(v=='roll')
 b.ops.wm.save_as_mainfile(filepath=os.path.abspath(f'Tools-04-{v}.blend'))
 if int(px):render(out,int(px),int(samples),list(map(int,poses)) or range(1,26))
