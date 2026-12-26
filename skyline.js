// Ciudad de JDA. El paisaje estático se compone una vez por escena.
function skyline(canvas, district) {
  const width = 480, height = 168;
  canvas.width = width;
  canvas.height = height;
  const backdrop = document.createElement("canvas");
  backdrop.width = width;
  backdrop.height = height;
  let ctx = backdrop.getContext("2d");
  let seed = 725 + district * 13;
  function random(n) {
    seed = (seed * 16807) % 2147483647;
    return Math.floor(seed / 2147483647 * n);
  }
  function rect(x,y,w,h,c) {
    ctx.fillStyle = c;
    ctx.fillRect(Math.round(x),Math.round(y),w,h);
  }
  function disk(x,y,r,c) {
    for (let i=-r;i<=r;i++) {
      const half = Math.floor(Math.sqrt(r*r-i*i));
      rect(x-half,y+i,half*2+1,1,c);
    }
  }
  const sky=ctx.createLinearGradient(0,0,0,151);
  ["#101333","#252369","#5941ae","#b86bc1","#ffad85"].forEach((color,i)=>sky.addColorStop(i/4,color));
  rect(0,0,width,height,sky);
  const stars=[];
  for(let i=0;i<194;i++) {
    const x=random(width), y=random(99);
    rect(x,y,1,1,["#9cbaff","#ffd7ec","#786ec9"][random(3)]);
    if(i%11===0) stars.push([x,y]);
  }
  // Luna y anillos, dibujados por filas para conservar los bordes de píxel.
  const mx=350,my=62;
  for(let i=40;i>24;i-=4)disk(mx,my,i,"#ffc8d009");
  const moon=ctx.createLinearGradient(0,39,0,85);
  moon.addColorStop(0,"#fff6c8");moon.addColorStop(1,"#ff969c");
  disk(mx,my,23,moon);
  for(const [off,len] of [[5,19],[9,32],[15,25],[18,25],[20,22]])rect(mx-len/2,my+off,len,1,"#f9829b80");
  for(let i=-55;i<=55;i++){
    const arc=Math.sqrt(1-i*i/3025)*6;
    if(Math.abs(i)>21)rect(mx+i,my-i*.31-arc,1,1,"#ffdeab");
    rect(mx+i,my-i*.31+arc,1,2,"#ffdfbd");
    rect(mx+i,my-i*.31+arc+4,1,1,"#ffbcad90");
  }
  for(let i=0;i<22;i++) {
    let x=random(width),y=73+random(44);
    for(let j=0;j<8;j++)rect(x+random(44),y+random(5),6+random(32),1+random(2),"#ffbaca40");
  }
  const lights=[];
  function blocks(y,range,size,front,side,lit) {
    for(let x=0;x<width;){
      const w=6+random(size),top=y-random(range);
      const edge= Math.floor(w*.27);
      rect(x,top,w,height-top,front);
      rect(x,top,edge,height-top,side);
      rect(x,top,w,1,"#ffa4ba66");
      if(random(2))rect(x+2,top-3,w-5,3,front);
      if(random(3)===0) {
        rect(x+4,top-12,1,12,front);
        lights.push([x+4,top-12]);
      }
      const style=random(3);
      for(let j=top+4;j<height;j+=4){
        for(let k=x+edge+2;k<x+w-2;k+=3) {
          if(random(5)<2)rect(k,j,style===2?1:2,style===0?2:1,lit[random(lit.length)]);
        }
      }
      if(style===1)rect(x+1,top+3,1,random(19),lit[0]);
      x+=w+random(4);
    }
  }
  blocks(126,29,11,"#7354ad","#885fb4",["#ffb393","#a875c7"]);
  blocks(148,47,20,"#332e79","#544394",["#ffbc95","#a17ac3","#7070dc"]);
  // Torre de telecomunicaciones
  const tx=412;
  for(let y=49;y<149;y++){
    const d=Math.floor((y-49)**2/630);
    for(const sign of [-1,1]){
      rect(tx+d*sign-1,y,3,1,"#161748");
      if(y%7===0)rect(tx-d,y,2*d+1,1,"#161748");
      rect(tx+sign*Math.floor(d*Math.abs(y%14-7)/7),y,1,1,"#312663");
    }
  }
  rect(tx,27,1,37,"#121937");
  rect(tx-1,42,3,16,"#ed82bc");
  for(const y of [56,65]){
    rect(tx-8,y,17,5,"#181744");rect(tx-6,y+1,13,1,"#8ceaff");
    rect(tx-10,y+4,21,1,"#151630");
  }
  blocks(167,40,26,"#101533","#24265b",["#4bdafa","#6a60ae","#fead85","#333769"]);
  rect(0,158,width,10,"#080e24");
  for(let x=0;x<width;x+=10)rect(x,153,1,6,"#080e24");
  rect(0,153,width,1,"#080e24");
  rect(0,158,width,1,"#63609a");
  ctx=canvas.getContext("2d");
  const motion=matchMedia("(prefers-reduced-motion: reduce)");
  function draw(t){
    ctx.drawImage(backdrop,0,0);
    stars.forEach(([x,y],i)=>{
      if(Math.sin(i*9+t/550)>.7){
        rect(x-1,y,3,1,"#d7edff");rect(x,y-2,1,5,"#d7edff");
      }
    });
    lights.forEach(([x,y],i)=>{if(Math.sin(i+t/390)>0)rect(x,y,1,1,"#ff7995")});
    disk(tx,27,2,"#ff69859a");rect(tx,26,1,2,"#fff1aa");
    for(let i=0;i<3;i++){
      if((t/430)%5<i)continue;
      for(let j=-3-i;j<=3+i;j++)for(const sign of [-1,1])
        rect(tx+sign*(6+i*4-Math.floor(j*j/(6+i*2))),27+j,1,1,"#75f9fa");
    }
    const train=Math.floor((t/38+244)%680)-126;
    for(let i=0;i<4;i++){
      const x=train+32*i;
      rect(x,148,31,9,"#262263");rect(x+1,147,29,2,"#89cffe");
      rect(x,154,31,1,"#53e9e9");
      for(let k=2;k<29;k+=5)rect(x+k,150,3,2,"#ffe0ae");
    }
    rect(train+126,152,2,2,"#fff2b4");
  }
  let timer, visible = true;
  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  });
  observer.observe(canvas);
  function sync(){
    clearInterval(timer);
    if (!visible || document.hidden) return;
    draw(motion.matches?1300:performance.now());
    if(!motion.matches && !document.hidden)timer=setInterval(()=>draw(performance.now()),65);
  }
  motion.addEventListener("change",sync);
  document.addEventListener("visibilitychange",sync);
  sync();
  return ()=>{
    clearInterval(timer);
    observer.disconnect();
    motion.removeEventListener("change",sync);
    document.removeEventListener("visibilitychange",sync);
  };
}

// Cada portada muestra un barrio de la misma ciudad del catálogo.
function paintDistrict(canvas) {
  const c = canvas.getContext('2d');
  const district = canvas.dataset.district;
  const palettes = {
    community_iot_box: ['#04224c','#1459a4','#4cdcec','#b2ffff'],
    hr_pago_horas: ['#291552','#7042be','#ef88cf','#ffe1a3'],
    hr_zk_adms: ['#1e1a58','#444cb4','#aa9bff','#a1f8ff'],
    pos_abonos_cuenta_cliente: ['#451c43','#9c4266','#ff9679','#ffeda7'],
    pos_encargos: ['#082841','#117881','#5bdbbb','#fff0a7'],
    pos_inventario_inicial: ['#36224a','#9d4661','#f8995e','#ffe098']
  };
  const [night, middle, horizon, light] = palettes[district] || palettes.community_iot_box;
  const ink='#0a102a';
  const w=canvas.width=222,h=canvas.height=54;
  let seed = district.length*381;
  const rand = n => (seed=seed*16807%2147483647)%n;
  function box(x,y,width,height,color){
    c.fillStyle=color;
    c.fillRect(Math.round(x),Math.round(y),width,height);
  }
  function circle(x,y,r,color){
    for(let i=-r;i<=r;i++){
      const a=Math.floor(Math.sqrt(r*r-i*i));
      box(x-a,y+i,a*2+1,1,color);
    }
  }
  const sky=c.createLinearGradient(0,0,0,46);
  sky.addColorStop(0,night);sky.addColorStop(.52,middle);sky.addColorStop(1,horizon);
  box(0,0,w,h,sky);
  for(let i=0;i<80;i++)box(rand(w),rand(32),1,1,'#ffffff77');
  for(let i=0;i<6;i++){
    const x=rand(w),y=rand(26);
    box(x-1,y,3,1,light);box(x,y-1,1,3,light);
  }
  const moon = district==='hr_pago_horas'? 195:148;
  circle(moon,26,15,'#fff9d518');circle(moon,26,12,'#fff8e526');circle(moon,26,9,light);
  for(let i=0;i<42;i++)box(rand(w),24+rand(13),rand(22)+4,1,'#ffebfa42');
  function city(base,range,depth,color){
    for(let x=0;x<w;){
      const y=base-rand(range),width=3+rand(depth);
      box(x,y,width,h-y,color);
      if(rand(3)===1)box(x+2,y-3,1,3,color);
      box(x,y,1,h-y,'#eddfff26');
      for(let j=x+2;j<x+width;j+=3){
        for(let k=y+2;k<h;k+=3)if(rand(3)===1)box(j,k,1,1,rand(3)?horizon:light);
      }
      x+=width+rand(3);
    }
  }
  city(44,13,6,night+'a6');city(53,16,11,night);
  const x=174;
  if(district==='community_iot_box'){
    for(let y=18;y<=52;y++){
      const d=Math.floor((y-18)**2/160);
      for(const sign of [-1,1])box(x+sign*d,y,2,1,ink);
      if(y%4===0)box(x-d,y,2*d+1,1,ink);
    }
    box(x,12,1,22,ink);
    for(const y of [23,29]){box(x-5,y,12,3,ink);box(x-4,y+1,9,1,light)}
    circle(x,12,2,'#65ffff72');box(x,12,1,1,'white');
    for(const sign of [-1,1])for(const r of [5,9,13]){
      for(let j=-r*.6;j<=r*.6;j+=.5)box(x+sign*Math.sqrt(r*r-j*j),12+j,1,1,light);
    }
  }else if(district==='hr_pago_horas'){
    box(x-8,23,17,30,ink);box(x-6,35,13,17,middle);
    for(let i=0;i<12;i++)box(x-i,11+i,2*i+1,1,ink);
    box(x,6,1,7,light);box(x-10,22,21,1,light);
    circle(x,28,5,light);box(x,25,1,4,ink);box(x,28,4,1,ink);
    for(let j=-4;j<=4;j+=4)box(x+j-1,37,2,9,light);
    box(x-10,34,21,1,horizon);
  }else if(district==='hr_zk_adms'){
    for(const [dx,y] of [[-9,14],[6,22]]){
      box(x+dx,y,12,40,ink);box(x+dx+5,y-7,1,8,light);
      for(let j=y+2;j<48;j+=3)box(x+dx+2,j,8,1,j%2?light:middle);
    }
    box(x-3,33,18,3,ink);
  }else{
    const bank=district==='pos_abonos_cuenta_cliente';
    box(x-19,31,39,22,ink);
    if(bank){
      for(let i=0;i<12;i++)box(x-i*2,19+i,1+i*4,1,ink);
      circle(x,26,2,light);
      for(let j=-15;j<=15;j+=6)box(x+j,34,3,12,light);
      box(x-21,32,43,1,horizon);
    }else{
      box(x-16,26,33,5,ink);box(x-11,28,23,1,light);
      for(let i=0;i<9;i++)box(x-18+i*4,32,4,5+i%2,i%2?horizon:light);
      box(x-16,39,21,9,horizon);box(x+8,39,8,12,light);
      box(x-6,39,1,9,ink);
      if(district==='pos_inventario_inicial')for(let j=39;j<49;j+=2)box(x-16,j,21,1,night);
    }
  }
  city(55,7,14,ink);
  box(0,53,w,1,ink);
}
