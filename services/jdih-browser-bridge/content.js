(async function extractJdihMetadataOnly() {
  const MAX_WAIT_MS = 30000;
  const POLL_INTERVAL_MS = 500;

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  function isChallengePage() {
    const bodyText = document.body?.innerText || "";
    const htmlText = document.documentElement?.innerHTML || "";
    return (
      htmlText.includes("::IM_UNDER_ATTACK_BOX::") ||
      bodyText.includes("Mendeteksi Status Akses") ||
      Boolean(document.querySelector("#challenge-form, #cf-wrapper, .cf-browser-verification"))
    );
  }

  function findPdfUrl() {
    const anchors = Array.from(document.querySelectorAll("a[href]"));
    for (const a of anchors) {
      const href = a.href || "";
      if (/\.pdf(\?|$)/i.test(href)) {
        return href;
      }
    }

    const embeds = Array.from(document.querySelectorAll("embed[src], object[data]"));
    for (const el of embeds) {
      const raw = el.getAttribute("src") || el.getAttribute("data") || "";
      if (/\.pdf(\?|$)/i.test(raw)) {
        return new URL(raw, window.location.href).href;
      }
    }

    const iframes = Array.from(document.querySelectorAll("iframe[src]"));
    for (const frame of iframes) {
      try {
        const frameUrl = new URL(frame.src, window.location.href);
        const fileParam = frameUrl.searchParams.get("file");
        if (fileParam && /\.pdf(\?|$)/i.test(fileParam)) {
          return new URL(fileParam, window.location.href).href;
        }
        const namaFile = frameUrl.searchParams.get("nama_file");
        if (namaFile && /\.pdf$/i.test(namaFile)) {
          const baseOrigin = window.location.origin;
          const dataFileEl = document.querySelector("[data-file*='.pdf'], [data-url*='.pdf']");
          if (dataFileEl) {
            const rawAttr = dataFileEl.getAttribute("data-file") || dataFileEl.getAttribute("data-url");
            return new URL(rawAttr, baseOrigin).href;
          }
          return `${baseOrigin}/assets/dokumen/${encodeURIComponent(namaFile)}`;
        }
      } catch (_) {}
    }

    return null;
  }

  function extractMetadata() {
    const meta = {
      title: document.querySelector("h1, h2, .title-produk")?.innerText?.trim() || document.title.trim(),
      fields: {}
    };

    const rows = document.querySelectorAll("table tr");
    for (const row of rows) {
      const cells = row.querySelectorAll("th, td");
      if (cells.length >= 2) {
        const key = cells[0].innerText.replace(/[:\s]+$/g, "").trim().toLowerCase();
        const val = cells[1].innerText.trim();
        if (key && val) {
          meta.fields[key] = val;
        }
      }
    }

    return meta;
  }

  const deadline = Date.now() + MAX_WAIT_MS;
  let resolvedPdfUrl = null;

  while (Date.now() < deadline) {
    if (!isChallengePage()) {
      resolvedPdfUrl = findPdfUrl();
      if (resolvedPdfUrl) break;
    }
    await sleep(POLL_INTERVAL_MS);
  }

  if (isChallengePage()) {
    chrome.runtime.sendMessage({
      type: "JDIH_METADATA_READY",
      ok: false,
      error_code: "CF_CHALLENGE_UNRESOLVED",
      detail: "Halaman masih berada pada status Cloudflare/JabarCloud challenge setelah 30 detik"
    });
    return;
  }

  if (!resolvedPdfUrl) {
    chrome.runtime.sendMessage({
      type: "JDIH_METADATA_READY",
      ok: false,
      error_code: "PDF_URL_NOT_FOUND",
      detail: "Tautan atau parameter file PDF tidak ditemukan di halaman detail"
    });
    return;
  }

  chrome.runtime.sendMessage({
    type: "JDIH_METADATA_READY",
    ok: true,
    pageUrl: window.location.href,
    resolvedPdfUrl,
    metadata: extractMetadata()
  });
})();
