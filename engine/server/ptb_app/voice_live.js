// Two people talking at once, while the recording runs. Who said each line is worked out with the words (alert.js). Nothing is sent anywhere.
import { AutoModelForAudioFrameClassification, AutoProcessor, env } from './transformers.js';

env.allowLocalModels = false;
env.remoteHost = new URL('../../whisper-models/', import.meta.url).href;
env.useBrowserCache = true;
env.useWasmCache = false;
env.backends.onnx.wasm.wasmPaths = { mjs: new URL('./ort-wasm-simd-threaded.mjs', import.meta.url).href, wasm: new URL('./ort-wasm-simd-threaded.wasm', import.meta.url).href };
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;

const SR = 16000;
const PIECE = 2, LEAST = 1.2, GAP = 0.6;      // seconds: how much speech is looked at at once, the least that says anything, and the pause that ends it
let parts = [], have = 0, quiet = 0, floor, waiting = 0, chain = Promise.resolve();

// two people talking at once: the segmentation model names, for every short frame, who is speaking, and has names for pairs (classes 4 to 6)
const OVER = 'onnx-community/pyannote-segmentation-3.0';
let cutter = null;
async function overlap(audio) {
  if (!cutter) cutter = Promise.all([AutoProcessor.from_pretrained(OVER), AutoModelForAudioFrameClassification.from_pretrained(OVER, { dtype: 'q8', device: 'wasm' })]);
  const [processor, net] = await cutter;
  const { logits } = await net(await processor(audio));
  const [, frames, classes] = logits.dims;
  let both = 0;
  for (let f = 0; f < frames; f++) { let top = 0; for (let c = 1; c < classes; c++) if (logits.data[f * classes + c] > logits.data[f * classes + top]) top = c; if (top >= 4) both++; }
  if (both * (audio.length / SR / frames) >= 0.35) postMessage({ overlap: true });
}

function flush(rate) {
  const all = new Float32Array(have); let at = 0;
  for (const p of parts) { all.set(p, at); at += p.length; }
  parts = []; have = 0;
  if (all.length < LEAST * rate || waiting > 1) return;       // too little to tell, or the device is behind: skip rather than queue up
  const audio = new Float32Array(Math.floor(all.length * SR / rate)), step = rate / SR;
  for (let i = 0; i < audio.length; i++) { const a = Math.floor(i * step), b = Math.max(a + 1, Math.floor((i + 1) * step)); let s = 0; for (let j = a; j < b; j++) s += all[j]; audio[i] = s / (b - a); }
  waiting++;
  chain = chain.then(() => overlap(audio)).catch(() => { cutter = null; }).then(() => { waiting--; });
}

self.onmessage = ({ data: { pcm, rate } }) => {
  let sum = 0; for (const v of pcm) sum += v * v;
  const rms = Math.sqrt(sum / pcm.length);
  floor = floor === undefined ? Math.min(rms, 0.01) : rms < floor ? rms : floor * 1.005 + 0.00002;
  if (rms > Math.max(0.006, floor * 2.5)) { parts.push(pcm); have += pcm.length; quiet = 0; } else quiet += pcm.length / rate;
  if (have >= PIECE * rate || (quiet >= GAP && have)) flush(rate);
};
