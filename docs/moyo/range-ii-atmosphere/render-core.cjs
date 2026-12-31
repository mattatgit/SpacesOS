// Load the single study script directly from its canonical HTML reference.
// The software renderer writes RGBA pixels, so Node needs no canvas packages.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const name='Moyo-Range-II-Atmosphere-04.html';
const html=fs.readFileSync(path.join(__dirname,name),'utf8');
const source=html.split('<script id="terrain">')[1].split('</script>')[0];
const {rangeWorld,forms,defaults}=new Function(source+'; return {rangeWorld,forms,defaults}')();
const ctx={
 createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}},
 putImageData(image){this.data=Buffer.from(image.data.buffer)}
};
function bottomRows(data,w,h){
 // Return the count of completely empty RGB scanlines at the bottom.
 for(let y=h-1;y>=0;y--){
   for(let p=4*w*y,end=p+4*w;p<end;p+=4){
     if(data[p]||data[p+1]||data[p+2])return h-1-y;
   }
 }
 return h;
}
function draw(world,w,h,t,params=defaults){
 const skyline=world.draw(ctx,w,h,t,params);
 const pixels=ctx.data;
 const gap=bottomRows(pixels,w,h);
 if(gap<1||gap>=h)throw Error('Invalid bottom clearance at '+t+'s ('+w+'×'+h+')');
 return {pixels,gap,skyline};
}
module.exports={name,rangeWorld,forms,defaults,draw,bottomRows,html};
