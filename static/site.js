const one = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const ar = document.documentElement.lang === "ar";
const t = (en, arabic) => (ar ? arabic : en);

const toggle = one("#toggle");
const nav = one("#navigation");
function closeMenus(except) {
  all(".dropdown[open]").forEach((menu) => {
    if (menu !== except) menu.open = false;
  });
}
function setMenu(open) {
  toggle.setAttribute("aria-expanded", String(open));
  nav.classList.toggle("open", open);
}
toggle.addEventListener("click", () => {
  const opening = !nav.classList.contains("open");
  setMenu(opening);
  if (opening) nav.querySelector("a").focus();
});
document.addEventListener("click", (e) => {
  closeMenus(e.target.closest(".dropdown"));
  if (!nav.contains(e.target) && !toggle.contains(e.target)) setMenu(false);
});
document.addEventListener("focusin", (e) => {
  closeMenus(e.target.closest(".dropdown"));
  if (!e.target.closest("header")) setMenu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const open = one(".dropdown[open]");
  if (open) {
    open.open = false;
    open.querySelector("summary").focus();
  } else if (nav.classList.contains("open")) {
    setMenu(false);
    toggle.focus();
  }
});

const slides = all(".slide");
if (slides.length) {
  let index = 0;
  function move(step) {
    index = (index + step + slides.length) % slides.length;
    slides.forEach((s, i) => (s.hidden = i !== index));
    one("#count").textContent = String(index + 1).padStart(2, "0");
    one(".track").dataset.slide = index;
  }
  one("#prev").onclick = () => move(-1);
  one("#next").onclick = () => move(1);
}

const filters = all(".filters button");
filters.forEach(
  (button, i) =>
    (button.onclick = () => {
      filters.forEach((b) =>
        b.setAttribute("aria-pressed", String(b === button)),
      );
      all(".cards .card").forEach(
        (card, j) => (card.hidden = i !== 0 && j !== i - 1),
      );
    }),
);

const form = one("#enquiry form");
if (form) {
  const fields = form.elements;
  const params = new URLSearchParams(location.search);
  const countries = all("#countries option");
  const selected = countries.find(
    (c) => c.dataset.id && c.dataset.id === params.get("country"),
  );
  if (selected) {
    fields.country.value = selected.value;
    fields.dial.value = selected.dataset.dial;
  }
  fields.country.addEventListener("change", () => {
    const match = countries.find((c) => c.value === fields.country.value);
    if (match) fields.dial.value = match.dataset.dial;
  });
  for (const name of ["interest", "kind"]) {
    const field = fields[name];
    if (
      field.options &&
      [...field.options].some((o) => o.value === params.get(name))
    ) {
      field.value = params.get(name);
    }
  }
  document.querySelectorAll(".language a").forEach((a) => {
    const url = new URL(a.href);
    for (const name of ["interest", "kind", "country"]) {
      if (params.has(name)) url.searchParams.set(name, params.get(name));
    }
    url.hash = location.hash;
    a.href = url;
  });
  const normalizeDigits = (str) =>
    str.replace(/[٠-٩۰-۹]/g, (v) => String(v.charCodeAt(0) & 15));
  for (const input of [fields.dial, fields.phone]) {
    input.oninput = () =>
      (input.value = normalizeDigits(input.value).replace(/[\s()-]/g, ""));
  }
  const output = form.querySelector("output");
  const button = form.querySelector("button");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    output.textContent = t("Sending…", "جارٍ الإرسال…");
    const body = Object.fromEntries(new FormData(form));
    body.consent = fields.consent.checked;
    try {
      const res = await fetch(form.action, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(20000),
      });
      if (res.status === 201 && (await res.json()).received) {
        form.reset();
        output.textContent = t(
          "Thank you. Your enquiry has been received.",
          "شكراً لك. تم استلام استفسارك.",
        );
      } else if (res.status === 422) {
        output.textContent = t(
          "Check your details, including the email address and phone number (up to 15 digits with country code).",
          "راجع بياناتك والبريد ورقم الهاتف (حتى ١٥ رقماً مع رمز البلد).",
        );
      } else if (res.status === 429) {
        output.textContent = t(
          "Please wait a minute before trying again.",
          "يرجى الانتظار دقيقة قبل المحاولة مجدداً.",
        );
      } else throw new Error();
    } catch {
      output.textContent = t(
        "We could not confirm delivery. Please try again later.",
        "تعذر تأكيد الاستلام. يرجى المحاولة لاحقاً.",
      );
    } finally {
      button.disabled = false;
    }
  });
}
