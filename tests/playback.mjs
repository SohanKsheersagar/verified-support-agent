import assert from 'node:assert/strict';
import test from 'node:test';
import { prepareOpening, speak } from '../ui/playback.js';

function setup(t, statuses, duration = 1) {
  const requests = [];
  const starts = [];
  const sources = [];
  t.mock.method(globalThis, 'fetch', async path => {
    requests.push(path);
    const status = statuses.shift();
    assert.ok(status, 'unexpected audio request');
    return new Response('audio', {status, headers: {'X-More-Audio': statuses.length ? '1' : '0'}});
  });
  const context = {
    currentTime: 0,
    decodeAudioData: async () => ({duration}),
    createBufferSource() {
      const source = {
        connect() {},
        start(at) { starts.push(at); },
        stop() { source.stopped = true; source.onended(); },
      };
      sources.push(source);
      return source;
    },
  };
  const controller = new AbortController();
  const result = speak(context, 'turn', controller.signal, () => {});
  return {controller, requests, sources, starts, result};
}

test('busy synthesis retries only the published sentence and schedules in order', async t => {
  const {requests, sources, starts, result} = setup(t, [429, 200, 200, 200]);
  await new Promise(resolve => setTimeout(resolve, 230));
  assert.deepEqual(starts, [0, 1]);
  assert.deepEqual(requests.map(url => url.at(-1)), ['0', '0', '1']);
  sources[0].onended();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(starts, [0, 1, 2]);
  sources[2].onended();
  await result;
});

test('speaking over a reply stops both current and scheduled speech', async t => {
  const {requests, sources, controller, result} = setup(t, [200, 200, 200]);
  await new Promise(resolve => setImmediate(resolve));
  controller.abort();
  await result;
  assert.equal(requests.length, 2);
  assert.ok(sources.every(source => source.stopped));
});

test('owner denials do not retry or start playback', async t => {
  const {result, starts} = setup(t, [404]);
  await assert.rejects(result, /Playback unavailable/);
  assert.deepEqual(starts, []);
});

test('immediate interruption avoids synthesizing the next sentence', async t => {
  const {result, requests, controller} = setup(t, [200, 200], 3);
  await new Promise(resolve => setImmediate(resolve));
  controller.abort();
  await result;
  assert.equal(requests.length, 1);
});

test('reuses the decoded opening only after authorization, then honors new continuation', async t => {
  const requests = [];
  const starts = [];
  const opening = {token:'abc', buffer:{duration:1}};
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    requests.push(options.headers['X-Voice-Opening']);
    if (url.endsWith('=0')) {
      return new Response(null, {status:204, headers:{'X-Voice-Opening':'abc', 'X-More-Audio':'1'}});
    }
    return new Response('audio');
  });
  const context = {
    currentTime:0,
    decodeAudioData: async () => ({duration:2}),
    createBufferSource: () => ({
      connect() {},
      start(at) { starts.push([this.buffer.duration, at]); setImmediate(() => this.onended()); }
    }),
  };
  const controller = new AbortController();
  await speak(context,'new',controller.signal,()=>{},opening);
  assert.deepEqual(starts, [[1,0],[2,1]]);
  assert.deepEqual(requests, ['abc',undefined]);
  opening.token = 'stale';
  await assert.rejects(speak(context,'new',controller.signal,()=>{},opening), /Invalid audio reuse/);
  assert.equal(starts.length,2);
});

test('prefetch waits briefly for a busy speaker and never plays or retries a denial', async t => {
  const opening = {};
  const context = {decodeAudioData: async () => ({duration:1})};
  const controller = new AbortController();
  const responses = [429, 200, 403];
  const fetch = t.mock.method(globalThis, 'fetch', async () =>
    new Response('audio', {status:responses.shift(), headers:{'X-Voice-Opening':'ok'}}));
  await prepareOpening(context, 'published', controller.signal, opening);
  assert.equal(opening.token, 'ok');
  assert.equal(opening.buffer.duration, 1);
  await assert.rejects(prepareOpening(context, 'denied', controller.signal, {}), /unavailable/);
  assert.equal(fetch.mock.callCount(), 3);
});

test('hang-up cancels the opening retry while the speaker is busy', async t => {
  const controller = new AbortController();
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response('', {status:429}));
  const pending = prepareOpening({}, 'published', controller.signal, {});
  controller.abort();
  await assert.rejects(pending, {name:'AbortError'});
  assert.equal(fetch.mock.callCount(), 1);
});
