import { api, element } from './common.js';

export function feedback(turn, destination, refresh, report) {
  const bar = element('div', null, 'actions');
  for (const rating of ['helpful', 'incomplete', 'incorrect']) {
    const button = element('button', rating[0].toUpperCase() + rating.slice(1));
    button.type = 'button';
    button.setAttribute('aria-pressed', String(turn.rating === rating));
    button.onclick = async () => {
      try {
        await api('/threads/' + destination + '/turns/' + turn.id + '/feedback', { rating });
        await refresh();
      } catch (error) { report(error); }
    };
    bar.append(button);
  }
  return bar;
}

export function assessment(turn, report) {
  const { rating, updated, reviewer, finding } = turn.feedback;
  const box = element('div', null, 'actions');
  box.append(element('strong', 'Customer rating · ' + rating));
  if (reviewer) box.append(element('span', finding + ' · ' + reviewer));
  if (reviewer || rating === 'helpful') return box;
  const select = element('select');
  select.setAttribute('aria-label', 'Cause of customer feedback');
  select.add(new Option('Choose a finding', ''));
  for (const value of ['speech','intent','context','retrieval','policy','answer','no_error']) {
    select.add(new Option(value.replace('_',' '), value));
  }
  const save = element('button', 'Record assessment');
  save.type = 'button';
  save.disabled = true;
  select.onchange = () => { save.disabled = !select.value; };
  save.onclick = async () => {
    save.disabled = select.disabled = true;
    try {
      await api('/admin/turns/' + turn.id + '/feedback', {rating_time: updated, finding: select.value});
      box.replaceChildren(element('p', 'Assessment recorded · ' + select.selectedOptions[0].text));
    } catch (error) {
      report(error);
      save.disabled = select.disabled = false;
    }
  };
  box.append(select, save);
  return box;
}
