const form = document.querySelector("#chat");
const input = document.querySelector("#message");
const messages = document.querySelector("#messages");
const status = document.querySelector("#status");
const reset = document.querySelector("#reset");
const send = document.querySelector("#send");
const starterButtons = document.querySelectorAll(".starter-card");

const SOURCE_LABELS = {
  "ra_9003_ecological_solid_waste_management_act_2000.pdf": "RA 9003 (Ecological Solid Waste Act)",
  "denr_dao_2023_02_ra_11898_epr_irr.pdf": "DENR DAO 2023-02 (EPR IRR)",
  "ra_11898_epr_act_2022.md": "RA 11898 (EPR Act)",
  "un_sdg12_extended_report_2026.pdf": "UN SDG 12 Report 2026",
  "un_metadata_12_3_1b_food_waste.pdf": "UN Indicator 12.3.1b",
  "un_metadata_12_5_1_recycling.pdf": "UN Indicator 12.5.1",
  "un_metadata_12_6_1_sustainability_reporting.pdf": "UN Indicator 12.6.1",
  "un_sdg12_targets.md": "UN SDG 12 Targets",
  "emf_circular_economy_overview.md": "Ellen MacArthur Circular Economy",
};

function setStatus(text, state = "ready") {
  status.textContent = text;
  status.dataset.state = state;
}

function setBusy(busy) {
  reset.disabled = busy;
  send.disabled = busy;
  for (const button of starterButtons) button.disabled = busy;
}

function formatSourceLabel(filename, page) {
  const base = SOURCE_LABELS[filename] || filename;
  return filename.toLowerCase().endsWith(".pdf") && page ? `${base} · p. ${page}` : base;
}

function mergeSources(apiSources, text) {
  const inline = [];
  const pattern = /\b([a-z0-9_]+\.(?:pdf|md))(?:\s*(?:,|\()\s*(?:p\.?|page)\s*(\d+))?/gi;
  for (const m of String(text || "").matchAll(pattern)) {
    inline.push({ source: m[1], page: m[2] ? Number(m[2]) : null });
  }
  const merged = [];
  const seen = new Set();
  for (const item of [...(apiSources || []), ...inline]) {
    if (!item || !item.source) continue;
    const key = `${item.source}#${item.page || ""}`;
    if (!seen.has(key)) {
      seen.add(key);
      merged.push(item);
    }
  }
  return merged;
}

const SUBSCRIPTS = { 0: "₀", 1: "₁", 2: "₂", 3: "₃", 4: "₄", 5: "₅", 6: "₆", 7: "₇", 8: "₈", 9: "₉" };
const SUPERSCRIPTS = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };

function cleanLatexExpr(expr) {
  let out = String(expr || "");
  for (let pass = 0; pass < 4; pass += 1) {
    const next = out.replace(/\\(?:text|mathrm|mathbf|textbf|operatorname)\{([^{}]*)\}/g, "$1");
    if (next === out) break;
    out = next;
  }
  out = out
    .replace(/\\times/g, "×")
    .replace(/\\cdot/g, "·")
    .replace(/\\approx/g, "≈")
    .replace(/\\leq?/g, "≤")
    .replace(/\\geq?/g, "≥")
    .replace(/\\%/g, "%")
    .replace(/\\_/g, "_")
    .replace(/\{([^{}]*)\}/g, "$1")
    .replace(/_([0-9])/g, (_, d) => SUBSCRIPTS[d] || d)
    .replace(/\^([0-9])/g, (_, d) => SUPERSCRIPTS[d] || d)
    .replace(/[{}]/g, "")
    .replace(/\s+/g, " ")
    .trim();
  return out;
}

function normalizeMarkdownText(text) {
  return String(text || "")
    .replace(/\r\n?/g, "\n")
    .replace(/(\d+\.)\s*\n+\s*(\d+)/g, "$1$2")
    .replace(/\$\$([\s\S]+?)\$\$/g, (_, inner) => cleanLatexExpr(inner))
    .replace(/\\\[([\s\S]+?)\\\]/g, (_, inner) => cleanLatexExpr(inner))
    .replace(/\\\((.+?)\\\)/g, (_, inner) => cleanLatexExpr(inner))
    .replace(/\$((?:[^$\n]*?(?:\\[a-zA-Z]+|[_^{}])[^$\n]*?))\$/g, (_, inner) => cleanLatexExpr(inner))
    .replace(/\\(?:text|mathrm|mathbf|textbf|operatorname)\{([^{}]*)\}/g, "$1");
}

function renderInline(text) {
  const frag = document.createDocumentFragment();
  let pos = 0;
  for (const m of text.matchAll(/(`[^`\n]+`|\*\*[^\n]+?\*\*|\*(?!\s)[^*\n]+?(?<!\s)\*)/g)) {
    if (m.index > pos) frag.append(document.createTextNode(text.slice(pos, m.index)));
    const tok = m[0];
    if (tok.startsWith("`")) {
      const el = document.createElement("code");
      el.textContent = tok.slice(1, -1);
      frag.append(el);
    } else if (tok.startsWith("**")) {
      const el = document.createElement("strong");
      el.append(renderInline(tok.slice(2, -2)));
      frag.append(el);
    } else {
      const el = document.createElement("em");
      el.append(renderInline(tok.slice(1, -1)));
      frag.append(el);
    }
    pos = m.index + tok.length;
  }
  if (pos < text.length) frag.append(document.createTextNode(text.slice(pos)));
  return frag;
}

function renderMarkdown(text) {
  const frag = document.createDocumentFragment();
  const lines = normalizeMarkdownText(text).split("\n");
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i += 1; continue; }

    if (/^\s*(?:---+|\*\*\*+|___+)\s*$/.test(line)) {
      frag.append(document.createElement("hr"));
      i += 1;
      continue;
    }

    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      const el = document.createElement(heading[1].length <= 2 ? "h3" : "h4");
      el.append(renderInline(heading[2].trim()));
      frag.append(el);
      i += 1;
      continue;
    }

    if (/^\s*(?:[-*]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\./.test(line);
      const list = document.createElement(ordered ? "ol" : "ul");
      const re = ordered ? /^\s*\d+\.\s+(.+)$/ : /^\s*[-*]\s+(.+)$/;
      while (i < lines.length && re.test(lines[i])) {
        const li = document.createElement("li");
        li.append(renderInline(lines[i].match(re)[1]));
        list.append(li);
        i += 1;
      }
      frag.append(list);
      continue;
    }

    const p = document.createElement("p");
    p.append(renderInline(line));
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,4}\s|\s*[-*]\s|\s*\d+\.\s|\s*(?:---+|\*\*\*+|___+)\s*$)/.test(lines[i])
    ) {
      p.append(document.createElement("br"), renderInline(lines[i]));
      i += 1;
    }
    frag.append(p);
  }
  return frag;
}

function addMessage(role, message, meta = {}) {
  const row = document.createElement("article");
  row.className = role;

  const head = document.createElement("div");
  head.className = "msg-head";
  const label = document.createElement("span");
  label.className = "msg-role";
  label.textContent = role === "user" ? "You" : "CirculAI";
  head.append(label);

  const tools = Array.isArray(meta.tools) ? [...new Set(meta.tools)] : [];
  if (role === "assistant" && tools.length) {
    const list = document.createElement("div");
    list.className = "msg-tools-list";
    for (const name of tools) {
      const pill = document.createElement("span");
      pill.className = "msg-tool-pill";
      pill.textContent = name;
      list.append(pill);
    }
    head.append(list);
  }
  row.append(head);

  if (role === "assistant") {
    const citations = mergeSources(meta.sources, message);
    if (citations.length) {
      const shelf = document.createElement("div");
      shelf.className = "msg-citations";
      shelf.setAttribute("aria-label", "Verified sources");
      const tag = document.createElement("span");
      tag.className = "citations-label";
      tag.textContent = "Sources";
      shelf.append(tag);
      for (const item of citations) {
        const chip = document.createElement("span");
        chip.className = "citation-pill";
        chip.title = item.source;
        chip.textContent = formatSourceLabel(item.source, item.page);
        shelf.append(chip);
      }
      row.append(shelf);
    }
  }

  const body = document.createElement("div");
  body.className = "msg-body";
  if (role === "user") body.textContent = message;
  else body.append(renderMarkdown(message));
  row.append(body);

  messages.append(row);
  row.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function request(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the request and try again.");
  return data;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message || send.disabled) return;
  setBusy(true);
  setStatus("Analyzing your scenario…", "busy");
  try {
    const res = await request("/api/chat", { message });
    addMessage("user", message);
    addMessage("assistant", res.answer, { tools: res.tools, sources: res.sources });
    input.value = "";
    setStatus(res.tools && res.tools.length ? "Completed with " + [...new Set(res.tools)].join(", ") : "Reply received.", "ready");
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    setBusy(false);
  }
});

input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    form.requestSubmit();
  }
});

for (const btn of starterButtons) {
  btn.addEventListener("click", () => {
    if (send.disabled) return;
    input.value = btn.dataset.prompt || "";
    form.requestSubmit();
  });
}

reset.addEventListener("click", async () => {
  setBusy(true);
  try {
    await request("/api/reset", {});
    messages.replaceChildren();
    input.value = "";
    setStatus("New conversation started.", "ready");
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    setBusy(false);
  }
});

request("/api/session").then((s) => {
  for (const m of s.messages) addMessage(m.role, m.content);
  setStatus(s.configured ? "Ready" : "Add your project prompt and API key to begin.", s.configured ? "ready" : "error");
  setBusy(false);
}).catch((err) => {
  setStatus(err.message + " Refresh the page to reconnect.", "error");
});
