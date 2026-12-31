(() => {
  const el = id => document.getElementById(id);
  const send = (key, value) => Shiny.setInputValue(key, value, {priority:"event"});
  const action = (id, fn) => el(id).onclick = fn;
  const text = (id, value) => el(id).textContent = value;
  const controls = {
    n:["basic","Samples · N",2,1000,1],
    h_orbits:["angles","Hue orbits", -8,8,.01],
    h1:["angles","Starting hue · °",0,359,.1],
    h2:["angles","Second hue · °",0,359,.1],
    l_cycles:["levels","Lightness cycles",.1,12,.01],
    l1:["levels","Starting lightness · %",0,100,.1],
    l2:["levels","Peak or trough · %",0,100,.1],
    c1:["levels","Initial chroma · %",0,100,.1],
    c_interval:["interval","Samples per group · k",1,1000,1],
    delta_c:["stepper","Chroma change · ΔC",-100,100,.1]
  };
  const history = [], future = [], tracks = new Map(), names = new Map(), surfaces = new Map();
  let data, settings, revision = 0, index = 0, view = "", timer, nameTimer, drag;
  const defaults = {...presets.default};
  delete defaults.label;
  const query = s => new URLSearchParams(s).toString();
  const equal = (a,b) => Object.keys(defaults).every(k => a[k] === b[k]);
  function locationForLink() {
    let url = new URL(location.href);
    try {
      if (top.location.origin === location.origin) url = new URL(top.location.href);
    } catch {
      if (document.referrer && new URL(document.referrer).origin === location.origin)
        url = new URL(document.referrer);
    }
    url.pathname = url.pathname.replace(/\/app_[a-z0-9]+\/?$/i,"/").replace(/\/edit\/?$/i,"/");
    url.hash = "";
    return url;
  }
  async function copy(value, show = false) {
    const fallback = el("fallback");
    fallback.value = value;
    fallback.hidden = !show;
    try {
      await navigator.clipboard.writeText(value);
      text("notice","Copied to clipboard");
    } catch {
      fallback.hidden = false;
      fallback.focus();
      fallback.select();
      text("notice","Select and copy the text above.");
    }
  }
  function request(search, optimize = false, delay = 0) {
    clearTimeout(timer);
    const payload = {search, optimize, revision:++revision};
    el("files").inert = true;
    for (const id of ["save","generate_link","optimize"]) el(id).disabled = true;
    el("fallback").hidden = true;
    text("notice","");
    text("result",optimize ? "Checking nearby palettes…" : "");
    timer = setTimeout(() => send("edit",payload),delay);
  }
  function sync(s) {
    for (const [key, [, , ,max]] of Object.entries(controls)) {
      const limit = key==="l_cycles" ? Math.min(12,s.n/2) : key==="c_interval" ? s.n : max;
      for (const id of [key,key+"_num"]) {
        const node = el(id);
        node.max = limit;
        if (node.valueAsNumber !== s[key]) node.value = s[key];
      }
    }
    for (const key of ["c_mode","delta_mode"]) el(key).value = s[key];
    for (const key of ["divergent","neutral"]) el(key).checked = s[key];
    for (const key of ["h_orbits","l_cycles","c_mode"]) el(key).disabled = s.divergent;
    el("neutral").disabled = el("h2").disabled = !s.divergent;
    el("interval").hidden = s.divergent || s.c_mode !== "k";
    el("delta_c").disabled = s.delta_mode === "halve";
    for (const key in controls) el(key+"_num").disabled = el(key).disabled;
    el("c_interval").disabled = el("c_interval_num").disabled = el("interval").hidden;
    el("preset").value = Object.keys(presets).find(key=>equal(s,{...defaults,...presets[key]})) || "";
    el("undo").disabled = !history.length;
    el("redo").disabled = !future.length;
  }
  function remember(s) {
    history.push(s);
    if (history.length > 100) history.shift();
    future.length = 0;
  }
  function apply(next, record = true, delay = 0) {
    if (!settings) return;
    if (record && !equal(settings,next)) remember(settings);
    settings = {...next, c_interval:Math.min(next.c_interval,next.n),
      l_cycles:next.divergent ? 1 : Math.min(next.l_cycles,next.n/2)};
    sync(settings);
    request(query(settings),false,delay);
  }
  for (const [key,[group,label,min,max,step]] of Object.entries(controls)) {
    const row = document.createElement("div");
    row.className = "control";
    row.innerHTML = '<label for="'+key+'">'+label+'</label><input type="range" id="'+key+'">'+
      '<input type="number" aria-label="'+label+' exact" id="'+key+'_num">';
    el(group).append(row);
    const range = el(key), number = el(key+"_num");
    for (const node of [range,number]) Object.assign(node,{min,max,step});
    if (step !== 1) number.step = "any";
    range.oninput = () => {
      apply({...settings,[key]:range.valueAsNumber},drag !== key,55);
      drag = key;
    };
    range.onchange = () => drag = null;
    number.onchange = () => {
      if (!Number.isFinite(number.valueAsNumber)) return sync(settings);
      let value = Math.max(min,Math.min(+number.max,number.valueAsNumber));
      apply({...settings,[key]:step===1 ? Math.round(value) : value});
    };
    number.onkeydown = e => { if(e.key==="Enter") number.blur(); };
  }
  for (const key of ["divergent","neutral","c_mode","delta_mode"]) {
    el(key).onchange = e => {
      const node = e.target;
      const next = {...settings,[key]:node.type==="checkbox" ? node.checked : node.value};
      if (key==="divergent" && next.divergent) next.delta_c = 0;
      apply(next);
    };
  }
  for (const [key,p] of Object.entries(presets)) el("preset").add(new Option(p.label,key));
  el("preset").onchange = e => {
    const preset = presets[e.target.value];
    if (!preset) return;
    const next = {...defaults,...preset};
    delete next.label;
    apply(next);
  };
  action("undo",()=>{ if(history.length){future.push(settings);apply(history.pop(),false);} });
  action("redo",()=>{ if(future.length){history.push(settings);apply(future.pop(),false);} });
  action("generate_link",()=>{
    const url = locationForLink();
    url.search = query({...settings,palette_name:data.name});
    copy(url.href,true);
  });
  action("hex",()=>copy(data.rows[index][0]));
  action("vector",()=>copy("c("+data.strips.Original.map(c=>JSON.stringify(c)).join(", ")+")"));
  action("optimize",()=>request(query(settings),true));

  // One device pixel per column, with both boundary samples anchored.
  function paint(canvas,colors) {
    const w = canvas.width = Math.max(2,Math.round(canvas.getBoundingClientRect().width*devicePixelRatio));
    canvas.height = 1;
    const ctx = canvas.getContext("2d");
    for(let x=0;x<w;x++) {
      ctx.fillStyle = colors[Math.floor(x*colors.length/w)];
      ctx.fillRect(x,0,1,1);
    }
    ctx.fillStyle = colors.at(-1);
    ctx.fillRect(w-1,0,1,1);
  }
  const resize = new ResizeObserver(()=>{
    if(!data) return;
    for(const [label,track] of tracks) paint(track.firstChild,data.strips[label]);
    markers();
    const n = data.rows.length;
    const steps = Math.min(n-1,Math.max(1,Math.floor(el("ticks").clientWidth/48)));
    el("ticks").replaceChildren(...Array.from({length:steps+1},(_,i)=>{
      const tick = document.createElement("span");
      tick.textContent = 1+Math.round(i*(n-1)/steps);
      return tick;
    }));
  });
  function makeTracks() {
    for(const label in data.strips) {
      const line = document.createElement("div");
      line.className = "line";
      line.innerHTML = "<b>"+label+"</b><button id='pair-"+label+"'></button>";
      el("views").append(line);
      action("pair-"+label,()=>{
        view = view===label ? "" : label;
        select(view ? data.pairs[label][0] : index);
      });
      const node = document.createElement("div");
      node.className = "track";
      node.tabIndex = 0;
      node.setAttribute("role","slider");
      node.setAttribute("aria-label",label);
      node.setAttribute("aria-valuemin",1);
      node.append(document.createElement("canvas"));
      (label==="Original" ? el("original") : el("views")).append(node);
      tracks.set(label,node);
      node.onclick = e => {
        const rect = node.getBoundingClientRect();
        const offset = e.clientX-rect.left;
        select(offset >= rect.width-1 ? data.rows.length-1 : Math.floor(offset/rect.width*data.rows.length));
        copy(data.strips[label][index]);
      };
      node.onkeydown = e => {
        const dest = {ArrowRight:index+1,ArrowUp:index+1,ArrowLeft:index-1,ArrowDown:index-1,
          Home:0,End:data.rows.length-1};
        if (e.key in dest) {e.preventDefault();select(dest[e.key]);}
        if (e.key==="Enter" || e.key===" ") {e.preventDefault();copy(data.strips[label][index]);}
      };
    }
    resize.observe(el("original"));
  }
  el("index").onchange = e => select(Number(e.target.value)-1);
  el("bg").oninput = () => {showPair();examples();};
  function markers() {
    const n = data.rows.length;
    for (const node of tracks.values()) {
      node.querySelectorAll(".marker").forEach(m=>m.remove());
      const width = Math.max(node.clientWidth/n,5);
      for(const j of new Set([index,...(view ? data.pairs[view].slice(0,2) : [])])) {
        const marker = document.createElement("span");
        marker.className = "marker"+(j===index ? "" : " paired");
        marker.style.width = width+"px";
        marker.style.left = ((j+.5)*node.clientWidth/n-width/2)+"px";
        node.append(marker);
      }
    }
  }
  function showPair() {
    const label = view || "Original";
    const [a,b] = data.pairs[label];
    const colors = data.strips[label];
    text("pairLabel",label+" · "+colors[a]+" / "+colors[b]);
    el("pair").style.background = el("bg").value;
    el("pair").innerHTML = [a,b].map(i=>'<div style="background:'+colors[i]+'"></div>').join("");
  }
  function select(i) {
    const n = data.rows.length;
    index = Math.max(0,Math.min(n-1,Math.round(i)));
    el("index").max = n;
    el("index").value = index+1;
    const [hex,L,C,h,fit] = data.rows[index];
    text("hex","Copy "+hex);
    text("coordinates","L "+L+"% · h "+h+"° · C "+C+"% requested / "+(+fit.toFixed(2))+"% fitted");
    for (const [label,node] of tracks) {
      const [a,b,d] = data.pairs[label];
      const button = el("pair-"+label);
      button.textContent = "#"+(a+1)+" + #"+(b+1)+" · "+d.toFixed(5);
      button.classList.toggle("active",label===view);
      node.setAttribute("aria-valuemax",n);
      node.setAttribute("aria-valuenow",index+1);
      node.setAttribute("aria-valuetext",(index+1)+" "+data.strips[label][index]);
    }
    markers();
    showPair();
    highlightRow();
    wheels();
    examples();
    lookup();
  }
  function examples() {
    if (data && el("plots").open)
      drawExamples(el("examples"),data.strips.Original,el("bg").value,index);
  }
  el("plots").ontoggle = examples;
  function highlightRow() {
    if(!el("table").open) return;
    const selected = el("rows").children[index];
    if(!selected) return;
    el("rows").querySelector("[aria-selected=true]")?.removeAttribute("aria-selected");
    selected.setAttribute("aria-selected","true");
    const box = el("scroll"), y = selected.offsetTop;
    if(y < box.scrollTop+42 || y+selected.offsetHeight > box.scrollTop+box.clientHeight)
      box.scrollTop = y-box.clientHeight/2;
  }
  function table() {
    if(!el("table").open) {el("rows").replaceChildren();return;}
    if(!data) return;
    el("rows").innerHTML = data.rows.map(([hex,L,C,h,fit],i)=>
      '<tr><td>'+(i+1)+'</td><td><i style="background:'+hex+'"></i>'+hex+
      '</td><td>'+L+'</td><td>'+C+'</td><td>'+fit.toFixed(3)+'</td><td>'+h+'</td><td></td></tr>').join("");
    highlightRow();
    lookup();
  }
  el("table").ontoggle = table;
  el("rows").onclick = e => {
    const row = e.target.closest("tr");
    if (row) {select(row.sectionRowIndex);copy(data.rows[index][0]);}
  };
  function fillNames() {
    text("nickname",names.get(data.rows[index][0]) || "");
    if(el("table").open) data.rows.forEach(([hex],i)=>{
      const row = el("rows").children[i];
      if(row) row.lastChild.textContent = names.get(hex) || "";
    });
  }
  function lookup() {
    clearTimeout(nameTimer);
    fillNames();
    nameTimer = setTimeout(()=>{
      const colors = el("table").open ? data.strips.Original : [data.rows[index][0]];
      const missing = [...new Set(colors.filter(c=>!names.has(c)))];
      if(missing.length) send("lookup",missing);
    },450);
  }
  el("block").onchange = e => select(data.blocks[+e.target.value][2]);
  el("wheels").ontoggle = () => wheels();
  el("discs").onclick = e => {
    if(e.target.matches("circle")) select(+e.target.dataset.index);
  };
  const pending = new Set();
  function wheels() {
    if(!data || !el("wheels").open) return;
    const selected = data.blocks.findIndex(([,,a,b])=>index>=a && index<=b);
    el("block").value = selected;
    const blocks = data.blocks.length<=4 ? data.blocks : [data.blocks[selected]];
    const full = data.blocks.length>1 ? [["Overview",data.blocks[0][1],0,data.rows.length-1],...blocks] : blocks;
    const key = data.revision+"/"+(data.blocks.length>4 ? selected : "");
    if(el("discs").dataset.key !== key) {
      el("discs").dataset.key = key;
      el("discs").innerHTML = full.map(([name,c,a,b])=>{
        const dots = [];
        for(let j=a;j<=b;j++){
          const [hex,L,,h] = data.rows[j];
          const angle = h*Math.PI/180, radius = 110*(1-L/100);
          dots.push('<circle data-index="'+j+'" cx="'+(110+radius*Math.sin(angle))+
            '" cy="'+(110-radius*Math.cos(angle))+'" r="3" fill="'+hex+'" stroke="'+
            (L>55?"black":"white")+'"><title>#'+(j+1)+' '+hex+'</title></circle>');
        }
        return '<div class="disc">'+name+' · C '+(+c.toFixed(2))+'% · '+(a+1)+'–'+(b+1)+
          '<div class="wheel"><div data-c="'+c+'">'+(surfaces.get(c)||"")+
          '</div><svg viewBox="0 0 220 220">'+dots.join("")+'</svg></div></div>';
      }).join("");
      for(const [,c] of full) if(!surfaces.has(c) && !pending.has(c)) {
        pending.add(c);
        setTimeout(()=>{
          if (document.querySelector('[data-c="'+c+'"]')) send("surface",c);
          else pending.delete(c);
        },80+pending.size*45);
      }
    }
    const discs = el("discs");
    discs.querySelectorAll(".selected").forEach(node=>node.remove());
    discs.querySelectorAll('[data-index="'+index+'"]').forEach(node=>{
      const top = node.cloneNode(true);
      top.classList.add("selected");
      top.setAttribute("r",6);
      top.setAttribute("stroke-width",2);
      node.parentNode.append(top);
    });
  }
  const storage = "barfbow.favorites.v1";
  let saved = [];
  try { saved = JSON.parse(localStorage.getItem(storage)||"[]"); } catch {}
  function compare() {
    const item = saved[el("saved").value];
    el("compare").replaceChildren();
    el("load").disabled = el("remove").disabled = !item;
    if (!item || !data) return;
    for(const [label,colors] of [["Current",data.strips.Original],[item.name,item.colors]]) {
      const part = document.createElement("div"), canvas = document.createElement("canvas");
      part.textContent = label;
      part.append(canvas);
      el("compare").append(part);
      paint(canvas,colors);
    }
  }
  function favorites(write=false) {
    if(write) {
      try {localStorage.setItem(storage,JSON.stringify(saved));}
      catch {text("notice","Storage unavailable. Saved for this session only.");}
    }
    el("saved").replaceChildren(...saved.map((s,i)=>new Option(s.name,i)));
    compare();
  }
  el("saved").onchange = compare;
  el("favorites").ontoggle = compare;
  action("save",()=>{
    saved = saved.filter(s=>!equal(s.settings,settings));
    saved.unshift({settings,name:data.name,colors:data.strips.Original});
    el("favorites").open = true;
    favorites(true);
  });
  action("load",()=>apply(saved[el("saved").value].settings));
  action("remove",()=>{saved.splice(+el("saved").value,1);favorites(true);});

  function render(palette) {
    if(palette.revision!==revision) return;
    data = palette;
    if(data.change) {
      const [before,after] = data.change;
      if(after>before) remember(settings);
      text("result","Worst pair across all views "+before.toFixed(6)+" → "+after.toFixed(6)+
        (after>before ? " · Applied. Undo to restore." : settings.n>256 ?
        " · Only 256 grays exist. Try fewer samples." : " · No local improvement."));
    }
    settings = data.settings;
    sync(settings);
    el("studio").inert = false;
    el("files").inert = false;
    for(const id of ["save","generate_link","optimize"]) el(id).disabled = false;
    el("h1").style.accentColor = data.accents[0];
    el("h2").style.accentColor = data.accents[1];
    text("slug",data.name);
    text("count",settings.n+" samples · "+data.unique+" unique HEX");
    text("rules",data.blocks.length+" chroma blocks · values clamp to 0–100%."+
      (settings.neutral && settings.divergent && settings.n>2 ? " Wheels show endpoint chroma. Dots taper to neutral." : ""));
    text("checks","Displayed lightness · "+data.reversals+" reversals · "+data.flat_steps+
      " flat steps · "+(settings.n-data.unique)+" duplicate samples");
    const single = data.blocks.length===1;
    el("delta_mode").disabled = single;
    el("delta_c").disabled = el("delta_c_num").disabled = single || settings.delta_mode==="halve";
    el("block").hidden = single;
    el("block").replaceChildren(...data.blocks.map(([key,c,a,b],i)=>
      new Option(key+" · "+(+c.toFixed(2))+"% · samples "+(a+1)+"–"+(b+1),i)));
    if (!tracks.size) makeTracks();
    for(const [label,node] of tracks) paint(node.firstChild,data.strips[label]);
    index = Math.min(index,settings.n-1);
    table();
    select(index);
    compare();
    el("studio").dataset.ready = data.revision;
  }
  el("studio").inert = true;
  el("files").append(el("downloads"));
  favorites();
  function connect() {
    if(!window.Shiny?.addCustomMessageHandler) return setTimeout(connect,30);
    Shiny.addCustomMessageHandler("palette",render);
    Shiny.addCustomMessageHandler("names",map=>{
      for(const [hex,name] of Object.entries(map)) names.set(hex,name);
      fillNames();
    });
    Shiny.addCustomMessageHandler("surface",([c,html])=>{
      pending.delete(c);
      if(surfaces.size>=32) surfaces.delete(surfaces.keys().next().value);
      surfaces.set(c,html);
      document.querySelectorAll('[data-c="'+c+'"]').forEach(node=>node.innerHTML=html);
    });
    $(document).on("shiny:connected",()=>request(settings ? query(settings) : locationForLink().search || location.search));
  }
  connect();
})();
