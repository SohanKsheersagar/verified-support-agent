// Deterministic worklet checks with generated samples and 8 ms render quanta.
import assert from 'node:assert/strict';
import test from 'node:test';

let Endpoint;
globalThis.AudioWorkletProcessor = class {
  port = {postMessage: message => this.events.push(message)};
  events = [];
};
globalThis.registerProcessor = (_, implementation) => { Endpoint = implementation; };
await import('../ui/endpoint.js');

function feed(node, count, level = 0) {
  const samples = new Float32Array(128).fill(level);
  for (let i=0; i<count; i++) node.process([[samples]]);
}

test('silence and clicks stay local, speech has one final endpoint', () => {
  const node = new Endpoint();
  feed(node, 100);
  feed(node, 2, 0.1);
  feed(node, 100);
  assert.deepEqual(node.events, []);
  feed(node, 80, 0.12);
  feed(node, 26);
  assert.equal(node.events[0], 'speech');
  assert.ok(node.events[1] instanceof Int16Array);
  assert.equal(node.events.length, 2);
  feed(node, 60);
  feed(node, 100, 0.1);
  assert.equal(node.events[2], 'final');
  assert.equal(node.events.length, 3);
});

test('a pause followed by more speech replaces the preview before finalization', () => {
  const node = new Endpoint();
  feed(node, 50, 0.15);
  feed(node, 35);
  feed(node, 50, 0.12);
  feed(node, 70);
  const [start, partial, whole, final] = node.events;
  assert.equal(start, 'speech');
  assert.equal(final, 'final');
  assert.ok(whole.length > partial.length);
  assert.deepEqual(whole.slice(0, partial.length), partial);
  assert.equal(node.events.length, 4);
});

test('playback interruption, cancellation and timeout never submit a truncated turn', () => {
  const node = new Endpoint();
  node.port.onmessage({data:'playback'});
  feed(node, 20, 0.1);
  assert.equal(node.events[0], 'speech');
  node.port.onmessage({data:'pause'});
  feed(node, 100);
  assert.equal(node.events.length, 1);
  node.port.onmessage({data:'listen'});
  feed(node, 4000, 0.12);
  assert.ok(node.events.some(e => e instanceof Int16Array));
  assert.deepEqual(node.events.filter(e => typeof e === 'string'), ['speech', 'speech', 'limit']);
});

test('three phrases update previews and submit one full endpoint', () => {
  const node = new Endpoint();
  for (let i = 0; i < 3; i++) {
    feed(node, 100, 0.11);
    feed(node, 20);
  }
  feed(node, 70);
  const [start, a, b, c, end] = node.events;
  assert.equal(node.events.length, 5);
  assert.equal(start, 'speech');
  assert.ok(a.length < b.length && b.length < c.length);
  assert.deepEqual(c.slice(0, b.length), b);
  assert.equal(end, 'final');
});

test('continuous speech yields interim audio but final recognition includes the end', () => {
  const node = new Endpoint();
  feed(node, 405, 0.2);
  const partial = node.events[1];
  assert.ok(partial instanceof Int16Array);
  assert.equal(node.events.length, 2);
  feed(node, 80);
  const [start, , whole, end] = node.events;
  assert.equal(start, 'speech');
  assert.ok(whole.length > partial.length);
  assert.equal(end, 'final');
});
