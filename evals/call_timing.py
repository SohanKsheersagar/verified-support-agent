"""Instrument the synthetic browser only. Keep durations, never audio, text or identifiers."""

import json
from collections import defaultdict

from app.storage.db import transaction
from evals.benchmark import latency

MIC = """
navigator.mediaDevices.getUserMedia = async () => {
  const ctx = new AudioContext({sampleRate:16000});
  const dest = ctx.createMediaStreamDestination();
  await ctx.resume();
  window.say = async encoded => {
    const player = ctx.createBufferSource();
    player.buffer = await ctx.decodeAudioData(Uint8Array.from(atob(encoded), c=>c.charCodeAt(0)).buffer);
    // Also report latency from an approximate last audible frame, before padded silence.
    const pcm = player.buffer.getChannelData(0);
    let end = pcm.length;
    while (end >= 128) {
      let energy = 0;
      for (let i=end-128; i<end; ++i) energy += pcm[i] ** 2;
      if (Math.sqrt(energy/128) > 0.009) break;
      end -= 128;
    }
    window.trailingMs = (pcm.length-end)*1000/player.buffer.sampleRate;
    player.connect(dest);
    player.start();
    return new Promise(resolve=>player.onended=()=>resolve(performance.now()));
  };
  window.micTrack = dest.stream.getAudioTracks()[0];
  return dest.stream;
};
"""


INSTRUMENT = """
const originalFetch = window.fetch.bind(window);
window.fetch = async (url, options) => {
  const start = performance.now();
  if (url.endsWith('/turns')) window.submitTime = start;
  const response = await originalFetch(url, options);
  const ms = performance.now() - start;
  if (url.includes('/voice/transcribe')) window.recognition = ms;
  if (url.endsWith('sentence=0')) {
    window.playRequest = start;
    window.playTime = ms;
    window.reused = response.status === 204;
  }
  return response;
};
"""


class Timings:
    def __init__(self):
        self.samples = defaultdict(lambda: defaultdict(list))

    def add(self, name, **measures):
        for key, elapsed in measures.items():
            self.samples[name][key].append(elapsed)

    def speech(self, page, name, end):
        asr, submit, play, audio, start = page.evaluate(
            "[window.recognition,window.submitTime,window.playRequest,window.playTime,window.started]"
        )
        if not end <= submit <= play <= start:
            raise AssertionError("Playback timing did not belong to the current utterance")
        with transaction() as db:
            row = db.one(
                "SELECT trace FROM turns WHERE channel='voice' AND state='published' ORDER BY finished DESC LIMIT 1"
            )
        trace = json.loads(row["trace"])
        print(name, "ms", round(start - end), "opening reused", page.evaluate("window.reused"))
        self.add(
            name,
            total=start - end,
            from_last_loud_frame=start - end + page.evaluate("window.trailingMs"),
            end_to_submit=submit - end,
            submit_to_play_request=play - submit,
            first_audio_request=audio,
            asr=asr,
            queue=trace["wait_ms"],
            graph=trace["elapsed_ms"],
            selector=trace.get("answerability", {}).get("elapsed_ms", 0),
        )

    def summary(self):
        print("p50 / p95 ms. ASR overlaps the pause. Queue and graph are inside submit to play request.")
        for name, metrics in self.samples.items():
            print(name, "n =", len(metrics["total"]))
            for key, values in metrics.items():
                print(" ", key, latency(values))
