# Login do AutoWork e dados locais

Escolha **Criar conta** para confirmar um novo endereço por código de e-mail. Use **Entrar** para acessar uma conta existente. No Windows, **Manter minha conta conectada neste PC** permite reabrir o AutoWork sem pedir outro código enquanto o Supabase puder renovar a sessão. O Windows protege a credencial salva para o usuário deste PC. **Sair da conta** remove a credencial. O cadastro, o login e a renovação precisam de internet. Depois de entrar, o perfil local continua disponível durante a sessão.

O núcleo e o agendador são iniciados depois da autenticação e encerrados ao sair. O identificador da conta define o perfil SQLite no PC. Agenda, histórico, memórias, anexos e configurações do núcleo ficam nesse perfil. Preferências da interface também são separadas por conta. O atalho global é uma preferência da instalação. Esses perfis separam contas na interface do AutoWork. O acesso aos arquivos no disco segue as permissões da conta Windows.

Na primeira abertura do perfil, o usuário pode importar as bases SQLite de uma instalação anterior. A importação usa o mecanismo de backup do SQLite, preserva os arquivos originais e só pode ser atribuída a uma conta. A configuração de chaves de outros provedores continua sendo própria de cada perfil. [Backup do SQLite](https://www.sqlite.org/backup.html)

## Configurar um projeto de autenticação

1. Crie um projeto Supabase exclusivo para o AutoWork. Habilite o provedor de e-mail, o cadastro e a confirmação de e-mail.
2. Inclua `{{ .Token }}` nos modelos **Confirm sign up** e **Magic link or OTP**. Mantenha um código de seis a dez dígitos e os limites de envio e verificação do Supabase. [Login por código de e-mail](https://supabase.com/docs/guides/auth/auth-email-passwordless)
3. Para enviar códigos a outros endereços, configure um serviço SMTP personalizado ou um hook **Send Email** com um provedor de e-mail. [Configuração de SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
4. Registre a URL `https://<referencia>.supabase.co` e a chave `sb_publishable_…` nas variáveis do repositório `AUTOWORK_AUTH_URL` e `AUTOWORK_AUTH_PUBLISHABLE_KEY` antes de empacotar. Para uma instalação de teste sem essas variáveis na compilação, crie `%APPDATA%\com.autowork.desktop\auth-provider.json` com a estrutura abaixo e reabra o AutoWork. [Chaves do Supabase](https://supabase.com/docs/guides/api/api-keys)

```json
{
  "url": "https://abcdefghijklmnopqrst.supabase.co",
  "publishable_key": "sb_publishable_SUBSTITUA_PELA_CHAVE_DO_PROJETO"
}
```

O projeto precisa apenas do Supabase Auth. A agenda e o histórico continuam no SQLite e nenhuma tabela da aplicação precisa ser criada no Postgres.

## Envio por SMTP do Gmail

A configuração do AutoWork usa uma conta Gmail dedicada como remetente. Em **Authentication → Emails → SMTP Settings**, use `smtp.gmail.com` na porta `587`, informe o Gmail dedicado como usuário e remetente e guarde a senha de app no campo de senha do Supabase. O Google exige verificação em duas etapas para gerar essa senha. [Senhas de app do Google](https://support.google.com/accounts/answer/185833?hl=pt-BR)

Mantenha `{{ .Token }}` nos modelos de confirmação de cadastro e de login e deixe o hook **Send Email** desativado enquanto o SMTP estiver em uso. Confira os limites do Gmail e do Supabase antes de ampliar o número de usuários. [Limites do Gmail](https://support.google.com/mail/answer/22839?hl=pt-BR) · [Limites do Supabase Auth](https://supabase.com/docs/guides/auth/rate-limits)

## Testar o código sem SMTP próprio

No plano gratuito, o hook HTTPS **Send Email** do Supabase pode entregar o código pela API de um provedor de e-mail. Para um teste individual sem domínio próprio, o Resend permite enviar de `onboarding@resend.dev` para o endereço da própria conta Resend. Use esse mesmo endereço para pedir o código no AutoWork. Para entregar a outros endereços, será necessário verificar um domínio de envio. [Hook do Supabase](https://supabase.com/docs/guides/auth/auth-hooks/send-email-hook) · [Destinatário de teste no Resend](https://resend.com/docs/api-reference/errors)

1. Crie uma chave com permissão de envio no Resend. Guarde-a nos segredos das Edge Functions com o nome `AUTOWORK_RESEND_API_KEY`. No mesmo painel, configure `AUTOWORK_EMAIL_TEST_RECIPIENT` com o endereço da conta Resend.
2. Implante a [Edge Function](../../../supabase/functions/autowork-send-email/index.ts) no projeto. Crie um hook **Send Email → HTTPS** em **Authentication → Auth Hooks** e informe a URL da função. Grave o segredo de assinatura do hook como `AUTOWORK_EMAIL_HOOK_SECRET` nos segredos das Edge Functions. A função autentica a chamada pela assinatura Standard Webhooks e, no modo de teste, restringe o envio ao destinatário configurado.
3. Com os três segredos configurados, habilite o hook. No AutoWork, peça o código para o endereço da conta Resend, digite o código recebido diretamente no aplicativo e verifique se a Central abriu.

## Liberar o envio para outras pessoas

1. Em **Domains** no Resend, adicione um domínio ou subdomínio sob seu controle. Publique no painel DNS os registros de envio exibidos pelo Resend e aguarde o status **Verified**. [Verificar domínio no Resend](https://resend.com/docs/add-a-domain)
2. Confira se a chave de envio do Resend tem permissão para o domínio verificado. Guarde-a como `AUTOWORK_RESEND_API_KEY` nos segredos das Edge Functions do Supabase.
3. Após implantar a Edge Function atualizada, defina `AUTOWORK_EMAIL_FROM` nos segredos do Supabase com um endereço do domínio verificado, como `acesso@contas.example.com`. Com esse valor, o hook envia o código ao endereço informado no login. Para voltar ao teste individual, mantenha `AUTOWORK_EMAIL_TEST_RECIPIENT` e remova `AUTOWORK_EMAIL_FROM`. A chave usada no teste deve continuar autorizada para o remetente de teste do Resend.
4. Confira os limites de envio do Supabase e do Resend. Valide o cadastro e o login no instalador conectado usando um e-mail diferente do destinatário de teste. [Limites do Supabase Auth](https://supabase.com/docs/guides/auth/rate-limits)

## Verificar a configuração

- Crie uma conta com um endereço autorizado a receber e-mails e confira que um código incorreto mantém o aplicativo bloqueado.
- Entre com o código válido e crie uma conversa e uma rotina de teste. Feche e reabra o AutoWork com a opção de manter a conta conectada marcada. Confira que ele abre o mesmo perfil e que você consegue reencontrar a conversa no **Histórico**.
- Use **Sair da conta** e verifique que reabrir o app e acionar o atalho global levam à tela de login.
- Entre com outro e-mail e confira que os dados da primeira conta não aparecem. Volte à primeira conta para confirmar a persistência no mesmo PC.
