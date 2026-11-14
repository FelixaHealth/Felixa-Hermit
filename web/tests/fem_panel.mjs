// The FEM tab's numbers (pure functions, no browser): what the Core says, what FEM says, and how they differ. Run: node web/tests/fem_panel.mjs
import { coreFacts, femFacts, differences, localModels, defaultReader } from '../js/fem_panel.js';
let bad = 0, count = 0;
const eq = (a, b, m) => { count++; if (JSON.stringify(a) !== JSON.stringify(b)) { bad++; console.log('FAIL', m, JSON.stringify(a), JSON.stringify(b)); } };
const core = { episodes: [{ stage: 'S3', stage_timeline: [{ n: 2, stage: 'S1' }, { n: 4, stage: 'S2' }, { n: 7, stage: 'S3' }] }, { stage: 'S1', stage_timeline: [{ n: 9, stage: 'S1' }] }] };
eq(coreFacts(core), { stage: 3, s2: 4, s3: 7 }, 'core facts');
eq(coreFacts(null), { stage: 0, s2: null, s3: null }, 'no core');
eq(coreFacts({ episodes: [] }), { stage: 0, s2: null, s3: null }, 'empty core');
const fem = { status: 'read', exchange_results: [{ loud: { peak: 3, by_message: [{ n: 1, stage: 0 }, { n: 3, stage: 2 }, { n: 5, stage: 3 }] }, quiet: [{ person: 'P', stage: 2 }, { person: 'A', stage: 0 }] }],
  marks: [{ n: 4, mark: 'W', track: 'loud' }, { n: 9, mark: 'W', track: 'quiet' }, { n: 8, mark: 'Q', track: 'quiet' }] };
eq(femFacts(fem), { read: true, stage: 3, s2: 3, s3: 5, warning: 4, quiet: 2, quietMark: 8 }, 'fem facts (the quiet W is not the loud warning)');
eq(femFacts({ status: 'not_read', reason: 'Not read: too little behaviour data.' }), { read: false, failed: false, reason: 'Not read: too little behaviour data.' }, 'not read keeps its reason');
eq(femFacts({ status: 'failed' }).failed, true, 'failed is not read, never calm');
eq(femFacts(null), null, 'no fem yet');
eq(differences({ stage: 3, s2: 4, s3: 7 }, femFacts(fem)).length, 3, 'S3 message, warning and quiet differences (same highest stage)');
eq(differences({ stage: 3, s2: 3, s3: 5 }, { read: true, stage: 3, s2: 3, s3: 5, warning: null, quiet: 0, quietMark: null }), [], 'same gives no differences');
eq(differences({ stage: 2 }, { read: false }), [], 'not read gives no differences');
const opts = { engines: [{ key: 'rules' }, { key: 'ollama', available: true, default_model: 'qwen2.5:14b', models: [{ id: 'qwen2.5:7b', label: 'Qwen 7b' }, { id: 'qwen2.5:14b' }] }, { key: 'claude_cli', available: true, models: [{ id: 'haiku' }] }] };
eq(localModels(opts).map((m) => m.id), ['qwen2.5:7b', 'qwen2.5:14b'], 'only the models of this computer are offered (never the cloud ones)');
eq(defaultReader(opts), 'qwen2.5:14b', 'the app default model');
eq(defaultReader({ engines: [{ key: 'ollama', available: true, default_model: 'gone', models: [{ id: 'a' }] }] }), 'a', 'a default that is not installed: the first installed one');
eq(localModels({ engines: [{ key: 'ollama', available: false, models: [{ id: 'a' }] }] }), [], 'Ollama not available: no AI reader, word rules only');
eq(defaultReader(null), '', 'no options: word rules only');
console.log(bad ? `${bad} of ${count} FAILED` : `fem_panel: ${count} checks passed`); process.exit(bad ? 1 : 0);
