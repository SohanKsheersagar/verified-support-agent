// Keep at most one decode running and one newer snapshot waiting. Only finish can submit.
export class Recognition {
  constructor(decode, preview) {
    this.decode = decode;
    this.preview = preview;
    this.controller = new AbortController();
  }
  push(samples) {
    if (this.closed) return;
    this.pending = samples;
    this.running ??= this.drain();
  }
  async drain() {
    const { signal } = this.controller;
    while (this.pending && !signal.aborted) {
      const samples = this.pending;
      this.pending = undefined;
      this.text = await this.decode(samples, signal).catch(() => null);
      if (this.text && !this.pending && !this.closed) this.preview(this.text);
    }
    this.running = undefined;
  }
  async finish() {
    if (this.closed) return;
    this.closed = true;
    await this.running;
    if (!this.controller.signal.aborted) return this.text;
  }
  cancel() {
    this.closed = true;
    this.pending = undefined;
    this.controller.abort();
  }
}
