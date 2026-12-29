// Installed only in the disposable browser with the synthetic microphone.
(() => {
  const connect = AudioNode.prototype.connect;
  const taps = new Map();
  let started;
  window.beginCallProof = () => { started = performance.now(); };
  window.proofTime = () => performance.now() - started;

  AudioNode.prototype.connect = function (destination, ...args) {
    const result = connect.call(this, destination, ...args);
    if (started === undefined || !(this instanceof AudioBufferSourceNode)) return result;
    const ctx = this.context;
    const role = destination === ctx.destination ? 'agent' : 'caller';
    if (role === 'caller' && destination.stream?.getAudioTracks()[0] !== window.micTrack)
      throw Error('Unknown microphone');
    if (ctx.sampleRate !== 16000) throw Error('Unexpected browser sample rate');
    if (!taps.has(role)) {
      // Tap rendered frames in parallel. The processor's output stays silent.
      const node = ctx.createScriptProcessor(1024, 1, 1);
      const tap = {node, chunks: []};
      node.onaudioprocess = event => {
        tap.offset ??= Math.max(0, window.proofTime() - 64);
        const data = event.inputBuffer.getChannelData(0);
        const pcm = Int16Array.from(data, x => Math.round(Math.max(-1, Math.min(1, x)) * 32767));
        tap.chunks.push(String.fromCharCode(...new Uint8Array(pcm.buffer)));
      };
      connect.call(node, ctx.destination);
      taps.set(role, tap);
    }
    connect.call(this, taps.get(role).node);
    return result;
  };

  window.endCallProof = () => ['caller', 'agent'].map(role => {
    const tap = taps.get(role);
    if (!tap?.chunks.length) throw Error('Missing rendered ' + role + ' audio');
    tap.node.disconnect();
    return [tap.offset, btoa(tap.chunks.join(''))];
  });
})();
