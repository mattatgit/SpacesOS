'use strict';
const fs=require('node:fs');
const {draw,rangeWorld}=require('./render-core.cjs');
const world=rangeWorld(2971),gaps={};
for(let frame=0;frame<43*30;frame++){
 const t=8*frame/30;
 const {pixels,gap}=draw(world,1620,1080,t);
 gaps[gap]=(gaps[gap]||0)+1;
 let off=0;
 while(off<pixels.length)off+=fs.writeSync(1,pixels,off,pixels.length-off);
 if(frame%120===0)console.error(frame,t);
}
console.error('Uninterrupted black rows, frame counts',gaps);
