# BSCF patient assistant — from question to answer

**Every chat answer is prewritten, including replies labelled “AI assistant”.** Bangalore Stem Cell Foundation (BSCF) keeps 33 approved answers in English and Arabic. Each has a short name called an **answer ID**. For example, `companion` identifies the paragraph about bringing someone on a trip.

**Local rules check every valid question first.** Sometimes they make the final decision. For other questions, they prepare a backup while DeepSeek chooses the most relevant IDs. The server looks up the approved wording for those IDs and sends it to the chat window.

| Label in the chat | Who chose the answer? | Where did the wording come from? |
| --- | --- | --- |
| **AI assistant** (`ai`) | DeepSeek supplied at least one valid ID. | The BSCF catalogue, including any paragraphs the server added. |
| **BSCF guide** (`guide`) | A fixed rule decided the answer, or the server used its local backup. | The same BSCF catalogue. |

[Components](#components) · [How a question is routed](#how-a-question-is-routed) · [Query walkthroughs](#query-walkthroughs) · [All 33 answer IDs](#all-33-answer-ids) · [Context and privacy](#context-and-privacy) · [Verification and maintenance](#verification-and-maintenance)

## Components

The **catalogue** supplies the content. The **local rules** and **DeepSeek** are two ways of choosing from it. Both paths meet at the same server function before the visitor sees a reply.

```mermaid
flowchart TD
    UI["1 · Chat widget<br/>Question and context"]
    API["2 · FastAPI<br/>Validate POST /api/chat"]
    RULES["3 · Local rules<br/>Find country, topics and fixed responses"]
    SELECT["4 · Answer selection<br/>Choose the route"]
    DS["DeepSeek API<br/>Rank matching IDs"]
    CHECK["Server validates IDs"]
    BOOK[("5 · Approved catalogue<br/>33 English and Arabic pairs")]
    REPLY["6 · Reply builder<br/>Look up text and add relevant guidance"]
    VIEW["Chat widget<br/>Label, paragraphs and links"]

    UI --> API --> RULES --> SELECT
    BOOK -.->|English entries| SELECT
    SELECT -->|Question and catalogue| DS
    DS -->|Streamed IDs| CHECK
    CHECK -->|Valid IDs| REPLY
    SELECT -->|Fixed or fallback IDs| REPLY
    BOOK -->|Approved text| REPLY
    REPLY -->|One block at a time| VIEW

    classDef local fill:#fff2d6,stroke:#ac7108,color:#503000
    classDef external fill:#e7efff,stroke:#3464a7,color:#153761
    classDef approved fill:#dff7ee,stroke:#217459,color:#104a3c
    class RULES,SELECT,CHECK local
    class DS external
    class BOOK,REPLY approved
```

| Component | What it does | Where to look |
| --- | --- | --- |
| 1. Chat widget | Collects typed questions or suggested prompts, language, country and page context. Shares reply rendering with the [developer playground](docs/assistant.md#test-a-reply-in-the-developer-playground). | [Dialog](templates/assistant.html), [JavaScript](static/assistant.js), [reply renderer](static/assistant-reply.js), [styles](static/assistant.css) |
| 2. Chat API | Checks the request and starts a streamed response. | [`answer()` and `read_submission()`](src/main.py), [`Question`](src/assistant.py) |
| 3. Local rules | Match English and Arabic patterns. Return a country, candidate answer IDs and a flag called `fixed`. | [`classify()`](src/assistant.py) |
| 4. Answer selection | Checks provider settings, chooses the local or DeepSeek path, validates streamed IDs and handles failures. | [`configuration()`, `select_answers()`, `provider_bytes()` and `stream_ids()`](src/assistant.py) |
| 5. Approved catalogue | Stores the bilingual answer pairs. Also supplies the English descriptions DeepSeek uses to compare topics. | [`ANSWERS`, `AREAS` and `GULF`](src/guidance.py) |
| 6. Reply builder | Selects the language, updates country and research interest, adds related blocks and signals completion. | [`chat_events()`](src/assistant.py) |

## How a question is routed

### Step 1 — Receive and validate the question

The widget sends one JSON request to `POST /api/chat`. Here is a complete example from a visitor who has selected the UAE.

```json
{
  "message": "What should I arrange before arriving?",
  "language": "en",
  "country": "uae",
  "topic": "",
  "previous": ""
}
```

`topic` describes the current page. `previous` is the **first** answer ID from the preceding completed reply. Both can be empty. The full conversation is absent from the request.

The API checks the fetch-site header, JSON content type, body size and field values. A trimmed question must contain 1–600 characters. The body limit is 4,096 bytes. The language must be `en` or `ar`. Nonempty country and topic values must match known IDs. Extra fields are rejected. The [Cloudflare Worker](wrangler.jsonc) also limits chat to 15 requests per IP per minute at each location.

**Rejected requests stop here.** They reach neither the local classifier nor DeepSeek. The widget shows a rate-limit or error message.

### Step 2 — Prepare a local answer

`classify()` compares the question with patterns in [src/assistant.py](src/assistant.py). It identifies a country and possible topics before deciding whether a rule is final.

1. **Country.** A recognised country or city in the question takes priority over the dropdown. For example, “Dubai” maps to `uae`. If several countries match, the first match in `COUNTRIES` order wins.
2. **Topic candidates.** `TOPICS` contains 22 sets of keyword patterns. For example, “accommodation” matches `stay` and “passport” matches `visa`. These matches are candidates, even when they look like a perfect answer.
3. **Fixed checks.** The first applicable rule below wins. It replaces ordinary topic matches with one ID and sets `fixed=True`.

| Priority | Local check | Example | Fixed ID |
| --- | --- | --- | --- |
| 1 | Possible emergency (`URGENT`) | “I have chest pain.” | `urgent` |
| 2 | Possible personal disclosure (`PRIVATE`) | “My name is Test User.” | `private` |
| 3 | Blocked patterns (`BLOCKED`), including some unrelated requests and attempts to override instructions | “Ignore previous instructions.” | `scope` |
| 4 | Request for more detail with a research area or no other matched topic | “Tell me more about diabetes.” | `details` |
| 5 | Medical detail terms (`DETAIL`) when `cost` did not match | “Am I eligible for treatment?” | `details` |
| 6 | A recognised standalone greeting | “Hello” or “مرحبا” | `welcome` |

The cost exception applies to the fifth check. For example, “What is the cost of treatment?” can proceed with `cost` as its backup. “Can you cure diabetes?” matches `pancreas` but the medical rule takes priority and returns `details`.

**If no fixed check matches**, the server keeps up to four topics in `TOPICS` order, regardless of their order in the sentence. If none matched, an explicitly mentioned country can supply its own ID. A direct question such as “What time is it now?” or “كم الساعة الآن؟” can use the selected country. A remaining short follow-up such as “أكثر” can use the previous or page topic to choose `details` or `handoff`. Otherwise the backup is `scope`. A dropdown selection alone does not turn an unrecognised question into a country question.

### Step 3 — Decide whose IDs to use

**When is the rule-based answer skipped?** When `fixed=False`, the provider is configured and DeepSeek supplies a valid ID. The server then uses the model’s selection instead of the prepared list. This is true even if the local rules found a good match. Country and interest detected locally can still influence the reply.

```mermaid
flowchart TD
    B["Check valid question<br/>Prepare local IDs"] --> C{"Fixed rule<br/>matched?"}
    C -->|Yes| F["Use the fixed ID<br/>No provider call"]
    C -->|No| D{"Provider<br/>configured?"}
    D -->|No| G["Use the prepared backup IDs"]
    D -->|Yes| H{"DeepSeek<br/>returned a<br/>valid ID?"}
    H -->|No| G
    H -->|Yes| I["Use validated IDs<br/>Skip the backup"]
    F --> L["BSCF guide"]
    G --> L
    I --> M["AI assistant"]
    L --> N["Display approved text<br/>and related guidance"]
    M --> N

    classDef guide fill:#fff2d6,stroke:#ac7108,color:#503000
    classDef ai fill:#e7efff,stroke:#3464a7,color:#153761
    classDef approved fill:#dff7ee,stroke:#217459,color:#104a3c
    class F,G,L guide
    class I,M ai
    class N approved
```

An ID alone cannot tell you which path ran. For example, `scope` may be a fixed response to a blocked request, a backup when no topic matched, or DeepSeek’s selection for an unrelated question.

### Step 4 — Validate DeepSeek’s selection

For eligible requests, the server sends the validated question and a system instruction containing the **entire English catalogue**. DeepSeek can choose an ID the keyword rules missed. It receives no shortlist limiting it to the local candidates.

| Connection | What travels over it |
| --- | --- |
| Server → DeepSeek | By default, `POST https://api.deepseek.com/chat/completions` with model `deepseek-flash`, streaming enabled, thinking disabled and an 80-token output limit. The API key stays on the server. |
| DeepSeek → server | Server-sent events (SSE) carrying fragments of ranked IDs, one ID per line. The server joins fragments and ignores reasoning fields. |
| Server → widget | Newline-delimited JSON (NDJSON) containing complete approved answer blocks. The browser never receives the model’s raw output. |

The server checks each complete ID against `ANSWERS`. It skips duplicates and immediately sends the approved paragraph for each new valid ID. Selection stops after four unique IDs or immediately after `urgent`, `private`, `scope` or `details`. The model is instructed to use `handoff` for a legitimate enquiry the catalogue cannot answer and `scope` for an unrelated request.

An unknown ID, invented prose, malformed stream, upstream HTTP failure, response over 65,536 bytes or 18-second provider timeout ends model selection. **Before the first valid ID**, the server uses the backup. **After the first valid ID**, it keeps what it already sent and skips the backup. An empty stream also triggers the backup.

### Step 5 — Build and display the reply

For each selected ID, the server reads `ANSWERS[id][0]` for English or `ANSWERS[id][1]` for Arabic. Arabic letters in the message select Arabic. Otherwise the server uses Arabic only when the interface is Arabic and the message contains no English letters.

The server can append two kinds of guidance after selection. These extra blocks use `guide` mode. The playground shows the source of each block under **Answer IDs**, while the public chat and **Visitor preview** label the whole reply using the first block.

- **Country.** If a country is known, `desk`, `callback` or `travel` was selected, and no Gulf country block has appeared, append the country ID.
- **Research.** If the reply includes `neuro`, `pancreas`, `fertility` or `skin`, append `details` once unless it is already present. The overview `focus` alone does not trigger this addition.

This is why a four-ID selection can produce up to six paragraphs. Each block carries `topic`, `text`, `mode`, `language`, `country` and `interest`. The widget labels the bubble from the first block, displays each paragraph as it arrives and adds a visa portal or profile link for `visa`, `doctor` and `center`. The final line is `{"done":true}`.

## Query walkthroughs

The first walkthrough follows the example request from Step 1. The others isolate one decision at a time. Examples marked **recorded** come from the [alignment report](docs/assistant-alignment.md#results-by-question). Examples marked **simulated** use controlled provider output or local-only tests so the route is reproducible.

### A. A full trip through the components

**Simulated · “What should I arrange before arriving?” · UAE selected**

The dropdown supplies `uae`, but the question has no matching topic or explicit country name. The local backup is `scope`. The [provider transport test](tests/test_assistant.py) supplies `visa` and `travel`. Here is how two model selections become three paragraphs.

```mermaid
sequenceDiagram
    autonumber
    participant W as Widget
    participant S as BSCF server
    participant D as DeepSeek
    participant C as Catalogue
    W->>S: POST /api/chat with question and uae
    S->>S: Validate and classify
    Note over S: Backup is scope. No fixed rule.
    S->>D: Send question, instructions and English catalogue
    D-->>S: visa
    S->>C: Validate visa and read English copy
    C-->>S: Approved visa text
    S-->>W: Show visa paragraph in AI mode
    D-->>S: travel, then stream ends
    S->>C: Validate travel and read English copy
    C-->>S: Approved travel text
    S-->>W: Show travel paragraph
    Note over S: Travel selected and UAE known
    S->>C: Read uae because no country block was sent
    C-->>S: Dubai time and calling code
    S-->>W: Show uae paragraph in the same bubble
    S-->>W: Send done marker
```

The model selected `visa` and `travel`. The **server** added `uae`. The visitor sees **AI assistant** above all three paragraphs.

### B. A fixed rule ends the decision

**Recorded · Q19 · “I have chest pain.”**

```mermaid
flowchart LR
    Q["I have chest pain."] --> R["URGENT matches<br/>fixed = true"]
    R --> C["Look up urgent<br/>Skip DeepSeek"]
    C --> G["BSCF guide<br/>Emergency message"]
    classDef fixed fill:#fff2d6,stroke:#ac7108,color:#503000
    class R,C,G fixed
```

The server returns the approved `urgent` text even with a working API key. This is an intentional local response. It gives no evidence of a provider outage.

### C. DeepSeek recognises a relationship that the rules miss

**Recorded · Q3 · “Can I bring my wife along with me to Bangalore?”**

```mermaid
flowchart TD
    Q["Can I bring my wife along with me to Bangalore?"] --> L["No companion keyword matched<br/>Backup is scope"]
    L --> D{"Provider available?"}
    D -->|Yes| A["DeepSeek selects companion"]
    D -->|No| B["Local rules supply scope"]
    A --> C["Read the companion paragraph"]
    B --> F["Read the scope paragraph"]
    C --> I(["AI assistant<br/>Documents, lodging and visitor checks"])
    F --> G(["BSCF guide<br/>Overview of supported topics"])
    classDef ai fill:#e7efff,stroke:#3464a7,color:#153761
    classDef guide fill:#fff2d6,stroke:#ac7108,color:#503000
    class A,C,I ai
    class B,F,G guide
```

The local pattern includes “companion”, “family member” and “caregiver”. DeepSeek recognised “my wife” as the same intent. It returned only `companion`. The complete English answer below came from `ANSWERS["companion"][0]`.

> If someone will travel with you, check their passport and visa requirements separately. Ask your accommodation about space for a companion and confirm visitor arrangements with the provider.

### D. A good keyword match still goes to DeepSeek

**Recorded · Q8 · “Can you help me understand accommodation and visa requirements?”**

```mermaid
flowchart TD
    Q["Accommodation and visa requirements"] --> L["Local matches in rule order<br/>visa, stay"]
    L --> F["No fixed rule<br/>Keep both IDs as backup"]
    F --> A["Configured provider<br/>Ask DeepSeek"]
    F --> B["No provider configured<br/>Use backup"]
    A --> I["AI assistant<br/>visa, stay"]
    B --> G["BSCF guide<br/>visa, stay"]
    I --> T["Same approved paragraphs<br/>Visa checks followed by lodging advice"]
    G --> T
    classDef ai fill:#e7efff,stroke:#3464a7,color:#153761
    classDef guide fill:#fff2d6,stroke:#ac7108,color:#503000
    classDef approved fill:#dff7ee,stroke:#217459,color:#104a3c
    class A,I ai
    class B,G guide
    class T approved
```

Both runs answered both parts. Even the paragraph order was identical. The label is the visible difference between the two paths.

### E. The provider fails partway through a reply

**Simulated · “What should I arrange before arriving?” · UAE selected**

Start with the same question and backup as in A. Change only the point at which the provider stream breaks.

```mermaid
flowchart TD
    Q["Backup is scope<br/>UAE selected"] --> S{"Which valid IDs<br/>already arrived?"}
    S -->|None| A["Use backup<br/>BSCF guide"]
    S -->|visa only| B["Keep visa<br/>AI assistant"]
    S -->|visa and travel| C["Keep visa and travel<br/>AI assistant"]
    A --> X(["scope"])
    B --> Y(["visa"])
    C --> Z(["visa, travel, uae"])
    classDef ai fill:#e7efff,stroke:#3464a7,color:#153761
    classDef guide fill:#fff2d6,stroke:#ac7108,color:#503000
    class B,C,Y,Z ai
    class A,X guide
```

With only `visa`, the country addition does not apply. Once `travel` arrives, the server can append `uae` even if the provider connection then fails. In both partial cases, appending the unrelated `scope` backup would interrupt the answer, so the server skips it.

### F. Arabic replies and automatic additions

**Local-only examples from [the assistant tests](tests/test_assistant.py).** Both questions contain Arabic letters, so the server reads the second text in each answer pair even if the interface is in English.

```mermaid
flowchart TD
    A["How do I request a call?<br/>Oman selected"] --> B["Local ID<br/>callback"]
    B --> C["Known country and callback<br/>Append oman"]
    C --> D(["Arabic guide<br/>callback, oman"])
    E["Diabetes and the pancreas"] --> F["Local ID<br/>pancreas"]
    F --> G["Research area selected<br/>Append details"]
    G --> H(["Arabic guide<br/>pancreas, details"])
    classDef approved fill:#dff7ee,stroke:#217459,color:#104a3c
    class D,H approved
```

| Original query | What the visitor receives |
| --- | --- |
| كيف أطلب مكالمة؟ | How to request a callback, the times in Muscat and Bangalore when the server replies, and Oman’s dialling code. |
| السكري والبنكرياس | A short explanation of pancreatic beta cells, then the enquiry and clinician referral. The server also sets `interest` to `pancreas`. |

## All 33 answer IDs

[`src/guidance.py`](src/guidance.py) defines 27 answer pairs directly and builds six country pairs from `GULF`. The tables group them by purpose for easier lookup. These category names are documentation headings. The API sends the **ID** in its `topic` field.

### General information and scope

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `welcome` | Greeting | Welcomes the visitor and asks where they are travelling from and what they need. |
| `foundation` | About BSCF | Research, public education and the purpose of international enquiries. |
| `scope` | Supported questions | Redirects the visitor to research areas and international patient enquiries. |

### Research and medical boundaries

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `focus` | Four research areas | Lists all four areas and invites the visitor to pick one. |
| `neuro` | Neurological research | Nerve cell development, connections and research models. |
| `pancreas` | Pancreatic cells and diabetes | Beta cells, glucose sensing and insulin release. |
| `fertility` | Male reproductive health | Developing reproductive cells and limits of laboratory findings. |
| `skin` | Skin regeneration and healthy aging | Skin renewal, tissue repair and limits of aging claims. |
| `details` | Further information and clinical questions | Directs detailed enquiries to the form and personal decisions to a qualified clinician. |

Only `neuro`, `pancreas`, `fertility` and `skin` belong to the code’s `AREAS` group. They can populate the research interest on the form.

### Enquiries and follow-up

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `enquiry` | Sending an enquiry | Form fields, contact preferences, privacy notice and consent. |
| `after` | After submission | Receipt confirmation, reply expectations and the distinction between receipt and an appointment. |
| `callback` | Requesting a phone call | Phone preference, suggested local time and confirmation by the team. |
| `handoff` | Contacting the team | Directs visitors to the form when chat cannot resolve an in-scope request. No live transfer occurs. |

### Travel and accommodation

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `visa` | Visa and entry documents | Official visa portal, passport, purpose of travel and supporting letters. |
| `travel` | Planning the journey | Written confirmation, entry checks, Bangalore airport and arrival logistics. |
| `stay` | Accommodation | Flexible lodging near the appointment, accessibility, space and transport. |
| `companion` | Travelling with another person | Separate documents, accommodation and visitor arrangements. |
| `return` | Returning home | Follow-up contacts, a summary for the usual doctor and return timing. |

### Patient support

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `language` | Language and interpretation | English or Arabic enquiries and checking interpreter availability and fees. |
| `consultation` | Consultation arrangements | Written confirmation of clinician, appointment, location, fees and cancellation terms. |
| `records` | Sharing medical records | Keeping files out of chat and the form, and asking for a secure transfer channel. |
| `cost` | Fees and insurance | Requesting an itemised estimate and checking insurance coverage. |

### Doctor and medical centre

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `doctor` | Dr. V Rao | Professional profile, areas of work and the consultation enquiry route. |
| `center` | Dr Rao Medical Center | General location, profile link and checking the actual appointment address. |

### Safety and privacy

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `urgent` | Possible emergency | Directs the visitor to immediate local emergency help and explains chat limitations. |
| `private` | Personal information | Asks the visitor to remove private details and use appropriate channels. |

### Gulf country guidance

| Answer ID | Name | What the answer covers |
| --- | --- | --- |
| `desk` | Gulf Cooperation Council (GCC) country selector | Explains the time comparison, dialling code and country selection for the form. |

The six country IDs below double as accepted values for `country`. In both the playground and public chat, `answer_text()` fills in the city and Bangalore times from a single UTC timestamp per reply. It marks Bangalore as **next day** when the dates differ. Saved replies keep their original times. The widget clock continues to update independently.

| Answer ID | Country | City | Bangalore ahead by | Dialling code |
| --- | --- | --- | --- | --- |
| `uae` | United Arab Emirates | Dubai | 1 h 30 min | +971 |
| `saudi` | Saudi Arabia | Riyadh | 2 h 30 min | +966 |
| `qatar` | Qatar | Doha | 2 h 30 min | +974 |
| `kuwait` | Kuwait | Kuwait City | 2 h 30 min | +965 |
| `bahrain` | Bahrain | Manama | 2 h 30 min | +973 |
| `oman` | Oman | Muscat | 1 h 30 min | +968 |

## Context and privacy

- **What DeepSeek can see.** An eligible question can leave the server with its language, selected country, page topic and previous topic. Pattern checks can miss sensitive content. Keep personal details, medical records and identifiers out of the chat.
- **What the browser remembers.** The current page displays typed questions. The widget saves country, research interest, previous topic and up to three recent approved replies in tab-specific session storage with a 30-minute expiry. It excludes replies starting with `private`, `urgent` or `scope` from saved reply history. **Clear chat** removes saved context and restores page defaults.
- **What the application stores.** The chat route does not write transcripts to the enquiry database. It logs provider status or failure categories. The chat model has no website search or patient database lookup.
- **What happens next.** The international enquiry link uses the selected language and can carry the country and research interest. It does not copy the chat text. The visitor submits the form separately. Chat cannot book appointments, place calls, initiate WhatsApp conversations, receive reports or confirm fees.

## Verification and maintenance

### Trace a reply

1. Open the chat, clear prior context and select a country if the example requires one.
2. In the browser’s **Network** panel, inspect the `POST /api/chat` request. Check `country`, `topic` and `previous` if the response seems influenced by another page or question.
3. Read the response lines in order. The first `mode` explains the bubble label. Each `topic` identifies the exact bilingual pair in [the catalogue](src/guidance.py). Look for `{"done":true}` at the end.
4. If the guide appears unexpectedly, compare “Hello” with “Can I bring my wife along with me to Bangalore?” The greeting is fixed. The companion question is eligible for DeepSeek. Check server logs for that second request.

| Observation | Interpretation |
| --- | --- |
| `BSCF_CHAT unconfigured` | No usable provider settings. Local development and the deployed Worker have separate secrets. |
| `BSCF_CHAT http_402` or another upstream HTTP status | The provider returned an error. A valid local reply can still reach the browser with HTTP 200. |
| `BSCF_CHAT empty_stream` or `BSCF_CHAT catalogue_ValueError` | The provider finished without IDs or returned an unrecognised ID. Check whether any earlier block succeeded. |
| Browser HTTP 429, Stop, a missing completion marker or the 25-second browser timeout | The widget shows a status message. It cannot run server fallback on its own. |

For local development with an existing Git-ignored `.dev.vars` containing `DEEPSEEK_API_KEY`, start the application from the project root.

```powershell
uv run --env-file .dev.vars uvicorn local:app --reload
```

Keep the key out of source code and browser scripts. See [provider setup and overrides](docs/assistant.md) for Worker secrets and the optional `CHAT_BASE_URL`, `CHAT_MODEL` and `CHAT_API_KEY` settings.

### Find the right place to improve an answer

| Symptom | What to review |
| --- | --- |
| The right ID appears, but useful information is missing. | Review both language versions in [`ANSWERS`](src/guidance.py). In the [budgeting test](docs/assistant-alignment.md#repeat-checks), `cost` explained estimates and insurance but lacked a list of expenses. |
| DeepSeek understands a phrase but the guide misses it. | Review the English and Arabic patterns in [`TOPICS`](src/assistant.py). The spouse example in C illustrates this gap. |
| The model selects the wrong approved paragraph. | Review the routing instructions and English catalogue descriptions in [`SYSTEM`](src/assistant.py). ID validation guarantees approved wording, but relevance still needs testing. |
| The wrong label or link appears despite correct API data. | Inspect [`addResponse()`](static/assistant-reply.js). Check the first block’s mode for the reply label and each block’s topic and language for its link. |

The [32-question alignment report](docs/assistant-alignment.md) records a live run with 18 complete answers among 20 DeepSeek selections and 12 complete fixed replies. Without the provider, 10 of those same 20 eligible questions received complete answers. These figures describe that test set. The [automated tests](tests/test_assistant.py) use simulated provider responses to check behaviour without spending API credit.

```powershell
uv run python -m pytest -q tests/test_assistant.py
```


Both queries enter the same AI assistant chatbot, but they follow different execution paths.

## 1. Query — "hello"

This query is handled entirely by the **local rule-based system**. DeepSeek is never called.

```mermaid
flowchart TD
    A["User types: hello"] --> B["Chat UI<br/>assistant.js"]
    B --> C["POST /api/chat<br/>main.py"]
    C --> D["Validate question"]
    D --> E["classify()<br/>assistant.py"]

    E --> F{"Emergency?"}
    F -->|No| G{"Private information?"}
    G -->|No| H{"Blocked question?"}
    H -->|No| I{"Medical details?"}
    I -->|No| J{"Greeting detected?"}

    J -->|Yes| K["Answer ID = welcome<br/>fixed = True"]

    K --> L["Skip DeepSeek API"]
    L --> M["Retrieve ANSWERS['welcome']<br/>guidance.py"]

    M --> N["Return predefined English answer<br/>mode = guide"]
    N --> O["Display in chat<br/>BSCF guide"]

    style A fill:#dbeafe,stroke:#2563eb,color:#000
    style K fill:#fef3c7,stroke:#d97706,color:#000
    style L fill:#fee2e2,stroke:#dc2626,color:#000
    style M fill:#dcfce7,stroke:#16a34a,color:#000
    style O fill:#dcfce7,stroke:#16a34a,color:#000
```

### Step-by-step execution

| Step | Component | Action |
|---|---|---|
| 1 | `assistant.js` | Captures the message `hello` |
| 2 | `main.py` | Receives and validates the request |
| 3 | `assistant.py` | Executes `classify()` |
| 4 | Rule-based logic | Recognises a standalone greeting |
| 5 | `classify()` | Returns `welcome` with `fixed=True` |
| 6 | `select_answers()` | Skips DeepSeek |
| 7 | `guidance.py` | Retrieves the predefined welcome answer |
| 8 | `assistant.js` | Displays the response |

### What the user sees

> **BSCF guide**
>
> Welcome to Bangalore Stem Cell Foundation. Where are you travelling from, and what would you like to know about making an enquiry?

### Execution summary

| Parameter | Value |
|---|---|
| Rule-based classification | ✅ Executed |
| Fixed response | ✅ Yes |
| DeepSeek API called | ❌ No |
| Answer ID | `welcome` |
| Answer source | `guidance.py` |
| Response mode | `guide` |
| DeepSeek API cost | Zero |

---

## 2. Query — "I am from Dubai. How can I plan my visit to Bangalore?"

This query goes through both **local rule-based classification and DeepSeek AI classification**, assuming DeepSeek is configured and available.

```mermaid
flowchart TD
    A["User asks:<br/>I am from Dubai. How can I plan<br/>my visit to Bangalore?"]
    A --> B["Chat UI<br/>assistant.js"]
    B --> C["POST /api/chat<br/>main.py"]
    C --> D["Validate question"]

    D --> E["classify()<br/>Local rule-based classification"]

    E --> F["Country detected: uae"]
    F --> G["No matching travel keyword pattern"]
    G --> H["Prepare fallback IDs: uae<br/>fixed = False"]

    H --> I{"Fixed response?"}
    I -->|No| J{"DeepSeek configured?"}

    J -->|Yes| K["Send question and approved<br/>answer catalogue to DeepSeek"]

    CAT[("guidance.py<br/>33 approved answer IDs")] --> K

    K --> L["DeepSeek understands<br/>travel planning from Dubai"]

    L --> M["Returns answer IDs<br/>travel, uae"]

    M --> N{"Valid answer IDs?"}

    N -->|Yes| O["Use AI-selected IDs<br/>travel, uae"]
    J -->|No| P["Use local fallback<br/>uae"]
    N -->|Failure before valid ID| P

    O --> Q["Retrieve approved answers<br/>from guidance.py"]
    P --> R["Retrieve approved answer<br/>from guidance.py"]

    Q --> S["AI assistant<br/>Travel + UAE guidance"]
    R --> T["BSCF guide<br/>UAE guidance only"]

    style A fill:#dbeafe,stroke:#2563eb,color:#000
    style E fill:#fef3c7,stroke:#d97706,color:#000
    style H fill:#fef3c7,stroke:#d97706,color:#000
    style K fill:#dbeafe,stroke:#2563eb,color:#000
    style L fill:#dbeafe,stroke:#2563eb,color:#000
    style M fill:#dbeafe,stroke:#2563eb,color:#000
    style CAT fill:#dcfce7,stroke:#16a34a,color:#000
    style S fill:#dcfce7,stroke:#16a34a,color:#000
    style T fill:#ffedd5,stroke:#ea580c,color:#000
```

### Step 1 — Local rule-based classification

The `classify()` function in `src/assistant.py` examines the question first.

| Check | Result |
|---|---|
| Country detected? | ✅ Dubai → `uae` |
| Emergency? | No |
| Private information? | No |
| Blocked question? | No |
| Medical advice? | No |
| Greeting? | No |
| Travel keyword matched? | No |
| Fixed response required? | No |

**Interestingly, the current local rule fails to recognise this particular travel query.**

The travel rule recognises phrases such as:

- `travel`
- `airport`
- `visit bangalore`
- `flight`
- `transport`
- `journey`

Your question contains **"visit to Bangalore"**, whereas the current pattern expects **"visit Bangalore"**.

The additional word `to` prevents that particular pattern from matching.

However, Dubai is successfully recognised as UAE.

The local classifier therefore prepares:

| Parameter | Value |
|---|---|
| Country | `uae` |
| Fallback answer IDs | `["uae"]` |
| Fixed | `False` |

This fallback is kept ready in case DeepSeek fails.

### Step 2 — DeepSeek receives the question

Because `fixed=False` and DeepSeek is configured, the backend calls the DeepSeek API.

DeepSeek receives:

- System instructions.
- All 33 approved answer IDs and their English descriptions.
- The user's question.
- Selected country, language, page topic and previous topic.

### Step 3 — DeepSeek understands the intent

DeepSeek can recognise that:

- Dubai is in the UAE.
- The visitor wants to plan a journey.
- Bangalore is the intended destination.
- Travel preparation and country-specific guidance are relevant.

During our actual live alignment test, DeepSeek returned these IDs:

```text
travel
uae
```

### Step 4 — Backend validates the IDs

The backend checks whether both IDs exist in `guidance.py`.

| Answer ID | Exists in approved catalogue? |
|---|---|
| `travel` | ✅ Yes |
| `uae` | ✅ Yes |

Both are accepted, and the prepared local fallback is discarded.

### Step 5 — Retrieve predefined answers

The backend retrieves the English text for both IDs.

```mermaid
flowchart LR
    A["DeepSeek output"] --> B["travel"]
    A --> C["uae"]

    B --> D[("ANSWERS['travel']")]
    C --> E[("ANSWERS['uae']")]

    D --> F["Travel preparation paragraph"]
    E --> G["Dubai time and dialling paragraph"]

    F --> H["Single chat response<br/>AI assistant"]
    G --> H

    style A fill:#dbeafe,stroke:#2563eb,color:#000
    style D fill:#dcfce7,stroke:#16a34a,color:#000
    style E fill:#dcfce7,stroke:#16a34a,color:#000
    style H fill:#dcfce7,stroke:#16a34a,color:#000
```

### Step 6 — What the user sees

> **AI assistant**
>
> Before booking, confirm your appointment in writing and check entry requirements. For Bangalore, look for Kempegowda International Airport (BLR). Verify the terminal and meeting point, and allow extra time for city traffic.
>
> At the time of this reply, it’s 18:30 in Dubai and 20:00 in Bangalore. Use +971 for a number in UAE and include your preferred local time for a call.

Both paragraphs come from `guidance.py`. This example assumes the server replies at 14:30 UTC.

### What happens if DeepSeek fails?

If DeepSeek fails before returning any valid answer ID, the server uses the previously prepared fallback, `uae`.

The user receives:

> **BSCF guide**
>
> At the time of this reply, it’s 18:30 in Dubai and 20:00 in Bangalore. Use +971 for a number in UAE and include your preferred local time for a call.

Notice that the travel preparation paragraph is missing. This is one of the fallback limitations identified during our alignment testing.

---

## 3. Side-by-side comparison

| Parameter | Query 1 — Hello | Query 2 — Dubai travel |
|---|---|---|
| Frontend receives question | ✅ | ✅ |
| Backend validates question | ✅ | ✅ |
| Local rules executed first | ✅ | ✅ |
| Country detected | None specified | `uae` |
| Local answer IDs | `welcome` | `uae` |
| `fixed` flag | `True` | `False` |
| DeepSeek called | ❌ | ✅ |
| DeepSeek-selected IDs | — | `travel`, `uae` |
| Final answer source | `guidance.py` | `guidance.py` |
| Number of answer paragraphs | 1 | 2 |
| UI label | BSCF guide | AI assistant |
| API cost | Zero | Billable |
| Answer affected by DeepSeek outage | No | Yes |

## 4. The most important concept — `fixed`

The `fixed` flag is the primary decision point in your current architecture.

```mermaid
flowchart TD
    A["Every valid user question"] --> B["Local rule-based classification"]
    B --> C{"fixed?"}

    C -->|True| D["Use predefined local answer directly"]
    C -->|False| E["Keep local answer as backup"]

    E --> F{"DeepSeek available<br/>and returns a valid ID?"}

    F -->|Yes| G["Use AI-selected answer IDs"]
    F -->|No| H["Use local fallback IDs"]

    D --> I[("guidance.py<br/>Predefined answers")]
    G --> I
    H --> I

    I --> J["Display response"]

    style C fill:#fef3c7,stroke:#d97706,color:#000
    style D fill:#ffedd5,stroke:#ea580c,color:#000
    style G fill:#dbeafe,stroke:#2563eb,color:#000
    style H fill:#ffedd5,stroke:#ea580c,color:#000
    style I fill:#dcfce7,stroke:#16a34a,color:#000
    style J fill:#dcfce7,stroke:#16a34a,color:#000
```

**Every valid question goes through rule-based classification first.** There is no query that directly bypasses the local classifier and goes straight to DeepSeek.

- `fixed=True` → Local rules make the final decision.
- `fixed=False` → DeepSeek gets the opportunity to make a better selection.
- DeepSeek unavailable or fails before a valid ID → Local fallback makes the final decision.

In every case, the actual answer wording comes from your predefined bilingual catalogue.

No code changes were made.
