import {invoke} from './bridge.js';
import {$, notice} from './dom.js';

const emailForm = $('#account-email-form');
const codeForm = $('#account-code-form');
const profileChoice = $('#account-profile-choice');
const retryChoice = $('#account-retry-choice');
let email = '';
let createAccount = false;
let loading = false;
export let profileKey = '';

function page(title, intro, form) {
  $('#account-title').textContent = title;
  $('#account-intro').textContent = intro;
  for (const panel of [emailForm, codeForm, profileChoice, retryChoice]) panel.hidden = panel !== form;
  $('#account-status').textContent = '';
}

function showEmail() {
  const title = createAccount ? 'Criar conta no AutoWork' : 'Entrar no AutoWork';
  const intro = createAccount
    ? 'Confirme seu e-mail para criar sua conta. Suas conversas ficam neste PC.'
    : 'Use o e-mail da sua conta para receber um código de acesso.';
  page(title, intro, emailForm);
  $('#account-mode').textContent = createAccount ? 'Já tenho conta' : 'Criar conta';
  $('#account-email').focus();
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
  $('#account-remember-label').hidden = account.remember_supported !== true;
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
    showEmail();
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
    page('Não foi possível abrir sua sessão', 'Tente novamente para manter a sessão salva ou solicite um novo código.', retryChoice);
    throw error;
  }
  await showAccount(account);
}

$('#account-mode').addEventListener('click', () => {
  createAccount = !createAccount;
  showEmail();
});
$('#account-retry').addEventListener('click', () => void busy(restoreAccount));
$('#account-use-code').addEventListener('click', () => void busy(async () => {
  await invoke('account_sign_out');
  await restoreAccount();
}));

emailForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    email = $('#account-email').value.trim();
    await invoke('account_request_code', {email, createAccount});
    page('Confira seu e-mail', `Digite o código enviado para ${email}.`, codeForm);
    $('#account-verify').textContent = createAccount ? 'Criar conta' : 'Entrar';
    $('#account-code').value = '';
    $('#account-code').focus();
  });
});
codeForm.addEventListener('submit', event => {
  event.preventDefault();
  void busy(async () => {
    const account = await invoke('account_verify_code', {
      email, code: $('#account-code').value,
      remember: !$('#account-remember-label').hidden && $('#account-remember').checked
    });
    $('#account-code').value = '';
    await showAccount(account);
  });
});
$('#account-resend').addEventListener('click', () => void busy(async () => {
  await invoke('account_request_code', {email, createAccount});
  $('#account-status').textContent = 'Novo código enviado.';
  $('#account-code').focus();
}));
$('#account-back').addEventListener('click', showEmail);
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
  showEmail();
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
