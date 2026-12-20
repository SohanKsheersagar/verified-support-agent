import { picker, refreshCommerce } from './commerce.js';
import { api, find, notice, stopVoice } from './common.js';
import { enableCustomer, refreshCustomer } from './customer.js';
import { clearStaff, refreshStaff } from './staff.js';

let role;
let generation = 0;
let timer;

function show(user) {
  const current = ++generation;
  clearTimeout(timer);
  role = user?.role;
  enableCustomer(role === 'customer');
  clearStaff();
  refreshCommerce(role);
  for (const [id, visible] of [
    ['signin', !user], ['logout', !!user], ['customer', role === 'customer'], ['staff', role === 'staff'],
  ]) find(id).hidden = !visible;
  find('identity').textContent = user?.name || '';
  if (user) poll(current, true);
}

function expired() {
  stopVoice();
  show();
  notice('Your session ended. Sign in again.');
}
window.addEventListener('support:expired', expired);

async function poll(current, initial = false) {
  try {
    if (role === 'customer') await refreshCustomer(initial);
    if (role === 'staff') await refreshStaff(() => current === generation);
  } catch (error) {
    if (current !== generation) return;
    if (error.status === 401) return expired();
    notice(error.message);
    if (initial) {
      timer = setTimeout(() => poll(current, true), 2200);
      return;
    }
  }
  if (current === generation) timer = setTimeout(() => poll(current), 2200);
}

find('login').onsubmit = async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button');
  button.disabled = true;
  notice();
  try {
    show(await api('/login', Object.fromEntries(new FormData(form))));
    form.reset();
  } catch (error) {
    notice(error.message);
  } finally {
    button.disabled = false;
  }
};

find('logout').onclick = async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  stopVoice();
  try {
    await api('/logout', {});
    notice();
    show();
    find('login').elements.account.focus();
  } catch (error) {
    notice(error.message);
  } finally {
    button.disabled = false;
  }
};

const starting = generation;
api('/me').then((user) => {
  if (starting === generation) show(user);
}).catch((error) => {
  if (starting === generation && error.status !== 401) notice(error.message);
});

picker(show);
