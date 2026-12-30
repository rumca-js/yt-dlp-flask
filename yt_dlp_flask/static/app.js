(() => {
  const inspectForm = document.getElementById("inspect-form");
  const urlInput = document.getElementById("url-input");
  const inspectBtn = document.getElementById("inspect-btn");
  const alertBox = document.getElementById("alert-box");
  const resultSection = document.getElementById("result-section");

  const mediaThumb = document.getElementById("media-thumb");
  const mediaDuration = document.getElementById("media-duration");
  const mediaExtractor = document.getElementById("media-extractor");
  const mediaUploader = document.getElementById("media-uploader");
  const mediaTitle = document.getElementById("media-title");

  const presetMerged = document.getElementById("preset-merged");
  const presetMp3 = document.getElementById("preset-mp3");

  const mergeBar = document.getElementById("merge-bar");
  const mergeVideoPill = document.getElementById("merge-video-pill");
  const mergeAudioPill = document.getElementById("merge-audio-pill");
  const clearMergeBtn = document.getElementById("clear-merge-btn");
  const downloadMergeBtn = document.getElementById("download-merge-btn");

  const formatsTbody = document.getElementById("formats-tbody");
  const emptyFormats = document.getElementById("empty-formats");
  const tabs = document.querySelectorAll(".tab");

  const state = {
    info: null,
    activeTab: "combined",
    selectedVideoId: null,
    selectedAudioId: null,
  };

  function showAlert(message, type = "error") {
    alertBox.textContent = message;
    alertBox.className = `alert alert-${type}`;
  }

  function clearAlert() {
    alertBox.textContent = "";
    alertBox.className = "alert hidden";
  }

  function setLoading(button, isLoading) {
    button.disabled = isLoading;
    const spinner = button.querySelector(".spinner");
    if (spinner) {
      spinner.classList.toggle("hidden", !isLoading);
    }
  }

  function updateMergeBar() {
    if (!state.info || !state.info.ffmpeg_available) {
      mergeBar.classList.add("hidden");
      return;
    }
    mergeBar.classList.remove("hidden");
    mergeVideoPill.textContent = `Video: ${state.selectedVideoId || "none"}`;
    mergeAudioPill.textContent = `Audio: ${state.selectedAudioId || "none"}`;
    downloadMergeBtn.disabled = !(state.selectedVideoId && state.selectedAudioId);
  }

  function formatBitrate(fmt) {
    const val = fmt.tbr || fmt.vbr || fmt.abr;
    return val ? `${val} kbps` : "—";
  }

  function createCell(text, className = "") {
    const td = document.createElement("td");
    td.textContent = text;
    if (className) td.className = className;
    return td;
  }

  function renderFormatsTable() {
    formatsTbody.innerHTML = "";
    if (!state.info) return;

    const list = state.info.formats[state.activeTab] || [];
    emptyFormats.classList.toggle("hidden", list.length > 0);

    const canMerge = Boolean(state.info.ffmpeg_available);

    for (const fmt of list) {
      const tr = document.createElement("tr");
      tr.appendChild(createCell(fmt.format_id, "mono"));
      tr.appendChild(createCell(fmt.ext.toUpperCase()));
      tr.appendChild(createCell(fmt.resolution));
      tr.appendChild(createCell(fmt.fps ? `${fmt.fps}` : "—"));
      tr.appendChild(createCell(fmt.vcodec, "mono"));
      tr.appendChild(createCell(fmt.acodec, "mono"));
      tr.appendChild(createCell(formatBitrate(fmt)));
      tr.appendChild(createCell(fmt.filesize_human));
      tr.appendChild(createCell(fmt.format_note || "—"));

      const actionTd = document.createElement("td");
      actionTd.className = "col-action";
      const group = document.createElement("div");
      group.className = "action-group";

      if (canMerge && (fmt.category === "video" || fmt.category === "audio")) {
        const selectBtn = document.createElement("button");
        selectBtn.type = "button";
        selectBtn.className = "btn btn-secondary btn-sm";
        const isSelected =
          (fmt.category === "video" && state.selectedVideoId === fmt.format_id) ||
          (fmt.category === "audio" && state.selectedAudioId === fmt.format_id);
        selectBtn.textContent = isSelected ? "Selected" : "Pick for Merge";
        selectBtn.addEventListener("click", () => {
          if (fmt.category === "video") {
            state.selectedVideoId = fmt.format_id;
          } else {
            state.selectedAudioId = fmt.format_id;
          }
          updateMergeBar();
          renderFormatsTable();
        });
        group.appendChild(selectBtn);
      }

      const dlBtn = document.createElement("button");
      dlBtn.type = "button";
      dlBtn.className = "btn btn-primary btn-sm";
      dlBtn.textContent = "Download";
      dlBtn.addEventListener("click", () => triggerDownload(fmt.format_id, false, dlBtn));
      group.appendChild(dlBtn);

      actionTd.appendChild(group);
      tr.appendChild(actionTd);
      formatsTbody.appendChild(tr);
    }
  }

  function renderInfo(info) {
    state.info = info;
    state.selectedVideoId = null;
    state.selectedAudioId = null;

    mediaThumb.src = info.thumbnail || "";
    mediaThumb.alt = info.title;
    mediaDuration.textContent = info.duration_human;
    mediaExtractor.textContent = info.extractor || "Media";
    mediaUploader.textContent = info.uploader || "Unknown";
    mediaTitle.textContent = info.title;

    presetMerged.classList.toggle("hidden", !info.ffmpeg_available);
    presetMp3.classList.toggle("hidden", !info.ffmpeg_available);

    document.getElementById("count-combined").textContent = info.formats.combined.length;
    document.getElementById("count-video").textContent = info.formats.video.length;
    document.getElementById("count-audio").textContent = info.formats.audio.length;

    if (info.formats.combined.length > 0) {
      setActiveTab("combined");
    } else if (info.formats.video.length > 0) {
      setActiveTab("video");
    } else {
      setActiveTab("audio");
    }

    updateMergeBar();
    resultSection.classList.remove("hidden");
  }

  function setActiveTab(tabName) {
    state.activeTab = tabName;
    tabs.forEach((tab) => {
      const active = tab.dataset.tab === tabName;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    renderFormatsTable();
  }

  function extractFilename(contentDisposition) {
    if (!contentDisposition) return "download";
    const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i);
    if (utf8Match) return decodeURIComponent(utf8Match[1]);
    const plainMatch = contentDisposition.match(/filename="?([^";]+)"?/i);
    return plainMatch ? plainMatch[1] : "download";
  }

  async function triggerDownload(formatId, convertMp3, button) {
    if (!state.info) return;
    clearAlert();
    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = "Downloading...";

    try {
      const response = await fetch("/api/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: state.info.webpage_url || urlInput.value.trim(),
          format_id: formatId,
          mp3: convertMp3,
        }),
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.error || `Download failed (${response.status})`);
      }

      const blob = await response.blob();
      const filename = extractFilename(response.headers.get("Content-Disposition"));
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(blobUrl);
      showAlert(`Downloaded ${filename}`, "info");
    } catch (err) {
      showAlert(err.message || "Download failed.", "error");
    } finally {
      button.disabled = false;
      button.textContent = originalText;
    }
  }

  inspectForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearAlert();
    const url = urlInput.value.trim();
    if (!url) {
      showAlert("Please enter a valid URL.", "error");
      return;
    }

    setLoading(inspectBtn, true);
    try {
      const response = await fetch("/api/info", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Unable to inspect URL.");
      }
      renderInfo(data);
    } catch (err) {
      resultSection.classList.add("hidden");
      showAlert(err.message || "Failed to fetch formats.", "error");
    } finally {
      setLoading(inspectBtn, false);
    }
  });

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => setActiveTab(tab.dataset.tab));
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const fmt = btn.dataset.format;
      const mp3 = btn.dataset.mp3 === "true";
      triggerDownload(fmt, mp3, btn);
    });
  });

  clearMergeBtn.addEventListener("click", () => {
    state.selectedVideoId = null;
    state.selectedAudioId = null;
    updateMergeBar();
    renderFormatsTable();
  });

  downloadMergeBtn.addEventListener("click", () => {
    if (!state.selectedVideoId || !state.selectedAudioId) return;
    triggerDownload(
      `${state.selectedVideoId}+${state.selectedAudioId}`,
      false,
      downloadMergeBtn
    );
  });
})();
