import { element } from './common.js';

const stamp = time => new Date(time * 1000).toLocaleString();

function evidence(step) {
  const block = element('details');
  block.append(element('summary', [stamp(step.created), step.channel, step.question].join(' · ')));
  block.append(element('p', [step.reason, step.version, step.reviewer].filter(Boolean).join(' · ')));
  const checks = step.checks || [];
  const fallback = checks.length ? [] : [step.lookup, step.policy];
  for (const check of checks) {
    const title = { order_status: 'Shipment', return_check: 'Return eligibility', refund_status: 'Refund' };
    block.append(element('strong', title[check.intent]), element('p', check.answer));
    if (check.policy_wording) block.append(element('p', check.policy_wording));
    block.append(element('small', [...check.records, check.policy_version].filter(Boolean).join(' · ')));
  }
  if (checks.length && step.next_step === 'staff') block.open = true;
  for (const text of [...fallback, step.decision, step.reply]) {
    if (text) block.append(element('p', text));
  }
  if (step.evidence) {
    block.append(element('p', step.evidence.answer), element('small', 'Saved version ' + step.evidence.version));
  }
  if (step.candidates.length) {
    block.append(element('p', 'Search candidates · check applicability', 'muted'));
    for (const id of step.candidates) {
      const link = element('a', id);
      link.href = '/articles/' + encodeURIComponent(id);
      link.target = '_blank';
      link.rel = 'noopener';
      block.append(link, document.createTextNode(' '));
    }
  }
  return block;
}

export function ticketPanel(ticket) {
  const panel = element('section');
  const info = ticket.investigation;
  panel.append(
    element('h2', ticket.id + ' · ' + (ticket.closed ? 'Closed' : ticket.priority)),
    element('p', [ticket.name, ticket.tier, stamp(ticket.opened), ticket.reason].join(' · ')),
    element('strong', 'Customer reports'),
    ...ticket.requests.map(request => element('p', request)),
  );
  if (ticket.actions?.length) {
    panel.append(element('p', 'Requested actions awaiting review · ' + ticket.actions.join(', ')));
  }
  for (const [issue, item] of Object.entries(info.issues || {})) {
    panel.append(element('p', issue + ' · ' + (item || 'Item unclear')));
  }
  for (const note of info.notes || []) {
    if (!ticket.requests.includes(note)) panel.append(element('p', note));
  }
  panel.append(element('strong', 'Investigation'));
  for (const finding of info.findings || []) panel.append(element('p', finding));
  if (info.pending) panel.append(element('p', 'Outstanding · ' + info.pending));
  if (ticket.record_error) panel.append(element('p', ticket.record_error));
  if (ticket.records.length) panel.append(element('strong', 'Current order records'));
  for (const line of ticket.records) {
    const facts = [line.id, line.item, line.membership, line.shipment, line.status, line.delivered, line.tracking];
    panel.append(element('p', facts.filter(Boolean).join(' · ')));
    for (const c of line.cases) {
      const status = [c.id, c.kind, c.state, c.refund_status, c.updated];
      if (c.refund_cents != null) status.push('$' + (c.refund_cents / 100).toFixed(2));
      panel.append(element('p', status.filter(Boolean).join(' · ')));
    }
  }
  panel.append(element('strong', 'Conversation and sources'), ...ticket.steps.map(evidence));
  panel.append(element('strong', 'Next step'), element('p', ticket.next_action));
  return panel;
}
