import { listFailures } from "./api.js";
import { formatAge } from "./format.js";
import { showToast } from "./toast.js";

// The failed tab: why links couldn't be grabbed, from GET /failures (failure log spec 5).
// Links and yt-dlp's text are someone else's words: everything goes in with textContent.

function text(tag, className, value) {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = value;
  return el;
}

function buildRow(record, now) {
  const row = document.createElement("li");
  row.className = "failure";

  const meta = [formatAge(record.at, now), record.source];
  if (record.items > 1) meta.push(`video ${record.item} of ${record.items}`);
  else if (record.item > 1) meta.push(`video ${record.item}`); // logged before items was
  const head = document.createElement("div");
  head.className = "failure-head";
  head.append(text("span", "failure-meta", meta.filter(Boolean).join(" · ")), text("code", "failure-code", record.error));
  row.append(head, text("p", "failure-message", record.message || ""));

  const url = typeof record.url === "string" ? record.url : "";
  if (url.startsWith("https://")) {
    const link = text("a", "failure-url", url);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    row.append(link);
  } else if (url) {
    row.append(text("p", "failure-url", url));
  }

  if (record.detail) {
    const details = document.createElement("details");
    details.className = "failure-detail";
    details.append(text("summary", "", "what went wrong"), text("pre", "", record.detail));
    row.append(details);
  }
  return row;
}

export function createFailures({ section, head, list, empty, copyButton }) {
  let records = [];
  let open = false;
  let loading = null;

  function render() {
    const now = Date.now();
    // Keep the rows someone expanded open across a refresh.
    const expanded = new Set(
      [...list.querySelectorAll("details[open]")].map((d) => d.closest(".failure").dataset.id),
    );
    list.replaceChildren(
      ...records.map((record) => {
        const row = buildRow(record, now);
        row.dataset.id = `${record.id}`;
        if (expanded.has(row.dataset.id)) row.querySelector("details")?.setAttribute("open", "");
        return row;
      }),
    );
    empty.hidden = records.length !== 0;
    head.hidden = records.length === 0;
  }

  async function refresh() {
    if (!open) return;
    if (loading) return loading;
    loading = (async () => {
      try {
        records = await listFailures();
        render();
      } catch (_) {
        // keep whatever is on screen; a 401 has already reloaded the page
      } finally {
        loading = null;
      }
    })();
    return loading;
  }

  copyButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(records, null, 2));
      showToast("copied");
    } catch (_) {
      showToast("couldn't copy", { error: true });
    }
  });

  return {
    show() {
      open = true;
      section.hidden = false;
      refresh();
    },
    hide() {
      open = false;
      section.hidden = true;
    },
    refresh,
  };
}
