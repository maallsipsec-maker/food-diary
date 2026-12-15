const $ = s => document.querySelector(s);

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
  toggleBtn.setAttribute('aria-label', show ? 'Jelszó elrejtése' : 'Jelszó megjelenítése');
  toggleBtn.title = show ? 'Jelszó elrejtése' : 'Jelszó megjelenítése';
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
    showError('Add meg a felhasználónevet és a jelszót.');
    (!username ? userEl : passEl).focus();
    return;
  }

  btnEl.disabled = true;
  btnEl.textContent = 'Belépés…';

  try {
    const r = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ username, password, remember: remEl.checked })
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) {
      showError(data.error || 'Sikertelen bejelentkezés.');
      passEl.select();
      return;
    }
    location.replace('/');
  } catch (_) {
    showError('A szerver nem érhető el. Ellenőrizd a hálózatot.');
  } finally {
    btnEl.disabled = false;
    btnEl.textContent = 'Belépés';
  }
});
