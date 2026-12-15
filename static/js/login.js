import {t,applyDom} from './i18n.js';

const $ = s => document.querySelector(s);
applyDom();

const form = $('#loginForm');
const userEl = $('#loginUser');
const passEl = $('#loginPass');
const remEl = $('#loginRemember');
const errEl = $('#loginError');
const btnEl = $('#loginBtn');
const toggleBtn = $('#togglePw');
const eyeOpen = $('#eyeOpen');
const eyeOff = $('#eyeOff');

function showError(msg) {
  errEl.textContent = msg;
  errEl.hidden = false;
}

toggleBtn.addEventListener('click', () => {
  const show = passEl.type === 'password';
  passEl.type = show ? 'text' : 'password';
  toggleBtn.setAttribute('aria-pressed', String(show));
  const label = t(show ? 'login.hidePw' : 'login.showPw');
  toggleBtn.setAttribute('aria-label', label);
  toggleBtn.title = label;
  eyeOpen.hidden = show;
  eyeOff.hidden = !show;
  passEl.focus();
});

form.addEventListener('submit', async ev => {
  ev.preventDefault();
  errEl.hidden = true;

  const username = userEl.value.trim();
  const password = passEl.value;
  if (!username || !password) {
    showError(t('login.err.empty'));
    (!username ? userEl : passEl).focus();
    return;
  }

  btnEl.disabled = true;
  btnEl.textContent = t('login.busy');

  try {
    const r = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ username, password, remember: remEl.checked })
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) {
      // a szerver magyar hibaszövege helyett a státuszkód szerinti fordítás
      showError(t(r.status === 429 ? 'login.err.tooMany' : r.status === 401 ? 'login.err.bad' : 'login.err.failed'));
      passEl.select();
      return;
    }
    location.replace('/');
  } catch (_) {
    showError(t('login.err.offline'));
  } finally {
    btnEl.disabled = false;
    btnEl.textContent = t('login.submit');
  }
});
