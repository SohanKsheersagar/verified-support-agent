import { api, element, find, notice, row, stopVoice } from './common.js';

const message = find('message');
const timeline = find('timeline');
const voiceTurns = new Set();
let thread;
let threads = [];
let active = false;
let sending = false;
let request;
let previous;
let detailsRequest = 0;
let session = 0;

function renderThreads() {
  find('threads').replaceChildren(...threads.map(({ id, title }) =>
    row(title || 'New conversation', thread === id, () => open(id).catch(report))));
}

function report(error) {
  if (error.status === 401) window.dispatchEvent(new Event('support:expired'));
  else notice(error.message);
}

function bubble(label, text, outgoing = false) {
  const box = element('div', null, outgoing ? 'message outgoing' : 'message');
  box.append(element('strong', label), element('p', text));
  return box;
}

async function refreshHistory() {
  if (!thread) return;
  const current = ++detailsRequest;
  const turns = await api('/threads/' + thread);
  if (!active || current !== detailsRequest) return;
  find('send').disabled = sending || turns.some(({ state }) => state === 'queued' || state === 'running');
  const snapshot = JSON.stringify(turns);
  const publishedVoice = turns.filter(({ id, state }) => state === 'published' && voiceTurns.delete(id));
  if (previous === snapshot) {
    for (const { id } of publishedVoice) window.dispatchEvent(new CustomEvent('support:reply', { detail: { id } }));
    return;
  }
  const newTurns = previous === undefined || turns.length > JSON.parse(previous).length;
  const atBottom = timeline.scrollHeight - timeline.clientHeight - timeline.scrollTop < 24;
  previous = snapshot;
  const content = document.createDocumentFragment();
  if (!turns.length) content.append(element('p', 'Send a message to start this conversation.', 'muted'));
  for (const turn of turns) {
    content.append(bubble(turn.channel === 'voice' ? 'You · Voice' : 'You', turn.question, true));
    if (turn.state === 'published') {
      const reply = bubble(turn.human ? 'Support team · Human reply' : 'Trailhead support', turn.reply);
      if (turn.source) {
        const source = element('a', 'Source · ' + turn.source);
        source.href = '/articles/' + encodeURIComponent(turn.source);
        reply.append(source);
      }
      if (turn.ticket_id) reply.append(element('p', 'Case ' + turn.ticket_id, 'muted'));
      content.append(reply);
    } else {
      const status = {
        review: 'I’ve passed your question to our team so they can check the details.',
        escalate: 'I’ve flagged this for priority review. Please keep passwords and card details out of chat.',
        failed: 'Processing failed. Please try again.',
      }[turn.state] || 'Working on your message…';
      content.append(bubble(turn.ticket_id || 'Conversation status', status));
    }
  }
  timeline.replaceChildren(content);
  if (atBottom || newTurns) timeline.scrollTop = timeline.scrollHeight;
  for (const { id } of publishedVoice) window.dispatchEvent(new CustomEvent('support:reply', { detail: { id } }));
}

async function open(id) {
  if (sending) return;
  stopVoice();
  voiceTurns.clear();
  thread = id;
  previous = undefined;
  request = undefined;
  message.value = '';
  delete message.dataset.transcript;
  renderThreads();
  find('threadRef').textContent = id ? 'Reference ' + id : '';
  find('compose').hidden = !id;
  timeline.replaceChildren(element('p', id ? 'Loading conversation…' : 'Start a conversation to get help with your order or gear.', 'muted'));
  if (id) find('send').disabled = true;
  await refreshHistory();
}

export async function refreshCustomer(initial = false) {
  const current = session;
  const list = await api('/threads');
  if (!active || session !== current) return;
  if (JSON.stringify(list) !== JSON.stringify(threads)) {
    threads = list;
    renderThreads();
  }
  if (initial) await open(threads[0]?.id);
  else await refreshHistory();
}

export function enableCustomer(enabled) {
  active = enabled;
  session++;
  if (enabled) return;
  thread = undefined;
  threads = [];
  request = undefined;
  previous = undefined;
  voiceTurns.clear();
  detailsRequest++;
  timeline.replaceChildren();
  find('threads').replaceChildren();
  find('threadRef').textContent = '';
  find('compose').hidden = true;
  message.value = '';
  delete message.dataset.transcript;
}

find('newThread').onclick = async (event) => {
  const button = event.currentTarget;
  if (sending) return;
  button.disabled = true;
  // The previous conversation remains visible until the new thread is ready.
  message.disabled = true;
  const current = session;
  notice();
  try {
    const { id } = await api('/threads', {});
    if (!active || session !== current) return;
    await refreshCustomer();
    if (!active || session !== current) return;
    await open(id);
  } catch (error) {
    report(error);
  } finally {
    button.disabled = false;
    message.disabled = false;
    if (active && session === current) message.focus();
  }
};

find('compose').onsubmit = async (event) => {
  event.preventDefault();
  const text = message.value.trim();
  if (!active || !thread || !text || sending || message.disabled) return;
  const channel = message.value === message.dataset.transcript ? 'voice' : 'text';
  const destination = thread;
  voiceTurns.clear();
  stopVoice();
  if (request?.text !== text || request?.channel !== channel) {
    request = { message_id: crypto.randomUUID(), text, channel };
  }
  sending = true;
  find('send').disabled = true;
  notice();
  try {
    const result = await api('/threads/' + destination + '/turns', request);
    if (destination !== thread) return;
    if (channel === 'voice') voiceTurns.add(result.id);
    if (message.value.trim() === text) {
      message.value = '';
      delete message.dataset.transcript;
    }
    request = undefined;
  } catch (error) {
    report(error);
  } finally {
    sending = false;
    if (destination === thread) {
      find('send').disabled = false;
      refreshHistory().catch(report);
    }
  }
};
