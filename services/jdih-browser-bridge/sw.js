const BRIDGE_BASE_URL = "http://127.0.0.1:8110/v1/browser-bridge";
const WORKER_ID = "chrome-prof-jdih-01";
const ALARM_NAME = "jdih_bridge_poll";
const DNR_RULE_ID = 9001;

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 0.25 });
  pollAndProcessNext();
});

chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 0.25 });
  pollAndProcessNext();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    pollAndProcessNext();
  }
});

async function getBridgeToken() {
  const data = await chrome.storage.local.get("bridgeToken");
  return (data.bridgeToken || "").trim();
}

async function getActiveJob() {
  const data = await chrome.storage.session.get("activeJob");
  return data.activeJob || null;
}

async function setActiveJob(jobObj) {
  if (jobObj) {
    await chrome.storage.session.set({ activeJob: jobObj });
  } else {
    await chrome.storage.session.remove("activeJob");
  }
}

async function reportJobFailure(leaseId, jobId, errorCode, detail) {
  const token = await getBridgeToken();
  if (!token) return;
  try {
    await fetch(`${BRIDGE_BASE_URL}/fail`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
      },
      body: JSON.stringify({
        lease_id: leaseId,
        job_id: jobId,
        error_code: errorCode,
        detail: String(detail || "")
      })
    });
  } catch (err) {
    console.error("[Bridge] Gagal mengirim report failure:", err);
  }
}

async function setPdfFetchHeaderRule(pdfUrl, refererUrl) {
  const originHeader = new URL(refererUrl).origin;
  await chrome.declarativeNetRequest.updateSessionRules({
    removeRuleIds: [DNR_RULE_ID],
    addRules: [
      {
        id: DNR_RULE_ID,
        priority: 1,
        action: {
          type: "modifyHeaders",
          requestHeaders: [
            { header: "Referer", operation: "set", value: refererUrl },
            { header: "Origin", operation: "set", value: originHeader }
          ]
        },
        condition: {
          urlFilter: pdfUrl,
          initiatorDomains: [chrome.runtime.id],
          resourceTypes: ["xmlhttprequest", "other"]
        }
      }
    ]
  });
}

async function clearPdfFetchHeaderRule() {
  await chrome.declarativeNetRequest.updateSessionRules({
    removeRuleIds: [DNR_RULE_ID]
  });
}

function hasPdfMagicBytes(uint8Arr) {
  return (
    uint8Arr.length >= 5 &&
    uint8Arr[0] === 0x25 &&
    uint8Arr[1] === 0x50 &&
    uint8Arr[2] === 0x44 &&
    uint8Arr[3] === 0x46 &&
    uint8Arr[4] === 0x2d
  );
}

async function sha256Hex(arrayBuffer) {
  const hashBuffer = await crypto.subtle.digest("SHA-256", arrayBuffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function pollAndProcessNext() {
  const token = await getBridgeToken();
  if (!token) {
    console.warn("[Bridge] bridgeToken belum disetel di chrome.storage.local.");
    return;
  }

  const existing = await getActiveJob();
  if (existing) {
    if (Date.now() - existing.startedAt > 75000) {
      if (existing.tabId) {
        chrome.tabs.remove(existing.tabId).catch(() => {});
      }
      await clearPdfFetchHeaderRule().catch(() => {});
      await reportJobFailure(
        existing.lease_id,
        existing.job_id,
        "SW_WATCHDOG_TIMEOUT",
        "Job melebihi batas 75 detik"
      );
      await setActiveJob(null);
    } else {
      return;
    }
  }

  let leaseRes;
  try {
    leaseRes = await fetch(`${BRIDGE_BASE_URL}/lease`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
      },
      body: JSON.stringify({
        worker_id: WORKER_ID,
        max_wait_ms: 2000
      })
    });
  } catch (err) {
    console.warn("[Bridge] Backend lokal belum aktif:", err.message);
    return;
  }

  if (leaseRes.status === 204 || !leaseRes.ok) {
    return;
  }

  const job = await leaseRes.json();
  if (!job || !job.target_url) {
    return;
  }

  const tab = await chrome.tabs.create({
    url: job.target_url,
    active: false
  });

  await setActiveJob({
    ...job,
    tabId: tab.id,
    startedAt: Date.now(),
    injected: false
  });
}

chrome.tabs.onUpdated.addListener(async (tabId, changeInfo) => {
  if (changeInfo.status !== "complete") return;

  const activeJob = await getActiveJob();
  if (!activeJob || activeJob.tabId !== tabId || activeJob.injected) return;

  await setActiveJob({ ...activeJob, injected: true });

  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      files: ["content.js"]
    });
  } catch (err) {
    await reportJobFailure(activeJob.lease_id, activeJob.job_id, "SCRIPT_INJECT_ERROR", err.message);
    chrome.tabs.remove(tabId).catch(() => {});
    await setActiveJob(null);
  }
});

chrome.tabs.onRemoved.addListener(async (tabId) => {
  const activeJob = await getActiveJob();
  if (activeJob && activeJob.tabId === tabId && !activeJob.downloading) {
    await reportJobFailure(
      activeJob.lease_id,
      activeJob.job_id,
      "TAB_CLOSED_PREMATURELY",
      "Tab kerja tertutup sebelum ekstraksi selesai"
    );
    await setActiveJob(null);
  }
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!sender.tab || message?.type !== "JDIH_METADATA_READY") {
    return false;
  }

  handleMetadataAndDownload(message, sender.tab.id).then(() => {
    sendResponse({ ok: true });
  });

  return true;
});

async function handleMetadataAndDownload(message, tabId) {
  const activeJob = await getActiveJob();
  if (!activeJob || activeJob.tabId !== tabId) {
    return;
  }

  const token = await getBridgeToken();
  if (!token) return;

  try {
    if (!message.ok) {
      await reportJobFailure(
        activeJob.lease_id,
        activeJob.job_id,
        message.error_code || "CONTENT_EXTRACTION_FAILED",
        message.detail || "Gagal mengekstrak metadata halaman"
      );
      return;
    }

    await setActiveJob({ ...activeJob, downloading: true });
    chrome.tabs.remove(tabId).catch(() => {});

    await setPdfFetchHeaderRule(message.resolvedPdfUrl, message.pageUrl || activeJob.target_url);

    const pdfRes = await fetch(message.resolvedPdfUrl, {
      method: "GET",
      credentials: "include"
    });

    if (!pdfRes.ok) {
      await reportJobFailure(
        activeJob.lease_id,
        activeJob.job_id,
        `SW_PDF_FETCH_HTTP_${pdfRes.status}`,
        `Gagal mengunduh PDF dari ${message.resolvedPdfUrl}`
      );
      return;
    }

    const arrayBuffer = await pdfRes.arrayBuffer();
    const bytes = new Uint8Array(arrayBuffer);

    if (!hasPdfMagicBytes(bytes)) {
      await reportJobFailure(
        activeJob.lease_id,
        activeJob.job_id,
        "INVALID_PDF_MAGIC_BYTES",
        "Respons biner bukan file PDF valid"
      );
      return;
    }

    const digestHex = await sha256Hex(arrayBuffer);
    const pdfBlob = new Blob([arrayBuffer], { type: "application/pdf" });

    const manifest = {
      lease_id: activeJob.lease_id,
      job_id: activeJob.job_id,
      source_url: activeJob.target_url,
      resolved_pdf_url: message.resolvedPdfUrl,
      retrieved_at: new Date().toISOString(),
      client_sha256: digestHex,
      metadata: message.metadata
    };

    const formData = new FormData();
    formData.append("manifest", JSON.stringify(manifest));
    formData.append("file", pdfBlob, `${activeJob.job_id}.pdf`);

    const uploadRes = await fetch(`${BRIDGE_BASE_URL}/ingest`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${token}`
      },
      body: formData
    });

    if (!uploadRes.ok) {
      const errText = await uploadRes.text();
      await reportJobFailure(
        activeJob.lease_id,
        activeJob.job_id,
        `INGEST_HTTP_${uploadRes.status}`,
        errText
      );
    }
  } catch (err) {
    await reportJobFailure(activeJob.lease_id, activeJob.job_id, "SW_DOWNLOAD_INGEST_EXCEPTION", err.message);
  } finally {
    await clearPdfFetchHeaderRule().catch(() => {});
    chrome.tabs.remove(tabId).catch(() => {});
    await setActiveJob(null);

    const jitterMs = 5000 + Math.floor(Math.random() * 5000);
    setTimeout(() => {
      pollAndProcessNext();
    }, jitterMs);
  }
}
