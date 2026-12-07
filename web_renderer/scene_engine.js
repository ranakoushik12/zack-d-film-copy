import * as THREE from './vendor/three.module.js';
import {
  PALETTE, mat, makeLabStage, makeHeadphones, makeDspChip,
  makeWaveCollisionRig, makeHologramCore, makeTelemetryScreen, telemetryPanelTexture,
  makeAircraft, makePressureChamber, makeEqualizationValve, makeCompoundFromBlueprint,
  makeComputer, makeMouse, makeKeyboard, makeDeskSurface, makeSkyClouds,
  makeRunwayGround, makeManifoldDucts, makeSupportPedestal,
  makeSubmarine, makeOceanWater, makeRoadGround,
} from './geometry.js';

const canvas = document.getElementById('view');
const hudBadge = document.getElementById('hud-badge');
const hudMetric = document.getElementById('hud-metric');

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, 9 / 16, 0.1, 200);

export function initViewport(width, height) {
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
}
initViewport(720, 1280);

// Signature Obsidian Lab 3-Point Rim Lighting (Electric Cyan + Warm Amber + Overhead White)
scene.add(new THREE.HemisphereLight(0xd8f3ff, 0x090d1a, 1.4));
const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(4, 9, 7); scene.add(keyLight);
const cyanRim = new THREE.DirectionalLight(0x00f0ff, 2.6);
cyanRim.position.set(-6, 3, -4); scene.add(cyanRim);
const amberRim = new THREE.DirectionalLight(0xffb020, 2.2);
amberRim.position.set(6, 2, -3); scene.add(amberRim);

const labStage = makeLabStage();
scene.add(labStage);

// Hero Diorama Assemblies
const acousticGroup = new THREE.Group();
scene.add(acousticGroup);
const headphones = makeHeadphones();
headphones.position.set(0, 0.4, 0);
acousticGroup.add(headphones);

const dspChip = makeDspChip();
dspChip.position.set(0, -0.75, 1.2);
acousticGroup.add(dspChip);

const waveRig = makeWaveCollisionRig(26);
waveRig.position.set(0, -0.05, 0.4);
acousticGroup.add(waveRig);

const holoGroup = new THREE.Group();
scene.add(holoGroup);
const holoCore = makeHologramCore();
holoCore.position.set(0, 0.25, 0);
holoGroup.add(holoCore);

// Dynamic Script-Object Diorama Registry (populated from scene_timings.json object_blueprints)
const dynamicObjectGroup = new THREE.Group();
dynamicObjectGroup.position.set(0, 0.25, 0);
scene.add(dynamicObjectGroup);
let builtObjectNodes = [];

function buildSceneObjectsFromTimings(timings) {
  while (dynamicObjectGroup.children.length > 0) {
    dynamicObjectGroup.remove(dynamicObjectGroup.children[0]);
  }
  builtObjectNodes = [];
  const scenes = timings.scenes || [];
  scenes.forEach((sc, sIdx) => {
    const bps = sc.object_blueprints || [];
    const ctxProps = sc.context_props || [];
    const holder = new THREE.Group();
    holder.visible = false;

    // 1. Mount validated contextual environments (sky/clouds, runway ground, desk, ducts, pedestal)
    const skyClouds = [];
    if (ctxProps.includes('sky_backdrop')) {
      const sky = makeSkyClouds();
      sky.userData.isSkyClouds = true;
      holder.add(sky);
      skyClouds.push(sky);
    } else if (ctxProps.includes('runway_ground')) {
      const rw = makeRunwayGround();
      rw.userData.animType = 'grounded_static';
      holder.add(rw);
    }
    if (ctxProps.includes('ocean_water') || ctxProps.includes('ocean_surface')) {
      const ow = makeOceanWater();
      ow.userData.animType = 'grounded_static';
      holder.add(ow);
    }
    if (ctxProps.includes('road_ground')) {
      const rd = makeRoadGround();
      rd.userData.animType = 'grounded_static';
      holder.add(rd);
    }
    if (ctxProps.includes('desk_surface')) {
      const desk = makeDeskSurface();
      desk.position.set(0, -0.45, 0);
      desk.userData.animType = 'grounded_static';
      holder.add(desk);
    }
    if (ctxProps.includes('manifold_ducts')) {
      const ducts = makeManifoldDucts();
      ducts.userData.animType = 'grounded_static';
      holder.add(ducts);
    }
    if (ctxProps.includes('support_pedestal')) {
      const ped = makeSupportPedestal();
      ped.userData.animType = 'grounded_static';
      holder.add(ped);
    }

    // 2. Mount validated 3D objects & attach desk peripherals cleanly to generated computer
    const hasComputer = bps.some((b) => b.object_id === 'computer');
    bps.forEach((bp, oIdx) => {
      const oid = bp.object_id || '';
      let mesh = null;
      if (oid === 'aircraft') mesh = makeAircraft();
      else if (oid === 'submarine' || oid === 'ship') mesh = makeSubmarine();
      else if (oid === 'pressure_chamber') mesh = makePressureChamber();
      else if (oid === 'equalization_valve') mesh = makeEqualizationValve();
      else if (oid === 'headphones') mesh = makeHeadphones();
      else if (oid === 'mouse') mesh = makeMouse();
      else if (oid === 'keyboard') mesh = makeKeyboard();
      else if (oid === 'computer') mesh = makeComputer();
      else if (oid === 'dsp_chip') mesh = makeDspChip();
      else if (oid === 'sound_wave') mesh = makeWaveCollisionRig(22);
      else mesh = makeCompoundFromBlueprint(bp);

      if (mesh) {
        if (hasComputer && oid === 'computer') {
          mesh.position.set(0, -0.45, -0.2);
          mesh.scale.multiplyScalar(0.92);
        } else if (hasComputer && (oid === 'mouse' || oid === 'keyboard' || oid === 'headphones')) {
          mesh.position.set(oid === 'mouse' ? 0.85 : (oid === 'headphones' ? -0.95 : -0.1), -0.42, 0.52);
          if (oid === 'headphones') mesh.scale.multiplyScalar(0.55);
        } else if (bps.length > 1) {
          const offset = (oIdx - (bps.length - 1) / 2) * 1.55;
          mesh.position.x += offset;
          mesh.scale.multiplyScalar(0.75);
        }
        if (bp.placement === 'sky' && bp.altitude_y) {
          mesh.position.y += Number(bp.altitude_y) * 0.45;
        } else if (bp.placement === 'ground') {
          mesh.position.y = -0.22;
        }
        mesh.userData.animType = bp.animation || 'orbit_bob';
        holder.add(mesh);
      }
    });
    holder.userData.skyClouds = skyClouds;
    holder.userData.hasOutdoorBackdrop = ctxProps.some((cp) =>
      ['sky_backdrop', 'runway_ground', 'ocean_water', 'ocean_surface', 'road_ground'].includes(cp),
    );
    dynamicObjectGroup.add(holder);
    builtObjectNodes[sIdx] = holder;
  });
}

// Glassmorphic 3D Telemetry Screen (hidden by default to keep scene clean unless acoustic_wave)
const telemetryScreen = makeTelemetryScreen(2.7, 1.52);
telemetryScreen.position.set(0, 1.92, -2.2);
telemetryScreen.visible = false;
scene.add(telemetryScreen);

const panelCache = new Map();
function setScreenState(opts) {
  const key = JSON.stringify(opts);
  if (!panelCache.has(key)) {
    panelCache.set(key, telemetryPanelTexture(opts));
  }
  const m = telemetryScreen.userData.screenMat;
  m.map = panelCache.get(key);
  m.needsUpdate = true;
}

let SHOTS = [];
let DURATION = 14.0;
let ACTIVE_MODE = 'acoustic_wave';

function buildDynamicShots(timings) {
  const scenes = timings.scenes || [];
  DURATION = Number(timings.total_video_duration_sec || timings.total_audio_duration_sec || 14.0);
  const firstPreset = scenes[0]?.visual_preset || 'hologram_lab';
  const allText = scenes.map((s) => s.narration || '').join(' ');
  ACTIVE_MODE = (firstPreset === 'acoustic_wave' || /headphone|noise|sound|wave/i.test(allText))
    ? 'acoustic_wave'
    : 'hologram_lab';

  const subShots = [];
  scenes.forEach((sc, idx) => {
    const start = Number(sc.start_sec);
    const end = Number(sc.end_sec);
    const span = Math.max(0.6, end - start);
    const t1 = start + span * 0.34;
    const t2 = start + span * 0.68;

    if (ACTIVE_MODE === 'acoustic_wave') {
      if (idx === 0) {
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: start, dur: t1 - start, shot: 'hero_wide', wavePhase: 'incoming', stage: 'STAGE 01 // INTAKE', title: 'NOISE CANCELLING', label: 'OUTSIDE NOISE', val: '+85 dB', col: '#ffb020', hud: 'NOISE IN: +85 dB' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t1, dur: t2 - t1, shot: 'mic_zoom', wavePhase: 'incoming', stage: 'STAGE 01 // SENSOR', title: 'MICROPHONE ARRAY', label: 'AMPLITUDE', val: '1,200 Hz', col: '#ffb020', hud: 'MIC SAMPLING...' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t2, dur: end - t2, shot: 'wave_amber', wavePhase: 'incoming', stage: 'STAGE 01 // WAVE', title: 'SOUND PRESSURE', label: 'PEAK ENERGY', val: '+85 dB', col: '#ffb020', hud: 'WAVE CAPTURED' });
      } else if (idx === scenes.length - 1) {
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: start, dur: t1 - start, shot: 'collision_track', wavePhase: 'collide', stage: 'STAGE 03 // COLLISION', title: 'PHASE INTERFERENCE', label: 'DELTA WAVE', val: '±0.00', col: '#00f0ff', hud: 'PHASE COLLISION' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t1, dur: t2 - t1, shot: 'flatline_macro', wavePhase: 'cancelled', stage: 'STAGE 03 // ZEROED', title: 'DESTRUCTIVE CANCEL', label: 'NET OUTPUT', val: '0 dB', col: '#22f59e', hud: '0 dB // SILENCE' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t2, dur: end - t2, shot: 'hero_pullback', wavePhase: 'cancelled', stage: 'STAGE 03 // PROOF', title: 'ACTIVE SILENCE', label: 'REDUCTION', val: '-99%', col: '#22f59e', hud: 'CANCELLED (-99%)' });
      } else {
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: start, dur: t1 - start, shot: 'mic_zoom', wavePhase: 'incoming', stage: 'STAGE 02 // CAPTURE', title: 'OUTER MICROPHONE', label: 'LATENCY', val: '0.02 ms', col: '#00f0ff', hud: 'LATENCY: 0.02 ms' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t1, dur: t2 - t1, shot: 'dsp_closeup', wavePhase: 'inverted', stage: 'STAGE 02 // INVERSION', title: 'DSP INVERTER CHIP', label: 'ANTI-WAVE', val: '-85 dB', col: '#00f0ff', hud: 'ANTI-WAVE: -85 dB' });
        subShots.push({ sceneIdx: idx, hasObjects: (sc.object_blueprints || []).length > 0, t: t2, dur: end - t2, shot: 'wave_dual', wavePhase: 'inverted', stage: 'STAGE 02 // MIRROR', title: 'INVERTED POLARITY', label: 'PHASE SHIFT', val: '180°', col: '#00f0ff', hud: '180° PHASE FLIP' });
      }
    } else {
      const stageTag = `STAGE 0${idx + 1} // LAB`;
      const metric = sc.prop_label || `STEP ${idx + 1}`;
      const bps = sc.object_blueprints || [];
      const hasObjects = bps.length > 0;
      const isWide = bps.some((b) =>
        ['aircraft', 'submarine', 'ship', 'car', 'pressure_chamber', 'equalization_valve', 'computer'].includes(b.object_id),
      );
      if (hasObjects) {
        // Single continuous smooth shot per scene so 3D object animations never reset mid-sentence
        subShots.push({
          sceneIdx: idx,
          hasObjects,
          t: start,
          dur: Math.max(0.6, end - start),
          shot: isWide ? 'wide_orbit' : 'hero_wide',
          stage: stageTag,
          title: metric,
          label: 'TELEMETRY',
          val: metric,
          col: idx === scenes.length - 1 ? '#22f59e' : '#00f0ff',
          hud: metric,
          wavePhase: idx === scenes.length - 1 ? 'cancelled' : 'incoming',
        });
      } else {
        subShots.push({ sceneIdx: idx, hasObjects, t: start, dur: t1 - start, shot: 'hero_wide', stage: stageTag, title: (sc.role || 'MECHANISM').toUpperCase(), label: 'TELEMETRY', val: metric, col: '#00f0ff', hud: metric, wavePhase: idx === scenes.length - 1 ? 'cancelled' : 'incoming' });
        subShots.push({ sceneIdx: idx, hasObjects, t: t1, dur: t2 - t1, shot: 'dsp_closeup', stage: stageTag, title: metric, label: 'SIGNAL', val: idx === scenes.length - 1 ? 'LOCKED' : 'ACTIVE', col: '#ffb020', hud: metric, wavePhase: 'inverted' });
        subShots.push({ sceneIdx: idx, hasObjects, t: t2, dur: end - t2, shot: 'hero_pullback', stage: stageTag, title: metric, label: 'VERIFIED', val: '100%', col: '#22f59e', hud: metric, wavePhase: 'cancelled' });
      }
    }
  });
  SHOTS = subShots;
}

const tmpLook = new THREE.Vector3();
function lerp(a, b, k) { return a + (b - a) * Math.min(1, Math.max(0, k)); }

function placeCamera(shot, local) {
  const k = Math.min(1, local / Math.max(0.01, shot.dur || 1));
  let p, look;
  switch (shot.shot) {
    case 'wide_orbit':
      // Wide tracking angle so full wingspan / vessel / manifold assembly fits cleanly in 9:16
      p = [lerp(-3.2, 2.9, k), lerp(1.85, 1.25, k), lerp(10.6, 9.5, k)];
      look = [0, 0.22, 0.0];
      break;
    case 'hero_wide':
      p = [lerp(-1.4, 1.1, k), lerp(1.2, 1.4, k), lerp(6.8, 5.6, k)];
      look = [0, 0.22, 0.0];
      break;
    case 'mic_zoom':
      p = [lerp(-2.8, -1.9, k), lerp(0.85, 0.55, k), lerp(2.8, 2.0, k)];
      look = [-1.15, 0.45, 0.1];
      break;
    case 'wave_amber':
      p = [lerp(-1.8, 1.8, k), 0.75, 3.8];
      look = [0, 0.1, 0.2];
      break;
    case 'dsp_closeup':
      p = [lerp(2.2, -1.3, k), lerp(0.85, 0.5, k), lerp(4.6, 3.8, k)];
      look = [0, 0.18, 0.15];
      break;
    case 'wave_dual':
      p = [lerp(1.9, -1.4, k), 0.95, 4.4];
      look = [0, 0.2, 0.2];
      break;
    case 'collision_track':
      p = [0, lerp(1.2, 0.65, k), lerp(5.0, 3.8, k)];
      look = [0, 0.25, 0.0];
      break;
    case 'flatline_macro':
      p = [lerp(-0.6, 0.6, k), 0.75, lerp(4.6, 3.9, k)];
      look = [0, 0.4, -0.5];
      break;
    case 'hero_pullback':
    default:
      p = [lerp(1.2, -0.6, k), lerp(1.0, 1.35, k), lerp(4.6, 5.9, k)];
      look = [0, 0.22, 0.0];
      break;
  }
  camera.position.set(...p);
  tmpLook.set(...look);
  camera.lookAt(tmpLook);
}

function updateLab(shot, local, t) {
  const isAcoustic = ACTIVE_MODE === 'acoustic_wave';
  const useDynamicObjs = !isAcoustic && !!shot.hasObjects && builtObjectNodes.length > 0;
  const activeHolder = useDynamicObjs ? builtObjectNodes[shot.sceneIdx] : null;
  const hideFloor = !!(activeHolder && activeHolder.userData.hasOutdoorBackdrop);
  const k = Math.min(1, local / Math.max(0.01, shot.dur || 1));

  acousticGroup.visible = isAcoustic;
  holoGroup.visible = !isAcoustic && !useDynamicObjs;
  dynamicObjectGroup.visible = useDynamicObjs;
  telemetryScreen.visible = false;
  labStage.visible = !hideFloor;

  if (useDynamicObjs) {
    builtObjectNodes.forEach((holder, hIdx) => {
      holder.visible = (hIdx === shot.sceneIdx);
      if (!holder.visible) return;
      holder.children.forEach((obj) => {
        if (obj.userData.isSkyClouds && obj.userData.clouds) {
          obj.userData.clouds.forEach((cl) => {
            cl.position.x = cl.userData.baseX - ((t * cl.userData.speed) % 4.0) + 1.4;
          });
          return;
        }
        if (obj.userData.isOceanWater && obj.userData.bubbles) {
          obj.userData.bubbles.forEach((b) => {
            b.position.y = -1.2 + ((b.userData.baseY + 1.2 + t * b.userData.speed) % 2.8);
          });
          return;
        }
        const at = obj.userData.animType || 'orbit_bob';
        if (at === 'climb_pitch') {
          obj.position.y = lerp(-0.15, 0.55, k) + Math.sin(t * 2.2) * 0.08;
          obj.rotation.z = 0.18 + Math.sin(t * 1.5) * 0.04;
          obj.rotation.y = -0.45 + Math.sin(t * 0.8) * 0.14;
        } else if (at === 'sub_glide') {
          obj.position.y = Math.sin(t * 1.6) * 0.12;
          if (obj.userData.prop) obj.userData.prop.rotation.x = t * 9.0;
        } else if (at === 'grounded_slide') {
          obj.position.z = 0.52 + Math.sin(t * 2.4) * 0.06;
        } else if (at === 'grounded_static') {
          // Stay firmly grounded on desk/runway surface
        } else if (at === 'pressure_pulse') {
          const { particles, divider } = obj.userData;
          if (divider) {
            const bulge = 1.0 + 0.24 * (0.5 + 0.5 * Math.sin(t * 4.5));
            divider.scale.set(1.0, bulge, bulge);
            divider.position.x = 0.22 * (0.5 + 0.5 * Math.sin(t * 4.5));
          }
          if (particles) {
            particles.forEach((sp) => {
              const p = sp.userData;
              sp.position.x = p.baseX + Math.sin(t * 6.5 + p.phase) * 0.22;
              sp.position.y = p.baseY + Math.cos(t * 4.8 + p.phase) * 0.16;
            });
          }
          obj.rotation.y = 0;
        } else if (at === 'valve_open') {
          const { disc, flowRing, flowParticles } = obj.userData;
          const openRatio = Math.min(1.0, k * 1.35);
          if (disc) disc.rotation.y = openRatio * (Math.PI * 0.47);
          if (flowRing) flowRing.scale.setScalar(0.85 + 0.32 * Math.sin(t * 6.0));
          if (flowParticles) {
            flowParticles.forEach((sp) => {
              const p = sp.userData;
              const stream = ((t * 1.6 + p.phase) % 3.2) - 1.6;
              sp.position.set(stream, p.py + Math.sin(t * 5.0 + p.phase) * 0.05, p.pz);
              sp.visible = openRatio > 0.15;
            });
          }
          obj.rotation.y = 0;
        } else {
          obj.rotation.y = t * 0.85;
          obj.position.y = Math.sin(t * 2.5) * 0.08;
        }
      });
    });
  }

  // Rotate radar rings and drift particles smoothly
  labStage.userData.ring1.rotation.z = t * 0.25;
  labStage.userData.ring2.rotation.z = -t * 0.18;
  labStage.userData.motes.rotation.y = t * 0.08;

  if (isAcoustic) {
    const showHp = ['hero_wide', 'mic_zoom', 'hero_pullback'].includes(shot.shot);
    const showChip = ['dsp_closeup', 'wave_dual'].includes(shot.shot);
    const showWaves = ['wave_amber', 'wave_dual', 'collision_track', 'flatline_macro', 'hero_wide', 'hero_pullback'].includes(shot.shot);

    headphones.visible = showHp;
    headphones.rotation.y = Math.sin(t * 0.9) * 0.25;
    dspChip.visible = showChip;
    dspChip.rotation.y = t * 0.6;
    waveRig.visible = showWaves;

    const { amberBars, cyanBars, sumBars } = waveRig.userData;
    const cancelAmt = shot.wavePhase === 'cancelled'
      ? 1.0
      : (shot.wavePhase === 'collide' ? Math.min(1, local / Math.max(0.1, shot.dur)) : 0.0);
    const showCyan = shot.wavePhase !== 'incoming';

    amberBars.forEach((bA, i) => {
      const x = i * 0.45 - t * 4.5;
      const vA = Math.sin(x);
      const bC = cyanBars[i];
      const bS = sumBars[i];

      const amp = 0.72 * (1 - cancelAmt * 0.92);
      bA.scale.y = Math.max(0.03, Math.abs(vA) * amp * 1.4);
      bA.position.y = 0.15 + vA * amp * 0.35;

      bC.visible = showCyan;
      const vC = -vA;
      bC.scale.y = Math.max(0.03, Math.abs(vC) * amp * 1.4);
      bC.position.y = 0.15 + vC * amp * 0.35;
      bC.position.z = lerp(0.55, 0.06, cancelAmt);
      bA.position.z = lerp(-0.55, -0.06, cancelAmt);

      bS.visible = showCyan;
      const net = showCyan ? (1 - cancelAmt) * 0.55 : 0.0;
      bS.scale.y = Math.max(0.04, Math.abs(Math.sin(x)) * net + 0.04);
    });
  } else {
    const { shell, inner, gyro1, gyro2 } = holoCore.userData;
    shell.rotation.y = t * 0.55;
    gyro1.rotation.y = t * 1.1;
    gyro1.rotation.x = t * 0.4;
    gyro2.rotation.z = -t * 0.9;
    inner.scale.setScalar(1.0 + 0.1 * Math.sin(t * 4.0));
  }

  setScreenState({
    stage: shot.stage,
    title: shot.title,
    metricLabel: shot.label,
    metricValue: shot.val,
    metricColor: shot.col,
    waveMode: shot.wavePhase || 'incoming',
  });

  hudBadge.textContent = shot.stage;
  hudMetric.textContent = shot.hud;
  hudMetric.style.color = shot.col;
}

window.loadTimings = (timings) => {
  buildDynamicShots(timings);
  buildSceneObjectsFromTimings(timings);
  window.setTime(0);
};

window.setTime = (t) => {
  if (!SHOTS.length) return;
  const clamped = Math.max(0, Math.min(DURATION - 0.001, t));
  let active = SHOTS[0];
  for (let i = 0; i < SHOTS.length; i++) {
    if (clamped >= SHOTS[i].t) active = SHOTS[i];
    else break;
  }
  const local = clamped - active.t;
  placeCamera(active, local);
  updateLab(active, local, clamped);
  renderer.render(scene, camera);
};

window.initViewport = initViewport;
