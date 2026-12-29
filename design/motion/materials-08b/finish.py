"""Icons 08, second material study. Run with the Blender 5.1.1 Python module.
python finish.py BASE OUT {settings,tools} [size samples [frames...]]
No save is ever made to a baseline file.
"""
import bpy as b, sys, math, hashlib, json, os
from pathlib import Path
root,out=map(lambda p:Path(p).resolve(),sys.argv[1:3])
key=sys.argv[3]
asset={'settings':'settings-02','tools':'tools-04'}[key]
meta=json.loads((root/'build'/asset/'map.json').read_text())
source=root/meta['scene']
assert hashlib.sha256(source.read_bytes()).hexdigest()==meta['sceneSHA256']
out.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
s=b.context.scene
s.frame_set(1)
b.context.preferences.filepaths.save_version=0
def mk(t,kind,x,y,label=''):
 n=t.nodes.new('ShaderNode'+kind);n.location=(x,y);n.label=label
 return n
def put(t,i,v):
 if isinstance(v,b.types.NodeSocket):t.links.new(v,i)
 else:i.default_value=v
def val(t,operation,a,c,x,y):
 n=mk(t,'Math',x,y);n.operation=operation
 put(t,n.inputs[0],a);put(t,n.inputs[1],c);return n.outputs[0]
def mix(t,a,c,fac,x,y,mode='MIX',label=''):
 n=mk(t,'MixRGB',x,y,label);n.blend_type=mode
 for i,v in enumerate((fac,a,c)):put(t,n.inputs[i],v)
 return n.outputs[0]
def lut(t,fac,stops,x,y,label):
 n=mk(t,'ValToRGB',x,y,label);r=n.color_ramp
 r.interpolation='EASE'
 for i,(position,color) in enumerate(stops):
  e=r.elements[i] if i<2 else r.elements.new(position)
  e.position=position;e.color=(*color,1)
 put(t,n.inputs[0],fac);return n.outputs[0]
def studio():
 # Virtual reflection panels. Diffuse light and existing fixtures are untouched.
 t=s.world.node_tree;bg=t.nodes.get('Background');fill=tuple(bg.inputs[0].default_value)
 co=mk(t,'TexCoord',-1530,200)
 dot=mk(t,'VectorMath',-1280,190);dot.operation='DOT_PRODUCT'
 put(t,dot.inputs[0],co.outputs['Generated']);dot.inputs[1].default_value=(.67,.73,-.12)
 f=val(t,'ADD',val(t,'MULTIPLY',dot.outputs[1],.5,-1070,200),.5,-880,200)
 ramp=lut(t,f,[(0,(.09,.08,.08)),(.24,(.425,.415,.4)),(.43,(.51,.5,.485)),(.63,(.23,.221,.216)),(.88,(.78,.758,.738)),(1,(.44,.423,.41))],-650,200,'Reflected studio flags')
 light=mk(t,'LightPath',-550,-140)
 put(t,bg.inputs[0],mix(t,fill,ramp,light.outputs['Is Glossy Ray'],-240,200,label='Reflection only'))
def material(name,color,metal,rough,coat=0,tex=None,grain=.1,wear=False):
 m=b.data.materials.new(name);m.use_nodes=True
 bs=m.node_tree.nodes.get('Principled BSDF');t=m.node_tree;bs.location=(400,350);t.nodes.get('Material Output').location=(740,350)
 m.diffuse_color=(*color,1);m.roughness=rough;m.metallic=metal
 for k,v in [('Roughness',rough),('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.105),('Specular IOR Level',.4)]:bs.inputs[k].default_value=v
 pigment=(*color,1)
 if tex:
  co=mk(t,'TexCoord',-1810,280)
  p=co.outputs['Object']
  if tex=='turned':
   sep=mk(t,'SeparateXYZ',-1580,220);put(t,sep.inputs[0],p)
   flat=mk(t,'CombineXYZ',-1370,240)
   for j in (0,1):put(t,flat.inputs[j],sep.outputs[j])
   rad=mk(t,'VectorMath',-1170,240);rad.operation='LENGTH';put(t,rad.inputs[0],flat.outputs[0])
   p=rad.outputs['Value']
   tangent=mk(t,'Tangent',45,-480);tangent.direction_type='RADIAL';tangent.axis='Z'
   put(t,bs.inputs['Tangent'],tangent.outputs[0]);bs.inputs['Anisotropic'].default_value=.45
  else:
   stretch=mk(t,'VectorMath',-1360,230);stretch.operation='MULTIPLY'
   put(t,stretch.inputs[0],p);stretch.inputs[1].default_value=tex;p=stretch.outputs[0]
  noise=mk(t,'TexNoise',-890,100,'Machining grain');put(t,noise.inputs['Vector'],p)
  noise.inputs['Scale'].default_value=100 if tex=='turned' else 1
  noise.inputs['Detail'].default_value=2
  pigment=mix(t,pigment,noise.outputs[0],grain,-605,360,'MULTIPLY','Brushed surface')
  bump=mk(t,'Bump',-210,-160);bump.inputs['Strength'].default_value=.12;bump.inputs['Distance'].default_value=.00085
  put(t,bump.inputs['Height'],noise.outputs[0]);put(t,bs.inputs['Normal'],bump.outputs[0])
  if tex=='turned':
   # Fine circular machining and a broad radial glint locked to the dial axis.
   angle=val(t,'ARCTAN2',sep.outputs[1],sep.outputs[0],-1240,720)
   twice=val(t,'MULTIPLY',angle,2,-1050,720)
   wave=val(t,'SINE',twice,0,-850,720)
   shine=val(t,'ADD',val(t,'MULTIPLY',wave,-.38,-643,720),.90,-440,720)
   pigment=mix(t,pigment,shine,1,-198,560,'MULTIPLY','Radial sheen')
   groove=val(t,'COSINE',val(t,'MULTIPLY',angle,56,-1110,1090),0,-900,1090)
   groove=val(t,'ADD',val(t,'MULTIPLY',groove,.214,-696,1090),.817,-480,1090)
   rim=val(t,'GREATER_THAN',rad.outputs[1],.513,-490,1350)
   fluting=mix(t,(1,1,1,1),groove,rim,-215,1120,label='Follow original 56 flutes')
   pigment=mix(t,pigment,fluting,1,85,835,'MULTIPLY','Knurl relief')
  if wear:
   # Polish on exposed edges only, with breaks along the tool's surface.
   geo=mk(t,'NewGeometry',-1150,-440)
   patina=mk(t,'TexNoise',-1140,-920);put(t,patina.inputs[0],co.outputs['Object'])
   patina.inputs['Scale'].default_value=31
   edge=val(t,'GREATER_THAN',geo.outputs['Pointiness'],.535,-810,-490)
   chips=val(t,'GREATER_THAN',patina.outputs[0],.566,-810,-710)
   fac=val(t,'MULTIPLY',edge,chips,-575,-610)
   pigment=mix(t,pigment,(.74,.55,.34,1),fac,-335,400,label='Exposed edge')
   put(t,bs.inputs['Roughness'],val(t,'SUBTRACT',rough,val(t,'MULTIPLY',fac,.09,-370,-650),50,-690))
 put(t,bs.inputs['Base Color'],pigment)
 return m
def tools():
 steel=material('Forged steel • satin',(.532,.483,.474),.79,.433,.01,(6,85,17),.245,True)
 grip=material('Carbon • vulcanised rubber',(.081,.07,.065),.025,.57,0,(23,27,24),.48,True)
 barrel=material('Warm almond • lacquer',(.8,.685,.545),.035,.34,.22,(3,46,9),.045,True)
 trims=material('Ferrules • warm nickel',(.692,.632,.581),.77,.418,.025,(7,77,40),.21,True)
 nib=material('Rhodium • nib',(.72,.634,.578),.86,.312,.16,(65,5,11),.24,True)
 copper=material('Burnished orange • grip bands',(.75,.283,.121),.42,.36,.16,(11,115,12),.15,True)
 chrome=material('Tang • aluminium',(.735,.738,.74),.71,.32,0,(115,8,12),.17)
 blue=material('Cobalt • ink',(.001,.027,.7),.3,.18,.54)
 t=grip.node_tree;bs=t.nodes['Principled BSDF']
 contact=mk(t,'AmbientOcclusion',100,525,'Crossing • ambient contact')
 contact.inputs['Distance'].default_value=.61;contact.samples=5
 put(t,contact.inputs[0],bs.inputs[0].links[0].from_socket);put(t,bs.inputs[0],contact.outputs[0])
 t=nib.node_tree;bs=t.nodes['Principled BSDF']
 edge=mk(t,'LayerWeight',-515,810)
 plating=lut(t,edge.outputs['Facing'],[(0,(1,1,1)),(.21,(.91,.89,.88)),(.42,(1.16,.92,.57)),(1,(1.1,.86,.54))],-295,895,'Warm bevel')
 pigment=mix(t,bs.inputs[0].links[0].from_socket,plating,.98,35,690,'MULTIPLY','Rhodium and gold')
 put(t,bs.inputs[0],pigment)
 for o in s.objects:
  if o.type!='MESH':continue
  n=o.name
  m=steel
  if 'grip' in n or 'butt' in n:m=grip
  elif 'ochre' in n:m=copper
  elif 'tang' in n:m=chrome
  elif 'barrel' in n:m=barrel
  elif 'reservoir' in n.lower():m=blue
  elif 'nib' in n:m=nib
  elif 'Pen' in n:m=trims
  o.data.materials[0]=m
def settings():
 rim=material('Satin aluminium • bezel',(.68,.67,.68),.45,.51,.03,(5,95,12),.16)
 dial=material('Lathed stainless • dial',(.721,.704,.696),.44,.58,.006,'turned',.21)
 for o in s.objects:
  if o.type!='MESH':continue
  if 'housing' in o.name:o.data.materials[0]=rim
  elif 'dial' in o.name:o.data.materials[0]=dial
  else:
   m=o.data.materials[0];m.name=o.name+' • anodised aluminium'
   t=m.node_tree;bs=t.nodes['Principled BSDF'];bs.location=(580,400)
   t.nodes['Material Output'].location=(930,400)
   ao=next(n for n in t.nodes if n.type=='AMBIENT_OCCLUSION')
   ao.location=(-1610,420);ao.label='Original colour keys • state signal'
   ao.inputs['Distance'].default_value=.00001;ao.samples=1
   sep=mk(t,'SeparateColor',-1360,420);put(t,sep.inputs[0],ao.outputs['Color'])
   state=val(t,'DIVIDE',sep.outputs[0],.696,-1140,420)
   col=mix(t,(.997,.126,.003,1),(.598,.59,.608,1),state,-890,420,label='On / off • orange and neutral')
   co=mk(t,'TexCoord',-1350,-80);stretch=mk(t,'VectorMath',-1130,-80)
   stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(3,82,2)
   put(t,stretch.inputs[0],co.outputs['Object'])
   noise=mk(t,'TexNoise',-870,-90);put(t,noise.inputs[0],stretch.outputs[0]);noise.inputs['Scale'].default_value=1
   col=mix(t,col,noise.outputs[0],.52,-570,410,'MULTIPLY','Linear brushing')
   # Shadowing and a soft light falloff across the recessed plate.
   sep2=mk(t,'SeparateXYZ',-880,740);put(t,sep2.inputs[0],co.outputs['Generated'])
   reflection=lut(t,sep2.outputs[0],[(0,(.61,)*3),(.205,(1.94,)*3),(.41,(1.24,)*3),(.98,(.31,)*3)],-565,760,'Brushed highlight')
   col=mix(t,col,reflection,.88,-265,425,'MULTIPLY')
   contact=mk(t,'AmbientOcclusion',16,425);contact.inputs['Distance'].default_value=.115;contact.samples=5
   put(t,contact.inputs[0],col);put(t,bs.inputs['Base Color'],contact.outputs[0])
   bs.inputs['Roughness'].default_value=.39;bs.inputs['Metallic'].default_value=.52;bs.inputs['Specular IOR Level'].default_value=.32
def refine():
 if key=='settings':
  m=b.data.materials['Lathed stainless • dial']
  bs=m.node_tree.nodes['Principled BSDF']
  bs.inputs['Coat Weight'].default_value=0
  bs.inputs['Specular IOR Level'].default_value=.25
  bs.inputs['Metallic'].default_value=.39
  bs.inputs['Roughness'].default_value=.615
  for m in b.data.materials:
   if 'anodised' not in m.name:continue
   t=m.node_tree;bs=t.nodes['Principled BSDF']
   state=next(n for n in t.nodes if n.label=='On / off • orange and neutral').inputs[0].links[0].from_socket
   co=next(n for n in t.nodes if n.type=='TEX_COORD')
   geo=mk(t,'SeparateXYZ',-1260,-650)
   put(t,geo.inputs[0],co.outputs['Generated'])
   diffuse=lut(t,geo.outputs[0],[(.0,(0,0,0)),(.196,(.42,.157,.012)),(.46,(0,0,0))],-970,-660,'Amber reflection')
   glow=mix(t,diffuse,(0,0,0,1),state,-614,-651)
   put(t,bs.inputs['Emission Color'],glow);bs.inputs['Emission Strength'].default_value=.68

  for o in s.objects:
   if 'fluted dial' in o.name:
    # Preserve the count and trim height. Soften the fluted valleys.
    for v in o.data.vertices:
     band,j=divmod(v.index,896)
     a=math.tau*j/896
     amp=[0,.6,.95,1.2,1.2,1.4,1.7,1.82,1.48,.85,.25][band] if band<=10 else 0
     r=.0034*amp*(1-(.5+.5*math.cos(56*a+.022*v.co.z*100))**.33)
     v.co.x+=r*math.cos(a);v.co.y+=r*math.sin(a)*(.964 if 'Lower' in o.name else 1.007)
    o.data.update()
 if key=='tools':
  # Ease the inside arc, lift the spine and taper the ends of the two tines.
  o=next(o for o in s.objects if 'forged' in o.name)
  basis=o.data.shape_keys.key_blocks[0]
  def ease(a,b,x):
   u=min(1,max(0,(x-a)/(b-a)))
   return u*u*(3-2*u)
  for i,v in enumerate(basis.data):
   x,y,z=v.co
   claw=ease(.56,1.63,x)
   crown=ease(-.5,.22,x)*ease(1.55,.2,x)*ease(2.48,3.41,y)
   neck=ease(-1.07,-.79,x)*ease(-.38,-.68,x)
   under=ease(.52,1.06,x)*ease(1.81,1.3,x)*ease(3.11,2.23,y)
   toe=ease(.85,1.82,x)*ease(2.8,1.5,y)
   dx=.034*claw+.066*toe-.035*under
   dy=.053*crown+.133*under+.019*claw-.08*toe-.074*neck*(y-2.68)
   dz=-z*(.122*claw+.09*toe+.077*neck)
   for k in o.data.shape_keys.key_blocks:
    p=k.data[i].co;p.x+=dx;p.y+=dy;p.z+=dz
   o.data.vertices[i].co=basis.data[i].co
  o.data.update()
  s.objects['Softbox'].data.size=24
  s.objects['Front'].data.size=29

studio()
locals()[key]()
refine()
for o in s.objects:
 if o.type=='MESH':o.color=o.data.materials[0].diffuse_color
s.frame_set(1)
s['Finish']='Icons 08 • material study 02'
s['Baseline SHA256']=meta['sceneSHA256']
s.render.filepath='//renders/'+key+'/pose##'
s.render.use_persistent_data=True
assert not list(b.utils.blend_paths(absolute=True))
dest=out/(source.stem+'-M08b.blend')
assert dest!=source
b.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
if len(sys.argv)>5:
 size,samples=map(int,sys.argv[4:6]);frames=list(map(int,sys.argv[6:])) or range(1,len(meta['frames'])+1)
 s.render.resolution_percentage=100;s.render.resolution_x=s.render.resolution_y=size;s.cycles.samples=samples
 s.render.threads_mode='FIXED';s.render.threads=int(os.getenv('THREADS','8'))
 for i in frames:
  s.frame_set(i);s.render.filepath=str(out/key/f'pose{i:02}.png')
  b.ops.render.render(write_still=True)
