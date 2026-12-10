/* 3D grain pile with bounded sphere contacts, gravity and dry friction.
   Geometry and studio lighting are rendered locally by pellet-renderer.js. */
(() => {
  'use strict';
  const field = document.querySelector('.sales-specimen');
  const canvas = document.querySelector('#pellet-pile');
  const resetButton = document.querySelector('#pile-reset');
  if (!field || !canvas) return;
  let renderer;
  try { renderer = window.createPelletRenderer?.(canvas); } catch { return; }
  if (!renderer) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const main = document.querySelector('main');
  let ready = false, onScreen = true, frame = 0, lastFrame = 0;
  let width = 0, height = 0, scale = 1, baseY = 0;
  let grains = [], runFor = 0, pointer = null, touch = null;
  let bounds = { x: 260, minZ: -220, maxZ: 220 };
  const neighbours = [];
  for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) {
    neighbours.push(x * 4096 + y * 64 + z);
  }

  function random(seed) {
    const value = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
    return value - Math.floor(value);
  }
  function enabled() {
    return ready && !reduced.matches && field.dataset.specimen === 'pp';
  }
  function canAnimate() {
    return enabled() && onScreen && !document.hidden && !main.inert;
  }
  function project(grain) {
    return { x: width / 2 + grain.x * scale, y: baseY + (grain.z * .65 - grain.y * .9) * scale };
  }
  function constrain(grain) {
    if (grain.y < grain.r) {
      grain.y = grain.r;
      grain.vy = grain.vy < -18 ? -grain.vy * .07 : 0;
      grain.vx *= .91; grain.vz *= .91; grain.spin *= .90;
    }
    const limit = bounds.x - grain.r;
    if (Math.abs(grain.x) > limit) {
      grain.x = Math.sign(grain.x) * limit;
      grain.vx *= -.18;
    }
    if (grain.z < bounds.minZ + grain.r) { grain.z = bounds.minZ + grain.r; grain.vz = Math.abs(grain.vz) * .18; }
    if (grain.z > bounds.maxZ - grain.r) { grain.z = bounds.maxZ - grain.r; grain.vz = -Math.abs(grain.vz) * .18; }
  }
  function step(dt) {
    for (const grain of grains) {
      grain.vy -= 650 * dt;
      grain.vx *= .995; grain.vz *= .995;
      grain.x += grain.vx * dt; grain.y += grain.vy * dt; grain.z += grain.vz * dt;
      grain.angle += grain.spin * dt;
      grain.tilt += grain.spin * dt * .33;
      grain.roll += grain.spin * dt * .21;
      grain.spin *= .977;
      constrain(grain);
    }
    // The hash restricts contact checks to neighbouring cells, not all pairs.
    for (let pass = 0; pass < 3; pass++) {
      const cells = new Map();
      grains.forEach((grain, index) => {
        grain.cell = Math.floor((grain.x + 512) / 25) * 4096 + Math.floor(grain.y / 25) * 64 + Math.floor((grain.z + 512) / 25);
        const bucket = cells.get(grain.cell);
        if (bucket) bucket.push(index); else cells.set(grain.cell, [index]);
      });
      for (let i = 0; i < grains.length; i++) {
        const a = grains[i];
        for (const offset of neighbours) {
          const bucket = cells.get(a.cell + offset);
          if (!bucket) continue;
          for (const j of bucket) {
            if (j <= i) continue;
            const b = grains[j];
            const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
            const radii = a.r + b.r;
            const distanceSquared = dx * dx + dy * dy + dz * dz;
            if (distanceSquared >= radii * radii || distanceSquared < .00001) continue;
            const distance = Math.sqrt(distanceSquared);
            const nx = dx / distance, ny = dy / distance, nz = dz / distance;
            const correction = (radii - distance) * .51;
            a.x -= nx * correction; a.y -= ny * correction; a.z -= nz * correction;
            b.x += nx * correction; b.y += ny * correction; b.z += nz * correction;
            const closing = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny + (b.vz - a.vz) * nz;
            if (closing < 0) {
              const impulse = -closing * .53;
              a.vx -= impulse * nx; a.vy -= impulse * ny; a.vz -= impulse * nz;
              b.vx += impulse * nx; b.vy += impulse * ny; b.vz += impulse * nz;
              a.vx *= .983; a.vz *= .983; b.vx *= .983; b.vz *= .983;
            }
          }
        }
      }
      grains.forEach(constrain);
    }
  }

  function rebuild() {
    cancelAnimationFrame(frame); frame = 0; pointer = null;
    grains = [];
    let index = 0;
    for (let layer = 0; layer < 7; layer++) {
      const radius = 177 - layer * 25;
      for (let row = -12; row <= 12; row++) for (let column = -12; column <= 12; column++) {
        const x = column * 19 + ((row + layer) % 2) * 9.5;
        const z = row * 16.5 + (layer % 2) * 5;
        const edge = radius * (1 + .06 * Math.sin(Math.atan2(z,x) * 5 + layer));
        if (x * x / 1.12 + z * z > edge * edge) continue;
        index++;
        const r = 7.8 + random(index) * 1.5;
        grains.push({
          x: x + (random(index + 400) - .5) * 3,
          y: r + layer * 14.5,
          z: z + (random(index + 800) - .5) * 3,
          r, vx: 0, vy: 0, vz: 0,
          angle: random(index + 200) * Math.PI * 2, spin: 0,
          tilt: random(index + 300) * Math.PI,
          roll: random(index + 500) * Math.PI,
          seed: random(index + 600) * 6,
          sx: .86 + random(index + 900) * .14,
          sy: .78 + random(index + 1000) * .30,
          sz: .86 + random(index + 1100) * .14,
          shade: .91 + random(index + 700) * .09
        });
      }
    }
    // A poured heap has a broken silhouette and a few loose grains, not a disc.
    for (let i = 0; i < 22; i++) {
      const source = grains[i * 7];
      const angle = random(i + 2300) * Math.PI * 2;
      const radius = 197 + random(i + 2500) * 24;
      grains.push({ ...source, x: Math.cos(angle) * radius, z: Math.sin(angle) * radius * .89,
        y: source.r, angle: angle * 2, seed: i * .87 });
    }
    // Settle once before showing the scene, so the first frame is already a pile.
    for (let i = 0; i < 80; i++) step(1 / 120);
    for (const grain of grains) { grain.vx = grain.vy = grain.vz = grain.spin = 0; }
    runFor = 0;
    canvas.dataset.state = 'resting';
    canvas.dataset.grains = String(grains.length);
    draw();
  }
  function draw() {
    renderer.draw(grains);
  }
  function tick(now) {
    frame = 0;
    if (!canAnimate()) return;
    const elapsed = Math.min((now - lastFrame) / 1000 || 1 / 60, 1 / 30);
    lastFrame = now;
    const steps = Math.max(1, Math.ceil(elapsed / (1 / 120)));
    for (let i = 0; i < steps; i++) step(elapsed / steps);
    draw();
    runFor -= elapsed;
    if (runFor > 0) frame = requestAnimationFrame(tick);
    else {
      runFor = 0;
      grains.forEach((grain) => { grain.vx = grain.vy = grain.vz = grain.spin = 0; });
      canvas.dataset.state = 'resting';
    }
  }
  function wake() {
    runFor = 4;
    canvas.dataset.state = 'moving';
    if (!frame && canAnimate()) { lastFrame = performance.now(); frame = requestAnimationFrame(tick); }
  }
  function push(x, y, previousX, previousY, strength = 1) {
    if (!canAnimate()) return;
    const dx = x - previousX, dy = y - previousY;
    const lengthSquared = dx * dx + dy * dy;
    const speed = Math.min(Math.sqrt(lengthSquared) / scale, 75);
    const reach = Math.max(24, 35 * scale);
    let touched = 0;
    // Screen-space stroke testing prevents a fast pointer from skipping grains.
    for (const grain of grains) {
      const point = project(grain);
      const t = lengthSquared ? Math.max(0, Math.min(1, ((point.x - previousX) * dx + (point.y - previousY) * dy) / lengthSquared)) : 1;
      const contactX = previousX + t * dx, contactY = previousY + t * dy;
      let nx = point.x - contactX, nz = point.y - contactY;
      const distance = Math.hypot(nx, nz);
      if (distance > reach + grain.r * scale * .6) continue;
      if (distance < 1) { nx = Math.cos(grain.angle); nz = Math.sin(grain.angle); }
      const normal = Math.hypot(nx, nz) || 1;
      const falloff = Math.max(.1, 1 - distance / (reach + grain.r * scale));
      const impulse = (145 + speed * 3.8) * falloff * strength;
      const directionLength = Math.sqrt(lengthSquared) || 1;
      grain.vx += (nx / normal * .70 + dx / directionLength * .78) * impulse;
      grain.vz += (nz / normal * .70 + dy / directionLength * .78) * impulse / .8;
      // Stronger sweeps remain bounded even with repeated rapid pointer strokes.
      const planarSpeed = Math.hypot(grain.vx, grain.vz);
      if (planarSpeed > 520) { grain.vx *= 520 / planarSpeed; grain.vz *= 520 / planarSpeed; }
      grain.vy += (12 + speed * .22) * falloff * strength;
      grain.spin += (nx > 0 ? 1 : -1) * impulse * .017;
      touched++;
    }
    if (touched) wake();
  }
  canvas.addEventListener('pointermove', (event) => {
    if (event.pointerType === 'touch') {
      if(touch&&event.pointerId===touch.id&&Math.hypot(event.clientX-touch.x,event.clientY-touch.y)>8)touch.moved=true;
      return; // Touch swipes belong to page scrolling; only completed taps push pellets.
    }
    const rect = canvas.getBoundingClientRect();
    const point = { x: event.clientX - rect.left, y: event.clientY - rect.top };
    if (pointer) push(point.x, point.y, pointer.x, pointer.y);
    else push(point.x, point.y, point.x, point.y, .45);
    pointer = point;
  });
  canvas.addEventListener('pointerdown', (event) => {
    if(event.button!==0)return;
    if(event.pointerType==='touch'){
      if(!event.isPrimary){touch=null;return;}
      touch={id:event.pointerId,x:event.clientX,y:event.clientY,moved:false};return;
    }
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left, y = event.clientY - rect.top;
    push(x, y, x, y, 1.5);
  });
  canvas.addEventListener('pointerup',event=>{
    if(event.pointerType!=='touch'||!touch||event.pointerId!==touch.id)return;
    if(!touch.moved&&Math.hypot(event.clientX-touch.x,event.clientY-touch.y)<=8){
      const rect=canvas.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top;
      push(x,y,x,y,1.5);
    }
    touch=null;
  });
  ['pointerleave', 'pointercancel'].forEach((event) => canvas.addEventListener(event, () => { pointer = null; touch = null; }));
  canvas.addEventListener('keydown', (event) => {
    if (!enabled()) return;
    if (event.key.toLowerCase() === 'r') { event.preventDefault(); rebuild(); return; }
    const directions = { ArrowLeft: [-30, 0], ArrowRight: [30, 0], ArrowUp: [0, -30], ArrowDown: [0, 30], ' ': [0, 0] };
    const direction = directions[event.key];
    if (!direction) return;
    event.preventDefault();
    const x = width / 2, y = baseY - 35 * scale;
    push(x, y, x - direction[0], y - direction[1], 1.8);
  });
  resetButton.addEventListener('click', () => { if (enabled()) rebuild(); });

  function resize() {
    touch=null;
    const rect = field.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    width = rect.width; height = rect.height;
    scale = Math.min(width / 560, height / 490);
    baseY = height * .49;
    bounds = { x: width / scale / 2 - 13, minZ: (height * .18 - baseY) / (.65 * scale), maxZ: (height * .76 - baseY) / (.65 * scale) };
    renderer.resize(width,height,scale,baseY);
    if (ready) draw();
  }
  function sync() {
    const active = enabled();
    if (!active && document.activeElement === canvas) document.querySelector('[data-specimen-tab="pp"]').focus({ preventScroll: true });
    canvas.hidden = !active; resetButton.hidden = !active;
    field.classList.toggle('pile-ready', ready && !reduced.matches);
    const hint=field.querySelector('.specimen-note .pile-hint');
    if(hint&&matchMedia('(pointer:coarse)').matches)hint.textContent=document.documentElement.lang==='zh-CN'
      ?'轻点拨动颗粒 · 上下滑动页面':'Tap to push pellets · swipe to scroll';
    canvas.setAttribute('aria-label', document.documentElement.lang === 'zh-CN'
      ? '可互动的聚丙烯颗粒堆。移动鼠标、轻点或按方向键拨动颗粒，按 R 重新堆起。'
      : 'Interactive polypropylene pile. Move the pointer, tap, or use arrow keys to push pellets; press R to reset.');
    cancelAnimationFrame(frame); frame = 0; pointer = null;
    if (canAnimate()) {
      resize(); draw();
      if (runFor > 0) { lastFrame = performance.now(); frame = requestAnimationFrame(tick); }
    }
  }
  new MutationObserver(sync).observe(field, { attributes: true, attributeFilter: ['data-specimen'] });
  new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  new MutationObserver(sync).observe(main, { attributes: true, attributeFilter: ['inert'] });
  if ('ResizeObserver' in window) new ResizeObserver(resize).observe(field);
  else window.addEventListener('resize', resize);
  if ('IntersectionObserver' in window) new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; sync(); }).observe(field);
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', sync);
  canvas.addEventListener('webglcontextlost', (event) => { event.preventDefault(); ready = false; sync(); });
  // If the graphics context is lost, keep the original material photo until reload.
  resize(); rebuild(); ready = true; sync();
})();
