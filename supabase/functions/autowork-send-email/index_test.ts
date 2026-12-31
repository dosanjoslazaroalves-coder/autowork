import { Webhook } from "npm:standardwebhooks@1.0.0";
import { mailHook } from "./index.ts";

const secret = btoa("local-test-signing-secret-32bytes");
const recipient = "owner@example.invalid";
const webhook = new Webhook(secret);

function event(email = recipient, action = "signup") {
  return JSON.stringify({ user: { email }, email_data: { email_action_type: action, token: "123456" } });
}

function request(payload: string, signed = true) {
  const id = "test-delivery";
  const now = new Date();
  return new Request("https://example.invalid/hook", {
    method: "POST",
    body: payload,
    headers: {
      "webhook-id": id,
      "webhook-timestamp": Math.floor(now.getTime() / 1000).toString(),
      "webhook-signature": signed ? webhook.sign(id, now, payload) : "invalid",
    },
  });
}

Deno.test("sends the numeric code to the authorized test recipient only", async () => {
  const calls: { url: string; init: RequestInit }[] = [];
  const handle = mailHook({ hookSecret: `v1,whsec_${secret}`, resendKey: "test", testRecipient: recipient }, async (url, init) => {
    calls.push({ url: String(url), init: init ?? {} });
    return Response.json({ id: "test-email" });
  });

  if ((await handle(request(event(), false))).status !== 401) throw new Error("Accepted an unsigned request");
  if ((await handle(request(event("other@example.invalid")))).status !== 403) throw new Error("Accepted another recipient");
  if ((await handle(request(event(recipient, "email_change")))).status !== 400) throw new Error("Accepted another action");
  if (calls.length) throw new Error("An invalid request reached the delivery provider");

  if ((await handle(request(event()))).status !== 200) throw new Error("Rejected a valid signup");
  if ((await handle(request(event(recipient, "magiclink")))).status !== 200) throw new Error("Rejected a valid login");
  if ((await handle(request(event(recipient, "recovery")))).status !== 200) throw new Error("Rejected a valid password recovery");
  const recovery = JSON.parse(String(calls.at(-1)?.init.body));
  if (recovery.subject !== "Seu código para definir a senha do AutoWork") {
    throw new Error("Sent a recovery code with an unexpected subject");
  }
  for (const call of calls) {
    const message = JSON.parse(String(call.init.body));
    if (
      call.url !== "https://api.resend.com/emails" ||
      message.from !== "AutoWork <onboarding@resend.dev>" ||
      message.to[0] !== recipient ||
      !message.text.includes("123456")
    ) {
      throw new Error("Sent an invalid delivery request");
    }
  }
});

Deno.test("a provider failure is not reported as a delivered code", async () => {
  const handle = mailHook({ hookSecret: secret, resendKey: "test", testRecipient: recipient }, async () => new Response(null, { status: 403 }));
  if ((await handle(request(event()))).status !== 502) throw new Error("The delivery failure was hidden");
});

Deno.test("the configured sender delivers signed login events to another inbox", async () => {
  const fromEmail = "acesso@contas.example.invalid";
  const otherRecipient = "reader@another.example.invalid";
  const messages: { from: string; to: string[] }[] = [];
  const handle = mailHook({ hookSecret: secret, resendKey: "test", testRecipient: recipient, fromEmail }, async (_url, init) => {
    const options: RequestInit = init ?? {};
    messages.push(JSON.parse(String(options.body)));
    return Response.json({ id: "test-email" });
  });

  if ((await handle(request(event(otherRecipient), false))).status !== 401) {
    throw new Error("Accepted an unsigned request");
  }
  if ((await handle(request(event("not an address")))).status !== 400) {
    throw new Error("Accepted an invalid recipient");
  }
  if (messages.length) throw new Error("An invalid request reached the delivery provider");
  if ((await handle(request(event(otherRecipient)))).status !== 200) throw new Error("Rejected a valid signup");
  if ((await handle(request(event(recipient, "magiclink")))).status !== 200) throw new Error("Rejected a valid login");

  const expected = [otherRecipient, recipient];
  if (messages.length !== expected.length || messages.some((message, index) =>
    message.from !== `AutoWork <${fromEmail}>` || message.to.length !== 1 || message.to[0] !== expected[index]
  )) {
    throw new Error("Sent the code to an unexpected inbox or used the wrong sender");
  }
});

Deno.test("the sandbox sender cannot be used to enable delivery to other inboxes", async () => {
  const handle = mailHook({
    hookSecret: secret,
    resendKey: "test",
    testRecipient: recipient,
    fromEmail: "onboarding@resend.dev",
  }, () => Promise.reject(new Error("An invalid sender reached the delivery provider")));
  if ((await handle(request(event()))).status !== 503) throw new Error("Accepted a sandbox sender as a verified domain");
});
