// The plan and the cutaway use the same coordinates, in centimetres.
const RoomArt = (() => {
  const finishes = [
    ["Terracota", "#cf6945"], ["Oliva", "#7c906e"], ["Lino", "#eadbc0"],
    ["Océano", "#367578"], ["Nogal", "#925631"], ["Carbón", "#364043"]
  ];
  // Width, depth, height, default finish.
  const pieces = [
    ["Sofá", 220, 90, 84, 0], ["Butaca", 90, 90, 84, 1], ["Mesa", 120, 60, 42, 4],
    ["Aparador", 150, 40, 70, 4], ["Planta", 60, 60, 138, 2], ["Lámpara", 50, 50, 158, 5]
  ];
  const tilt = .46;
  const shade = (color, amount) => "#" + color.slice(1).match(/../g).map(pair =>
    Math.min(255, Math.max(0, parseInt(pair, 16) + amount)).toString(16).padStart(2, "0")).join("");
  const group = (transform, content) => `<g transform="${transform}">${content}</g>`;
  const at = (x, y, content) => group(`translate(${x} ${y})`, content);
  const rect = (x,y,w,h,fill,r=0) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}"/>`;
  const oval = (x,y,w,h,fill) => `<ellipse cx="${x}" cy="${y}" rx="${w}" ry="${h}" fill="${fill}"/>`;
  const path = (d,fill) => `<path d="${d}" fill="${fill}"/>`;
  const line = (d,color,w=1) => `<path d="${d}" fill="none" stroke="${color}" stroke-width="${w}"/>`;
  const plane = (z, art) => group(`matrix(1 ${tilt} -1 ${tilt} 0 ${-z})`, art);
  const wall = (side, art) => group(`matrix(${side} ${tilt} 0 1 0 0)`, art);
  const times = (count, draw) => Array.from({length:count}, (_,i) => draw(i)).join("");
  function size(item) {
    const [,w,d] = pieces[item.kind];
    return item.r % 2 ? [d,w] : [w,d];
  }

  function furniture(item, plan) {
    const {kind,r} = item;
    const [,w,d] = pieces[kind], color = finishes[item.finish][1];
    const [W,D] = size(item);
    const origin = [[0,0],[d,0],[w,d],[0,w]][r];
    const rotate = art => at(...origin, group(`rotate(${90*r})`, art));
    const top = (z,art) => plan ? rotate(art) : plane(z,rotate(art));
    const point = (x,y) => [[x,y],[d-y,x],[w-x,d-y],[y,w-x]][r];
    const center = (a,b) => plan ? [a,b] : [a-b, (a+b)*tilt];
    // Map each prism into the room before shading the two visible faces.
    function box(x,y,z,a,b,h,c,radius=0) {
      let sides = "";
      if (!plan) {
        const [u,v] = point(x,y), [s,t] = point(x+a,y+b);
        const X = Math.max(u,s), Y = Math.max(v,t);
        const corner = center(X,Y);
        const A = Math.abs(u-s), B = Math.abs(v-t);
        const cut = radius*.65;
        const face = (dx, color) => {
          const length = Math.abs(dx), offset = cut * Math.sign(dx);
          return path(`M0 0 L${dx-offset} ${-length*tilt+cut} v${h} L0 ${h}Z`, color);
        };
        sides = at(corner[0],corner[1]-z-h-cut,
          face(-A, shade(c,-19)) + face(B,shade(c,-41)));
      }
      return sides + top(z+h,rect(x,y,a,b,c,radius));
    }
    const legs = (height,inset) => plan ? "" : [inset,w-inset-5].map(x =>
      [inset,d-inset-5].map(y => box(x,y,0,5,5,height,"#704832")).join("")).join("");
    const [cx,cy] = center(W/2,D/2);
    function seat() {
      const n = kind === 0 ? 3 : 1, a = (w-30)/n;
      const back = box(2,2,24,w-4,17,58,shade(color,-9),5) +
        times(n,i => box(16+i*a,12,43,a-2,15,41,shade(color,8),5));
      const arm = x => box(x,4,19,14,d-6,43,color,5);
      const cushions = times(n,i =>
        box(16+i*a,20,28,a-2,d-21,16,shade(color,13),5) +
        top(44,rect(18+i*a,24,a-6,d-29,shade(color,17),6)));
      function pillow(u,c,angle) {
        if (plan) return top(72,rect(u-17,25,34,17,c,5));
        const [px,py]=center(...point(u,36));
        return at(px,py-60,wall(r%2 ? -1 : 1,group(`rotate(${angle})`,
          path("M-16 -18Q0 -15 16 -18Q19 0 16 17Q0 22 -17 17Q-20 1 -16 -18Z",shade(c,-24)) +
          path("M-16 -18Q0 -15 15 -18Q13 1 11 13Q-5 18 -17 13Q-20 0 -16 -18Z",c) +
          line("M-13 9q6 4 18 2",shade(c,13),1.6))));
      }
      const pillows = pillow(37,kind ? "#e9c07c" : "#edd8b6",-12) +
        (kind ? "" : pillow(w-42,"#466c5c",12));
      const far = r===0 || r===1 ? 0 : w-14;
      return legs(16,8) + box(1,1,13,w-2,d-2,21,shade(color,-13),4)
        + (plan || r===0 || r===3 ? back + arm(far) + cushions + pillows + arm(w-14-far)
          : arm(far) + cushions + pillows + arm(w-14-far) + back);
    }
    function table() {
      return legs(38,10) + box(0,0,36,w,d,6,shade(color,17),7) +
        top(42,times(4,i => rect(3,10+i*13,w-6,.65,shade(color,9)))) +
        box(25,18,42,32,23,4,"#e8c98d") + box(27,16,46,24,20,3,"#f8f2e5") +
        top(49,rect(28,16,3,20,"#355248") + rect(35,19,13,4,"#d07b57")) +
        top(43,oval(84,30,14,14,"#d8c8a9") + oval(84,30,9,9,"#f7ecd9") + oval(84,30,6,6,"#815535"));
    }
    function cabinet() {
      const fronts = times(3,i => box(1+i*50,38,12,48,2,52,shade(color,16),1) +
        box(21+i*50,39,52,10,1,2,"#e7bb7f"));
      return legs(14,5) + box(0,0,10,w,38,55,color) + (plan || r===0 || r===3 ? fronts : "") +
        box(0,0,65,w,d,5,shade(color,22)) +
        box(15,4,70,43,32,6,"#313a36",2) +
        top(76,oval(33,20,14,14,"#131f1e") + oval(33,20,4,4,"#ec954e") + rect(51,8,2,20,"#e7dbc8")) +
        times(6,i => box(98+i*6,7,70,5,25,22+(i*7)%13,["#ddaa6f","#e9dec9","#507163"][i%3]));
    }
    function plant() {
      let leaves = "";
      for (let i=0; i<17; i++) {
        const angle=i*137, len=plan ? 18+i%4*3 : 23+i%4*5;
        const x=plan ? 0 : Math.sin(angle)*19, y=plan ? 0 : -47-i*4;
        const green=["#2a5542","#437459","#77954c","#426244"][i%4];
        if (!plan) leaves += line(`M0 -20 Q${x/2} ${y} ${x} ${y}`,"#495d3a",2);
        leaves += at(x,y,group(`rotate(${plan ? angle : (i%2 ? -1 : 1)*(48+i*19%80)})`,
          path(`M0 0 Q-24 -10 0 -${len} Q21 -14 0 0`,green) +
          path(`M0 0 L0 -${len} Q21 -14 0 0`,shade(green,20))));
      }
      return at(cx,cy,plan ? oval(0,0,21,21,color)+leaves :
        path("M-26 -34 26 -34 20 -2Q0 14 -20 -2Z",shade(color,-19)) +
        path("M2 -34 26 -34 20 -2Q12 4 2 5Z",shade(color,-40)) +
        oval(0,-34,26,12,color) + oval(0,-34,21,9,"#5b402c") + leaves);
    }
    function lamp() {
      return at(cx,cy,plan ? oval(0,0,23,23,color)+oval(0,0,6,6,"#f1cd85") :
        oval(0,-2,22,10,"#574437") + oval(0,-5,22,10,"#ac8656") + rect(-2,-135,4,130,"#815c37") +
        path("M-25 -117 L-17 -155 H17 L25 -117Z",color) +
        path("M9 -155H17L25 -117H13Z",shade(color,-18)) +
        oval(0,-117,25,8,"#ffdd8f") + oval(0,-155,17,5,shade(color,26)));
    }
    return [seat,seat,table,cabinet,plant,lamp][kind]();
  }

  function walls(w,d) {
    // One window looks across the hills. The other wall holds a framed print.
    const x = (d-230)/2, a = (w-120)*.65;
    const landscape = at(x,-224,
      rect(-6,-6,242,146,"#957353") + rect(-4,-4,238,142,"#fcf5dd") +
      rect(0,0,230,134,"#bbd9db") + oval(64,43,22,22,"#fff4cd") +
      path("M0 68 45 45 80 74 156 35 230 84V134H0Z","#89a79b") +
      path("M0 104Q65 55 131 79T230 68V134H0Z","#527f72") +
      path("M0 80Q80 99 133 117T230 88V134H0Z","#315949") +
      times(3,i => rect(55+i*58,0,5,134,"#fff9e6")) + rect(0,38,230,4,"#fff9e6") +
      rect(-10,134,250,10,"#bb916c") + rect(-10,134,250,5,"#f8e6c6"));
    const print = at(a,-214,
      rect(4,5,120,101,"#c0ab91") + rect(0,0,120,101,"#775436") +
      rect(4,4,112,93,"#fff5d9") + rect(14,14,92,73,"#efdfbc") +
      oval(78,39,19,19,"#e98d55") + path("M14 87V33Q67 33 67 87Z","#316055") +
      path("M50 87Q51 56 106 54V87Z","#d56440") + rect(14,75,92,12,"#233e39"));
    return wall(-1,rect(0,-255,d,255,"#acc2b4") + rect(0,-255,15,254,"#a0b7a8") +
      rect(0,-12,d,12,"#f9efdc") + landscape + rect(d,-255,9,263,"#648478")) +
      wall(1,rect(0,-255,w,255,"#efe3cc") + rect(0,-12,w,12,"#fff7e8") +
        rect(0,-255,10,242,"#e3d6c1") + print + rect(w,-255,9,263,"#bfaa8b")) +
      plane(255,rect(-9,-9,w+18,9,"#fff9e6") + rect(-9,0,9,d+9,"#e4f0e2"));
  }

  function floor(w,d,plan,rug,grid) {
    let art = rect(0,0,w,d,"#dfbc95");
    for (let y=0; y<d; y+=20) {
      for (let x=-(y*3%120); x<w; x+=120) {
        const left=Math.max(x,0), length=Math.min(x+120,w)-left;
        art += rect(left,y,length-.9,Math.min(20,d-y)-.85,shade("#efd2a8",(x+y*3)%29-13));
      }
    }
    if (!plan) {
      art += rect(0,0,w,9,"#75512725") + rect(0,0,11,d,"#6e4a2325") +
        times(4,i => path(`M14 ${d/2-110+53*i} l125 13 v48 l-125 -13Z`,"#ffffed65"));
    }
    if (rug) {
      art += at(w/2-130,d/2-100,
        rect(1,2,260,200,"#573f2933",2) + rect(0,0,260,200,"#faf0db",2) +
        times(64,i => line(`M${3+i*4} -5v5m0 200v5`,"#f7e9ca",2)) +
        times(2,i => at(8+i*235,0,rect(0,0,3,200,"#a75939") + rect(6,0,3,200,"#bc8765"))) +
        times(7,i => times(5,j => at(40+i*30,20+j*40,
          line("M-12 0 0 -16 12 0 0 16Z","#d7bb96",2) + rect(-2,-3,4,6,"#b49773")))));
    }
    if (grid) {
      for (let x=10; x<w; x+=10) art+=line(`M${x} 0v${d}`,"#54433355",x%50 ? .4 : 1.25);
      for (let y=10; y<d; y+=10) art+=line(`M0 ${y}h${w}`,"#54433355",y%50 ? .4 : 1.25);
    }
    return plan ? art + line(`M0 0H${w}V${d}H0Z`,"#453c32",5) :
      wall(1,rect(-d,d*tilt*2,w,14,"#c49b71")) +
      wall(-1,rect(-w,w*tilt*2,d,14,"#a17856")) + plane(0,art) + walls(w,d);
  }

  function dimension(x,y,length,angle,cm) {
    const mid=length/2;
    return at(x,y,group(`rotate(${angle})`,
      line(`M0 -6v12M${length} -6v12M0 0H${mid-60}M${mid+60} 0H${length}`,"currentColor",1.3) +
      `<text x="${mid}" y="7" text-anchor="middle" fill="currentColor" font-family="Arial,sans-serif" font-size="21">${cm} cm</text>`));
  }
  function frame(w,d,plan) {
    return plan ? [-24,-24,w+96,d+96] : [-d-62,-290,w+d+124,(w+d)*tilt+380];
  }

  function draw(room, plan, grid, active, exporting=false) {
    const {w,d,items,rug} = room;
    const bounds = frame(w,d,plan);
    let art = floor(w,d,plan,rug,grid);
    const shadows=[], forms=[];
    items.forEach((item,i) => {
      const [a,b]=size(item);
      const {x,y,kind}=item;
      if (!plan) {
        const cast=times(5,k => rect(x-k*2+10,y-k+4,a+k*4-7,b+k*2-6,"#61422513",6));
        shadows.push(plane(1,cast));
      }
      const pic = furniture(item,plan);
      const focus = i===active && !exporting ? `<rect x="-3" y="-3" width="${a+6}" height="${b+6}" fill="none" stroke="#154f6c" stroke-dasharray="9 4" stroke-width="3"/>` : "";
      const mat = (exporting ? "" : rect(0,0,a,b,"transparent")) + focus;
      const body = plan ? at(x,y,pic+mat) : at(x-y,(x+y)*tilt,plane(0,mat)+pic);
      const markup = exporting ? body : `<g data-index="${i}"><title>${pieces[kind][0]}</title>${body}</g>`;
      forms.push({x,y,a,b,markup});
    });
    // For disjoint footprints, paint the farther object before its neighbour.
    const ordered = [];
    while (forms.length) {
      const index = forms.findIndex(o => !forms.some(p => p.x+p.a <= o.x && p.y < o.y+o.b ||
        p.y+p.b <= o.y && p.x < o.x+o.a));
      ordered.push(forms.splice(Math.max(0,index),1)[0].markup);
    }
    art += shadows.join("") + ordered.join("");
    const angle=Math.atan(tilt)*180/Math.PI, scale=Math.hypot(1,tilt);
    art += plan ? dimension(0,d+40,w,0,w) + dimension(w+40,d, d,-90,d) :
      dimension(-d-18,d*tilt+53,w*scale,angle,w) + dimension(w-d+18,(w+d)*tilt+53,d*scale,-angle,d);
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${bounds.join(" ")}" role="img" aria-label="${plan ? "Planta" : "Volumen"} de ${w} por ${d} cm">${art}</svg>`;
  }
  function thumbnail(kind) {
    const [,w,d,h,finish] = pieces[kind];
    const pad = 12;
    return `<svg aria-hidden="true" viewBox="${-d-pad} ${-h-pad} ${w+d+pad*2} ${(w+d)*tilt+h+pad*2}">${furniture({kind,r:0,finish},false)}</svg>`;
  }

  return { pieces, finishes, size, draw, thumbnail, tilt };
})();
