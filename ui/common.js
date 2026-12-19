export const find = (id) => document.getElementById(id);

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export async function api(path, body) {
  const response = await fetch(path, body === undefined ? undefined : {
    method: 'POST',
    headers: { 'X-Support': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const error = new Error(typeof data.detail === 'string' ? data.detail : 'Request failed. Try again.');
    error.status = response.status;
    throw error;
  }
  return response.json();
}

export function notice(text = '') {
  find('notice').textContent = text;
  find('notice').hidden = !text;
}

export function row(label, selected, action) {
  const button = element('button', label);
  button.type = 'button';
  button.setAttribute('aria-current', String(selected));
  button.addEventListener('click', action);
  return button;
}

export function stopVoice() {
  window.dispatchEvent(new Event('support:stop'));
}
