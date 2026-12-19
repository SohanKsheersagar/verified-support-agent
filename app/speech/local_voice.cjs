// Local ONNX backend. Use stdin for user content, stdout only for the result.
const fs = require('node:fs');
const path = require('node:path');
const { env, pipeline } = require('@huggingface/transformers');
env.allowRemoteModels = false;
env.localModelPath = path.resolve(__dirname, '../../models') + '/';
console.log = console.error;

async function run() {
  const input = fs.readFileSync(0);
  if (process.argv[2] === 'listen') {
    const asr = await pipeline('automatic-speech-recognition',
      'onnx-community/whisper-small_timestamped', { dtype: 'q8', device: 'cpu' });
    const pcm = new Int16Array(input.buffer, input.byteOffset, input.byteLength / 2);
    const result = await asr(Float32Array.from(pcm, x => x / 32768), {task:'transcribe', language:process.argv[3]});
    process.stdout.write(result.text.trim());
  } else if (process.argv[2] === 'speak') {
    const { KokoroTTS } = require('kokoro-js');
    const tts = await KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX',
      { dtype: 'fp32', device: 'cpu' });
    const speech = await tts.generate(input.toString('utf8'), {voice: process.argv[3]});
    const pcm = Int16Array.from(speech.audio, x => Math.max(-1, Math.min(1,x)) * 32767);
    process.stdout.write(Buffer.from(pcm.buffer));
  } else {
    throw new Error('Expected listen or speak');
  }
}
run().catch(error => {console.error(error.message);process.exitCode=1});
