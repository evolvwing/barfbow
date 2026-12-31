// The chart uses measured, displayed OKLab L. Keep its focus target and the
// entire curve in place when the user moves between individual samples.
function drawProfile(container, data, index, select) {
  if (!container.updateProfile) {
    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:4px;flex-wrap:wrap;font-size:14px">
        <b>OKLab L after sRGB conversion</b><span class="profile-value"></span>
      </div>
      <svg class="profile-chart" width="100%" height="144" tabindex="0"
           role="slider" aria-label="Displayed lightness by sample" aria-valuemin="1"
           style="display:block;cursor:crosshair;touch-action:pan-y;font:12px system-ui">
        <g class="profile-curve" aria-hidden="true"></g>
        <g class="profile-selection" aria-hidden="true">
          <line stroke="#172f31" y1="16" y2="115"/>
          <circle r="6" stroke="#172f31" stroke-width="1.5"/>
          <circle r="4.5" fill="none" stroke="white" stroke-width="1.5"/>
        </g>
      </svg>
      <div style="display:flex;gap:4px 16px;flex-wrap:wrap;font-size:13px">
        <span><b style="color:#a33c13" aria-hidden="true">◆</b> Reversal</span>
        <span><b style="color:#5255a5" aria-hidden="true">┃</b> Flat step</span>
        <span class="profile-midpoint">┄ Midpoint</span>
      </div>`;
    const svg = container.querySelector("svg");
    const curve = svg.querySelector(".profile-curve");
    const cursor = svg.querySelector(".profile-selection");
    const value = container.querySelector(".profile-value");
    const midpoint = container.querySelector(".profile-midpoint");
    const left = 41;
    let width, report, current, choose;
    const x = i => left + (width - left - 20) * i / (report.settings.n - 1);
    const y = i => 115 - report.lightness[i];

    function highlight() {
      const description = "#" + (current + 1) + " · L " + report.lightness[current].toFixed(2) + "%";
      value.textContent = description;
      svg.setAttribute("aria-valuenow", current + 1);
      svg.setAttribute("aria-valuetext", description);
      cursor.setAttribute("transform", "translate(" + x(current) + " 0)");
      for (const dot of cursor.querySelectorAll("circle")) dot.setAttribute("cy", y(current));
      cursor.querySelector("circle").setAttribute("fill", report.strips.Original[current]);
    }

    function plot() {
      width = svg.clientWidth;
      if (!width) return;
      const {n, divergent} = report.settings;
      const end = x(n - 1), center = x((n - 1) / 2);
      svg.setAttribute("aria-valuemax", n);
      midpoint.hidden = !divergent;
      // Combine repeated marks into paths so dense ramps remain lightweight.
      const line = report.lightness.map((_, i) => x(i) + "," + y(i)).join(" ");
      const flats = report.flat_indices.map(i => "M" + x(i) + " " + (y(i)-4) + "v8").join("");
      const turns = report.reversal_indices.map(i =>
        "M" + x(i) + " " + (y(i)-3.5) + "l3.5 3.5 -3.5 3.5 -3.5 -3.5Z").join("");
      const grid = [0, 50, 100].map(l => `
        <line x1="${left}" x2="${end}" y1="${115-l}" y2="${115-l}" stroke="#d6dfdc"/>
        <text x="${left-7}" y="${119-l}" text-anchor="end">${l}%</text>`).join("");
      curve.innerHTML = `
        <g fill="#465e5d">${grid}
          <text x="${left}" y="136" text-anchor="middle">1</text>
          <text x="${center}" y="136" text-anchor="middle">Sample</text>
          <text x="${end}" y="136" text-anchor="middle">${n}</text>
        </g>
        ${divergent ? `<line x1="${center}" x2="${center}" y1="8" y2="121"
          stroke="#465e5d" stroke-width="1.5" stroke-dasharray="4 3"/>` : ""}
        <polyline points="${line}" fill="none" stroke="#105853" stroke-width="2" stroke-linejoin="round"/>
        <path d="${flats}" stroke="#5255a5" stroke-width="1.5"/>
        <path d="${turns}" fill="#a33c13"/>`;
      highlight();
    }

    svg.onclick = event => {
      const offset = event.clientX - svg.getBoundingClientRect().left - left;
      const last = report.settings.n - 1;
      choose(Math.max(0, Math.min(last, Math.round(offset * last / (x(last) - left)))));
    };
    svg.onkeydown = event => {
      const last = report.settings.n - 1;
      const target = {Home: 0, End: last, ArrowLeft: current - 1, ArrowDown: current - 1,
                      ArrowRight: current + 1, ArrowUp: current + 1}[event.key];
      if (target === undefined) return;
      event.preventDefault();
      choose(Math.max(0, Math.min(last, target)));
    };
    new ResizeObserver(() => { if (width !== svg.clientWidth) plot(); }).observe(svg);
    container.updateProfile = (next, i, callback) => {
      const redraw = next !== report || svg.clientWidth !== width;
      report = next;
      current = i;
      choose = callback;
      if (redraw) plot();
      else highlight();
    };
  }
  container.updateProfile(data, index, select);
}
