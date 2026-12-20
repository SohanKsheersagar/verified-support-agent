import { api, element, find, notice } from './common.js';

const kinds = {
  return: 'Return', refund: 'Refund review', exchange: 'Exchange', replacement: 'Replacement',
  address: 'Change address', cancellation: 'Cancel item', missing: 'Report missing delivery',
};
const conditions = {
  other: 'Other or unsure', unused: 'Unused, original condition with tags', damaged: 'Arrived damaged',
  wrong: 'Wrong item', defective: 'Defective', used: 'Used or tags removed',
};
const money = cents => '$' + (cents / 100).toFixed(2);
const readable = value => value.replaceAll('_', ' ');
let generation = 0;

function button(label, action) {
  const node = element('button', label);
  node.type = 'button';
  node.onclick = async () => {
    node.disabled = true;
    notice();
    try {
      await action();
    } catch (error) {
      if (node.isConnected) notice(error.message);
    } finally {
      node.disabled = false;
    }
  };
  return node;
}

export async function picker(show) {
  try {
    const people = await api('/demo/customers');
    const box = find('demoProfiles');
    if (!people.length) return;
    box.hidden = false;
    box.append(element('strong', 'Try a fictional customer'));
    for (const user of people) {
      box.append(button(user.name, async () => show(await api('/demo/customers/' + user.id, {}))));
    }
  } catch (error) {
    notice(error.message);
  }
}

function select(parent, label, options) {
  const field = element('label', label);
  const input = element('select');
  for (const [key, text] of Object.entries(options)) input.add(new Option(text, key));
  field.append(input);
  parent.append(field);
  return input;
}

function order(line) {
  const card = element('details');
  card.append(element('summary', line.order_id + ' · ' + line.item + ' × ' + line.quantity + ' · ' + line.status));
  card.append(element('p', [line.membership + ' at purchase', line.shipment, line.delivered, line.tracking,
    money(line.unit_cents) + ' each', line.final_sale && 'Final sale'].filter(Boolean).join(' · ')));
  for (const c of line.cases) {
    const detail = c.refund_status ? c.refund_status + ' ' + money(c.refund_cents) : readable(c.state);
    card.append(element('p', kinds[c.kind] + ' × ' + c.quantity + ' · ' + detail));
  }
  const fields = element('div', null, 'orderFields');
  const kind = select(fields, 'How can we help?', kinds);
  const reason = select(fields, 'Item condition', conditions);
  const qty = select(fields, 'Quantity', Object.fromEntries(Array.from({length: line.quantity}, (_, i) => [i+1, i+1])));
  const result = element('div');
  result.setAttribute('aria-live', 'polite');
  const path = '/items/' + encodeURIComponent(line.id);
  let revision = 0;
  fields.onchange = () => { revision++; result.replaceChildren(); };
  const preview = button('Check options', async () => {
    const current = ++revision;
    result.replaceChildren();
    const request = {kind: kind.value, reason: reason.value, quantity: Number(qty.value)};
    const offer = await api(path + '/preview', request);
    if (current !== revision || !card.isConnected) return;
    result.append(element('p', offer.explanation));
    if (offer.outcome === 'blocked') return;
    const title = offer.outcome === 'eligible' ? 'Confirm return' : 'Send for review';
    result.append(button(title, async () => {
      const receipt = await api(path + '/confirm', {...request, fingerprint: offer.fingerprint, confirm: true});
      if (!card.isConnected) return;
      notice(receipt.state === 'return_created' ? 'Your return is open. We’ll review the item before issuing a refund.'
        : 'We received your request. Our team will check it.');
      await refreshCommerce('customer');
    }));
  });
  card.append(fields, preview, result);
  return card;
}

function staffRequest(record) {
  const card = element('details');
  const total = money(record.unit_cents * record.quantity - record.fee_cents);
  card.append(element('summary', [record.order_id, kinds[record.kind], record.item, readable(record.state)].join(' · ')));
  card.append(element('p', [record.customer_id, record.membership, record.policy_version,
    conditions[record.reason], 'Qty ' + record.quantity, 'Fee ' + money(record.fee_cents)].join(' · ')));
  const note = element('input');
  note.maxLength = 300;
  const label = element('label', 'Decision reason (required)');
  label.append(note);
  card.append(label);
  const actions = {
    staff_review: {accept: 'Accept request', decline: 'Decline'},
    return_created: {inspect: 'Confirm inspection passed', decline: 'Decline after inspection'},
    awaiting_approval: {approve_refund: 'Approve simulated refund of ' + total, decline: 'Decline refund'},
  };
  for (const [action, name] of Object.entries(actions[record.state])) {
    card.append(button(name, async () => {
      if (note.value.trim().length < 2) return notice('Please explain your decision.');
      await api('/admin/requests/' + record.id, {action, note: note.value.trim()});
      if (card.isConnected) await refreshCommerce('staff');
    }));
  }
  return card;
}

export async function refreshCommerce(role) {
  const current = ++generation;
  find('myOrders').replaceChildren();
  find('requests').replaceChildren();
  if (!role) return;
  const staff = role === 'staff';
  const target = find(staff ? 'requests' : 'myOrders');
  target.append(button('Refresh', () => refreshCommerce(role)));
  try {
    const records = await api(staff ? '/admin/requests' : '/orders');
    if (current !== generation) return;
    if (!records.length) target.append(element('p', staff ? 'No pending requests.' : 'No orders yet.'));
    for (const record of records) target.append(staff ? staffRequest(record) : order(record));
  } catch (error) {
    if (current === generation) notice(error.message);
  }
}
