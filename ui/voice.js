import { Recognition } from './recognition.js';
import { find } from './common.js';
import { prepareOpening, speak } from './playback.js';

const call = find('call');
const language = find('voiceLanguage');
const status = find('voiceStatus');
let current;

function end(text = '') {
  const session = current;
  current = undefined;
  if (session) {
    session.prefetch?.abort();
    session.recognition?.cancel();
    session.playback?.abort();
    session.stream?.getTracks().forEach(track => track.stop());
    session.context.close();
    window.dispatchEvent(new Event('support:hangup'));
  }
  call.setAttribute('aria-pressed', 'false');
  call.textContent = 'Start call';
  status.textContent = text;
}

function listen(session, text = 'Listening…') {
  if (current !== session) return;
  session.node?.port.postMessage('listen');
  status.textContent = text;
}

async function transcribe(samples, signal) {
  const res = await fetch('/voice/transcribe?language=' + language.value, {
    method: 'POST', body: samples, signal,
    headers: {'X-Support':'1', 'Content-Type':'application/octet-stream'},
  });
  if (res.status === 422) return '';
  if (!res.ok) throw new Error();
  return (await res.json()).text;
}

async function finalize(session) {
  const recognition = session.recognition;
  status.textContent = 'Transcribing…';
  const text = await recognition.finish();
  if (current !== session || recognition !== session.recognition) return;
  session.recognition = undefined;
  if (text === null) return end('Could not transcribe. Chat is available.');
  if (!text) return listen(session, 'Please say that again. Listening…');
  status.textContent = 'Checking…';
  window.dispatchEvent(new CustomEvent('support:utterance', {detail: {text}}));
}

function handleAudio(session, data) {
  if (current !== session || session.waiting) return;
  if (data === 'limit') return end('Long utterance discarded. Please call again with a shorter question.');
  if (data === 'quiet') return listen(session);
  if (data === 'speech') {
    session.playback?.abort();
    status.textContent = 'Hearing you…';
    return;
  }
  if (data === 'final') return finalize(session);
  session.recognition ??= new Recognition(transcribe, text => {
    if (session === current && !session.waiting) status.textContent = 'Hearing you… ' + text.slice(-90);
  });
  session.recognition.push(data);
}

async function start() {
  if (find('send').disabled) {
    status.textContent = 'Wait for the current answer before starting a call.';
    return;
  }
  const context = new AudioContext({sampleRate: 16000});
  const session = {context, opening:{}, prefetch:new AbortController()};
  current = session;
  call.setAttribute('aria-pressed', 'true');
  call.textContent = 'End call';
  status.textContent = 'Connecting…';
  try {
    await context.resume();
    await context.audioWorklet.addModule('/endpoint.js');
    if (current !== session) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {channelCount:1, echoCancellation:true, noiseSuppression:true, autoGainControl:true},
    });
    if (current !== session) return stream.getTracks().forEach(track => track.stop());
    session.stream = stream;
    const node = new AudioWorkletNode(context, 'endpoint');
    session.node = node;
    node.port.onmessage = ({data}) => handleAudio(session, data);
    node.onprocessorerror = () => { if (current === session) end('Microphone processing failed.'); };
    stream.getAudioTracks()[0].onended = () => { if (current === session) end('Microphone disconnected.'); };
    context.createMediaStreamSource(stream).connect(node).connect(context.destination);
    listen(session);
    const previous = find('timeline').lastElementChild?.dataset.opening;
    prepareOpening(context, previous, session.prefetch.signal, session.opening).catch(() => {});
  } catch {
    if (current === session) end('Microphone unavailable. Please use chat.');
  }
}

call.onclick = () => current ? end() : start().catch(() => end('Audio unavailable.'));
language.onchange = () => {
  end();
  find('languageWarning').hidden = language.value !== 'hi';
};
window.addEventListener('support:stop', () => end());
window.addEventListener('pagehide', () => end());
document.addEventListener('visibilitychange', () => { if (document.hidden) end(); });
window.addEventListener('support:sent', () => {
  if (!current) return;
  current.waiting = true;
  current.recognition?.cancel();
  current.recognition = undefined;
  current.playback?.abort();
  current.node?.port.postMessage('pause');
  status.textContent = 'Checking…';
});
window.addEventListener('support:reply', async ({detail}) => {
  const session = current;
  if (!session) return;
  session.waiting = false;
  session.prefetch.abort();
  const controller = new AbortController();
  session.playback = controller;
  try {
    await speak(session.context, detail.id, controller.signal, () => {
      status.textContent = 'Speaking… You can interrupt.';
      session.node?.port.postMessage('playback');
    }, session.opening);
    if (!controller.signal.aborted) listen(session);
  } catch {
    if (!controller.signal.aborted && current === session) {
      controller.abort();
      listen(session, 'Answer available in chat. Listening…');
    }
  }
});
