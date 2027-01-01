(() => {
  const el = id => document.getElementById(id);
  const send = (key, value) => Shiny.setInputValue(key, value, {priority:"event"});
  const action = (id, fn) => el(id).onclick = fn;
  const text = (id, value) => el(id).textContent = value;
  const controls = {
    n:["basic","Samples · N",2,1000,1],
    center_hue:["centerControls","Center hue · °",0,360,.1],
    center_chroma:["centerControls","Center chroma · %",0,100,.1],
    h_orbits:["angles","Hue orbits", -8,8,.1],
    h1:["angles","Starting hue · °",0,360,.1],
    h2:["angles","Second hue · °",0,360,.1],
    l_cycles:["levels","Lightness cycles",.1,12,.1],
    l1:["levels","Starting lightness · %",0,100,.1],
    l2:["levels","Peak or trough · %",0,100,.1],
    c1:["levels","Initial chroma · %",0,100,.1],
    c_interval:["interval","Samples per group · k",1,1000,1],
    delta_c:["stepper","Chroma change · ΔC",-100,100,.1]
  };
  const history = [], future = [], tracks = new Map(), names = new Map();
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
  let copyTimer, copyAttempt = 0;
  function clearCopy() {
    copyAttempt++;
    clearTimeout(copyTimer);
    for (const id of ["fallback","copyValue"]) el(id).hidden = true;
    for (const id of ["notice","copyStatus"]) text(id,"");
  }
  for (const id of ["fallback","copyValue"]) el(id).onclick = e => e.target.select();
  async function copy(value, link = false) {
    clearCopy();
    const attempt = copyAttempt;
    const fallback = el(link ? "fallback" : "copyValue");
    const message = link ? "notice" : "copyStatus";
    fallback.value = value;
    fallback.hidden = !link;
    try {
      await navigator.clipboard.writeText(value);
      if (copyAttempt !== attempt) return;
      text(message,value.startsWith("#") ? "Copied "+value : "Copied to clipboard");
      copyTimer = setTimeout(()=>text(message,""),1800);
    } catch {
      if (copyAttempt !== attempt) return;
      fallback.hidden = false;
      // Leave keyboard focus on the strip when copying is blocked.
      text(message,link ? "Select and copy the link above." : "Tap the field to select and copy.");
      if (link) fallback.select();
      else copyTimer = setTimeout(()=>text(message,""),2600);
    }
  }
  function request(search, optimize = false, delay = 0) {
    clearTimeout(timer);
    const payload = {search, optimize, revision:++revision};
    el("files").inert = true;
    for (const id of ["save","generate_link","optimize","centerHex"]) el(id).disabled = true;
    clearCopy();
    el("difference").hidden = true;
    text("result",optimize ? "Checking nearby palettes…" : "");
    timer = setTimeout(() => send("edit",payload),delay);
  }
  function hueMidpoints({h1, h2}) {
    // The two arc midpoints are antipodes. For a 180° tie, use the
    // arithmetic mean first, independent of the order of the endpoints.
    const a = h1 % 360, b = h2 % 360;
    const mean = (a + b) / 2;
    const opposite = (mean + 180) % 360;
    // Decimal inputs such as 76.1 and 256.1 can differ by 180 plus roundoff.
    const clean = n => Number(n.toFixed(12));
    const pair = clean(Math.abs(a - b)) > 180 ? [opposite, mean] : [mean, opposite];
    return pair.map(h => clean(h) % 360);
  }
  function sync(s) {
    for (const [key, [, , ,max]] of Object.entries(controls)) {
      const limit = key==="l_cycles" ? Math.min(12,s.n/2) : key==="c_interval" ? s.n : max;
      for (const id of [key,key+"_num"]) {
        const node = el(id);
        node.max = limit;
        // A previous server reply must not overwrite a new draft being typed.
        if (node.type==="number" && node===document.activeElement && node.dataset.draft) continue;
        if (node.valueAsNumber !== s[key]) node.value = s[key];
        // The thumb may snap to a nearby tenth for an exact typed or shared value.
        if (node===el(key)) node.setAttribute("aria-valuetext",String(s[key]));
      }
    }
    for (const key of ["c_mode","delta_mode"]) el(key).value = s[key];
    for (const key of ["divergent","neutral","chromatic"]) el(key).checked = s[key];
    for (const key of ["h_orbits","l_cycles","c_mode"]) el(key).disabled = s.divergent;
    for (const key of ["h_orbits","l_cycles"]) el(key).parentNode.hidden = s.divergent;
    el("progression").hidden = s.divergent;
    el("h2").disabled = !s.divergent;
    const hasCenter = s.divergent && s.n > 2;
    el("midpoints").hidden = !s.divergent;
    el("needsCenter").hidden = !s.divergent || s.n > 2;
    el("neutral").disabled = el("chromatic").disabled = !hasCenter;
    const colorCenter = hasCenter && s.chromatic;
    el("centerControls").hidden = !colorCenter;
    if (colorCenter) hueMidpoints(s).forEach((hue, i) => {
      const button = el("mid" + (i+1));
      button.value = hue;
      button.title = "Set center hue to " + hue + "°";
      button.style.setProperty("--hue", hue);
    });
    el("center_hue").disabled = el("center_chroma").disabled = !colorCenter;
    el("centerHex").hidden = !colorCenter || !data?.center_hex;
    // Reuse the existing L2 control so there's only one center lightness.
    const light = el("l2").parentNode;
    if (colorCenter && light.parentNode !== el("centerControls")) el("centerControls").append(light);
    if (!colorCenter && light.parentNode !== el("levels")) el("c1").parentNode.before(light);
    const lightLabel = hasCenter ? "Center lightness · %" : controls.l2[1];
    light.querySelector("label").textContent = lightLabel;
    el("l2_num").setAttribute("aria-label",lightLabel+" exact");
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
    const caption = '<label for="'+key+'">'+label+'</label>';
    const heading = key==="center_hue" ? '<div class="hue-heading">'+caption+
      '<button type="button" id="mid1">mid1</button><button type="button" id="mid2">mid2</button></div>' : caption;
    row.innerHTML = heading+'<input type="range" id="'+key+'">'+
      '<input type="number" aria-label="'+label+' exact" id="'+key+'_num">';
    el(group).append(row);
    const range = el(key), number = el(key+"_num");
    for (const node of [range,number]) Object.assign(node,{min,max,step});
    if (step !== 1) number.step = "any";
    range.oninput = () => {
      const value = Math.round(range.valueAsNumber * 10) / 10;
      apply({...settings,[key]:value},drag !== key,55);
      drag = key;
    };
    range.onchange = () => drag = null;
    number.oninput = () => number.dataset.draft = "1";
    number.onchange = () => {
      delete number.dataset.draft;
      if (!Number.isFinite(number.valueAsNumber)) return sync(settings);
      let value = Math.max(min,Math.min(+number.max,number.valueAsNumber));
      apply({...settings,[key]:step===1 ? Math.round(value) : value});
    };
    number.onblur = () => {
      delete number.dataset.draft;
      number.value = settings[key];
    };
    number.onkeydown = e => {
      if (e.key==="Escape") number.value = settings[key];
      if (e.key==="Enter" || e.key==="Escape") number.blur();
    };
  }
  for (const id of ["mid1","mid2"]) {
    action(id, () => apply({...settings,center_hue:Number(el(id).value)}));
  }
  for (const key of ["divergent","neutral","chromatic","c_mode","delta_mode"]) {
    el(key).onchange = e => {
      const node = e.target;
      const next = {...settings,[key]:node.type==="checkbox" ? node.checked : node.value};
      if (key==="divergent" && next.divergent) next.delta_c = 0;
      if (key==="chromatic" && next.chromatic) next.neutral = false;
      if (key==="neutral" && next.neutral) next.chromatic = false;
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
  action("centerHex",()=>{
    if (data.rows.length%2) select((data.rows.length-1)/2);
    copy(data.center_hex);
  });
  action("vector",()=>copy("c("+data.strips.Original.map(c=>JSON.stringify(c)).join(", ")+")"));
  action("optimize",()=>request(query(settings),true));

  // Use the same device-pixel mapping for hit testing and painting. Downsample
  // the entire ramp, anchoring both ends even on a narrow high-density screen.
  function pixelSample(x, width, n) {
    if (width < n) return Math.round(x * (n-1) / (width-1));
    return Math.floor((x+0.5) * n / width);
  }
  function paint(canvas,colors) {
    const w = canvas.width = Math.max(2,Math.round(canvas.getBoundingClientRect().width*devicePixelRatio));
    canvas.height = 1;
    const ctx = canvas.getContext("2d");
    for (let x=0; x<w; x++) {
      ctx.fillStyle = colors[pixelSample(x,w,colors.length)];
      ctx.fillRect(x,0,1,1);
    }
  }
  function ticks() {
    const bar = el("ticks"), n = data.rows.length, width = bar.clientWidth;
    const minGap = n <= 99 ? 27 : 42;
    const step = Math.max(1,Math.ceil(n*minGap/Math.max(1,width)));
    const indices = [0];
    for(let i=step; i<n-1; i+=step)
      if ((n-1-i)*width/n >= minGap) indices.push(i);
    indices.push(n-1);
    bar.replaceChildren(...indices.map(i=>{
      const tick = document.createElement("span");
      tick.textContent = i+1;
      const half = String(i+1).length * 4;
      tick.style.left = Math.max(half,Math.min(width-half,(i+0.5)*width/n))+"px";
      return tick;
    }));
    bar.classList.toggle("has-midpoint", data.settings.divergent && n>2);
  }
  // The name row points at swatch centers. Leave enough room perpendicular
  // to the slanted text, even when rounding to whole sample indices.
  function nameSlots() {
    const bar = el("swatchNames"), n = data.rows.length;
    const width = tracks.get("Original").clientWidth;
    const stride = Math.max(1, Math.ceil(n * 27 / Math.max(1,width)));
    const count = Math.max(2, Math.min(32, 1 + Math.floor((n-1) / stride)));
    const key = n + "/" + count;
    if (bar.dataset.key === key) return false;
    bar.dataset.key = key;
    bar.replaceChildren();
    for (let j=0; j<count; j++) {
      const i = Math.round(j*(n-1)/(count-1));
      const button = document.createElement("button");
      button.dataset.index = i;
      button.style.left = (100*(i+0.5)/n)+"%";
      button.onclick = () => {select(i);copy(data.rows[i][0]);};
      bar.append(button);
    }
    return true;
  }
  const resize = new ResizeObserver(()=>{
    if(!data) return;
    for(const [label,track] of tracks) paint(track.firstChild,data.strips[label]);
    markers();
    ticks();
    if(nameSlots()) lookup();
    compare();
  });
  // Keep the palette and cylinders together once the simulations scroll away.
  const pin = new ResizeObserver(()=>{
    const height = el("live").offsetHeight +
      (getComputedStyle(el("cylinders")).position==="sticky" ? el("cylinders").offsetHeight : 0);
    el("studio").style.setProperty("--pin-height",height+"px");
  });
  pin.observe(el("live"));
  pin.observe(el("cylinders"));
  function makeTracks() {
    for(const label in data.strips) {
      const line = label==="Original" ? el("original") : document.createElement("div");
      line.className = "band";
      if (label!=="Original") el("views").append(line);
      const pair = document.createElement("button");
      pair.id = "pair-"+label;
      pair.setAttribute("aria-controls","distances");
      pair.textContent = label;
      line.append(pair);
      action("pair-"+label,()=>{
        view = view===label ? "" : label;
        el("distances").open = !!view;
        select(view ? data.pairs[label][0] : index);
        if (view) el("inspector").scrollIntoView({block:"nearest"});
      });
      const node = document.createElement("div");
      node.className = "track";
      node.tabIndex = 0;
      node.setAttribute("role","slider");
      node.setAttribute("aria-label",label);
      node.title = "Click to copy · Arrow keys to inspect · Home / End for endpoints";
      node.setAttribute("aria-valuemin",1);
      node.append(document.createElement("canvas"));
      line.append(node);
      tracks.set(label,node);
      node.onclick = e => {
        const rect = node.getBoundingClientRect();
        const width = node.firstChild.width;
        const x = Math.min(width-1,Math.max(0,Math.floor((e.clientX-rect.left)*width/rect.width)));
        select(pixelSample(x,width,data.rows.length));
        copy(data.strips[label][index]);
      };
      node.onkeydown = e => {
        const dest = {ArrowRight:index+1,ArrowUp:index+1,ArrowLeft:index-1,ArrowDown:index-1,
          Home:0,End:data.rows.length-1};
        if (e.key in dest) {e.preventDefault();select(dest[e.key]);}
        if (e.key==="Enter" || e.key===" ") {e.preventDefault();copy(data.strips[label][index]);}
      };
    }
    resize.observe(tracks.get("Original"));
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
  // Each mark is drawn in CSS pixels to preserve size across device densities.
  for (const id of ["stroke","diameter"]) {
    el(id).oninput = () => {if (el(id).validity.valid && el(id).value) showPair();};
    el(id).onchange = () => {
      const node = el(id);
      const value = node.valueAsNumber || +node.defaultValue;
      node.value = Math.max(+node.min,Math.min(+node.max,value));
      showPair();
    };
  }
  function showPair() {
    const label = view || "Original";
    const [a,b,d] = data.pairs[label];
    const stroke = el("stroke").valueAsNumber || 2;
    const diameter = el("diameter").valueAsNumber || 6;
    text("pairLabel",label+" · #"+(a+1)+" + #"+(b+1)+" · Δ "+d.toFixed(5));
    el("pair").style.background = el("bg").value;
    el("pair").innerHTML = [a,b].map(i=>{
      const hex = data.strips[label][i];
      return '<button data-sample="'+i+'" aria-label="Copy sample '+(i+1)+' '+hex+'" style="color:'+hex+'">'+
        '<span class="patch"></span><span class="test-line" style="height:'+stroke+'px"></span>'+
        '<span class="test-dots">'+('<i style="width:'+diameter+'px;height:'+diameter+'px"></i>').repeat(3)+'</span></button>';
    }).join("");
    for (const node of el("pair").children) {
      node.onclick = () => {
        const i = +node.dataset.sample;
        select(i);
        copy(data.strips[label][i]);
      };
    }
    text("pairHex",[a,b].map(i=>"#"+(i+1)+"  "+data.strips[label][i]).join("      "));
  }
  el("distances").ontoggle = () => {
    if(!data) return;
    const next = el("distances").open ? view || "Original" : "";
    if (next!==view) {
      view = next;
      select(view ? data.pairs[view][0] : index);
    }
  };
  function profile() {
    if (data && el("light").open) drawProfile(el("profile"),data,index,select);
  }
  el("light").ontoggle = profile;
  function select(i) {
    if (index !== i) clearCopy();
    const n = data.rows.length;
    index = Math.max(0,Math.min(n-1,Math.round(i)));
    el("index").max = n;
    el("index").value = index+1;
    const [hex,L,C,h,fit] = data.rows[index];
    text("hex","Copy "+hex);
    text("coordinates","L "+L+"% · h "+h+"° · C "+C+"% → "+(+fit.toFixed(2))+"% fitted");
    for (const [label,node] of tracks) {
      const [a,b,d] = data.pairs[label];
      const button = el("pair-"+label);
      button.title = "Compare closest pair · OKLab distance "+d.toFixed(5);
      button.classList.toggle("active",label===view);
      button.setAttribute("aria-pressed",String(label===view));
      button.setAttribute("aria-label",label+" closest pair, samples "+(a+1)+" and "+(b+1)+", distance "+d.toFixed(5));
      node.setAttribute("aria-valuemax",n);
      node.setAttribute("aria-valuenow",index+1);
      node.setAttribute("aria-valuetext",(index+1)+" "+data.strips[label][index]);
    }
    markers();
    showPair();
    highlightRow();
    profile();
    cylinders.show(data,index,view ? data.pairs[view].slice(0,2) : []);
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
    const comparison = view ? data.pairs[view].slice(0,2) : [];
    el("rows").querySelectorAll(".is-pair").forEach(row=>row.classList.remove("is-pair"));
    for (const j of comparison) el("rows").children[j]?.classList.add("is-pair");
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
  el("scroll").onkeydown = e => {
    const next = {ArrowDown:index+1,ArrowUp:index-1,Home:0,End:data.rows.length-1};
    if (Object.hasOwn(next,e.key)) {
      e.preventDefault();
      select(next[e.key]);
    } else if (e.key==="Enter" || e.key===" ") {
      e.preventDefault();
      copy(data.rows[index][0]);
    }
  };
  el("rows").onclick = e => {
    const row = e.target.closest("tr");
    if (row) {select(row.sectionRowIndex);copy(data.rows[index][0]);}
  };
  function fillNames() {
    const current = names.get(data.rows[index][0]) || "";
    text("nickname",current);
    el("nickname").title = current;
    for (const button of el("swatchNames").children) {
      const i = +button.dataset.index, hex = data.rows[i][0];
      const name = names.get(hex) || "";
      button.hidden = !name;
      if (name!==button.textContent) button.textContent = name;
      button.title = name+" · #"+(i+1)+" · "+hex;
      button.classList.toggle("current",i===index);
    }
    if(el("table").open) data.rows.forEach(([hex],i)=>{
      const row = el("rows").children[i];
      const name = names.get(hex) || "";
      if (row && row.lastChild.textContent!==name) row.lastChild.textContent = name;
    });
  }
  function lookup() {
    clearTimeout(nameTimer);
    fillNames();
    nameTimer = setTimeout(()=>{
      const colors = el("table").open ? data.strips.Original :
        [data.rows[index][0], ...Array.from(el("swatchNames").children,
                                           button=>data.rows[+button.dataset.index][0])];
      const missing = [...new Set(colors.filter(c=>!names.has(c)))];
      if(missing.length) send("lookup",missing);
    },200);
  }
  const cylinders = createCylinders(el("cylinders"), i=>{
    select(i);
    copy(data.rows[index][0]);
  }, select, hex=>names.get(hex));
  const storage = "barfbow.favorites.v1";
  let saved = [];
  try {
    const list = JSON.parse(localStorage.getItem(storage) || "[]");
    // Supply just the missing midpoint fields for favorites saved before
    // chromatic centers were available. Keep validating every other field.
    const {chromatic,center_hue,center_chroma} = defaults;
    if (Array.isArray(list)) saved = list.map(item=>({
      ...item, settings:{chromatic,center_hue,center_chroma,...item?.settings}
    })).filter(item=>
      item && typeof item.name==="string" && item.settings &&
      Object.keys(defaults).every(key=>typeof item.settings[key]===typeof defaults[key]) &&
      Array.isArray(item.colors) && item.colors.length===item.settings.n &&
      item.colors.every(c=>typeof c==="string" && /^#[0-9a-f]{6}$/i.test(c)));
  } catch { /* Storage can be blocked or contain a damaged snapshot. */ }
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
    const previous = data;
    data = palette;
    if(data.change) {
      const [before,after] = data.change;
      if(after>before) {
        remember(settings);
        const changes = Object.keys(controls).filter(key=>settings[key]!==data.settings[key])
          .map(key=>controls[key][1].split(" ·")[0]+" "+settings[key]+" → "+data.settings[key]);
        el("difference").hidden = false;
        el("difference").innerHTML = "<div></div><label>Before<canvas></canvas></label><label>After<canvas></canvas></label>";
        el("difference").firstChild.textContent = changes.join(" · ");
        const strips = el("difference").querySelectorAll("canvas");
        paint(strips[0],previous.strips.Original);
        paint(strips[1],data.strips.Original);
      }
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
    if (data.center_hex) {
      const chip = el("centerHex");
      chip.disabled = false;
      chip.style.backgroundColor = data.center_hex;
      chip.title = "Copy center " + data.center_hex;
      chip.setAttribute("aria-label",chip.title);
      el("center_hue").style.accentColor = data.accents[2];
    }
    text("slug",data.name);
    text("count",settings.n+" samples · "+data.unique+" unique HEX");
    text("rules", settings.divergent && settings.n>2 && (settings.neutral || settings.chromatic)
      ? (settings.n%2 ? "Center at sample "+(settings.n+1)/2 : "Center between samples "+settings.n/2+" and "+(settings.n/2+1))
      : data.blocks.length+(data.blocks.length===1 ? " chroma block" : " chroma blocks"));
    text("checks",data.reversals+" reversals · "+data.flat_steps+
      " flat steps · "+(settings.n-data.unique)+" duplicate samples");
    const single = data.blocks.length===1;
    el("delta_mode").disabled = single;
    el("delta_c").disabled = el("delta_c_num").disabled = single || settings.delta_mode==="halve";
    if (!tracks.size) makeTracks();
    for(const [label,node] of tracks) paint(node.firstChild,data.strips[label]);
    nameSlots();
    ticks();
    if (!previous || settings.divergent!==previous.settings.divergent ||
        settings.l_cycles!==previous.settings.l_cycles)
      el("light").open = settings.divergent || settings.l_cycles<=0.5;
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
    $(document).on("shiny:connected",()=>request(settings ? query(settings) : locationForLink().search || location.search));
  }
  connect();
})();
