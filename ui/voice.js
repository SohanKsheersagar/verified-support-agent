const mic = document.getElementById('mic');
const stopAudio = document.getElementById('stopAudio');
const language = document.getElementById('voiceLanguage');
language.addEventListener('change', () => {
  stop();
  document.getElementById('languageWarning').hidden = language.value !== 'hi';
});
const status = document.getElementById('voiceStatus');
const message = document.getElementById('message');
let recorder, sound, timeout, pending, generation = 0;
const label = mic.textContent;
function reset() {
  clearTimeout(timeout);
  mic.textContent = label;
  mic.setAttribute('aria-pressed', 'false');
  recorder?.stream.getTracks().forEach(track => track.stop());
  recorder = null;
}
function stop() {
  generation++;
  pending?.abort();
  if (recorder?.state === 'recording') recorder.stop();
  reset();
  if (sound) {
    sound.pause();
    URL.revokeObjectURL(sound.src);
    sound = null;
  }
  status.textContent = '';
  mic.disabled = false;
}
window.addEventListener('support:stop', stop);
window.addEventListener('pagehide', stop);
stopAudio.addEventListener('click', stop);
async function post(path, body) {
  pending = new AbortController();
  const res = await fetch(path, {method:'POST', body, signal:pending.signal,
    headers:{'X-Support':'1', 'Content-Type':'application/octet-stream'}});
  if (!res.ok) throw new Error((await res.json()).detail);
  return res;
}
async function transcribe(blob, token) {
  if (token !== generation) return;
  reset();
  mic.disabled = true;
  status.textContent = 'Transcribing locally…';
  const original = message.value;
  try {
    const context = new OfflineAudioContext(1, 1, 16000);
    const audio = await context.decodeAudioData(await blob.arrayBuffer());
    const input = audio.getChannelData(0);
    const pcm = Int16Array.from(input, v => Math.max(-1, Math.min(1, v))*32767);
    if (token !== generation) return;
    const {text} = await (await post('/voice/transcribe?language='+language.value, pcm)).json();
    if (token !== generation) return;
    if (message.value !== original) throw new Error('Your typed message was kept. Please record again.');
    message.value = [original,text].filter(Boolean).join(' ');
    message.dataset.transcript = message.value;
    message.dispatchEvent(new Event('input', {bubbles:true}));
    message.focus();
    status.textContent = 'Check the transcript, then send.';
  } catch (error) {
    if (token === generation) status.textContent = error.message || 'Please type your question.';
  } finally {
    if (token === generation) mic.disabled = false;
  }
}
mic.addEventListener('click', async () => {
  if (recorder?.state === 'recording') return recorder.stop();
  stop();
  const token = generation;
  mic.disabled = true;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio:true});
    if (token !== generation) return stream.getTracks().forEach(track => track.stop());
    recorder = new MediaRecorder(stream);
    const parts = [];
    recorder.ondataavailable = e => parts.push(e.data);
    recorder.onstop = () => transcribe(new Blob(parts), token);
    recorder.start();
    mic.textContent = 'Finish';
    mic.setAttribute('aria-pressed', 'true');
    status.textContent = 'Listening… Tap Finish when done.';
    timeout = setTimeout(() => recorder?.stop(), 29000);
  } catch {
    stream?.getTracks().forEach(track => track.stop());
    if (token === generation) status.textContent = 'Microphone unavailable. Type your question instead.';
  } finally {
    if (token === generation) mic.disabled = false;
  }
});
window.addEventListener('support:reply', async event => {
  if (recorder || mic.disabled) return;
  stop();
  const token = generation;
  try {
    const blob = await (await post('/voice/play/'+event.detail.id)).blob();
    if (token !== generation) return;
    sound = new Audio(URL.createObjectURL(blob));
    sound.onended = () => { if (token === generation) stop(); };
    await sound.play();
    if (token === generation) status.textContent = 'Speaking…';
  } catch {
    if (token === generation) status.textContent = 'Playback unavailable. Read your reply in chat.';
  }
});
