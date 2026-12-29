# Login do AutoWork e dados locais

O AutoWork usa o Supabase Auth para identificar a conta por um código recebido por e-mail. O primeiro código confirmado também cria a conta. O aplicativo solicita login ao iniciar. Depois de entrar, o perfil local continua disponível durante a sessão sem depender do serviço de login.

O núcleo e o agendador são iniciados depois da autenticação e encerrados ao sair. O identificador da conta define o perfil SQLite no PC. Agenda, histórico, memórias, anexos e configurações do núcleo ficam nesse perfil. Preferências da interface também são separadas por conta. O atalho global é uma preferência da instalação. Esses perfis separam contas na interface do AutoWork. O acesso aos arquivos no disco segue as permissões da conta Windows.

Na primeira abertura do perfil, o usuário pode importar as bases SQLite de uma instalação anterior. A importação usa o mecanismo de backup do SQLite, preserva os arquivos originais e só pode ser atribuída a uma conta. A configuração de chaves de outros provedores continua sendo própria de cada perfil. [Backup do SQLite](https://www.sqlite.org/backup.html)

## Configurar um projeto de autenticação

1. Crie um projeto Supabase exclusivo para o AutoWork. Habilite o provedor de e-mail, o cadastro e a confirmação de e-mail.
2. Inclua `{{ .Token }}` nos modelos **Confirm sign up** e **Magic link or OTP**. Mantenha um código de seis a dez dígitos e os limites de envio e verificação do Supabase. [Login por código de e-mail](https://supabase.com/docs/guides/auth/auth-email-passwordless)
3. Para enviar códigos a endereços externos à equipe do projeto, configure um serviço SMTP próprio no Supabase. [Configuração de SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
4. Registre a URL `https://<referencia>.supabase.co` e a chave `sb_publishable_…` nas variáveis do repositório `AUTOWORK_AUTH_URL` e `AUTOWORK_AUTH_PUBLISHABLE_KEY` antes de empacotar. Para uma instalação de teste sem essas variáveis na compilação, crie `%APPDATA%\com.autowork.desktop\auth-provider.json` com a estrutura abaixo e reabra o AutoWork. [Chaves do Supabase](https://supabase.com/docs/guides/api/api-keys)

```json
{
  "url": "https://abcdefghijklmnopqrst.supabase.co",
  "publishable_key": "sb_publishable_SUBSTITUA_PELA_CHAVE_DO_PROJETO"
}
```

O projeto precisa apenas do Supabase Auth. A agenda e o histórico continuam no SQLite e nenhuma tabela da aplicação precisa ser criada no Postgres.

## Testar o código sem SMTP próprio

No plano gratuito, o hook HTTPS **Send Email** do Supabase pode entregar o código pela API de um provedor de e-mail. Para um teste individual sem domínio próprio, o Resend permite enviar de `onboarding@resend.dev` para o endereço da própria conta Resend. Use esse mesmo endereço para pedir o código no AutoWork. Para entregar a outros endereços, será necessário verificar um domínio de envio. [Hook do Supabase](https://supabase.com/docs/guides/auth/auth-hooks/send-email-hook) · [Destinatário de teste no Resend](https://resend.com/docs/api-reference/errors)

1. Crie uma chave com permissão de envio no Resend. Guarde-a nos segredos das Edge Functions com o nome `AUTOWORK_RESEND_API_KEY`. No mesmo painel, configure `AUTOWORK_EMAIL_TEST_RECIPIENT` com o endereço da conta Resend.
2. Implante a [Edge Function de teste](../../../supabase/functions/autowork-send-email/index.ts) no projeto. Crie um hook **Send Email → HTTPS** em **Authentication → Auth Hooks** e informe a URL da função. Grave o segredo de assinatura do hook como `AUTOWORK_EMAIL_HOOK_SECRET` nos segredos das Edge Functions. A função autentica a chamada pela assinatura Standard Webhooks e restringe o envio ao destinatário configurado.
3. Com os três segredos configurados, habilite o hook. No AutoWork, peça o código para o endereço da conta Resend, digite o código recebido diretamente no aplicativo e verifique se a Central abriu.

## Verificar a configuração

- Entre com um endereço autorizado a receber e-mails e confira que um código incorreto mantém o aplicativo bloqueado.
- Entre com o código válido e crie uma conversa e uma rotina de teste. Saia e verifique que o atalho global leva à tela de login.
- Entre com outro e-mail e confira que os dados da primeira conta não aparecem. Volte à primeira conta para confirmar a persistência no mesmo PC.
