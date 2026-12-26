// Pictogramas de 16 píxeles. Cada sección comparte su tinta con el índice.
const chapters = {
  manual: ["aqua",[
    "................","..####....####..",".#WWWW#..#WWWW#.","#W++++W##W++++W#","#W+++++##+++++W#","#W+ooo+##+ooo+W#","#W+++++##+++++W#","#W+ooo+##+ooo+W#","#W+++++##+++++W#","#W+oo++##+oo++W#","#W+++++##+++++W#","#W+++++##+++++W#","#oooooo##oooooo#",".######oo######.",".......##.......","................"]],
  descripcion:["violet",[
    "......####......","....##WWWW##....","...#W+++++++W#..","..#W+++oo++++#..",".#W++++oo+++oo#.",".#+++++oo++ooo#.","#W++++++++ooo++#","#W+oo++WWoooo++#","#W+oo++WW+++oo+#","#+++oooo++++++o#",".#++ooo+++++++#.",".#o+oo+oo++++o#.","..#oo++oo+++o#..","...##oooooo##...",".....######.....","................"]],
  funcionalidades:["mint",[
    ".........###....","........#WW#....",".......#WW+#....","......#WW+#.....",".....#WW++#.....","....#WW+++####..","...#WW+++++++o#.","..#WW+++++++o#..",".#W++++++++o#...","..####++++o#....",".....#+++o#.....","....#+++o#......","....#++o#.......","...#++o#........","...#oo#.........","....##.........."]],
  arquitectura:["rose",[
    ".....######.....",".....#WWWW#.....",".....#W+++#.....",".....#W+++#.....",".....#oooo#.....",".....######.....",".......++.......","..++++++++++++..","..++++++++++++..","..++........++..","######....######","#WWWW#....#WWWW#","#W+++#....#W+++#","#W+++#....#W+++#","#oooo#....#oooo#","######....######"]],
  uso:["amber",[
    ".........####...","........#WW+#...",".......#WW+#....",".......#W++#..##",".......#W++###o#",".......#W+++++o#","......#WW++++o#.",".....#WW+oooo#..","....#WW+o####...","...#WW+o#.......","..#WW+o#........",".#WW+o#.........","#WW++o#.........","#W#++o#.........","#oooo#..........",".####..........."]],
  vistas:["aqua",[
    "................","..###########...",".#WWWWWWWWWWW#..",".#+++++++++++#..",".#############..",".#W++++++++++#..",".#W++##########.",".#W+#WWWWWWWWWW#",".#W+#++++++++++#",".#oo############","..###W+++++++++#","....#W+ooo+ooo+#","....#W+++++++++#","....#oooooooooo#",".....##########.","................"]],
  referencia:["violet",[
    "................","................","....##...++.....","...#W#...++.....","..#W+#..++..##..",".#W+#...++..#W#.","#W+#....++...#W#","#W#....++....#+#","#W+#...++...#++#",".#W+#..++..#++#.","..#W+#++..#++#..","...#o#++..#o#...","....##++...#....",".....++.........","................","................"]],
  instalacion:["mint",[
    "......####......","......#WW#......","......#W+#......","......#W+#......","......#W+#......","...####W+####...","...#W++++++o#...","....#W++++o#....",".....#W++o#.....","......#oo#......",".##....##....##.",".#W#........#o#.",".#W##########o#.",".#W++++++++++o#.",".#oooooooooooo#.","..############.."]]
};

function chapterIcon(id){
  const grid=chapters[id][1];
  const colors={'#':'#121332',W:'#fff','+':'var(--pixel)',o:'var(--shade)'};
  const paths=Object.entries(colors).map(([key,fill])=>{
    const d=grid.map((row,y)=>[...row].map((v,x)=>v===key?'M'+x+' '+y+'h1v1h-1z':'').join("")).join("");
    return '<path fill="'+fill+'" d="'+d+'"/>';
  }).join("");
  return '<svg class="chapter-art" aria-hidden="true" viewBox="0 0 16 16" shape-rendering="crispEdges">'+paths+'</svg>';
}

function styleChapters(mod){
  const reader=document.querySelector(".docs-layout");
  for(const [id,[tone]] of Object.entries(chapters)){
    const section=document.getElementById(id);
    if(!section)continue;
    section.dataset.tone=tone;
    section.querySelector("h2").insertAdjacentHTML("afterbegin",chapterIcon(id));
    reader.querySelectorAll('[data-jump="'+id+'"],[data-toc-link="'+id+'"]').forEach(el=>el.dataset.tone=tone);
  }
  const list=reader.querySelector(".step-list");
  if(!list)return;
  const storageKey="jda-check:"+mod.slug+":"+mod.version;
  const tasks=[...list.children];
  let saved=[];
  try{const items=JSON.parse(localStorage.getItem(storageKey));if(Array.isArray(items))saved=items}catch{}
  const progress=document.createElement("div");
  progress.className="task-progress";
  progress.setAttribute("role","status");
  list.before(progress);
  function refresh(){
    const done=tasks.filter(li=>li.querySelector("input").checked);
    progress.textContent=done.length===tasks.length?"Configuración completada":done.length+" de "+tasks.length+" pasos completados";
    progress.style.setProperty("--done",done.length/tasks.length*100+"%");
    try{localStorage.setItem(storageKey,JSON.stringify(done.map(li=>li.textContent)))}catch{}
  }
  tasks.forEach(li=>{
    const label=document.createElement("label"), box=document.createElement("input");
    box.type="checkbox";box.checked=saved.includes(li.textContent);
    box.onchange=refresh;
    markTechnicalNames(li.firstElementChild);
    label.append(li.firstElementChild,box);
    li.append(label);
  });
  refresh();
}

// Solo remarcar nombres que aparecen literalmente en las instrucciones.
function markGuideTerms(container){
  const terms=/\b(Community IoT Direct Print|Community IoT Printing|Imprimir cotización PDF|Imprimir pagina de prueba|Auto print ticket|Print test page|Generate token|Test connection|Use Community IoT|New IoT Box|Preparation Printers|Receipt Printer|Folio Printer|IoT Devices|IoT Boxes|IoT Jobs|CUPS Printer Name|Device Type|Ticket Printer|Standard Printer|Last Seen|Dashboard|Mostrador Centro|Oficina A4|Tickets Centro|ESC\/POS|Network|Host|Port|Pending|Online|Draft|Nuevo|Guardar)\b/g;
  const text=container.textContent;
  const parts=text.split(terms);
  container.replaceChildren(...parts.map((s,i)=>{
    if(i%2===0)return s;
    const mark=document.createElement("mark");mark.textContent=s;
    return mark;
  }));
}


function markTechnicalNames(el){
  const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
  const nodes=[];
  while(walker.nextNode())nodes.push(walker.currentNode);
  for(const node of nodes){
    const parts=node.data.split(/(\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b)/g);
    if(parts.length===1)continue;
    node.replaceWith(...parts.map((s,i)=>{
      if(!(i%2))return s;
      const code=document.createElement("code");code.textContent=s;
      return code;
    }));
  }
}
