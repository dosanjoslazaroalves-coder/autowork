import {vertexShader, fragmentShader} from "./shaders/neural-core.js";

const stateValues = { IDLE: 0, OUVINDO: 1, LISTENING: 1, PROCESSANDO: 2, TRANSCREVENDO: 2, THINKING: 2, EXECUTANDO: 3, SPEAKING: 4, FALANDO: 4, SUCESSO: 5, ERROR: 6, ERRO: 6, DISCONNECTED: 7, RECONNECTING: 8, STARTING: 8, INICIALIZANDO: 8, TRANSCRIBING: 2, EXECUTING: 3, SUCCESS: 5 };

function compile(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const error = gl.getShaderInfoLog(shader);
    gl.deleteShader(shader);
    throw new Error(error || "Falha no shader.");
  }
  return shader;
}

function createProgram(gl) {
  const program = gl.createProgram();
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, vertexShader));
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragmentShader));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program) || "Falha no programa WebGL.");
  return program;
}

function resizeCanvas(canvas, context, quality = 1) {
  const ratio = Math.min(window.devicePixelRatio || 1, 1.5) * quality;
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(1, Math.round(rect.width * ratio));
  const height = Math.max(1, Math.round(rect.height * ratio));
  if (canvas.width === width && canvas.height === height) return false;
  canvas.width = width;
  canvas.height = height;
  if (context.viewport) context.viewport(0, 0, width, height);
  return true;
}

function drawOrbFallback(ctx, canvas, time, level, state) {
  const x=canvas.width/2,y=canvas.height/2,r=Math.min(canvas.width,canvas.height)*.28;
  ctx.clearRect(0,0,canvas.width,canvas.height);
  ctx.save();ctx.translate(x,y);
  const gradient=ctx.createRadialGradient(0,0,0,0,0,r*.6);
  gradient.addColorStop(0,"#fff");gradient.addColorStop(.3,"#fff");gradient.addColorStop(1,"#ffffff00");
  ctx.fillStyle=gradient;ctx.fillRect(-r,-r,r*2,r*2);
  for(let layer=0;layer<3;layer++){
    ctx.save();ctx.rotate(time*.00008*(layer%2?-1:1));
    const rad=r*(.55+layer*.28+level*.1);
    for(let i=0;i<12;i++){
      const angle=i*Math.PI/6;ctx.beginPath();ctx.arc(0,0,rad,angle+.05,angle+.43);
      ctx.lineWidth=layer===1?r*.12:r*.04;ctx.strokeStyle=layer===1?"#a6a6a6":"#d9d9d9";ctx.stroke();
    }ctx.restore();
  }ctx.restore();
}

function createNetwork(canvas) {
  const ctx = canvas.getContext("2d", { alpha: true });
  if (!ctx) return null;
  let particles = [];
  let pointer = { x: -1000, y: -1000 };
  const reset = () => {
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    canvas.width = Math.round(rect.width * ratio);
    canvas.height = Math.round(rect.height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const count = Math.max(60, Math.min(340, Math.round(rect.width / 4)));
    const columns = Math.ceil(Math.sqrt(count * rect.width / Math.max(rect.height,1)));
    const rows = Math.ceil(count / columns);
    particles = Array.from({ length: count }, (_, index) => ({
      x: ((index % columns) + .2 + Math.random() * .6) * rect.width / columns,
      y: (Math.floor(index / columns) + .2 + Math.random() * .6) * rect.height / rows,
      vx: (Math.random() - .5) * .18, vy: (Math.random() - .5) * .18,
      phase: Math.random() * Math.PI * 2, depth: .35 + Math.random() * .65,
    }));
    // Each quality profile takes a prefix; shuffle strata so reduced counts
    // still cover the whole viewport instead of occupying only the top rows.
    for (let i = particles.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [particles[i], particles[j]] = [particles[j], particles[i]];
    }
  };
  reset();
  window.addEventListener("resize", reset, { passive: true });
  const move = event => { pointer.x = event.clientX; pointer.y = event.clientY; };
  window.addEventListener("pointermove", move, { passive: true });
  return {
    destroy() { window.removeEventListener("resize", reset); window.removeEventListener("pointermove", move); },
    draw(time, state, profile, options) {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      ctx.clearRect(0, 0, width, height);
      const connection = options.density;
      const activity = ["PROCESSANDO", "EXECUTANDO", "TRANSCREVENDO", "THINKING", "EXECUTING", "TRANSCRIBING"].includes(state) ? .14 : ["FALANDO", "SPEAKING"].includes(state) ? .3*(options.level||0) : .025;
      const active = particles.slice(0, options.particles);
      const cells = new Map();
      for (const point of active) {
        const key = `${Math.floor(point.x / connection)},${Math.floor(point.y / connection)}`;
        if (!cells.has(key)) cells.set(key, []);
        cells.get(key).push(point);
      }
      for (let i = 0; i < active.length; i += 1) {
        const point = active[i];
        const dxPointer = pointer.x - point.x;
        const dyPointer = pointer.y - point.y;
        const pointerDistance = Math.hypot(dxPointer, dyPointer);
        if (pointerDistance < 110 && pointerDistance > 0) { point.vx -= dxPointer / pointerDistance * .0005; point.vy -= dyPointer / pointerDistance * .0005; }
        point.x += point.vx; point.y += point.vy;
        point.vx = Math.max(-.25, Math.min(.25, point.vx + Math.sin(time * .0002 + point.phase) * .00015));
        point.vy = Math.max(-.25, Math.min(.25, point.vy + Math.cos(time * .0002 + point.phase) * .00015));
        if (point.x < -5 || point.x > width + 5) point.vx *= -1;
        if (point.y < -5 || point.y > height + 5) point.vy *= -1;
        point.x = Math.max(-4, Math.min(width + 4, point.x));
        point.y = Math.max(-4, Math.min(height + 4, point.y));
        const neighbors = [];
        const cx = Math.floor(point.x / connection), cy = Math.floor(point.y / connection);
        for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
          neighbors.push(...(cells.get(`${cx+dx},${cy+dy}`) || []));
        }
        for (const other of neighbors) {
          if (other === point || other.x < point.x) continue;
          const distance = Math.hypot(point.x - other.x, point.y - other.y);
          if (distance < connection) {
            const alpha = (1 - distance / connection) * .28 * point.depth;
            ctx.strokeStyle = `rgba(210,210,210,${alpha + activity * Math.max(0, Math.sin(time * .0015 + point.phase))})`;
            ctx.lineWidth = .65;
            ctx.beginPath(); ctx.moveTo(point.x, point.y); ctx.lineTo(other.x, other.y); ctx.stroke();
            const pulse = (time * .00018 + point.phase) % 1;
            if (activity > .05 && pulse < .08) {
              const blend = pulse / .08;
              ctx.fillStyle = `rgba(255,255,255,${activity * 2})`;
              ctx.beginPath(); ctx.arc(point.x + (other.x - point.x) * blend, point.y + (other.y - point.y) * blend, 1.3, 0, Math.PI * 2); ctx.fill();
            }
          }
        }
        const glow = .3 + .3 * Math.max(0, Math.sin(time * .001 + point.phase));
        ctx.fillStyle = `rgba(235,235,235,${glow * point.depth})`;
        ctx.beginPath(); ctx.arc(point.x, point.y, 1 + point.depth * .55, 0, Math.PI * 2); ctx.fill();
      }
    }
  };
}

export function startGraphics(onFps = () => {}) {
  const orbCanvas = document.querySelector("#orb-canvas");
  const fallbackCanvas = document.querySelector("#orb-fallback-canvas");
  const orbStage = document.querySelector("#orb-stage");
  const networkCanvas = document.querySelector("#neural-network");
  const fallbackContext = fallbackCanvas.getContext("2d", { alpha: true });
  let buffer = null;
  let gl = null;
  let program = null;
  let useFallback = false;
  try {
    gl = orbCanvas.getContext("webgl", { alpha: true, antialias: true, powerPreference: "low-power" });
    if (gl) {
      program = createProgram(gl);
      buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
      gl.useProgram(program);
      const position = gl.getAttribLocation(program, "a_position");
      gl.enableVertexAttribArray(position);
      gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    } else useFallback = true;
  } catch { gl = null; useFallback = true; }
  if (useFallback) orbStage.classList.add("fallback");

  const network = createNetwork(networkCanvas);
  let state = "DISCONNECTED";
  let level = 0;
  let targetLevel = 0;
  let profile = "balanced";
  let options = { particles:220, density:145, speed:1, fps:60, quality:1, glow:1, effects:1 };
  let reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let frame = 0;
  let frames = 0;
  let lastFrame = 0;
  let lastReport = performance.now();
  let fps = 0;
  let paused = false;
  let visibleCore = true;
  let particlesEnabled = true;
  let animationClock = 0;
  let previousTime = 0;
  let slowReports = 0;
  let lastLevelAt = 0;
  const render = time => {
    frame = requestAnimationFrame(render);
    if (document.hidden || paused) { previousTime = time; return; }
    const elapsed = previousTime ? Math.min(100, time - previousTime) : 16; previousTime = time;
    if (!reduceMotion) animationClock += elapsed;
    const visualTime = reduceMotion ? 0 : animationClock;
    if (time-lastLevelAt>300) targetLevel=0;
    const maxFps = reduceMotion ? 10 : Math.min(options.fps, profile === "economy" ? 30 : 60);
    if (time - lastFrame < 1000 / maxFps) return;
    lastFrame = time - ((time - lastFrame) % (1000 / maxFps));
    level += (targetLevel - level) * (1 - Math.exp(-elapsed / 70));
    const stateId = stateValues[state] ?? 7;
    if (gl && program && visibleCore) {
      resizeCanvas(orbCanvas, gl, options.quality);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(program);
      gl.uniform2f(gl.getUniformLocation(program, "u_resolution"), orbCanvas.width, orbCanvas.height);
      gl.uniform1f(gl.getUniformLocation(program, "u_time"), visualTime * .001 * options.speed);
      gl.uniform1f(gl.getUniformLocation(program, "u_level"), level);
      gl.uniform1f(gl.getUniformLocation(program, "u_state"), stateId);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    } else if (fallbackContext && visibleCore) {
      resizeCanvas(fallbackCanvas, fallbackContext, options.quality);
      drawOrbFallback(fallbackContext, fallbackCanvas, visualTime, level, stateId);
    }
    if (particlesEnabled && !reduceMotion) network?.draw(visualTime * options.speed, state, profile, {...options,level});
    else networkCanvas.getContext("2d")?.clearRect(0,0,networkCanvas.width,networkCanvas.height);
    frames += 1;
    if (time - lastReport >= 1000) {
      fps = Math.round(frames * 1000 / (time - lastReport));
      onFps(fps);
      if (profile === "balanced" && fps < options.fps*.65) slowReports++; else slowReports=0;
      if(slowReports>=3){options.particles=Math.max(60,Math.round(options.particles*.8));slowReports=0;}
      frames = 0;
      lastReport = time;
    }
  };
  orbCanvas?.addEventListener("webglcontextlost", event => { event.preventDefault(); gl = null; useFallback = true; orbStage.classList.add("fallback"); });
  frame = requestAnimationFrame(render);

  return {
    setCoreVisible(value) { visibleCore = Boolean(value); },
    setParticles(value) { particlesEnabled = Boolean(value); },
    setPaused(value) { paused = Boolean(value); frames = 0; lastReport = performance.now(); },
    setState(value) { state = String(value || "DISCONNECTED").toUpperCase(); if (state === "DISCONNECTED") { level = 0; targetLevel = 0; } },
    setLevel(value) { lastLevelAt=performance.now(); targetLevel = state === "DISCONNECTED" ? 0 : Math.max(0, Math.min(1, Number(value) || 0)); },
    setProfile(value) {
      profile = ["economy","balanced","immersive","accessible"].includes(value) ? value : "balanced";
      options = { particles:profile === "accessible" ? 0 : profile === "economy" ? 70 : profile === "immersive" ? 320 : 220, density:profile === "immersive" ? 180 : 145, speed:1, fps:profile === "economy" ? 30 : 60, quality:profile === "economy" ? .75 : 1, glow:profile === "immersive" ? 1.4 : 1, effects:1 };
    },
    setOptions(value) {
      const bounds = {particles:[0,340], density:[80,200], speed:[.25,2], fps:[15,60], quality:[.5,1.5], glow:[.5,1.8], effects:[.2,1.5]};
      for (const [key, [min,max]] of Object.entries(bounds)) {
        if (Number.isFinite(Number(value[key]))) options[key] = Math.max(min, Math.min(max, Number(value[key])));
      }
    },
    setReducedMotion(value) { reduceMotion = Boolean(value); },
    getFps() { return fps; },
    destroy() { cancelAnimationFrame(frame); network?.destroy(); if(gl) {if(buffer)gl.deleteBuffer(buffer);if(program)gl.deleteProgram(program);gl.getExtension("WEBGL_lose_context")?.loseContext();} }
  };
}
