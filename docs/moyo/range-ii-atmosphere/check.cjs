'use strict';
// Run with Node 22+ from the reference directory. No browser or server needed.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const zlib=require('node:zlib');
const {createHash}=require('node:crypto');
const {html,draw,rangeWorld,forms,defaults}=require('./render-core.cjs');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const root=__dirname;
const generate=process.argv.includes('--frames');
const out=path.join(root,'frames');
if(generate)fs.mkdirSync(out,{recursive:true});

// One unfiltered row of RGBA8 per scanline. Keep the same sRGB byte values.
function png(w,h,rgba) {
  function chunk(type,data) {
    const tag=Buffer.from(type),len=Buffer.alloc(4),check=Buffer.alloc(4);
    len.writeUInt32BE(data.byteLength);
    check.writeUInt32BE(zlib.crc32(data,zlib.crc32(tag)));
    return Buffer.concat([len,tag,data,check]);
  }
  const info=Buffer.alloc(13);
  info.writeUInt32BE(w);info.writeUInt32BE(h,4);info[8]=8;info[9]=6;
  const stride=w*4,pixels=Buffer.alloc(h*(1+stride));
  for(let i=0;i<h;i++)rgba.copy(pixels,i*(stride+1)+1,i*stride,(i+1)*stride);
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',info),
    chunk('sRGB',Buffer.from([0])),chunk('IDAT',zlib.deflateSync(pixels)),chunk('IEND',Buffer.alloc(0))]);
}

const seed=2971,world=rangeWorld(seed);
const scenes=[5,61,93,119,189,267,334,610];
const cycles=Array.from({length:12},(_,i)=>{
  const p=world.plan(i);
  return {form:forms[p.kind],start:p.start,end:p.end};
});
assert.deepEqual(cycles.slice(0,6).map(p=>p.start),[0,60,114,184,262,329]);
assert.equal(new Set(cycles.map(p=>p.form)).size,6);
assert.deepEqual(defaults,{rows:61,weight:1.38,roughness:54,relief:100,ink:'#e5ff08',low:'#bae802',level:75,blur:1.1,start:25});

function inspect(scene,w,h,t,style=defaults) {
  const {pixels,gap,skyline}=draw(scene,w,h,t,style);
  assert(skyline.every(y=>Number.isFinite(y)&&y>0&&y<h));
  const units=Math.min(h,Math.max(w/1.18,.65*h));
  assert(gap>=Math.max(1,Math.floor(.002*units)),'lost bottom clearance');
  assert(gap<Math.ceil(units*.012),'unexpected bottom margin');
  for(const x of [0,w-1]){
    let found=false;
    for(let y=0;y<h;y++)if(pixels[4*(w*y+x)+1]>8){found=true;break}
    assert(found,'empty side column');
  }
  return {pixels,gap};
}

const frames=[];
for(const [width,height] of [[1350,900],[2880,1920],[1920,1080],[1170,2532],[2560,1080],[1000,600]]){
  const gaps=[];
  for(const t of scenes){
    const {pixels,gap}=inspect(world,width,height,t);
    gaps.push(gap);
    if(width===1350 || width===2880&&[5,61].includes(t)){
      const file='range-ii-'+seed+'-'+t+'s-'+width+'x'+height+'.png';
      frames.push({file,width,height,seconds:t,blackRows:gap,sha256RGBA:hash(pixels)});
      if(generate)fs.writeFileSync(path.join(out,file),png(width,height,pixels));
    }
  }
  console.log(width+' × '+height,Math.min(...gaps)+'–'+Math.max(...gaps)+' black rows');
}
const reference={sourceSHA256:hash(html),seed,defaults,cycles,frames};
const file=path.join(root,'reference.json');
if(process.argv.includes('--record')){
  fs.writeFileSync(file,JSON.stringify(reference,null,2)+'\n',{flag:'wx'});
}else{
  const expected=JSON.parse(fs.readFileSync(file,'utf8'));
  assert.equal(reference.sourceSHA256,expected.sourceSHA256,'different HTML bytes');
  assert.deepEqual(cycles,expected.cycles);
  assert.deepEqual(frames.map(f=>f.blackRows),expected.frames.map(f=>f.blackRows));
  const diffs=frames.filter((f,i)=>f.sha256RGBA!==expected.frames[i].sha256RGBA);
  if(diffs.length)console.warn('Check pixel differences across JS runtimes:',diffs.map(x=>x.file));
  else console.log('All ten held reference buffers match.');
}
for(const s of [0,17,2971,4294967295]){
  const w=rangeWorld(s);
  for(const t of [4,61,184,334]){
    inspect(w,360,240,t);
    inspect(w,640,360,t,{...defaults,weight:2.5,rows:96,roughness:100,relief:145});
  }
}
for(const {start} of cycles.slice(1)){
  const before=draw(world,640,360,start-.00001).skyline.slice();
  const after=draw(world,640,360,start+.00001).skyline;
  assert(Math.max(...after.map((y,i)=>Math.abs(y-before[i])))<.01,'cycle jump');
}
const again=draw(world,1350,900,5);
assert.equal(hash(again.pixels),frames[0].sha256RGBA,'rewind changed the held frame');
console.log('Sides, edge clearance, replay and cycle boundaries passed.');
