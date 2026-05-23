const queryInput = document.getElementById("query");
const generateBtn = document.getElementById("generateBtn");
const statusEl = document.getElementById("status");
const itineraryEl = document.getElementById("itinerary");
const leadEl = document.getElementById("lead");
const priceEl = document.getElementById("price");
const previewBox = document.getElementById("previewBox");
const launchSampleBtn = document.getElementById("launchSample");
const clearFormBtn = document.getElementById("clearForm");
const healthStatusEl = document.getElementById("healthStatus");
const lastRecordEl = document.getElementById("lastRecord");
const lastPdfEl = document.getElementById("lastPdf");

const sampleQuery =
  "Plan a 5-day Tokyo family trip in October under INR 1.5 lakh with cultural activities and local food.";

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.style.color = isError ? "#c0392b" : "rgba(14, 17, 22, 0.6)";
}

function updatePreview(lead, price, pdf) {
  const lines = [
    `Destination: ${lead?.destination ?? "—"}`,
    `Duration: ${lead?.duration ?? "—"} days`,
    `Budget: INR ${lead?.budget ?? "—"}`,
    `Price: INR ${price ?? "—"}`,
    `PDF: ${pdf ?? "—"}`,
  ];
  previewBox.innerHTML = lines.map((line) => `<div class="preview__line">${line}</div>`).join("");
}

function renderLead(lead) {
  if (!lead) {
    leadEl.textContent = "No lead parsed yet.";
    return;
  }

  const entries = Object.entries(lead)
    .filter(([key]) => key !== "classification")
    .map(([key, value]) => {
      const val = Array.isArray(value) ? value.join(", ") : value ?? "—";
      return `<div><strong>${key.replace(/_/g, " ")}</strong>: ${val}</div>`;
    })
    .join("");

  const classification = lead.classification
    ? `<div class="classification">Priority: ${lead.classification.priority} | Budget: ${lead.classification.budget_category}</div>`
    : "";

  leadEl.innerHTML = entries + classification;
}

function renderItinerary(text) {
  if (!text) {
    itineraryEl.textContent = "Itinerary will appear here.";
    return;
  }

  const lines = text.split("\n").filter(Boolean);
  itineraryEl.innerHTML = lines.map((line) => `<div>${line}</div>`).join("");
}

function renderPrice(value, pdfUrl) {
  if (!value) {
    priceEl.textContent = "Pricing will appear here.";
    return;
  }

  const pdfLink = pdfUrl
    ? `<a href="${pdfUrl}" target="_blank" rel="noopener">Download PDF</a>`
    : "";

  priceEl.innerHTML = `<div class="price">INR ${value}</div>${pdfLink}`;
}

function updatePipelineStatus({ ok, recordId, pdfUrl }) {
  if (healthStatusEl) {
    healthStatusEl.textContent = ok ? "Online" : "Offline";
    healthStatusEl.classList.toggle("status-value--ok", ok);
    healthStatusEl.classList.toggle("status-value--warn", !ok);
  }

  if (lastRecordEl) {
    lastRecordEl.textContent = recordId ? `#${recordId}` : "—";
  }

  if (lastPdfEl) {
    lastPdfEl.innerHTML = pdfUrl
      ? `<a href="${pdfUrl}" target="_blank" rel="noopener">Open PDF</a>`
      : "—";
  }
}

async function checkHealth() {
  if (!healthStatusEl) {
    return;
  }

  try {
    const response = await fetch("/health");
    updatePipelineStatus({ ok: response.ok });
  } catch (error) {
    updatePipelineStatus({ ok: false });
  }
}

async function generateTrip() {
  const query = queryInput.value.trim();
  if (!query) {
    setStatus("Please enter a travel inquiry.", true);
    return;
  }

  setStatus("Generating itinerary...");
  generateBtn.disabled = true;

  try {
    const response = await fetch("/generate-trip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Failed to generate trip.");
    }

    renderLead(data.lead);
    renderItinerary(data.itinerary);
    renderPrice(data.price, data.pdf_url);
    updatePreview(data.lead, data.price, data.pdf_url);
    updatePipelineStatus({ ok: true, recordId: data.record_id, pdfUrl: data.pdf_url });

    setStatus("Trip generated successfully.");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    generateBtn.disabled = false;
  }
}

launchSampleBtn.addEventListener("click", () => {
  queryInput.value = sampleQuery;
});

clearFormBtn.addEventListener("click", () => {
  queryInput.value = "";
  renderLead(null);
  renderItinerary("");
  renderPrice(null, null);
  updatePreview({}, null, null);
  updatePipelineStatus({ ok: true, recordId: null, pdfUrl: null });
  setStatus("Ready");
});

generateBtn.addEventListener("click", generateTrip);

renderLead(null);
renderItinerary("");
renderPrice(null, null);
updatePreview({}, null, null);
checkHealth();
