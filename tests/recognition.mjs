import assert from 'node:assert/strict';
import test from 'node:test';
import { Recognition } from '../ui/recognition.js';

test('slow decode skips obsolete snapshots and finalizes only the latest', async () => {
  const requests = [];
  const captions = [];
  let release;
  const recognition = new Recognition(async samples => {
    requests.push(samples);
    if (samples === 1) await new Promise(resolve => { release = resolve; });
    return String(samples);
  }, text => captions.push(text));
  recognition.push(1);
  recognition.push(2);
  recognition.push(3);
  const result = recognition.finish();
  release();
  assert.equal(await result, '3');
  assert.equal(await recognition.finish(), undefined);
  assert.deepEqual(requests, [1, 3]);
  assert.deepEqual(captions, []);
});

test('failed correction never submits an earlier caption', async () => {
  const captions = [];
  const recognition = new Recognition(async samples => {
    if (samples === 2) throw Error('offline');
    return 'Earlier phrase';
  }, text => captions.push(text));
  recognition.push(1);
  await recognition.running;
  recognition.push(2);
  assert.equal(await recognition.finish(), null);
  assert.deepEqual(captions, ['Earlier phrase']);
});

test('hangup drops pending input and late results even if the server finishes', async () => {
  let release;
  const recognition = new Recognition(() => new Promise(resolve => { release = resolve; }), assert.fail);
  recognition.push(1);
  const result = recognition.finish();
  recognition.cancel();
  release('stale');
  assert.equal(await result, undefined);
});
