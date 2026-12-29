import { assessment } from './feedback.js';
import { ticketPanel } from './ticket.js';
import { api, element, find, notice, row } from './common.js';

const detail = find('turnDetail');
let selected;
let queue;
let displayed;
let loading = 0;

function showQueue() {
  const state = find('filter').value;
  const channel = find('channel').value;
  const age = Number(find('age').value);
  const query = find('query').value.trim().toLowerCase();
  const turns = (queue?.turns || []).filter(turn =>
    (state === 'flagged' ? ['incorrect', 'incomplete'].includes(turn.rating) : !state || turn.state === state) && (!channel || turn.channel === channel) &&
    (!age || turn.created >= Date.now() / 1000 - age) &&
    [turn.ticket_id || '', turn.thread_id, turn.customer_id, turn.question].some(value => value.toLowerCase().includes(query)));
  const snapshot = JSON.stringify([turns, selected]);
  if (snapshot === displayed) return;
  displayed = snapshot;
  find('queue').replaceChildren(...(turns.length ? turns.map((turn) =>
    row([turn.ticket_id, turn.rating, turn.finding, turn.state, turn.question].filter(Boolean).join(' · '), selected === turn.id, () => open(turn.id).catch(report))) :
    [element('p', 'No matching turns.', 'muted')]));
}

function report(error) {
  if (error.status === 401) window.dispatchEvent(new Event('support:expired'));
  else notice(error.message);
}

function disclosure(label, data) {
  const section = element('details');
  section.append(element('summary', label), element('pre', JSON.stringify(data, null, 2)));
  return section;
}

function field(form, label, input) {
  const wrapper = element('label', label);
  wrapper.append(input);
  form.append(wrapper);
}

function reviewForm(id, turn) {
  const form = element('form');
  form.append(element('h2', 'Publish a human reply'));
  const reply = element('textarea');
  const verified = turn.trace?.verified === true && turn.reason === 'approval_required';
  reply.value = verified ? turn.draft : '';
  if (turn.draft && !verified) {
    form.append(element('p','Draft withheld. Check the evidence and write a new reply.'));
    form.append(disclosure('Withheld draft',turn.draft));
  }
  reply.required = true;
  reply.rows = 5;
  reply.maxLength = 2000;
  field(form, 'Customer reply', reply);
  const reason = element('input');
  reason.required = true;
  reason.maxLength = 500;
  field(form, 'Decision reason', reason);
  const release = element('input');
  release.type = 'checkbox';
  field(form, 'Close this case and return future questions to the agent after this reply', release);
  const submit = element('button', 'Publish reply', 'primary');
  form.append(submit);
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (!reply.value.trim() || !reason.value.trim()) return notice('Enter a reply and a decision reason.');
    submit.disabled = true;
    notice();
    try {
      await api('/admin/turns/' + id + '/review', {
        revision: turn.revision, release: release.checked, reply: reply.value.trim(), reason: reason.value.trim(),
      });
      if (selected === id) await open(id);

    } catch (error) {
      report(error);
      if (error.status === 409 && selected === id) {
        notice('This turn changed. Copy any edits to keep them, then reopen the turn for its current status.');
      }
    } finally {
      submit.disabled = false;
    }
  };
  return form;
}

async function open(id) {
  selected = id;
  const current = ++loading;
  showQueue();
  detail.replaceChildren(element('p', 'Loading turn…'));
  const turn = await api('/admin/turns/' + id).catch((error) => {
    if (current === loading) {
      detail.replaceChildren(element('p', 'Select the turn again to retry.'));
      report(error);
    }
  });
  if (!turn) return;
  if (current !== loading) return;
  detail.replaceChildren(
    element('h2', turn.question),
    element('p', [turn.state, turn.channel, turn.customer_id].filter(Boolean).join(' · '), 'muted'),
    element('p', 'Thread ' + turn.thread_id, 'muted'),
    element('p', turn.reason || ''),
  );
  if (turn.feedback) detail.append(assessment(turn, report));
  if (turn.ticket) detail.append(ticketPanel(turn.ticket));
  if (turn.manual_candidates) {
    const section = element('details');
    section.open = turn.state === 'review';
    section.append(element('summary', 'Current manual sections'));
    section.append(element('p', 'Check the exact product and requested detail before replying.', 'muted'));
    for (const item of turn.manual_candidates) {
      section.append(element('strong', item.source), element('p', item.answer));
    }
    if (!turn.manual_candidates.length) section.append(element('p', 'No current approved evidence.'));
    detail.append(section);
  }
  if (turn.reply) detail.append(element('h2', 'Published reply'), element('p', turn.reply));
  if (turn.draft && !['review', 'escalate'].includes(turn.state)) detail.append(disclosure('Staff draft', turn.draft));
  detail.append(disclosure('Processing trace', turn.trace ?? {}), disclosure('Thread history', turn.history ?? []));
  if (['review', 'escalate'].includes(turn.state)) detail.append(reviewForm(id, turn));
}

export async function refreshStaff(isCurrent = () => true) {
  const data = await api('/admin/queue');
  if (!isCurrent()) return;
  queue = data;
  showQueue();
  const counts = ['queued', 'running', 'review', 'escalate', 'published'];
  const labels = { escalate: 'Escalated', review: 'In review' };
  const metrics = counts.map((state) => (labels[state] || state[0].toUpperCase() + state.slice(1)) + ' · ' + (queue.counts?.[state] || 0));
  metrics.push(queue.p50_ms == null ? 'p50 · Unavailable' : 'p50 · ' + Math.round(queue.p50_ms) + ' ms');
  metrics.push('Order requests · ' + queue.pending_requests, 'Store lookups · ' + queue.lookups,
    'Invalid drafts · ' + queue.invalid_outputs, 'Reported input tokens · ' + queue.reported_input_tokens);
  metrics.push('Manual searches · ' + queue.manual_searches, 'Retrieval abstentions · ' + queue.manual_abstentions);
  for (const rating of ['helpful', 'incorrect', 'incomplete']) {
    metrics.push('Rated ' + rating + ' · ' + (queue.feedback?.[rating] || 0));
  }
  metrics.push('Awaiting assessment · ' + queue.unassessed);
  for (const [finding, total] of Object.entries(queue.findings || {})) {
    metrics.push('Finding · ' + finding.replace('_', ' ') + ' · ' + total);
  }
  metrics.push('Oldest wait · ' + queue.oldest_wait_s + ' s');
  metrics.push('Verified · ' + queue.verified + ' of ' + queue.checked + ' checked');
  metrics.push('Handed off · ' + queue.handoffs + ' of ' + queue.decided + ' decided');
  metrics.push(queue.p95_ms == null ? 'p95 · Unavailable' : 'p95 · ' + Math.round(queue.p95_ms) + ' ms');
  metrics.push('Worker heartbeat · ' + (queue.heartbeat ? new Date(queue.heartbeat * 1000).toLocaleTimeString() : 'Unavailable'));
  find('metrics').replaceChildren(...metrics.map((text) => element('div', text, 'metric')));
}

export function clearStaff() {
  selected = undefined;
  queue = undefined;
  displayed = undefined;
  for (const id of ['filter','channel','age','query']) find(id).value = '';
  loading++;
  find('queue').replaceChildren();
  find('metrics').replaceChildren();
  detail.replaceChildren(element('h2', 'Select a turn'));
}

for (const id of ['filter','channel','age','query']) find(id).oninput = showQueue;
