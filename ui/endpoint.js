// 16 kHz mono. Keep a short lead-in so the onset test doesn't clip quiet consonants.
class Endpoint extends AudioWorkletProcessor {
  constructor() {
    super();
    this.floor = 0.002;
    this.enabled = true;
    this.reset();
    this.port.onmessage = ({data}) => {
      this.enabled = data !== 'pause';
      this.playing = data === 'playback';
      this.reset();
    };
  }
  reset() {
    this.frames = [];
    this.total = this.hot = this.silence = this.voiced = 0;
    this.active = this.preview = false;
    this.lastPreview = this.interim = 0;
  }
  sendSamples() {
    const pcm = new Int16Array(this.total);
    let i = 0;
    for (const frame of this.frames) {
      for (const v of frame) pcm[i++] = Math.max(-1, Math.min(1, v)) * 32767;
    }
    this.port.postMessage(pcm, [pcm.buffer]);
  }
  process(inputs) {
    const samples = inputs[0]?.[0];
    if (!samples || !this.enabled) return true;
    let energy = 0;
    for (const v of samples) energy += v * v;
    const rms = Math.sqrt(energy / samples.length);
    const loud = rms > Math.max(this.playing ? 0.025 : 0.009, this.floor * 3);
    const n = samples.length;
    this.frames.push(samples.slice());
    this.total += n;
    if (!this.active) {
      if (!loud) this.floor = 0.98 * this.floor + 0.02 * rms;
      this.hot = loud ? this.hot + n : Math.max(0, this.hot - n);
      while (this.total > 4800) this.total -= this.frames.shift().length;
      if (this.hot < (this.playing ? 1920 : 1152)) return true;
      this.active = true;
      this.voiced = this.hot;
      this.playing = false;
      this.port.postMessage('speech');
    }
    this.silence = loud ? 0 : this.silence + n;
    if (loud) {
      this.voiced += n;
      this.preview = false;
    }
    // Long continuous utterances get interim captions. A live snapshot is never final.
    if (loud && this.total - Math.max(this.interim, this.lastPreview) >= 48000 && this.total < 29 * 16000) {
      this.interim = this.total;
      this.sendSamples();
    }
    // Refresh a growing transcript at natural pauses, at most once per 600 ms.
    // A final endpoint always replaces a preview that missed any later speech.
    if (!this.preview && this.voiced >= 2400 && this.silence >= 2176 &&
        (!this.lastPreview || this.total - this.lastPreview >= 9600)) {
      this.lastPreview = this.total;
      this.preview = true;
      this.sendSamples();
    }
    if (this.total >= 29 * 16000) {
      // Never submit an incomplete request just because the recording limit expired.
      this.enabled = false;
      this.port.postMessage('limit');
      this.reset();
    } else if (this.silence >= 7680) {
      if (this.voiced >= 2400) {
        this.enabled = false;
        if (!this.preview) this.sendSamples();
        this.port.postMessage('final');
      } else this.port.postMessage('quiet');
      this.reset();
    }
    return true;
  }
}
registerProcessor('endpoint', Endpoint);
