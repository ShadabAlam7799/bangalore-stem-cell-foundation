// Both chat surfaces use these approved links. Response text stays plain text.
export function answerSource(mode, language = "en") {
  if (language === "ar")
    return mode === "ai" ? "المساعد الذكي" : "دليل المؤسسة";
  return mode === "ai" ? "AI assistant" : "BSCF guide";
}

export function addResponse(
  node,
  { topic, language, mode, text },
  { showSource = true, newTab = false } = {},
) {
  const ar = language === "ar";
  if (!node.hasChildNodes()) {
    node.lang = ar ? "ar" : "en";
    node.dir = ar ? "rtl" : "ltr";
    if (showSource) {
      const source = document.createElement("small");
      source.textContent = answerSource(mode, language);
      node.append(source);
    }
  }
  const paragraph = document.createElement("p");
  paragraph.textContent = text;
  node.append(paragraph);

  if (!["visa", "doctor", "center"].includes(topic)) return;
  const link = document.createElement("a");
  if (topic === "visa") {
    link.href = "https://www.indianvisaonline.gov.in/visa/";
    link.textContent = ar ? "بوابة التأشيرات الهندية" : "India Visa Online";
  } else {
    link.href = ar ? "/ar/leadership/" : "/leadership/";
    link.textContent = ar ? "تعرّف إلى الدكتور راو" : "Read Dr. Rao’s profile";
  }
  if (newTab) {
    link.target = "_blank";
    link.rel = "noopener noreferrer";
  }
  node.append(link);
}
