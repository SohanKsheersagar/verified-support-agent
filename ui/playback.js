// Stay one sentence ahead so an interruption stops unnecessary synthesis.
async function fetchPart(id, part, signal, context, opening, retries = 4) {
  const headers = {'X-Support':'1'};
  if (part === 0 && opening?.token) headers['X-Voice-Opening'] = opening.token;
  const res = await fetch('/voice/play/' + id + '?sentence=' + part, {
    method: 'POST', signal, body: '', headers,
  });
  // An interrupted sentence may still be finishing in the local speech process.
  if (res.status === 429 && retries > 0) {
    await new Promise(resolve => setTimeout(resolve, 150));
    signal.throwIfAborted();
    return fetchPart(id, part, signal, context, opening, retries - 1);
  }
  if (!res.ok) throw new Error('Playback unavailable');
  const more = res.headers.get('X-More-Audio') === '1';
  // A 204 authorizes the exact same opening in the currently authenticated thread.
  const token = res.headers.get('X-Voice-Opening');
  if (res.status === 204) {
    if (part || !token || token !== opening?.token || !opening.buffer) throw Error('Invalid audio reuse');
    return {buffer:opening.buffer, more};
  }
  const buffer = await context.decodeAudioData(await res.arrayBuffer());
  if (part === 0 && opening && token && !signal.aborted) Object.assign(opening, {token, buffer});
  return {buffer, more};
}

export async function prepareOpening(context, id, signal, opening) {
  // Prefetch only a published opening. Never play anything until a fresh reply is authorized.
  if (id) await fetchPart(id, 0, signal, context, opening, 2);
}

export async function speak(context, id, signal, onStart, opening) {
  let part = 0;
  let previous;
  let startAt = 0;
  while (!signal.aborted) {
    const {buffer, more} = await fetchPart(id, part, signal, context, opening);
    if (signal.aborted) return;
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(context.destination);
    const done = new Promise(resolve => {
      source.onended = resolve;
    });
    signal.addEventListener('abort', () => source.stop(), {once:true});
    startAt = Math.max(startAt, context.currentTime);
    source.start(startAt);
    if (part === 0) onStart();
    if (!more) return done;
    startAt += buffer.duration;
    // Give the 120 ms barge-in detector a chance before starting costly lookahead.
    if (!previous && buffer.duration > 1.5) {
      await new Promise(resolve => setTimeout(resolve, 350));
    }
    await previous;
    previous = done;
    part++;
  }
}
