import * as THREE from './vendor/three.module.js';

export const PALETTE = {
  obsidian: 0x070b16,
  slate: 0x10192e,
  steel: 0x8d99ae,
  titanium: 0xcbd5e1,
  cyan: 0x00f0ff,
  cyanDeep: 0x0077aa,
  amber: 0xffb020,
  amberDeep: 0xaa5500,
  green: 0x22f59e,
  red: 0xff3b5c,
  white: 0xffffff,
};

export function mat(color, opts = {}) {
  return new THREE.MeshStandardMaterial({
    color,
    roughness: opts.roughness ?? 0.32,
    metalness: opts.metalness ?? 0.45,
    emissive: opts.emissive ?? 0x000000,
    emissiveIntensity: opts.emissiveIntensity ?? 0,
    transparent: !!opts.transparent,
    opacity: opts.opacity ?? 1,
    side: opts.side ?? THREE.FrontSide,
    map: opts.map ?? null,
  });
}

function canvasTexture(w, h, draw) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const ctx = cv.getContext('2d');
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

export function obsidianSkyTexture() {
  return canvasTexture(64, 512, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0.0, '#040710');
    g.addColorStop(0.45, '#0b1429');
    g.addColorStop(0.75, '#132448');
    g.addColorStop(1.0, '#070c18');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
  });
}

export function radarGridTexture() {
  return canvasTexture(1024, 1024, (ctx, w, h) => {
    ctx.fillStyle = '#060a14';
    ctx.fillRect(0, 0, w, h);

    // Subtle precision coordinate grid
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.12)';
    ctx.lineWidth = 2;
    const step = 64;
    for (let i = 0; i <= w; i += step) {
      ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, h); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(w, i); ctx.stroke();
    }

    // Concentric radar rings
    const cx = w / 2, cy = h / 2;
    [130, 240, 360, 470].forEach((r, idx) => {
      ctx.strokeStyle = idx % 2 === 0 ? 'rgba(0, 240, 255, 0.32)' : 'rgba(255, 176, 32, 0.22)';
      ctx.lineWidth = idx === 3 ? 4 : 2;
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    });
  });
}

export function telemetryPanelTexture({
  stage = 'STAGE 01 // INTAKE',
  title = 'ACTIVE NOISE CONTROL',
  metricLabel = 'INCOMING NOISE',
  metricValue = '+85 dB',
  metricColor = '#ffb020',
  waveMode = 'incoming',
}) {
  return canvasTexture(1024, 576, (ctx, w, h) => {
    // Glassmorphic dark obsidian panel
    const g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, '#081022');
    g.addColorStop(1, '#0e1a36');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);

    // Glowing cyan/amber border
    ctx.strokeStyle = metricColor;
    ctx.lineWidth = 6;
    ctx.strokeRect(14, 14, w - 28, h - 28);

    // Header bar
    ctx.fillStyle = 'rgba(0, 240, 255, 0.12)';
    ctx.fillRect(28, 28, w - 56, 62);
    ctx.fillStyle = '#00f0ff';
    ctx.font = 'bold 26px monospace';
    ctx.textAlign = 'left';
    ctx.fillText(stage, 48, 68);

    ctx.fillStyle = '#94a3b8';
    ctx.textAlign = 'right';
    ctx.fillText('OBSIDIAN LAB', w - 48, 68);

    // Title
    ctx.fillStyle = '#f8fafc';
    ctx.font = 'bold 44px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(title.slice(0, 28), 48, 152);

    // Metric readout
    ctx.fillStyle = '#94a3b8';
    ctx.font = 'bold 22px monospace';
    ctx.fillText(metricLabel, 48, 224);

    ctx.fillStyle = metricColor;
    ctx.font = 'bold 74px monospace';
    ctx.fillText(metricValue, 48, 304);

    // Mini waveform graph box
    ctx.fillStyle = 'rgba(4, 8, 18, 0.85)';
    ctx.fillRect(48, 344, w - 96, 176);
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
    ctx.lineWidth = 2;
    ctx.strokeRect(48, 344, w - 96, 176);

    const midY = 432;
    ctx.strokeStyle = 'rgba(255,255,255,0.15)';
    ctx.beginPath(); ctx.moveTo(64, midY); ctx.lineTo(w - 64, midY); ctx.stroke();

    const drawWave = (color, amp, phase) => {
      ctx.strokeStyle = color;
      ctx.lineWidth = 5;
      ctx.beginPath();
      for (let x = 64; x <= w - 64; x += 6) {
        const u = (x - 64) / (w - 128);
        const y = midY + Math.sin(u * Math.PI * 6 + phase) * amp;
        if (x === 64) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    };

    if (waveMode === 'incoming') {
      drawWave('#ffb020', 54, 0);
    } else if (waveMode === 'inverted') {
      drawWave('#ffb020', 50, 0);
      drawWave('#00f0ff', 50, Math.PI);
    } else {
      drawWave('rgba(255, 176, 32, 0.35)', 44, 0);
      drawWave('rgba(0, 240, 255, 0.35)', 44, Math.PI);
      drawWave('#22f59e', 2, 0);
    }
  });
}

export function makeLabStage() {
  const g = new THREE.Group();

  const sky = new THREE.Mesh(
    new THREE.PlaneGeometry(110, 80),
    new THREE.MeshBasicMaterial({ map: obsidianSkyTexture(), toneMapped: false }),
  );
  sky.position.set(0, 6, -34);
  g.add(sky);

  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(18, 64),
    mat(0x090f1d, { roughness: 0.16, metalness: 0.72, map: radarGridTexture() }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -1.6;
  g.add(floor);

  // Glowing perimeter rings
  const ring1 = new THREE.Mesh(
    new THREE.TorusGeometry(4.2, 0.03, 12, 64),
    mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.6, roughness: 0.2 }),
  );
  ring1.rotation.x = Math.PI / 2;
  ring1.position.y = -1.56;
  g.add(ring1);

  const ring2 = new THREE.Mesh(
    new THREE.TorusGeometry(5.6, 0.025, 12, 64),
    mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.2, roughness: 0.2 }),
  );
  ring2.rotation.x = Math.PI / 2;
  ring2.position.y = -1.56;
  g.add(ring2);

  // Floating subtle lab light particles
  const motes = new THREE.Group();
  const moteMatCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 2.0 });
  const moteMatAmber = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.8 });
  const moteGeo = new THREE.SphereGeometry(0.035, 6, 6);
  for (let i = 0; i < 42; i++) {
    const ang = i * 1.37;
    const r = 2.6 + (i % 5) * 1.1;
    const m = new THREE.Mesh(moteGeo, i % 3 === 0 ? moteMatAmber : moteMatCyan);
    m.position.set(Math.cos(ang) * r, -0.8 + (i % 7) * 0.65, Math.sin(ang) * r - 2.0);
    motes.add(m);
  }
  g.add(motes);
  g.userData = { ring1, ring2, motes };
  return g;
}

export function makeHeadphones() {
  const g = new THREE.Group();
  const bodyMat = mat(0x182238, { roughness: 0.26, metalness: 0.72 });
  const padMat = mat(0x0d1220, { roughness: 0.8, metalness: 0.1 });
  const metalMat = mat(PALETTE.titanium, { roughness: 0.18, metalness: 0.9 });
  const cyanGlow = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.8, roughness: 0.2 });
  const amberGlow = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.8, roughness: 0.2 });

  // Headband arch
  const band = new THREE.Mesh(new THREE.TorusGeometry(1.15, 0.12, 16, 48, Math.PI), bodyMat);
  band.position.y = 0.45;
  g.add(band);

  const bandTrim = new THREE.Mesh(new THREE.TorusGeometry(1.25, 0.03, 10, 48, Math.PI), metalMat);
  bandTrim.position.y = 0.45;
  g.add(bandTrim);

  // Left and Right Ear Cups
  for (const side of [-1, 1]) {
    const cupGroup = new THREE.Group();
    cupGroup.position.set(side * 1.15, 0.35, 0);
    cupGroup.rotation.z = side * -0.08;

    const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.52, 0.42, 32), bodyMat);
    shell.rotation.z = Math.PI / 2;
    cupGroup.add(shell);

    const pad = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.16, 16, 32), padMat);
    pad.rotation.y = Math.PI / 2;
    pad.position.x = -side * 0.22;
    cupGroup.add(pad);

    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.48, 0.032, 12, 36),
      side < 0 ? amberGlow : cyanGlow,
    );
    ring.rotation.y = Math.PI / 2;
    ring.position.x = side * 0.22;
    cupGroup.add(ring);

    // Outer ANC Microphone capsule
    const mic = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.14, 16), metalMat);
    mic.rotation.z = Math.PI / 2;
    mic.position.set(side * 0.26, 0.24, 0.16);
    cupGroup.add(mic);

    const micLed = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 10), amberGlow);
    micLed.position.set(side * 0.33, 0.24, 0.16);
    cupGroup.add(micLed);

    g.add(cupGroup);
  }

  return g;
}

export function makeDspChip() {
  const g = new THREE.Group();
  const base = new THREE.Mesh(
    new THREE.BoxGeometry(1.4, 0.18, 1.4),
    mat(0x0b1222, { roughness: 0.22, metalness: 0.78 }),
  );
  g.add(base);

  const core = new THREE.Mesh(
    new THREE.BoxGeometry(0.75, 0.22, 0.75),
    mat(0x0b2538, { emissive: PALETTE.cyan, emissiveIntensity: 0.45, roughness: 0.2, metalness: 0.85 }),
  );
  core.position.y = 0.04;
  g.add(core);

  const ring = new THREE.Mesh(
    new THREE.BoxGeometry(0.52, 0.24, 0.52),
    mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.1, roughness: 0.2 }),
  );
  ring.position.y = 0.04;
  g.add(ring);

  const pinMat = mat(PALETTE.amber, { metalness: 0.9, roughness: 0.2, emissive: PALETTE.amber, emissiveIntensity: 0.5 });
  for (let i = -2; i <= 2; i++) {
    for (const s of [-1, 1]) {
      const px = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.06, 0.09), pinMat);
      px.position.set(s * 0.78, -0.02, i * 0.24);
      g.add(px);
      const pz = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.06, 0.18), pinMat);
      pz.position.set(i * 0.24, -0.02, s * 0.78);
      g.add(pz);
    }
  }
  return g;
}

export function makeWaveCollisionRig(count = 26) {
  const g = new THREE.Group();
  const amberMat = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.5, roughness: 0.2 });
  const cyanMat = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.5, roughness: 0.2 });
  const greenMat = mat(PALETTE.green, { emissive: PALETTE.green, emissiveIntensity: 1.8, roughness: 0.15 });

  const amberBars = [];
  const cyanBars = [];
  const sumBars = [];
  const barGeo = new THREE.BoxGeometry(0.14, 1.0, 0.14);

  for (let i = 0; i < count; i++) {
    const x = (i - (count - 1) / 2) * 0.24;
    const bA = new THREE.Mesh(barGeo, amberMat);
    bA.position.set(x, 0.4, -0.45);
    g.add(bA); amberBars.push(bA);

    const bC = new THREE.Mesh(barGeo, cyanMat);
    bC.position.set(x, 0.4, 0.45);
    g.add(bC); cyanBars.push(bC);

    const bS = new THREE.Mesh(barGeo, greenMat);
    bS.position.set(x, -0.55, 0);
    g.add(bS); sumBars.push(bS);
  }

  g.userData = { amberBars, cyanBars, sumBars };
  return g;
}

export function makeHologramCore() {
  const g = new THREE.Group();
  const shell = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.85, 2),
    mat(PALETTE.cyan, { transparent: true, opacity: 0.24, emissive: PALETTE.cyan, emissiveIntensity: 0.6, roughness: 0.15 }),
  );
  g.add(shell);

  const inner = new THREE.Mesh(
    new THREE.SphereGeometry(0.45, 24, 24),
    mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.5, roughness: 0.2 }),
  );
  g.add(inner);

  const gyro1 = new THREE.Mesh(
    new THREE.TorusGeometry(1.15, 0.035, 14, 48),
    mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.6 }),
  );
  const gyro2 = new THREE.Mesh(
    new THREE.TorusGeometry(1.38, 0.03, 14, 48),
    mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.4 }),
  );
  gyro2.rotation.x = Math.PI / 3;
  g.add(gyro1, gyro2);
  g.userData = { shell, inner, gyro1, gyro2 };
  return g;
}

export function makeTelemetryScreen(width = 3.2, height = 1.8) {
  const g = new THREE.Group();
  const bezel = new THREE.Mesh(
    new THREE.BoxGeometry(width + 0.14, height + 0.14, 0.08),
    mat(0x0c1324, { roughness: 0.25, metalness: 0.7 }),
  );
  g.add(bezel);
  const screenMat = new THREE.MeshBasicMaterial({
    map: telemetryPanelTexture({}),
    toneMapped: false,
  });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(width, height), screenMat);
  screen.position.z = 0.05;
  g.add(screen);
  g.userData = { screen, screenMat };
  return g;
}

export function makeAircraft() {
  const g = new THREE.Group();
  const bodyMat = mat(0xf1f5f9, { roughness: 0.22, metalness: 0.45 });
  const wingMat = mat(0xcbd5e1, { roughness: 0.28, metalness: 0.55 });
  const accentMat = mat(0x0284c7, { roughness: 0.30, metalness: 0.4, emissive: 0x004477, emissiveIntensity: 0.35 });
  const glowCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.5, roughness: 0.2 });
  const glowAmber = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.4, roughness: 0.2 });

  const fuse = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.24, 2.5, 24), bodyMat);
  fuse.rotation.z = Math.PI / 2;
  g.add(fuse);

  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.65, 24), bodyMat);
  nose.rotation.z = -Math.PI / 2;
  nose.position.x = 1.57;
  g.add(nose);

  const cockpit = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.16, 0.28), glowCyan);
  cockpit.position.set(1.12, 0.19, 0);
  cockpit.rotation.z = -0.25;
  g.add(cockpit);

  const wingGeo = new THREE.BoxGeometry(0.68, 0.05, 2.95);
  const wings = new THREE.Mesh(wingGeo, wingMat);
  wings.position.set(0.08, -0.05, 0);
  g.add(wings);

  for (const s of [-1, 1]) {
    const tip = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.22, 0.05), glowCyan);
    tip.position.set(-0.08, 0.06, s * 1.46);
    g.add(tip);

    const eng = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.11, 0.54, 18), accentMat);
    eng.rotation.z = Math.PI / 2;
    eng.position.set(0.22, -0.17, s * 0.65);
    g.add(eng);

    const intake = new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.02, 10, 24), glowAmber);
    intake.rotation.y = Math.PI / 2;
    intake.position.set(0.49, -0.17, s * 0.65);
    g.add(intake);
  }

  const vTail = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.56, 0.05), accentMat);
  vTail.position.set(-1.05, 0.34, 0);
  vTail.rotation.z = 0.25;
  g.add(vTail);

  const hTail = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.04, 1.05), wingMat);
  hTail.position.set(-1.12, 0.08, 0);
  g.add(hTail);

  g.rotation.y = -0.55;
  return g;
}

export function makePressureChamber() {
  const g = new THREE.Group();
  const metalMat = mat(PALETTE.titanium, { roughness: 0.25, metalness: 0.85 });
  const glassMat = mat(PALETTE.cyan, { transparent: true, opacity: 0.24, emissive: PALETTE.cyan, emissiveIntensity: 0.3, roughness: 0.12 });
  const ringAmber = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.3 });
  const sphereAmber = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.5, roughness: 0.2 });
  const sphereCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.5, roughness: 0.2 });

  const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.88, 0.88, 1.85, 32, 1, true), glassMat);
  shell.rotation.z = Math.PI / 2;
  g.add(shell);

  for (const sx of [-0.95, 0.95]) {
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 0.92, 0.14, 32), metalMat);
    cap.rotation.z = Math.PI / 2;
    cap.position.x = sx;
    g.add(cap);

    const clamp = new THREE.Mesh(new THREE.TorusGeometry(0.94, 0.04, 12, 36), ringAmber);
    clamp.rotation.y = Math.PI / 2;
    clamp.position.x = sx * 0.72;
    g.add(clamp);
  }

  const divider = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, 0.05, 32), mat(PALETTE.cyan, { transparent: true, opacity: 0.55, emissive: PALETTE.cyan, emissiveIntensity: 0.8 }));
  divider.rotation.z = Math.PI / 2;
  g.add(divider);

  const particles = [];
  for (let i = 0; i < 10; i++) {
    const isLeft = i < 5;
    const sp = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 14), isLeft ? sphereAmber : sphereCyan);
    const baseX = isLeft ? -0.45 + (i % 3) * 0.14 : 0.45 - (i % 3) * 0.14;
    const baseY = ((i % 5) - 2) * 0.22;
    const baseZ = ((i % 2) === 0 ? 1 : -1) * 0.24;
    sp.position.set(baseX, baseY, baseZ);
    sp.userData = { baseX, baseY, phase: i * 0.9, isLeft };
    g.add(sp);
    particles.push(sp);
  }
  g.userData = { divider, particles };
  return g;
}

export function makeEqualizationValve() {
  const g = new THREE.Group();
  const housingMat = mat(PALETTE.titanium, { roughness: 0.24, metalness: 0.88 });
  const glowCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.4, roughness: 0.2 });
  const glowGreen = mat(PALETTE.green, { emissive: PALETTE.green, emissiveIntensity: 1.4, roughness: 0.2 });

  const duct = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.76, 1.4, 32, 1, true), mat(0x0c1a30, { transparent: true, opacity: 0.48, side: THREE.DoubleSide }));
  duct.rotation.z = Math.PI / 2;
  g.add(duct);

  for (const sx of [-0.65, 0.65]) {
    const flange = new THREE.Mesh(new THREE.TorusGeometry(0.78, 0.07, 14, 36), housingMat);
    flange.rotation.y = Math.PI / 2;
    flange.position.x = sx;
    g.add(flange);
  }

  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.66, 0.06, 32), glowCyan);
  disc.rotation.z = Math.PI / 2;
  g.add(disc);

  const flowRing = new THREE.Mesh(new THREE.TorusGeometry(0.45, 0.035, 12, 36), glowGreen);
  flowRing.rotation.y = Math.PI / 2;
  g.add(flowRing);

  const flowParticles = [];
  for (let i = 0; i < 10; i++) {
    const sp = new THREE.Mesh(new THREE.SphereGeometry(0.085, 12, 12), i % 2 === 0 ? glowGreen : glowCyan);
    const py = ((i % 5) - 2) * 0.16;
    const pz = ((i % 2) === 0 ? 1 : -1) * 0.18;
    sp.position.set(-1.2 + i * 0.25, py, pz);
    sp.userData = { py, pz, phase: i * 0.32 };
    g.add(sp);
    flowParticles.push(sp);
  }

  g.userData = { disc, flowRing, flowParticles };
  return g;
}

export function makeCompoundFromBlueprint(bp) {
  const g = new THREE.Group();
  (bp.parts || []).forEach((p) => {
    let geo;
    if (p.shape === 'cylinder') geo = new THREE.CylinderGeometry(0.5, 0.5, 1.0, 24);
    else if (p.shape === 'sphere') geo = new THREE.SphereGeometry(0.55, 22, 18);
    else if (p.shape === 'torus') geo = new THREE.TorusGeometry(0.65, 0.05, 14, 42);
    else if (p.shape === 'cone') geo = new THREE.ConeGeometry(0.55, 1.0, 20);
    else if (p.shape === 'icosahedron') geo = new THREE.IcosahedronGeometry(0.58, 1);
    else geo = new THREE.BoxGeometry(1.0, 1.0, 1.0);

    const mesh = new THREE.Mesh(
      geo,
      mat(p.color || PALETTE.titanium, {
        roughness: p.roughness ?? 0.3,
        metalness: p.metallic ?? 0.6,
        emissive: p.emissive || 0x000000,
        emissiveIntensity: p.emissive_intensity ?? 0,
      }),
    );
    if (p.pos) mesh.position.set(...p.pos);
    if (p.scale) mesh.scale.set(...p.scale);
    if (p.rot) mesh.rotation.set(...p.rot);
    g.add(mesh);
  });
  return g;
}

export function makeComputer() {
  const g = new THREE.Group();
  const bodyMat = mat(PALETTE.slate, { roughness: 0.28, metalness: 0.78 });
  const trimMat = mat(PALETTE.titanium, { roughness: 0.25, metalness: 0.85 });
  const screenMat = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 0.75, roughness: 0.15 });
  const amberGlow = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.4 });

  // Widescreen Monitor
  const bezel = new THREE.Mesh(new THREE.BoxGeometry(1.75, 1.02, 0.08), bodyMat);
  bezel.position.set(0, 0.62, -0.35);
  g.add(bezel);
  const display = new THREE.Mesh(new THREE.PlaneGeometry(1.62, 0.88), screenMat);
  display.position.set(0, 0.62, -0.305);
  g.add(display);

  // Monitor Stand & Foot
  const neck = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.45, 0.10), trimMat);
  neck.position.set(0, 0.22, -0.40);
  g.add(neck);
  const foot = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.04, 0.34), trimMat);
  foot.position.set(0, 0.02, -0.35);
  g.add(foot);

  // Desktop PC Tower on Right
  const tower = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.96, 0.82), bodyMat);
  tower.position.set(1.22, 0.48, -0.22);
  g.add(tower);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.78, 0.04), amberGlow);
  strip.position.set(1.00, 0.48, 0.20);
  g.add(strip);
  return g;
}

export function makeMouse() {
  const g = new THREE.Group();
  const shellMat = mat(PALETTE.slate, { roughness: 0.24, metalness: 0.65 });
  const glowCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.5 });
  const body = new THREE.Mesh(new THREE.SphereGeometry(0.22, 20, 14), shellMat);
  body.scale.set(0.85, 0.55, 1.35);
  body.position.y = 0.07;
  g.add(body);
  const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.05, 14), glowCyan);
  wheel.rotation.z = Math.PI / 2;
  wheel.position.set(0, 0.13, -0.10);
  g.add(wheel);
  // Attached USB cable routing toward the computer
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.95, 10), glowCyan);
  cable.rotation.x = Math.PI / 2;
  cable.position.set(0, 0.03, -0.68);
  g.add(cable);
  return g;
}

export function makeKeyboard() {
  const g = new THREE.Group();
  const base = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.06, 0.42), mat(PALETTE.slate, { metalness: 0.7 }));
  base.position.y = 0.03;
  g.add(base);
  const keys = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.03, 0.34), mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 0.6 }));
  keys.position.y = 0.065;
  g.add(keys);
  return g;
}

export function makeDeskSurface() {
  const g = new THREE.Group();
  const top = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.12, 2.2), mat(0x111c33, { roughness: 0.35, metalness: 0.45 }));
  top.position.y = -0.06;
  g.add(top);
  const edge = new THREE.Mesh(new THREE.BoxGeometry(4.42, 0.03, 2.22), mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 0.55 }));
  edge.position.y = -0.02;
  g.add(edge);
  return g;
}

export function makeSkyClouds() {
  const g = new THREE.Group();
  const cloudMat = mat(0xdbeafe, { roughness: 0.85, metalness: 0.0, emissive: 0x1e3a8a, emissiveIntensity: 0.45 });
  const skyBand = new THREE.Mesh(
    new THREE.SphereGeometry(22, 24, 16),
    mat(0x13386b, { side: THREE.BackSide, emissive: 0x0b254a, emissiveIntensity: 0.9, roughness: 1.0 }),
  );
  g.add(skyBand);

  const cloudOffsets = [
    [-2.4, 1.35, -3.5, 1.1], [2.2, 1.55, -4.0, 1.25], [-1.8, -0.95, -2.6, 1.0],
    [1.9, -1.15, -3.0, 1.15], [0.0, -1.35, -3.8, 1.4],
  ];
  const puffs = [];
  cloudOffsets.forEach(([cx, cy, cz, sc], idx) => {
    const cluster = new THREE.Group();
    cluster.position.set(cx, cy, cz);
    for (let k = 0; k < 3; k++) {
      const puff = new THREE.Mesh(new THREE.SphereGeometry(0.42 * sc, 14, 12), cloudMat);
      puff.position.set((k - 1) * 0.38 * sc, (k === 1 ? 0.12 : 0.0), 0);
      puff.scale.set(1.3, 0.65, 0.9);
      cluster.add(puff);
    }
    cluster.userData = { baseX: cx, speed: 0.25 + idx * 0.06 };
    g.add(cluster);
    puffs.push(cluster);
  });
  g.userData = { clouds: puffs };
  return g;
}

export function makeRunwayGround() {
  const g = new THREE.Group();
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(22, 24, 16),
    mat(0x164178, { side: THREE.BackSide, emissive: 0x0d2852, emissiveIntensity: 0.85 }),
  );
  g.add(sky);
  const tarmac = new THREE.Mesh(new THREE.BoxGeometry(12, 0.16, 14), mat(0x1b2232, { roughness: 0.85, metalness: 0.1 }));
  tarmac.position.y = -0.52;
  g.add(tarmac);
  const stripeMat = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.3 });
  for (let i = -3; i <= 3; i++) {
    const dash = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.02, 0.75), stripeMat);
    dash.position.set(0, -0.43, i * 1.4);
    g.add(dash);
  }
  return g;
}

export function makeManifoldDucts() {
  const g = new THREE.Group();
  const pipeMat = mat(PALETTE.titanium, { roughness: 0.25, metalness: 0.85 });
  const ringGlow = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.2 });
  for (const sx of [-1.25, 1.25]) {
    const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 1.20, 24), pipeMat);
    pipe.rotation.z = Math.PI / 2;
    pipe.position.x = sx;
    g.add(pipe);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.04, 12, 28), ringGlow);
    ring.rotation.y = Math.PI / 2;
    ring.position.x = sx * 0.72;
    g.add(ring);
  }
  return g;
}

export function makeSupportPedestal() {
  const g = new THREE.Group();
  const base = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.28, 0.22, 32), mat(PALETTE.slate, { metalness: 0.75, roughness: 0.3 }));
  base.position.y = -0.62;
  g.add(base);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(1.18, 0.03, 12, 48), mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.2 }));
  ring.rotation.x = Math.PI / 2;
  ring.position.y = -0.52;
  g.add(ring);
  return g;
}

export function makeSubmarine() {
  const g = new THREE.Group();
  const hullMat = mat(0x1e293b, { roughness: 0.32, metalness: 0.75 });
  const trimAmber = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.2 });
  const glowCyan = mat(PALETTE.cyan, { emissive: PALETTE.cyan, emissiveIntensity: 1.4 });

  const hull = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.34, 2.35, 28), hullMat);
  hull.rotation.z = Math.PI / 2;
  g.add(hull);
  for (const sx of [-1.18, 1.18]) {
    const cap = new THREE.Mesh(new THREE.SphereGeometry(sx > 0 ? 0.38 : 0.34, 20, 16), hullMat);
    cap.position.x = sx;
    cap.scale.x = 1.25;
    g.add(cap);
  }
  const tower = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.48, 0.24), hullMat);
  tower.position.set(0.25, 0.45, 0);
  g.add(tower);
  const periscope = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.42, 12), trimAmber);
  periscope.position.set(0.32, 0.78, 0);
  g.add(periscope);
  const view = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.14, 0.28), glowCyan);
  view.position.set(0.45, 0.48, 0);
  g.add(view);
  const prop = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.56, 0.12), trimAmber);
  prop.position.set(-1.55, 0, 0);
  g.add(prop);
  g.userData = { prop };
  g.rotation.y = -0.45;
  return g;
}

export function makeOceanWater() {
  const g = new THREE.Group();
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(22, 24, 16),
    mat(0x032b4d, { side: THREE.BackSide, emissive: 0x021f3d, emissiveIntensity: 0.95, roughness: 0.9 }),
  );
  g.add(dome);

  const surface = new THREE.Mesh(
    new THREE.PlaneGeometry(18, 18),
    mat(0x0ea5e9, { transparent: true, opacity: 0.35, emissive: 0x0284c7, emissiveIntensity: 0.5, side: THREE.DoubleSide }),
  );
  surface.rotation.x = Math.PI / 2;
  surface.position.y = 1.95;
  g.add(surface);

  const floor = new THREE.Mesh(new THREE.BoxGeometry(16, 0.2, 16), mat(0x0a1c2e, { roughness: 0.95 }));
  floor.position.y = -1.65;
  g.add(floor);

  const bubbleMat = mat(0xbae6fd, { transparent: true, opacity: 0.7, emissive: PALETTE.cyan, emissiveIntensity: 0.9 });
  const bubbles = [];
  for (let i = 0; i < 16; i++) {
    const b = new THREE.Mesh(new THREE.SphereGeometry(0.055 + (i % 3) * 0.025, 10, 10), bubbleMat);
    const bx = ((i % 5) - 2) * 0.85;
    const by = -1.2 + (i % 6) * 0.48;
    const bz = ((i % 3) - 1) * 0.9;
    b.position.set(bx, by, bz);
    b.userData = { baseX: bx, baseY: by, speed: 0.4 + (i % 4) * 0.15 };
    g.add(b);
    bubbles.push(b);
  }
  g.userData = { isOceanWater: true, bubbles };
  return g;
}

export function makeRoadGround() {
  const g = new THREE.Group();
  const road = new THREE.Mesh(new THREE.BoxGeometry(10, 0.14, 14), mat(0x181c26, { roughness: 0.85 }));
  road.position.y = -0.52;
  g.add(road);
  const stripeMat = mat(PALETTE.amber, { emissive: PALETTE.amber, emissiveIntensity: 1.2 });
  for (let i = -3; i <= 3; i++) {
    const dash = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.02, 0.8), stripeMat);
    dash.position.set(0, -0.44, i * 1.45);
    g.add(dash);
  }
  return g;
}
