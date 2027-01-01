import {invoke} from './bridge.js';
import {$, notice} from './dom.js';

const loginForm = $('#account-email-form');
const registrationForm = $('#account-register-form');
const recoveryForm = $('#account-recover-form');
const codeForm = $('#account-code-form');
const passwordForm = $('#account-password-form');
const profileChoice = $('#account-profile-choice');
const retryChoice = $('#account-retry-choice');
let email = '';
let codePurpose = 'signup';
let rememberSupported = false;
let loading = false;
export let profileKey = '';

function page(title, intro, form) {
  $('#account-title').textContent = title;
  $('#account-intro').textContent = intro;
  for (const panel of [loginForm, registrationForm, recoveryForm, codeForm, passwordForm, profileChoice, retryChoice]) {
    if (panel !== form) {
      for (const password of panel.querySelectorAll('input[type="password"]')) password.value = '';
    }
    panel.hidden = panel !== form;
  }
  $('#account-status').textContent = '';
}

function showLogin(address = '') {
  page('Entrar no AutoWork', 'Use o e-mail e a senha da sua conta.', loginForm);
  $('#account-email').value = address;
  $(address ? '#account-password' : '#account-email').focus();
}

function showRegistration(address = '') {
  page('Criar conta no AutoWork', 'Preencha seus dados. Enviaremos um código para confirmar seu e-mail.', registrationForm);
  registrationForm.reset();
  $('#register-email').value = address;
  $('#register-name').focus();
}

function showRecovery(address = '') {
  page('Definir ou recuperar senha', 'Se você usava códigos para entrar, confirme seu e-mail aqui para definir sua primeira senha.', recoveryForm);
  $('#recover-email').value = address;
  $('#recover-email').focus();
}

function showCode(purpose, address, sent = false) {
  email = address;
  codePurpose = purpose;
  const intro = purpose === 'password'
    ? `Se houver uma conta para ${email}, você receberá um código para definir a senha.`
    : sent ? `Digite o código de confirmação enviado para ${email}.`
           : `Use o código de cadastro de ${email} ou peça outro em «Reenviar código».`;
  page('Confirme seu e-mail', intro, codeForm);
  $('#account-remember-label').hidden = !rememberSupported || purpose === 'password';
  $('#account-code').value = '';
  $('#account-code').focus();
}

async function busy(task) {
  if (loading) return;
  loading = true;
  const form = $('#account-shell');
  form.setAttribute('aria-busy', 'true');
  const buttons = [...form.querySelectorAll('button')];
  for (const button of buttons) button.disabled = true;
  try {
    await task();
  } catch (error) {
    $('#account-status').textContent = String(error);
  } finally {
    for (const button of buttons) button.disabled = false;
    form.setAttribute('aria-busy', 'false');
    loading = false;
  }
}

async function openWorkspace(account) {
  profileKey = account.profile_key;
  $('#active-account-email').textContent = account.email;
  const sessionNotice = $('#active-account-notice');
  sessionNotice.textContent = account.session_notice || '';
  sessionNotice.hidden = !account.session_notice;
  $('#account-shell').hidden = true;
  $('.app-shell').hidden = false;
  $('.skip-link').hidden = false;
  try {
    await import('./main.js');
    if (account.session_notice) {
      $('#active-account').open = true;
      notice(account.session_notice);
    }
  } catch (error) {
    $('#account-shell').hidden = false;
    $('.app-shell').hidden = true;
    $('.skip-link').hidden = true;
    throw error;
  }
}

async function showAccount(account) {
  rememberSupported = account.remember_supported === true;
  $('#account-login-remember-label').hidden = !rememberSupported;
  if (account.active) {
    await openWorkspace(account);
  } else if (account.email) {
    if (!account.legacy_available) {
      page('Abrir seu perfil', 'Os dados desta conta ficam neste PC.', profileChoice);
      $('#account-import').hidden = true;
      $('#account-empty').textContent = 'Abrir perfil';
      await openWorkspace(await invoke('account_open_profile', {importLegacy: false}));
      return;
    }
    page('Dados deste PC', 'Há uma agenda ou histórico de uma instalação anterior. Você pode copiar esses dados para sua conta. Os arquivos originais serão preservados.', profileChoice);
    $('#account-import').hidden = false;
    $('#account-empty').textContent = 'Começar com perfil vazio';
    $('#account-import').focus();
  } else if (account.configured) {
    showLogin();
    $('#account-status').textContent = account.session_notice || '';
  } else {
    page('Login indisponível', 'O provedor de login do AutoWork ainda precisa ser configurado nesta instalação.');
  }
}

async function restoreAccount() {
  page('Abrindo o AutoWork', 'Verificando sua sessão…');
  let account;
  try {
    account = await invoke('account_status');
  } catch (error) {
    page('Não foi possível abrir sua sessão', 'Tente novamente ou entre com e-mail e senha.', retryChoice);
    throw error;
  }
  await showAccount(account);
}

$('#account-mode').addEventListener('click', () => showRegistration($('#account-email').value.trim()));
$('#register-back').addEventListener('click', () => showLogin($('#register-email').value.trim()));
$('#account-recover').addEventListener('click', () => showRecovery($('#account-email').value.trim()));
$('#recover-back').addEventListener('click', () => showLogin($('#recover-email').value.trim()));
$('#account-confirm').addEventListener('click', () => {
  const input = $('#account-email');
  if (input.reportValidity()) showCode('signup', input.value.trim());
});
$('#account-retry').addEventListener('click', () => void busy(restoreAccount));
$('#account-use-password').addEventListener('click', () => void busy(async () => {
  await invoke('account_sign_out');
  await restoreAccount();
}));

loginForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const account = await invoke('account_sign_in', {
      email: $('#account-email').value.trim(),
      password: $('#account-password').value,
      remember: rememberSupported && $('#account-login-remember').checked
    });
    await showAccount(account);
  });
});
registrationForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const registration = {
      name: $('#register-name').value.trim(),
      preferredName: $('#register-preferred-name').value.trim(),
      gender: $('#register-gender').value,
      email: $('#register-email').value.trim(),
      emailConfirmation: $('#register-email-confirmation').value.trim(),
      password: $('#register-password').value,
      passwordConfirmation: $('#register-password-confirmation').value
    };
    if (registration.email.toLowerCase() !== registration.emailConfirmation.toLowerCase()) {
      throw new Error('Os endereços de e-mail precisam ser iguais.');
    }
    if (registration.password !== registration.passwordConfirmation) throw new Error('As senhas precisam ser iguais.');
    await invoke('account_register', {registration});
    registrationForm.reset();
    showCode('signup', registration.email, true);
  });
});
recoveryForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const address = $('#recover-email').value.trim();
    await invoke('account_request_password_code', {email: address});
    showCode('password', address, true);
  });
});
codeForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const code = $('#account-code').value;
    if (codePurpose === 'password') {
      await invoke('account_verify_password_code', {email, code});
      $('#account-code').value = '';
      page('Definir senha', 'Escolha a senha que você usará para entrar no AutoWork.', passwordForm);
      $('#recover-password').focus();
      return;
    }
    const account = await invoke('account_verify_signup', {
      email, code, remember: rememberSupported && $('#account-remember').checked
    });
    $('#account-code').value = '';
    await showAccount(account);
  });
});
$('#account-resend').addEventListener('click', () => void busy(async () => {
  await invoke(codePurpose === 'signup' ? 'account_resend_signup' : 'account_request_password_code', {email});
  $('#account-status').textContent = codePurpose === 'signup' ? 'Novo código solicitado.' : 'Se houver uma conta, um novo código será enviado.';
  $('#account-code').focus();
}));
$('#account-back').addEventListener('click', () => {
  $('#account-code').value = '';
  if (codePurpose === 'signup') showLogin(email);
  else showRecovery(email);
});
passwordForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const password = $('#recover-password').value;
    const confirmation = $('#recover-password-confirmation').value;
    if (password !== confirmation) throw new Error('As senhas precisam ser iguais.');
    await invoke('account_set_password', {password, confirmation});
    showLogin(email);
    $('#account-status').textContent = 'Senha salva. Entre com seu e-mail e a nova senha.';
  });
});
$('#password-back').addEventListener('click', () => void busy(async () => {
  await invoke('account_sign_out');
  showLogin(email);
}));
for (const [selector, importLegacy] of [['#account-import', true], ['#account-empty', false]]) {
  $(selector).addEventListener('click', () => void busy(async () => {
    const account = await invoke('account_open_profile', {importLegacy});
    if (importLegacy) {
      try {
        const legacy = localStorage.getItem('autowork.desktop.preferences.v1');
        if (legacy) localStorage.setItem(`autowork.desktop.preferences.v1.${account.profile_key}`, legacy);
      } catch { /* The SQLite profile is already available if browser storage is disabled. */ }
    }
    await openWorkspace(account);
  }));
}
$('#account-cancel').addEventListener('click', () => void busy(async () => {
  await invoke('account_sign_out');
  showLogin();
}));
$('#account-sign-out').addEventListener('click', async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    await invoke('account_sign_out');
    location.replace(location.pathname);
  } catch (error) {
    notice(error);
    button.disabled = false;
  }
});
void busy(restoreAccount);
