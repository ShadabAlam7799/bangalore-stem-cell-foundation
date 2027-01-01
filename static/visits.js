// Only public pages include this script. Count one view per document load.
(() => {
  const key = "bscf:visitor:v1";
  const panel = document.getElementById("visit-choice");
  const settings = document.getElementById("visit-settings");
  const valid = /^[a-f0-9]{32}$/;
  let reported = false;

  function report() {
    if (document.visibilityState !== "visible" || reported) return;
    let visitor;
    try {
      visitor = localStorage.getItem(key);
    } catch {
      return;
    }
    if (!valid.test(visitor)) return;
    reported = true;
    fetch("/api/visit", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-BSCF-Analytics": "1" },
      body: JSON.stringify({ visitor }),
      referrerPolicy: "no-referrer",
      credentials: "omit",
      redirect: "error",
      keepalive: true,
    }).catch(() => {});
  }

  function choose(allow) {
    panel.hidden = true;
    settings.setAttribute("aria-expanded", "false");
    settings.focus();
    try {
      let id = localStorage.getItem(key);
      if (allow && !valid.test(id)) {
        id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (v) =>
          v.toString(16).padStart(2, "0"),
        ).join("");
      }
      localStorage.setItem(key, allow ? id : "off");
    } catch {
      return;
    }
    if (allow) report();
  }

  try {
    if (navigator.globalPrivacyControl || navigator.doNotTrack === "1") return;
    settings.hidden = false;
  } catch {
    return;
  }
  settings.onclick = () => {
    panel.hidden = !panel.hidden;
    settings.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) document.getElementById("visit-no").focus();
  };
  document.getElementById("visit-no").onclick = () => choose(false);
  document.getElementById("visit-yes").onclick = () => choose(true);
  document.addEventListener("visibilitychange", report);
  report();
})();
