(() => {
  const { pieces, finishes, size, draw, thumbnail, tilt } = RoomArt;
  const $ = id => document.getElementById(id);
  const scene = $("scene");
  const limit = 18;
  function piece(kind,x,y,r=0) { return {kind,x,y,r,finish:pieces[kind][4]}; }
  const example = {w:500,d:400,rug:true,items:[
    piece(0,170,20),piece(1,60,260,3),piece(2,200,170),piece(3,10,80,3),piece(4,20,10),piece(5,410,40)
  ]};
  let start={room:example,plan:false,grid:false};
  const source=$("estancia-v1").textContent.trim();
  let notice="";
  if (source && source!=="{}") {
    try { start=readLayout(source); }
    catch { notice="Distribución inicial no válida. Se muestra el ejemplo."; }
  }
  const history = [start.room];
  let step = 0, selected = start.room.items.length ? 0 : -1, plan = start.plan, grid = start.grid, drag = null;
  const room = () => history[step];
  const item = () => room().items[selected];
  const snap = n => Math.round(n/10)*10;
  const status = text => { $("status").textContent = text; };

  function fits({w,d,items}, i, candidate) {
    const {x,y}=candidate, [a,b]=size(candidate);
    return x>=0 && y>=0 && x+a<=w && y+b<=d && items.every((other,j) => {
      if (j===i) return true;
      const [u,v]=size(other);
      return x+a<=other.x || y+b<=other.y || other.x+u<=x || other.y+v<=y;
    });
  }
  function valid(data) {
    const within = n => Number.isInteger(n) && n>=300 && n<=700 && n%10===0;
    const validItem = p => p && Number.isInteger(p.kind) && pieces[p.kind] &&
      Number.isInteger(p.finish) && finishes[p.finish] && [0,1,2,3].includes(p.r) &&
      [p.x,p.y].every(n => Number.isInteger(n) && n%10===0);
    return data && within(data.w) && within(data.d) && typeof data.rug==="boolean" &&
      Array.isArray(data.items) && data.items.length<=limit && data.items.every(validItem) &&
      data.items.every((p,i) => fits(data,i,p));
  }

  // Use the same validated settings for a project default and a saved SVG.
  function readLayout(source) {
    const data=JSON.parse(source);
    if (!valid(data.room) || typeof data.plan!=="boolean" || typeof data.grid!=="boolean") throw new Error();
    const {w,d,rug,items}=data.room;
    const clean=items.map(({kind,x,y,r,finish}) => ({kind,x,y,r,finish}));
    return {room:{w,d,rug,items:clean},plan:data.plan,grid:data.grid};
  }
  function paint(data=room()) {
    scene.innerHTML = draw(data,plan,grid,selected);
  }
  function show(message="") {
    const data=room(), p=item();
    $("undo").disabled = step===0;
    $("redo").disabled = step===history.length-1;
    $("volume").setAttribute("aria-pressed",!plan);
    $("plan").setAttribute("aria-pressed",plan);
    $("grid").setAttribute("aria-pressed",grid);
    $("rug").checked = data.rug;
    $("width").value = data.w;
    $("depth").value = data.d;
    $("count").textContent = data.items.length + " / " + limit;
    $("clear").disabled = !data.items.length;
    $("area").textContent = (data.w*data.d/10000).toLocaleString("es-ES") + " m² · " + data.w + " × " + data.d + " cm";
    $("pieces").replaceChildren(...data.items.map((part,i) => new Option((i+1) + " · " + pieces[part.kind][0],i)));
    $("pieces").value = selected;
    $("size").textContent = p ? size(p).join(" × ") + " cm" : "";
    for (const id of ["pieces","turn","remove","x","y"]) $(id).disabled = !p;
    $("x").value = p ? p.x : "";
    $("y").value = p ? p.y : "";
    for (const button of $("finishes").children) {
      button.disabled = !p;
      button.setAttribute("aria-pressed",!!p && p.finish===Number(button.value));
    }
    paint();
    status(message);
  }
  function commit(data, index=selected, message="") {
    if (![data.w,data.d].every(n => n>=300 && n<=700)) return show("Usa medidas de 300 a 700 cm.");
    if (!valid(data)) return show("No cabe. Evita solapar piezas o salir de la sala.");
    if (JSON.stringify(data)!==JSON.stringify(room())) {
      history.splice(step+1);
      history.push(data);
      if (history.length>80) history.shift();
      step=history.length-1;
    }
    selected = index;
    show(message);
  }
  function changed(edit) {
    const items = room().items.slice();
    items[selected] = {...item(), ...edit};
    return {...room(),items};
  }
  function moveTo(stepNumber) {
    if (!history[stepNumber]) return;
    step=stepNumber;
    selected=Math.min(Math.max(0,selected),room().items.length-1);
    show();
  }

  function add(kind) {
    const data=room(), index=data.items.length;
    if (index===limit) return status("Ya hay 18 piezas. Quita una para añadir otra.");
    const [,w,d]=pieces[kind];
    for (const r of w===d ? [0] : [0,1]) {
      for (let y=0;y<data.d;y+=10) {
        for (let x=0;x<data.w;x+=10) {
          const p=piece(kind,x,y,r);
          if (fits(data,index,p)) return commit({...data,items:[...data.items,p]},index,pieces[kind][0]+" en la sala.");
        }
      }
    }
    status("No queda un hueco suficiente para esta pieza.");
  }
  pieces.forEach(([name,w,d],kind) => {
    const button = document.createElement("button");
    button.innerHTML = thumbnail(kind) + name;
    button.title = name+" · "+w+" × "+d+" cm";
    button.setAttribute("aria-label","Añadir "+name);
    button.onclick = () => add(kind);
    $("shelf").append(button);
  });
  finishes.forEach(([name,color],index) => {
    const button=document.createElement("button");
    button.value=index;
    button.title=name;
    button.style.setProperty("--color",color);
    button.setAttribute("aria-label",name);
    button.onclick=() => commit(changed({finish:index}));
    $("finishes").append(button);
  });
  $("pieces").onchange = e => { selected=Number(e.target.value); show(); };
  $("remove").onclick = () => {
    const items=room().items.filter((_,i) => i!==selected);
    commit({...room(),items},Math.min(selected,items.length-1));
  };
  $("turn").onclick = () => commit(changed({r:(item().r+1)%4}));
  $("undo").onclick = () => moveTo(step-1);
  $("redo").onclick = () => moveTo(step+1);
  $("width").onchange = () => commit({...room(),w:snap($("width").valueAsNumber)});
  $("depth").onchange = () => commit({...room(),d:snap($("depth").valueAsNumber)});
  $("clear").onclick = () => commit({...room(),items:[],rug:false},-1);
  $("rug").onchange = () => commit({...room(),rug:$("rug").checked});
  $("reset").onclick = () => {
    plan=start.plan;
    grid=start.grid;
    commit(start.room,start.room.items.length ? 0 : -1);
  };
  $("plan").onclick = () => { plan=true; show(); };
  $("volume").onclick = () => { plan=false; show(); };
  $("grid").onclick = () => { grid=!grid; show(); };
  for (const axis of ["x","y"]) $(axis).onchange = () => commit(changed({[axis]:snap($(axis).valueAsNumber)}));

  scene.onkeydown = e => {
    const delta = {ArrowUp:[0,-10],ArrowDown:[0,10],ArrowLeft:[-10,0],ArrowRight:[10,0]}[e.key];
    if (!delta || !item() || drag || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    commit(changed({x:item().x+delta[0],y:item().y+delta[1]}));
  };
  function locate(e) {
    const u = new DOMPoint(e.clientX,e.clientY).matrixTransform(scene.firstElementChild.getScreenCTM().inverse());
    return plan ? [u.x,u.y] : [(u.y/tilt+u.x)/2,(u.y/tilt-u.x)/2];
  }
  // Keep the touched element attached through touchstart. A touch on empty
  // floor can scroll the page, while a touch on furniture owns the drag.
  scene.addEventListener("touchstart", e => {
    if (drag && e.cancelable) e.preventDefault();
  }, {passive:false});
  scene.onpointerdown = e => {
    const target=e.target.closest("[data-index]");
    if (!target || e.button!==0 || !e.isPrimary || drag) return;
    e.preventDefault();
    selected=Number(target.dataset.index);
    scene.focus({preventScroll:true});
    scene.setPointerCapture(e.pointerId);
    drag={id:e.pointerId,start:locate(e),step,selected};
    scene.classList.add("dragging");
    if (e.pointerType!=="touch") show();
  };
  function destination(e) {
    const [u,v]=locate(e);
    return {x:item().x+snap(u-drag.start[0]),y:item().y+snap(v-drag.start[1])};
  }
  scene.onpointermove = e => {
    if (drag?.id!==e.pointerId || step!==drag.step || selected!==drag.selected) return;
    const pos=destination(e);
    if (!fits(room(),selected,{...item(),...pos})) return status("Fuera de la sala o sobre otra pieza.");
    status("");
    if (drag.last?.x===pos.x && drag.last.y===pos.y) return;
    drag.last=pos;
    $("x").value=pos.x;
    $("y").value=pos.y;
    paint(changed(pos));
  };
  function finish(e) {
    if (drag?.id!==e.pointerId) return;
    const moved=e.type==="pointerup" && step===drag.step && selected===drag.selected ? destination(e) : null;
    drag=null;
    scene.classList.remove("dragging");
    if (moved) commit(changed(moved));
    else show();
  }
  scene.onpointerup = scene.onpointercancel = scene.onlostpointercapture = finish;

  $("save").onclick = () => {
    const label=document.querySelector("h1").textContent.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
    const metadata = '<metadata id="estancia-v1">'+JSON.stringify({room:room(),plan,grid})+'</metadata>';
    const svg=draw(room(),plan,grid,-1,true).replace(">",() => ' color="#332d25"><title>'+label+'</title>'+metadata);
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([svg],{type:"image/svg+xml"}));
    link.download="estancia.svg";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),30000);
    status("SVG guardado. Puedes abrirlo de nuevo en Estancia.");
  };
  $("open").onclick=() => $("source").click();
  $("source").onchange=async e => {
    const file=e.target.files[0];
    e.target.value="";
    if (!file) return;
    try {
      if (file.size>1500000) throw new Error();
      // Read only plain settings. Never insert or execute uploaded SVG markup.
      const match=(await file.text()).match(/<metadata id="estancia-v1">([^<]{1,6000})<\/metadata>/);
      const data=readLayout(match[1]);
      plan=data.plan;
      grid=data.grid;
      commit(data.room,data.room.items.length ? 0 : -1,"Distribución cargada.");
    } catch { status("Elige un SVG de Estancia con una distribución válida."); }
  };
  $("estancia-v1").vitruviusStart = () => ({
    saved_settings: start, start_settings: {room: room(), plan, grid}
  });
  show(notice);
})();
