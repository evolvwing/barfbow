// Orthographic views of the same ordered samples. The engine supplies both the
// requested OKLCh positions and the fitted display colors. No work on the server
// is needed for picking, tilting, or rotating the model.
function createCylinders(root, pick, select, nameFor) {
  const pi = Math.PI, rad = pi / 180;
  const home = {yaw:pi / 4, tilt:Math.asin(1 / Math.sqrt(3))};
  const clamp = (x,a,b) => Math.min(b, Math.max(a,x));
  const tips = root.querySelector("#hoverSample");
  const views = Array.from(root.querySelectorAll("canvas"), canvas => ({
    canvas, ctx:canvas.getContext("2d"), points:[], order:[], radius:0
  }));
  let yaw = home.yaw, tilt = home.tilt, frame = 0, animation, drag;
  let palette, selected = 0, pair = [], hover = -1, model = [];
  const rim = Array.from({length:120}, (_,i) => ({
    x:Math.sin(i*3*rad), y:-Math.cos(i*3*rad), color:"oklch(68% 0.15 "+i*3+")"
  }));
  function show(data,index,comparison) {
    if (palette !== data) {
      clearHover();
      palette = data;
      const continuous = (data.settings.neutral || data.settings.chromatic) && data.rows.length>2;
      const split = data.settings.divergent && !continuous ? Math.ceil(data.rows.length/2) : -1;
      model = data.rows.map(([hex,L,C,h],i) => ({
        x:C/100*Math.sin(h*rad), y:-C/100*Math.cos(h*rad), z:L/50-1, hex,
        prev:i === 0 || i === split ? i : i-1,
        next:i+1 === data.rows.length || i+1 === split ? i : i+1
      }));
      for (const v of views) {
        v.points = model.map((p,i)=>({i,x:0,y:0,depth:0}));
        v.order = v.points.slice();
      }
    }
    selected = index;
    pair = comparison;
    for (const v of views) {
      v.dirty=true;
      const {canvas}=v;
      canvas.dataset.index = index;
      canvas.dataset.pair = pair.join(",");
      canvas.setAttribute("aria-description","Sample "+(index+1)+" of "+model.length+" · "+model[index].hex);
    }
    schedule();
  }
  function schedule() {
    if (!frame && palette) frame = requestAnimationFrame(paint);
  }
  function paint(now) {
    frame = 0;
    if (animation) {
      const remaining = Math.pow(clamp(1-(now-animation.start)/240,0,1),3);
      yaw = home.yaw + remaining*animation.dyaw;
      tilt = home.tilt + remaining*animation.dtilt;
      if (remaining) schedule();
      else animation = null;
    }
    const sy = Math.sin(yaw), cy = Math.cos(yaw);
    for (const v of views) {
      const angle = v.canvas.id === "iso" ? tilt : v.canvas.id === "topView" ? pi/2 : 0;
      v.canvas.dataset.yaw = yaw.toFixed(5);
      v.canvas.dataset.tilt = angle.toFixed(5);
      if (!v.w || !v.h) continue;
      // A tilt-only drag leaves the plan and elevation untouched.
      if (v.yaw===yaw && v.angle===angle && v.hover===hover && !v.dirty) continue;
      draw(v,angle,sy,cy);
      v.dirty=false;
      v.yaw=yaw;
      v.angle=angle;
      v.hover=hover;
    }
  }
  function draw(v,angle,sy,cy) {
    const {canvas,ctx,w,h,points,order} = v;
    const top = canvas.id === "topView", side = canvas.id === "lateral";
    const sin = Math.sin(angle), cos = top ? 0 : Math.cos(angle);
    const compact = w < 190;
    const font = (side && w < 92) || (!compact && w < 245) ? 11 : 12;
    ctx.font = font+"px system-ui";
    // Give each scale its own projection. The iso view stays free of text,
    // even when its top and bottom rims nearly coincide during a rotation.
    // Keep lettering outside the model, including at the extremes of a drag.
    // On narrow canvases move the lightness scale above the projection.
    const left = side && !compact ? Math.ceil(ctx.measureText("L 100").width)+16 : 0;
    const margin = side ? Math.ceil(ctx.measureText("−100").width/2)+2 :
      compact ? 11 : top ? Math.ceil(ctx.measureText("270°").width)+18 : 13;
    const inset = compact && (top || side) ? 28 : top ? font+23 : margin;
    const bottom = side ? (compact ? 41 : 48) : inset;
    const cx = (w+left)/2;
    const r = Math.max(1, Math.min((w-left)/2-margin, (h-inset-bottom)/(2*(sin+cos))));
    const mid = side ? Math.min(h/2,h-bottom-r) : h/2;
    const width = clamp(r*(model.length>220 ? .068 : .123),4,15);
    v.radius = width/2;
    ctx.clearRect(0,0,w,h);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    function stroke(color,size=1) {
      ctx.strokeStyle = color;
      ctx.lineWidth = size;
      ctx.stroke();
    }
    function line(x,y,X,Y,color,size) {
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);stroke(color,size);
    }
    function dot(p,size,color,border,weight=1) {
      ctx.beginPath();ctx.arc(p.x,p.y,size,0,2*pi);
      if (color) {ctx.fillStyle = color;ctx.fill();}
      if (border) stroke(border,weight);
    }
    function ring(z,f,color,fill) {
      const y = mid-r*cos*z;
      ctx.beginPath();
      ctx.ellipse(cx,y,r*f,r*f*sin,0,0,2*pi);
      if (fill) {ctx.fillStyle=fill;ctx.fill();}
      stroke(color);
    }
    const guide = "#c5d7d3", grid = "#deebe8";
    const upper = mid-r*cos, lower = mid+r*cos;
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#49625d";
    if (!top) {
      for (const x of [cx-r,cx+r]) line(x,upper,x,lower,guide);
      if (side) {
        ctx.textAlign = "right";
        for (let L=0;L<=100;L+=25) {
          const y = lower - 2*r*L/100;
          line(cx-r-4,y,cx+r,y,L%100 ? grid : guide);
          if (!compact) ctx.fillText(L===100 ? "L 100" : String(L),cx-r-16,y);
        }
        ctx.textAlign = "center";
        if (compact) ctx.fillText("L 0–100 ↑",cx,upper-18);
        // Horizontal position is signed C sin(h + yaw), not the radial C.
        const step = r >= 75 ? 50 : 100;
        for (let c=-100;c<=100;c+=step) {
          const x = cx+r*c/100;
          if (Math.abs(c)===50) line(x,upper,x,lower,grid);
          line(x,lower,x,lower+5,guide);
          const tick = c<0 ? "−"+(-c) : c>0 ? "+"+c : "0";
          ctx.fillText(tick,x,lower+(compact ? 18 : 22));
        }
        const title = ["Projected chroma (%)","Proj. chroma (%)"].find(
          label => ctx.measureText(label).width <= w-left-4
        ) || "Chroma (%)";
        ctx.fillText(title,cx,lower+(compact ? 33 : 39));
      } else {
        ring(-1,1,guide,"#a0beba0a");
        ctx.setLineDash([3,4]);
        for (const z of [-.5,0,.5]) ring(z,1,grid);
        ctx.setLineDash([]);
      }
      ctx.setLineDash([3,4]);
      line(cx,upper,cx,lower,"#b3c8c3");
      ctx.setLineDash([]);
    }
    if (!side) {
      if (top) {
        ctx.textAlign = "center";
        for (const f of [.25,.5,.75]) ring(0,f,grid);
        for (const hue of [0,90,180,270]) {
          const x = Math.sin(yaw+hue*rad), y = -Math.cos(yaw+hue*rad);
          line(cx,mid,cx+x*r,mid+y*r,grid);
          if (!compact) ctx.fillText(hue+"°",cx+x*(r+margin/2+7),mid+y*(r+font+15));
        }
        if (compact) {
          // The bearings at twelve and six o'clock change as the rim rotates.
          const north = (Math.round(-yaw/rad)%360+360)%360;
          line(cx,mid-r-5,cx,mid+r+5,grid);
          ctx.fillText(north+"°",cx,mid-r-18);
          ctx.fillText((north+180)%360+"°",cx,mid+r+18);
        }
      }
      let x = cx+r*sy, y = upper-r*sin*cy;
      for (let i=0;i<rim.length;i++) {
        const p = rim[(i+1)%rim.length];
        const X = cx+r*(p.x*cy-p.y*sy), Y = upper+r*sin*(p.x*sy+p.y*cy);
        line(x,y,X,Y,rim[i].color,2.2);
        x=X;y=Y;
      }
    }
    // Project before drawing. Reuse the same points for hit testing, and
    // paint far to near so crossings and overlapping samples keep their depth.
    for (const p of points) {
      const m = model[p.i], d = m.x*sy+m.y*cy;
      p.x = cx+r*(m.x*cy-m.y*sy);
      p.y = mid+r*(sin*d-cos*m.z);
      p.depth = cos*d+sin*m.z;
    }
    const mark = points[selected];
    const level = mid-r*cos*model[selected].z;
    if (side) line(cx-r,level,cx+r,level,"#789e96");
    else if (!top) ring(model[selected].z,1,"#95b2ab","#a6ccc21c");
    ctx.setLineDash([3,3]);
    line(cx,level,mark.x,mark.y,"#527e75",1.2);
    if (side) line(mark.x,mark.y,mark.x,lower,"#527e75",1.2);
    ctx.setLineDash([]);
    // The top projection always paints in lightness order.
    if (!top || v.sorted!==model) {
      order.sort((a,b) => a.depth-b.depth || a.i-b.i);
      v.sorted=model;
    }
    // Each swatch occupies its half of each adjacent segment, with a real
    // endpoint at either end. Diverging hues can have a break at the center.
    ctx.lineCap = "butt";
    for (const p of order) {
      const m = model[p.i], a = points[m.prev], b = points[m.next];
      if (Math.abs(a.x-b.x)+Math.abs(a.y-b.y)<.01 && Math.abs(p.x-a.x)+Math.abs(p.y-a.y)<.01) {
        dot(p,width/2,m.hex,"#203d4130");
        continue;
      }
      ctx.beginPath();
      ctx.moveTo((a.x+p.x)/2,(a.y+p.y)/2);
      ctx.lineTo(p.x,p.y);
      ctx.lineTo((p.x+b.x)/2,(p.y+b.y)/2);
      stroke("#142f3426",width+1.6);
      stroke(m.hex,width);
      if (model.length<=Math.min(120,2*r)) dot(p,Math.max(.85,width*.083),"white","#18302b50");
    }
    for (const i of pair) if (i!==selected) {
      dot(points[i],width*.54+3,model[i].hex,"#213632",2);
      ctx.setLineDash([3,2]);
      dot(points[i],width*.54+3,null,"#ffdf39",2);
      ctx.setLineDash([]);
    }
    if (hover>=0 && hover!==selected) dot(points[hover],width*.55+1,model[hover].hex,"white",2);
    dot(mark,width*.55+3,"white","#173d37",1.8);
    dot(mark,width*.55,model[selected].hex,"#173d3730");
  }
  function clearHover() {
    tips.hidden = true;
    if (hover!==-1) {hover=-1;schedule();}
  }
  // Find the closest visible sample or the portion of the ribbon between
  // adjacent samples. Repeated clicks cycle through exactly coincident points.
  function hit(v,event,cycle=false) {
    const rect = v.canvas.getBoundingClientRect();
    const x=event.clientX-rect.left, y=event.clientY-rect.top;
    const reach = Math.max(v.radius+3,event.pointerType==="touch" ? 16 : 9);
    let best=reach*reach, result=-1;
    const ties=[];
    for (const p of v.order) {
      const a=v.points[model[p.i].prev];
      const dx=p.x-a.x, dy=p.y-a.y;
      const len=dx*dx+dy*dy;
      const t=len ? clamp(((x-a.x)*dx+(y-a.y)*dy)/len,0,1) : 1;
      const dist=(x-a.x-t*dx)**2+(y-a.y-t*dy)**2;
      const i=t<.5 ? a.i : p.i;
      if (dist>best+1e-7) continue;
      if (dist<best-1e-7) ties.length=0;
      best=dist;
      if (i!==result) ties.push(i);
      result=i;
    }
    const pos=ties.indexOf(selected);
    return cycle && pos>=0 ? ties[(pos+ties.length-1)%ties.length] : result;
  }
  function inspect(v,event) {
    const i=hit(v,event);
    if (i===-1) return clearHover();
    if (i!==hover || tips.hidden) {
      hover=i;
      const [hex,L,C,h]=palette.rows[i], name=nameFor(hex);
      tips.textContent = "#"+(i+1)+" · "+hex+(name ? " · "+name : "")+
        "\nL "+L+"% · C "+C+"%"+(C ? " · h "+h+"°" : "");
      tips.hidden=false;
      schedule();
    }
    const rect=root.getBoundingClientRect();
    tips.style.left=clamp(event.clientX-rect.left+12,4,rect.width-tips.offsetWidth-6)+"px";
    tips.style.top=Math.max(0,event.clientY-rect.top-tips.offsetHeight-14)+"px";
  }
  const size = new ResizeObserver(entries=>{
    for (const {target,contentRect} of entries) {
      const v=views.find(v=>v.canvas===target);
      v.dirty=true;
      v.w=contentRect.width;
      v.h=contentRect.height;
      if (!v.w || !v.h) continue;
      const dpr=Math.min(devicePixelRatio||1,2);
      target.width=Math.round(v.w*dpr);
      target.height=Math.round(v.h*dpr);
      v.ctx.setTransform(target.width/v.w,0,0,target.height/v.h,0,0);
    }
    schedule();
  });
  for (const v of views) {
    const {canvas}=v;
    size.observe(canvas);
    canvas.onpointerdown=e=>{
      if (!palette || !e.isPrimary || e.button!==0 || drag) return;
      animation=null;
      clearHover();
      drag={id:e.pointerId,x:e.clientX,y:e.clientY,yaw,tilt,moved:false};
      canvas.setPointerCapture(e.pointerId);
    };
    canvas.onpointermove=e=>{
      if (!palette) return;
      if (!drag) {
        if (e.pointerType!=="touch") inspect(v,e);
        return;
      }
      if (e.pointerId!==drag.id) return;
      const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
      if (!drag.moved && dx*dx+dy*dy<16) return;
      drag.moved=true;
      yaw=drag.yaw-dx*pi/v.w;
      if (canvas.id==="iso") tilt=clamp(drag.tilt+dy*pi/v.h,0,pi/2);
      schedule();
    };
    canvas.onpointerleave=clearHover;
    canvas.onpointerup=e=>{
      if (drag?.id!==e.pointerId) return;
      if (!drag.moved) {
        const i=hit(v,e,true);
        if (i>=0) pick(i);
      }
      drag=null;
    };
    canvas.onlostpointercapture=canvas.onpointercancel=e=>{
      if (drag?.id===e.pointerId) drag=null;
    };
    canvas.onkeydown=e=>{
      if (!palette) return;
      const key=e.key;
      const direction=key==="ArrowLeft"||key==="ArrowDown" ? -1 : 1;
      if (!["ArrowUp","ArrowDown","ArrowLeft","ArrowRight","Home","End","Enter"," "].includes(key)) return;
      e.preventDefault();
      animation=null;
      clearHover();
      if (key==="Home" || key==="End") select(key==="Home" ? 0 : model.length-1);
      else if (key==="Enter" || key===" ") pick(selected);
      else if (e.shiftKey) select(selected+direction);
      else if (canvas.id==="iso" && (key==="ArrowUp" || key==="ArrowDown"))
        tilt=clamp(tilt+direction*5*rad,0,pi/2);
      else yaw+=direction*5*rad;
      schedule();
    };
  }
  root.querySelector("#resetView").onclick=()=>{
    clearHover();
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      animation=null;
      ({yaw,tilt}=home);
    } else {
      const diff=yaw-home.yaw;
      animation={start:performance.now(),dyaw:Math.atan2(Math.sin(diff),Math.cos(diff)),dtilt:tilt-home.tilt};
    }
    schedule();
  };
  return {show};
}
