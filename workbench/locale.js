/* Shared display locale for the workbench and the two offline readers.
 * Application state, source offsets and exported records keep their original values.
 * The Chinese text is retained per DOM node so switching also preserves open panels,
 * focus, selection, filters and typed input. */
(() => {
  "use strict";
  const dictionary = globalThis.IFG_ENGLISH;
  const hasHan = /[\u3400-\u9fff]/u;
  const storageKey = "halliday.displayLanguage";
  const sourceNodes = new WeakMap();
  const attributes = ["aria-label", "title", "placeholder", "alt"];
  const ignore = "script,style,textarea,pre,code,[translate=no],[lang=en]:not(html)";
  let lang = "en";
  try {
    const preferred = new URL(location.href).searchParams.get("lang") || localStorage.getItem(storageKey);
    if (preferred === "zh" || preferred === "zh-CN") lang = "zh";
  } catch { /* Local files can run with storage disabled. */ }

  // A composed label may join a known system name, a code, and a count or citation.
  // Match the longest known phrase at each position and pass literal text through.
  const starts = new Map();
  for (const key of Object.keys(dictionary)) {
    const list = starts.get(key[0]) ?? [];
    list.push(key);
    starts.set(key[0], list);
  }
  for (const list of starts.values()) list.sort((a, b) => b.length - a.length);
  function english(value) {
    if (!value || !hasHan.test(value)) return value;
    const trimmed = value.trim();
    if (Object.hasOwn(dictionary, trimmed)) return value.replace(trimmed, () => dictionary[trimmed]);
    let out = "", i = 0;
    while (i < value.length) {
      const match = starts.get(value[i])?.find(k => value.startsWith(k, i));
      if (!match) { out += value[i++]; continue; }
      const part = dictionary[match];
      if (/[\w)]$/.test(out) && /^\w/.test(part)) out += " ";
      out += part;
      i += match.length;
      if (/\w$/.test(part) && /^\w/.test(value.slice(i, i+1))) out += " ";
    }
    return out.replace(/　/g," ").replace(/；/g,"; ").replace(/，/g,", ").replace(/。/g,".")
      .replace(/（/g," (").replace(/）/g,")").replace(/、/g,", ").replace(/：/g,": ");
  }

  function update(node, attr, records) {
    const current = attr ? node.getAttribute(attr) : node.data;
    if (!current) return;
    const prior = records.get(node);
    const source = prior?.shown === current ? prior.source : current;
    if (!prior && !hasHan.test(source)) return;
    // Some code families use the same Chinese term for different functions.
    // Prefer the entry's bilingual field when the renderer supplies one.
    const specific = !attr && node.parentElement.firstChild === node && node.parentElement.dataset.english;
    const shown = lang === "zh" ? source : specific || english(source);
    records.set(node, {source, shown});
    if (shown !== current) {
      if (attr) node.setAttribute(attr, shown);
      else node.data = shown;
    }
  }
  const attrRecords = new Map(attributes.map(a => [a, new WeakMap()]));
  function localize(root) {
    if (root.nodeType === Node.TEXT_NODE) {
      if (root.parentElement && !root.parentElement.closest(ignore)) update(root, null, sourceNodes);
      return;
    }
    if (root.nodeType !== Node.ELEMENT_NODE || root.closest(ignore)) return;
    for (const attr of attributes) if (root.hasAttribute(attr)) update(root, attr, attrRecords.get(attr));
    for (const child of root.childNodes) localize(child);
  }
  const watcher = new MutationObserver(records => {
    for (const record of records) {
      if (record.type === "attributes") {
        if (!record.target.closest(ignore)) update(record.target, record.attributeName, attrRecords.get(record.attributeName));
      } else if (record.type === "characterData") localize(record.target);
      else for (const node of record.addedNodes) localize(node);
    }
  });
  function apply() {
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    const picker = document.querySelector("[data-language]");
    if (picker) picker.value = lang;
    localize(document.documentElement);
  }
  function choose(next) {
    lang = next === "zh" ? "zh" : "en";
    try { localStorage.setItem(storageKey, lang); } catch { /* Optional preference. */ }
    const url = new URL(location.href);
    if (url.searchParams.has("lang")) {
      url.searchParams.set("lang", lang);
      try { history.replaceState(history.state, "", url); } catch { /* file URL policy */ }
    }
    apply();
  }
  function init() {
    apply();
    document.querySelector("[data-language]")?.addEventListener("change", e => choose(e.target.value));
    watcher.observe(document.documentElement, {subtree:true, childList:true, characterData:true, attributes:true, attributeFilter:attributes});
    window.addEventListener("storage", e => { if (e.key === storageKey) { lang = e.newValue === "zh" ? "zh" : "en"; apply(); } });
    // file URLs have browser-dependent storage isolation. Carry the explicit locale
    // when following a link to another local reader, without changing its deep link.
    document.addEventListener("click", e => {
      const link = e.target.closest?.("a[href]");
      if (!link || link.getAttribute("href").startsWith("#")) return;
      const url = new URL(link.href, location.href);
      const offline = url.protocol === "file:" && /\.html$/i.test(url.pathname);
      const explicit = location.protocol.startsWith("http") && url.origin === location.origin &&
        new URL(location.href).searchParams.has("lang") && ["/", "/framework", "/reference"].includes(url.pathname);
      if (offline || explicit) {
        url.searchParams.set("lang", lang); link.href = url.href;
      }
    }, true);
  }
  globalThis.IFGLocale = {english, text:value => lang === "zh" ? value : english(value)};
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, {once:true});
  else init();
})();
