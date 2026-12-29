export let chinese = (localStorage.getItem("skyskill.language") || navigator.language).startsWith("zh");

export function t(en, zh) {
  return chinese ? zh : en;
}

export function language() {
  chinese = !chinese;
  localStorage.setItem("skyskill.language", chinese ? "zh" : "en");
}

export function skillTitle(name, useChinese = chinese) {
  if (name === "plan-field-trip") return useChinese ? "制作旅行简报" : "Plan a field trip";
  return name.replaceAll("-", " ").replace(/^./, (first) => first.toUpperCase());
}

export function intent(text) {
  const practice = "Preview a Fieldnotes trip brief with a title, region and optional map";
  if (text === practice)
    return t(
      "Preview a trip brief in Fieldnotes with a title, region and optional map.",
      "在 Fieldnotes 中填写行程标题、选择地区，并预览可附带地图的旅行简报。",
    );
  return text;
}

export const stepIcon = {
  fill: "type",
  select: "list",
  toggle: "square-check",
  click: "mouse-pointer-2",
  press: "keyboard",
  review: "circle-alert",
  verify: "check-circle-2",
};
export function stepTitle(step) {
  const names = {
    "Fill Trip title": t("Enter trip title", "填写行程标题"),
    "Choose Region": t("Select region", "选择地区"),
    "Set Include a map": t("Include a map", "设置是否附带地图"),
    "Click Preview brief": t("Preview brief", "点击预览简报"),
    "Check that status is visible": t("Check the result", "检查结果提示"),
  };
  return names[step.title] || step.title;
}
export function fieldLabel(text) {
  return (
    {
      "Trip title": t("Trip title", "行程标题"),
      Region: t("Region", "地区"),
      "Include a map": t("Include a map", "附带地图"),
    }[text] || text
  );
}
export function providerLabel(name) {
  return {
    rules: t("Local rules", "本地规则"),
    local: t("Local vision", "本地视觉模型"),
    openai: "OpenAI",
  }[name];
}
export function kindLabel(name) {
  return {
    text: t("Text", "文本"),
    multiline: t("Long text", "多行文本"),
    email: t("Email", "邮箱"),
    number: t("Number", "数字"),
    date: t("Date", "日期"),
    option: t("Option", "选项"),
    boolean: t("Boolean", "开关"),
  }[name];
}
