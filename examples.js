// Fixed synthetic data makes changes in the palette easy to compare.
function drawExamples(container, colors, background, selected) {
  const last = colors.length - 1;
  const count = Math.min(6, colors.length);
  const indices = Array.from({length: count}, (_, i) => Math.round(i * last / (count - 1)));
  // Keep both endpoints and one series in the inspected color on long ramps.
  if (selected >= 0 && selected <= last && !indices.includes(selected)) {
    indices[Math.max(1, Math.min(count - 2, Math.round(selected * (count - 1) / last)))] = selected;
  }
  const samples = 'Samples ' + indices.map(i => i + 1).join(', ');
  const grid = document.createElement('div');
  grid.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:1rem';

  function chart(name, description, detail = samples) {
    const figure = document.createElement('figure');
    figure.style.margin = '0';
    const caption = document.createElement('figcaption');
    caption.style.cssText = 'font-size:.875rem;font-weight:600;margin-bottom:.35rem';
    caption.textContent = name;
    const note = document.createElement('small');
    note.style.cssText = 'display:block;font-weight:400';
    note.textContent = detail;
    caption.append(note);

    const canvas = document.createElement('canvas');
    canvas.width = 672;
    canvas.height = 320;
    canvas.style.cssText = 'display:block;width:100%;height:auto;border-radius:6px';
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', description + '. ' + detail);
    figure.append(caption, canvas);
    grid.append(figure);
    const ctx = canvas.getContext('2d');
    ctx.scale(2, 2);
    ctx.fillStyle = background;
    ctx.fillRect(0, 0, 336, 160);
    return ctx;
  }

  const scatter = chart('Scatter', 'Partially overlapping groups of points');
  const lines = chart('Lines', 'Crossing time series with thin strokes');
  const bars = chart('Stacked bars', 'Eight bars with varying proportions of each series');
  indices.forEach((index, group) => {
    const phase = 2 * Math.PI * group / count;
    scatter.fillStyle = lines.strokeStyle = colors[index];
    lines.lineWidth = 2;
    lines.beginPath();
    for (let i = 0; i <= 80; i++) {
      const x = i / 80;
      const y = 80 + 36 * Math.sin(x * 7 + phase) + 18 * Math.cos(x * 13 - phase);
      lines.lineTo(12 + 312 * x, y);
    }
    lines.stroke();
    for (let i = 0; i < 16; i++) {
      const angle = 2.4 * i + phase;
      const x = 168 + 93 * Math.cos(phase) + 15 * Math.sqrt(i) * Math.cos(angle);
      const y = 80 + 39 * Math.sin(phase) + 8 * Math.sqrt(i) * Math.sin(angle);
      scatter.beginPath();
      scatter.arc(x, y, 4, 0, 2 * Math.PI);
      scatter.fill();
    }
  });

  for (let col = 0; col < 8; col++) {
    const weights = indices.map((_, i) => 1 + 0.65 * Math.cos(i + col * 0.8));
    const sum = weights.reduce((a, b) => a + b);
    let top = 148;
    indices.forEach((index, i) => {
      const height = 136 * weights[i] / sum;
      bars.fillStyle = colors[index];
      bars.fillRect(16 + 39 * col, Math.round(top - height), 31, Math.round(top) - Math.round(top - height));
      top -= height;
    });
  }

  const heat = chart('Heatmap', 'Two peaks separated by a trough, mapped across the full palette',
                     'Scale from 1 to ' + colors.length);
  const field = Array.from({length: 36 * 16}, (_, i) => {
    const x = i % 36, y = Math.floor(i / 36);
    return Math.sin(x / 5 + y / 7) * Math.cos(y / 6) + 0.7 * Math.cos(x / 4 - y / 5);
  });
  const low = Math.min(...field), span = Math.max(...field) - low;
  field.forEach((value, i) => {
    heat.fillStyle = colors[Math.round(last * (value - low) / span)];
    heat.fillRect(6 + 9 * (i % 36), 8 + 9 * Math.floor(i / 36), 9, 9);
  });
  container.replaceChildren(grid);
}
