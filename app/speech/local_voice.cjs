// One model per process. Only model weights persist between requests.
const path = require('node:path');
const readline = require('node:readline');
const { env, pipeline, StyleTextToSpeech2Model, AutoTokenizer } = require('@huggingface/transformers');
env.allowRemoteModels = false;
env.localModelPath = path.resolve(__dirname, '../../models') + '/';
console.log = console.error;
// Bound CPU contention during simultaneous listening and playback.
const session_options = {intraOpNumThreads: Math.min(4, require('node:os').availableParallelism())};

async function load(task) {
  if (task === 'listen') {
    const asr = await pipeline('automatic-speech-recognition',
      'onnx-community/whisper-small_timestamped', { dtype: 'q8', device: 'cpu', session_options });
    return async (input, language) => {
      if (input.length % 2 || input.length > 960000) throw Error();
      const pcm = new Int16Array(input.buffer, input.byteOffset, input.byteLength / 2);
      const result = await asr(Float32Array.from(pcm, x => x / 32768), {task:'transcribe', language});
      return Buffer.from(result.text.trim());
    };
  }
  if (task === 'speak') {
    const { KokoroTTS } = require('kokoro-js');
    const id = 'onnx-community/Kokoro-82M-v1.0-ONNX';
    const [model, tokenizer] = await Promise.all([
      StyleTextToSpeech2Model.from_pretrained(id, { dtype: process.env.KOKORO_DTYPE === 'q8' ? 'q8' : 'fp32', device: 'cpu', session_options }),
      AutoTokenizer.from_pretrained(id),
    ]);
    const tts = new KokoroTTS(model, tokenizer);
    return async (input, voice) => {
      const speech = await tts.generate(input.toString('utf8'), {voice});
      const pcm = Int16Array.from(speech.audio, x => Math.max(-1, Math.min(1,x)) * 32767);
      return Buffer.from(pcm.buffer);
    };
  }
  throw Error();
}

async function run() {
  const infer = await load(process.argv[2]);
  const requests = readline.createInterface({input:process.stdin, terminal:false});
  for await (const line of requests) {
    const [option, payload] = JSON.parse(line);
    const output = payload === null ? Buffer.alloc(0) : await infer(Buffer.from(payload, 'base64'), option);
    process.stdout.write('ok:' + output.toString('base64') + '\n');
  }
}

run().catch(() => process.exit(1));
