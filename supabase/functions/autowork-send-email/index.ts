import { Webhook } from "npm:standardwebhooks@1.0.0";

const SEND_EMAIL = "https://api.resend.com/emails";

interface Settings {
  hookSecret: string;
  resendKey: string;
  testRecipient: string;
  fromEmail?: string;
}

function fail(status: number, message: string): Response {
  return Response.json({ error: { http_code: status, message } }, { status });
}

export function mailHook(settings: Settings, send: typeof fetch = fetch) {
  const secret = settings.hookSecret.replace(/^v1,whsec_/, "");
  const testRecipient = settings.testRecipient.trim().toLowerCase();
  const fromEmail = settings.fromEmail?.trim() ?? "";
  const invalidSender = fromEmail !== "" &&
    (!/^[\w.+-]+@(?:[a-z0-9-]+\.)+[a-z0-9-]+$/i.test(fromEmail) ||
      /@(?:[^@]+\.)?resend\.dev$/i.test(fromEmail));

  return async (request: Request): Promise<Response> => {
    if (request.method !== "POST") return fail(405, "Método não permitido.");
    if (!secret || !settings.resendKey || invalidSender || (!fromEmail && !testRecipient)) {
      return fail(503, "Remetente de e-mail ainda não configurado.");
    }

    let event: {
      user?: { email?: unknown };
      email_data?: { token?: unknown; email_action_type?: unknown };
    };
    try {
      event = new Webhook(secret).verify(
        await request.text(),
        Object.fromEntries(request.headers),
      ) as typeof event;
    } catch {
      return fail(401, "Assinatura do hook inválida.");
    }

    const email = event?.user?.email;
    const action = event?.email_data?.email_action_type;
    const code = event?.email_data?.token;
    const destination = typeof email === "string" ? email.trim() : "";
    if (!fromEmail && destination.toLowerCase() !== testRecipient) {
      return fail(403, "Destinatário fora do teste autorizado.");
    }
    if (!/^[^\s@<>]+@[^\s@<>]+$/.test(destination)) {
      return fail(400, "Destinatário inválido.");
    }
    if ((action !== "signup" && action !== "magiclink" && action !== "recovery") ||
        typeof code !== "string" || !/^\d{6,10}$/.test(code)) {
      return fail(400, "Evento de login não aceito.");
    }
    const purpose = action === "recovery" ? "para definir sua senha" : "de acesso";

    const deliveryId = request.headers.get("webhook-id");
    if (!deliveryId || deliveryId.length > 230) {
      return fail(400, "Identificador do evento inválido.");
    }

    try {
      const result = await send(SEND_EMAIL, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${settings.resendKey}`,
          "Content-Type": "application/json",
          "Idempotency-Key": `autowork-login/${deliveryId}`,
        },
        body: JSON.stringify({
          from: `AutoWork <${fromEmail || "onboarding@resend.dev"}>`,
          to: [destination],
          subject: action === "recovery" ? "Seu código para definir a senha do AutoWork" : "Seu código de acesso ao AutoWork",
          text: `Seu código ${purpose} é ${code}. Digite-o no aplicativo AutoWork. Se você não pediu este código, ignore este e-mail.`,
        }),
        redirect: "error",
        signal: AbortSignal.timeout(3500),
      });
      if (!result.ok) return fail(502, "O provedor de e-mail recusou o envio.");
    } catch {
      return fail(502, "O provedor de e-mail não respondeu.");
    }

    return Response.json({});
  };
}

export default {
  fetch(request: Request) {
    return mailHook({
      hookSecret: Deno.env.get("AUTOWORK_EMAIL_HOOK_SECRET") ?? "",
      resendKey: Deno.env.get("AUTOWORK_RESEND_API_KEY") ?? "",
      testRecipient: Deno.env.get("AUTOWORK_EMAIL_TEST_RECIPIENT") ?? "",
      fromEmail: Deno.env.get("AUTOWORK_EMAIL_FROM"),
    })(request);
  },
};
