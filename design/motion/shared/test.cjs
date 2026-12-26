const fs=require('fs'),assert=require('assert');
let now=0;
const nodes={},document={getElementById:id=>nodes[id]??={style:{},querySelectorAll:()=>[]}},window={},Image=class{decode(){return Promise.resolve()}},matchMedia=()=>({matches:false}),performance={now:()=>now},requestAnimationFrame=()=>1,cancelAnimationFrame=()=>{};
eval(fs.readFileSync('viewer.html','utf8').split('<script>')[1].split('</script>')[0].replace('FRAMES','Array.from({length:30},(_,i)=>i)')+`
function step(n){for(let i=0;i<n&&raf;i++){now+=10;tick(now);assert(drawn>=0&&drawn<=29)}}
set(true);step(20);assert.equal(drawn,6);set(false);step(30);assert.equal(drawn,0);assert.equal(raf,0);
set(true);step(99);assert.equal(drawn,29);step(70);assert.equal(drawn,17);assert.equal(raf,0);set(false);step(40);assert.equal(drawn,0);assert.equal(raf,0);
repeat=true;set(true);step(450);assert(raf);set(false);step(70);assert.equal(raf,0);assert.equal(drawn,0);
reduced.matches=true;set(true);assert.equal(drawn,17);assert.equal(raf,0);set(false);assert.equal(drawn,0);console.log('Pass')`)
