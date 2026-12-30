(() => {
  const $ = (selector) => document.querySelector(selector);
  const dialog = $("#patient-dialog");
  const launch = $("#patient-launch");
  const region = $("#assistant-country");
  const compare = $("#compare-country");
  const conversation = $("#conversation");
  const welcome = $(".chat-welcome");
  const log = $("#chat-log");
  const prompts = $("#chat-prompts");
  const form = $("#chat-compose");
  const input = form.querySelector("textarea");
  const submit = form.querySelector("[type=submit]");
  const stop = $("#chat-stop");
  const status = $("#chat-status");
  const scroller = $(".chat-scroll");
  const pageLang = document.documentElement.lang;
  let lang = pageLang;
  const labels = {
    title: ["BSCF Patient Assistant", "مساعد المرضى"],
    subtitle: [
      "International enquiries · AI",
      "استفسارات دولية · ذكاء اصطناعي",
    ],
    close: ["Close assistant", "إغلاق المساعد"],
    country: ["Select Gulf country", "اختر دولة خليجية"],
    uae: ["United Arab Emirates", "الإمارات العربية المتحدة"],
    saudi: ["Saudi Arabia", "السعودية"],
    qatar: ["Qatar", "قطر"],
    kuwait: ["Kuwait", "الكويت"],
    bahrain: ["Bahrain", "البحرين"],
    oman: ["Oman", "عُمان"],
    intro: [
      "How would you like to connect? I can guide you through your enquiry in English or Arabic.",
      "كيف تفضّل التواصل؟ يمكنني مساعدتك في تقديم استفسارك بالعربية أو الإنجليزية.",
    ],
    start: ["Chat with AI", "تحدّث مع المساعد الذكي"],
    resume: ["Continue conversation", "متابعة المحادثة"],
    form: ["International enquiry form", "نموذج الاستفسار الدولي"],
    whatsapp: ["Chat on WhatsApp", "المحادثة عبر واتساب"],
    call: ["Call Medical Center", "الاتصال بالمركز الطبي"],
    soon: ["Coming soon", "قريباً"],
    menu: ["Options", "الخيارات"],
    reset: ["Clear chat", "مسح المحادثة"],
    ask: ["Ask about your visit…", "اسأل عن زيارتك…"],
    send: ["Send question", "إرسال السؤال"],
    stop: ["Stop reply", "إيقاف الرد"],
    notice: [
      "AI providers may process your question. Leave out personal and medical details. General guidance only.",
      "قد يعالج مزود الذكاء الاصطناعي سؤالك. لا تذكر بيانات شخصية أو طبية. للإرشاد العام فقط.",
    ],
    privacy: ["Privacy", "الخصوصية"],
    welcome: ["Welcome to BSCF", "أهلاً بك في المؤسسة"],
    hello: [
      "What would you like to know about our research areas or planning a visit to Bangalore?",
      "ماذا تود أن تعرف عن مجالات البحث أو التخطيط لزيارة بنغالور؟",
    ],
    enquiry: ["How do I send an enquiry?", "كيف أرسل استفساراً؟"],
    focus: ["What are your four focus areas?", "ما مجالات البحث الأربعة؟"],
    neuro: ["Neurological research", "أبحاث الأعصاب"],
    pancreas: ["Diabetes and the pancreas", "السكري والبنكرياس"],
    fertility: ["Male reproductive health", "الصحة الإنجابية للرجل"],
    skin: ["Skin and healthy aging", "الجلد والشيخوخة الصحية"],
    travel: ["How do I plan my travel?", "كيف أخطط للسفر؟"],
    language: ["Can I get Arabic support?", "هل يتوفر دعم باللغة العربية؟"],
    records: ["How do I share reports?", "كيف أشارك التقارير؟"],
    doctor: ["Who is Dr. Rao?", "من هو الدكتور راو؟"],
    callback: ["How do I request a callback?", "كيف أطلب مكالمة؟"],
    busy: ["Preparing your reply…", "جارٍ إعداد الرد…"],
    guide: ["BSCF guide", "دليل المؤسسة"],
    ai: ["AI assistant", "المساعد الذكي"],
    limited: [
      "Please wait a minute before asking another question.",
      "يرجى الانتظار دقيقة قبل إرسال سؤال آخر.",
    ],
    error: [
      "The assistant couldn't finish replying. Please retry or use the enquiry form.",
      "تعذر إكمال الرد. أعد المحاولة أو استخدم نموذج الاستفسار.",
    ],
    visaLink: ["India Visa Online", "بوابة التأشيرات الهندية"],
    profile: ["Read Dr. Rao’s profile", "تعرّف إلى الدكتور راو"],
    earlier: [
      "Earlier guidance in this tab",
      "إرشادات سابقة في علامة التبويب هذه",
    ],
    stopped: ["Reply stopped.", "توقف الرد."],
    blr: ["Bangalore", "بنغالور"],
    tomorrow: ["Next day", "اليوم التالي"],
  };
  const label = (key, language = lang) =>
    labels[key][language === "ar" ? 1 : 0];
  const regions = {
    uae: ["Dubai", "دبي", "Asia/Dubai"],
    saudi: ["Riyadh", "الرياض", "Asia/Riyadh"],
    qatar: ["Doha", "الدوحة", "Asia/Qatar"],
    kuwait: ["Kuwait City", "مدينة الكويت", "Asia/Kuwait"],
    bahrain: ["Manama", "المنامة", "Asia/Bahrain"],
    oman: ["Muscat", "مسقط", "Asia/Muscat"],
  };
  const areas = ["neuro", "pancreas", "fertility", "skin"];
  const storageKey = "bscf-assistant-v1";
  const params = new URLSearchParams(location.search);
  let previous = "",
    interest = "",
    active = null,
    history = [];
  let saved;
  try {
    const stored = JSON.parse(sessionStorage.getItem(storageKey));
    if (stored?.expires > Date.now()) saved = stored;
    else sessionStorage.removeItem(storageKey);
  } catch {
    /* The assistant also works without browser storage. */
  }

  const validCountry = (value) => (Object.hasOwn(regions, value) ? value : "");
  region.value =
    validCountry(dialog.dataset.country) ||
    validCountry(params.get("country")) ||
    validCountry(saved?.country);
  if (compare && region.value) compare.value = region.value;
  const initialArea = areas.find((k) =>
    [dialog.dataset.topic, params.get("interest")].includes(k),
  );
  interest =
    initialArea || (areas.includes(saved?.interest) ? saved.interest : "");
  previous = saved?.previous || "";
  if (Array.isArray(saved?.history)) history = saved.history;
  function save() {
    // Only catalogue replies and choices. Never persist visitor-entered text.
    try {
      sessionStorage.setItem(
        storageKey,
        JSON.stringify({
          country: region.value,
          previous,
          interest,
          history: history.slice(-3),
          expires: Date.now() + 1800000,
        }),
      );
    } catch {
      /* Private browsing */
    }
  }
  function linkToForm() {
    const url = new URL(
      (lang === "ar" ? "/ar" : "") + "/international-patients/",
      location.origin,
    );
    if (region.value) url.searchParams.set("country", region.value);
    if (interest) url.searchParams.set("interest", interest);
    url.hash = "enquiry";
    dialog.querySelectorAll("[data-enquiry]").forEach((a) => (a.href = url));
  }
  function updateTime() {
    const now = new Date();
    const clock = (zone) =>
      now.toLocaleTimeString("en-GB", {
        timeZone: zone,
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      });
    const india = clock("Asia/Kolkata");
    if (compare) {
      const city = regions[compare.value];
      $("[data-local-city]").textContent = city[pageLang === "ar" ? 1 : 0];
      $("[data-local-time]").textContent = clock(city[2]);
      $("[data-india-time]").textContent = india;
      $("#day-offset").textContent =
        india < clock(city[2]) ? label("tomorrow", pageLang) : "";
    }
    const current = regions[region.value];
    $(".time-pair").textContent = current
      ? current[lang === "ar" ? 1 : 0] +
        " " +
        clock(current[2]) +
        " · " +
        label("blr") +
        " " +
        india +
        (india < clock(current[2]) ? " (+1)" : "")
      : label("blr") + " " + india;
  }
  function greeting() {
    if (!region.value) return label("welcome");
    return lang === "ar"
      ? "أهلاً بزوارنا من " + label(region.value)
      : "Welcome from " +
          (region.value === "uae" ? "the " : "") +
          label(region.value);
  }
  function setRegion(value) {
    region.value = validCountry(value);
    if (compare && region.value) compare.value = region.value;
    $("#chat-greeting").textContent = greeting();
    updateTime();
    linkToForm();
  }
  function element(tag, contents, cls) {
    const el = document.createElement(tag);
    el.textContent = contents;
    if (cls) el.className = cls;
    return el;
  }
  function suggestions(focus = false) {
    prompts.replaceChildren();
    const shortcuts = focus
      ? areas
      : history.length
        ? ["enquiry", "travel", "language", "records", "focus"]
            .filter((key) => key !== previous)
            .slice(0, 2)
        : [
            ...new Set([
              dialog.dataset.topic || "enquiry",
              "focus",
              region.value ? "callback" : "travel",
              "language",
              "records",
            ]),
          ];
    for (const key of shortcuts) {
      const btn = element("button", label(key));
      btn.type = "button";
      btn.onclick = () => send(btn.textContent);
      prompts.append(btn);
    }
  }
  function translate() {
    dialog.lang = lang;
    dialog.dir = lang === "ar" ? "rtl" : "ltr";
    dialog
      .querySelectorAll("[data-label]")
      .forEach((el) => (el.textContent = label(el.dataset.label)));
    dialog
      .querySelectorAll("[data-aria]")
      .forEach((el) => el.setAttribute("aria-label", label(el.dataset.aria)));
    $("#assistant-switch").textContent = lang === "ar" ? "English" : "العربية";
    $("#assistant-switch").lang = lang === "ar" ? "en" : "ar";
    input.placeholder = label("ask");
    $(".chat-notice a").href =
      (lang === "ar" ? "/ar" : "") + "/privacy-policy/";
    if (log.querySelector(".chat-message"))
      dialog.querySelector('[data-label="start"]').textContent =
        label("resume");
    setRegion(region.value);
    if (!active) suggestions(previous === "focus");
    const hi = log.querySelector(".chat-hello");
    if (hi) hi.textContent = label("hello");
  }
  function bottom() {
    scroller.scrollTop = scroller.scrollHeight;
  }
  function bubble(kind, language) {
    const node = element("div", "", "chat-message " + kind);
    node.lang = language;
    node.dir = language === "ar" ? "rtl" : "ltr";
    log.append(node);
    return node;
  }
  function addResponse(node, part) {
    if (!node.hasChildNodes())
      node.append(
        element(
          "small",
          label(part.mode === "ai" ? "ai" : "guide", part.language),
        ),
      );
    node.append(element("p", part.text));
    if (["visa", "doctor", "center"].includes(part.topic)) {
      const visa = part.topic === "visa";
      const a = element(
        "a",
        label(visa ? "visaLink" : "profile", part.language),
      );
      a.href = visa
        ? "https://www.indianvisaonline.gov.in/visa/"
        : (part.language === "ar" ? "/ar" : "") + "/leadership/";
      node.append(a);
    }
  }
  function resetLog() {
    log.replaceChildren();
    log.append(element("p", label("hello"), "chat-hello"));
    if (history.length)
      log.append(element("small", label("earlier"), "earlier"));
    history.forEach((parts) => {
      if (!Array.isArray(parts) || !parts.length) return;
      const node = bubble("reply", parts[0].language);
      for (const part of parts) addResponse(node, part);
    });
    suggestions(previous === "focus");
  }
  function showChat() {
    welcome.hidden = true;
    conversation.hidden = false;
    if (!log.hasChildNodes()) resetLog();
    bottom();
    if (matchMedia("(min-width: 670px)").matches) input.focus();
    else $("#chat-menu").focus();
  }
  function open(chat = false) {
    translate();
    if (!dialog.open) dialog.showModal();
    if (chat) showChat();
    else if (!conversation.hidden) bottom();
  }
  function menu() {
    conversation.hidden = true;
    welcome.hidden = false;
    translate();
    welcome.querySelector("button").focus();
  }
  function busy(state) {
    stop.hidden = !state;
    submit.hidden = state;
    prompts.hidden = state;
    input.readOnly = state;
    region.disabled = state;
    $("#assistant-switch").disabled = state;
    $("#chat-menu").disabled = state;
    $("#chat-clear").disabled = state;
    status.textContent = state ? label("busy") : "";
    log.setAttribute("aria-busy", String(state));
  }
  async function send(message) {
    message = message.trim();
    if (active || !message) return;
    const controller = new AbortController();
    active = controller;
    const timer = setTimeout(() => controller.abort("timeout"), 25000);
    const mine = bubble("mine", lang);
    mine.dir = "auto";
    mine.textContent = message;
    input.value = "";
    busy(true);
    bottom();
    let error = "",
      reply,
      done = false;
    const parts = [];
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          language: lang,
          country: region.value,
          topic: dialog.dataset.topic,
          previous,
        }),
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(String(res.status));
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (!done) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += chunk.value;
        const lines = buffer.split("\n");
        buffer = lines.pop();
        for (const line of lines) {
          if (!line) continue;
          const part = JSON.parse(line);
          if (part.done) {
            done = true;
            break;
          }
          if (!part.text) continue;
          const follow =
            scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight <
            90;
          reply ??= bubble("reply", part.language);
          status.textContent = "";
          addResponse(reply, part);
          parts.push(part);
          if (areas.includes(part.interest)) interest = part.interest;
          setRegion(part.country);
          if (follow) bottom();
        }
      }
      if (!done || !parts.length) throw new Error("stream");
      previous = parts[0].topic;
      if (!["private", "urgent", "scope"].includes(previous)) {
        history.push(parts);
        history = history.slice(-3);
        save();
      }
    } catch (err) {
      error = label(
        controller.signal.reason === "stop"
          ? "stopped"
          : err.message === "429"
            ? "limited"
            : "error",
      );
    } finally {
      clearTimeout(timer);
      active = null;
      suggestions(previous === "focus");
      busy(false);
      status.textContent = error;
      if (error) bottom();
      else if (reply)
        scroller.scrollTop =
          reply.offsetTop + reply.offsetHeight - mine.offsetTop <=
          scroller.clientHeight
            ? mine.offsetTop - 8
            : reply.offsetTop - 8;
    }
  }
  launch.onclick = () => open();
  document.querySelectorAll("[data-start-chat]").forEach(
    (btn) =>
      (btn.onclick = () => {
        if (btn.closest("#patient-assistant")) setRegion(compare.value);
        open(true);
      }),
  );
  $("#assistant-switch").onclick = () => {
    lang = lang === "ar" ? "en" : "ar";
    translate();
  };
  $("#assistant-close").onclick = () => dialog.close();
  $("#chat-menu").onclick = menu;
  $("#chat-clear").onclick = () => {
    history = [];
    previous = "";
    interest = initialArea || "";
    input.value = "";
    status.textContent = "";
    setRegion(validCountry(dialog.dataset.country));
    try {
      sessionStorage.removeItem(storageKey);
    } catch {}
    resetLog();
    linkToForm();
    input.focus();
  };
  stop.onclick = () => active?.abort("stop");
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) {
      const rect = dialog.getBoundingClientRect();
      if (
        e.clientX < rect.left ||
        e.clientX > rect.right ||
        e.clientY < rect.top ||
        e.clientY > rect.bottom
      )
        dialog.close();
    }
    if (e.target.closest("a")) dialog.close();
  });
  dialog.addEventListener("close", () => active?.abort("stop"));
  region.onchange = () => {
    setRegion(region.value);
    save();
    suggestions(previous === "focus");
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    send(input.value);
  };
  input.onkeydown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      send(input.value);
    }
  };
  if (compare) {
    compare.onchange = () => {
      setRegion(compare.value);
      save();
    };
    $("#patient-assistant").hidden = false;
  }
  translate();
  setInterval(updateTime, 30000);
  launch.hidden = false;
})();
