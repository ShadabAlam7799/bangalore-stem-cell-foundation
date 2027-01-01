# GCC patient assistant

The floating launcher opens the language and contact menu. The home page also has a live GCC/Bangalore clock and a shortcut directly into chat. WhatsApp and calling are disabled inside the assistant. The international enquiry form is the only active handoff. The conversation does not submit an enquiry.

## Enable DeepSeek

Set a **Secret** named `DEEPSEEK_API_KEY` in the **bangalore-stem-cell-foundation** Worker under Settings → Variables and Secrets. Alternatively, from the project root in Windows PowerShell, run

```powershell
npx.cmd --yes --package=node@22.22.0 --package=wrangler@4.177.0 wrangler secret put DEEPSEEK_API_KEY
```

Enter the value only at the hidden prompt. This command publishes a new Worker version. See [Worker secrets](https://developers.cloudflare.com/workers/configuration/secrets/). Never put secrets in Git, build variables, static JavaScript, screenshots or chat. Confirm provider terms, privacy notices and medical content review before enabling third-party processing. Set spend limits on the provider account.

For local testing create an ignored `.dev.vars` in the project root with a single line `DEEPSEEK_API_KEY=your-local-key`. Use a dedicated test key. Then run

```sh
uv run --env-file .dev.vars uvicorn local:app --reload
```

Wrangler dev loads this file automatically. Local and deployed secrets are independent. No SQL migration is needed.

## Test a reply in the developer playground

Open **AI assistant** at `/admin/assistant` and use synthetic questions only. Select **Local guide only** to test without calling the AI provider. Leave it unchecked to use the same routing as public chat. A configured provider may charge for that request.

1. Choose a language and a Gulf country. Use the sample visa question or write your own. Changing the interface language translates the sample and leaves custom questions intact. The assistant chooses its reply language from the question first.
2. For a follow-up test, open **Conversation context**. Set the page topic and the first answer ID from the previous reply. Each run uses the context you select.
3. Click **Test assistant** once. Switch views to inspect that same run without another provider request.

| View | What to check |
| --- | --- |
| **Answer IDs** | Inspect the order, source and clickable links for each paragraph. The server can append guide content after AI selections. |
| **Visitor preview** | Read the combined reply with one source label, the same text direction and the same links as the public widget. Playground links open in a new tab so the test remains available. |
| **JSON** | Inspect the submitted playground request and validated API response. The browser adds links using the answer ID. Provider credentials and raw model output are excluded. |

With **Local guide only** selected, try “What visa documents do I need?” and check for **India Visa Online** under `visa`. Try “أين يقع المركز؟” and check that `center` links to `/ar/leadership/`. **Reset** restores the default form and clears the displayed result. The activity log records the outcome and duration without the question or reply.

## Verify and operate

1. Open an Arabic or English GCC page and choose the patient assistant. Check country, local time, Bangalore time and disabled contact actions.
2. Ask “I’m visiting from Doha with a companion. What should we confirm before booking?” or “كيف أرتب السفر من مسقط مع مرافق؟”. A provider-selected response is labelled **AI assistant**. The local fallback is labelled **BSCF guide**. Direct safety and privacy responses always use guide mode.
3. Choose a focus area, then follow the form link. Check the language, country code and interest. No chat text is transferred. Confirm unrelated questions receive a scope reminder.
4. Run `uv run python -m pytest -q` to exercise the catalogue, input limits, simulated upstream streaming, provider switching and page markup.

The FastAPI route `POST /api/chat` accepts a single question (up to 600 characters), language, optional GCC country and two validated topic IDs. The Worker rate limit is 15 requests per minute per IP at each Cloudflare location. The enquiry limit remains separate. The local Uvicorn server is a development preview only.

`src/guidance.py` contains the bilingual answer text. `src/assistant.py` owns the policy, prompt, provider transport and fallback. The model selects up to four answer IDs from the approved context using [streaming Chat Completions](https://api-docs.deepseek.com/). FastAPI validates IDs and streams matching guidance as newline-delimited JSON. Raw completions, reasoning fields and provider errors never become visitor-facing HTML. Answers arrive in blocks. A single-topic question can finish in one block. With missing credentials, timeouts or invalid output, rule-based guidance remains available. Check provider status and usage if ordinary questions always return guide mode.

The normal chat request may send its question, language, country and topic IDs to a provider. Pattern checks intercept some sensitive disclosures but cannot detect all personal or medical information. Keep real patient details out of chat. The application does not log transcripts or write them to D1. The current tab retains country, interest, earlier topics and up to three guidance replies for 30 minutes between page loads. Typed questions stay in the current page's memory. Clear chat removes this context.

## Change providers

The default model is `deepseek-flash` at `https://api.deepseek.com`. To use another OpenAI-compatible endpoint, configure the following Worker runtime settings together, or add them to your local ignored file.

| Setting | Type | Value |
| --- | --- | --- |
| CHAT_BASE_URL | Variable | HTTPS base URL, for example https://provider.example/v1 |
| CHAT_MODEL | Variable | Model ID supporting streaming Chat Completions |
| CHAT_API_KEY | Secret | Dedicated credential for that endpoint |

The adapter adds `/chat/completions`. It never forwards the default DeepSeek secret to another host. Providers with different wire protocols require a compatible gateway or an adapter at `provider_bytes`. Keep the answer ID validation and browser interface unchanged. Update both privacy pages and review processing terms when changing providers. Remove the three overrides to restore DeepSeek.
