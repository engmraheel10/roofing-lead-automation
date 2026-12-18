(function () {
  const API_BASE = window.ROOFING_API_BASE || "http://localhost:8200";
  const params = new URLSearchParams(window.location.search);
  if (params.get("clean") === "1") {
    const bar = document.getElementById("demo-bar");
    if (bar) bar.style.display = "none";
  }

  const form = document.getElementById("quote-form");
  const alertBox = document.getElementById("form-alert");
  const submitBtn = document.getElementById("submit-btn");

  function showAlert(type, html) {
    alertBox.className = "alert " + type;
    alertBox.innerHTML = html;
  }

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    alertBox.className = "alert";
    submitBtn.disabled = true;
    submitBtn.textContent = "Sending Request...";

    const payload = {
      tenant_slug: "lone-star-roofing",
      full_name: document.getElementById("full_name").value.trim(),
      phone: document.getElementById("phone").value.trim(),
      email: document.getElementById("email").value.trim() || null,
      job_type: document.getElementById("job_type").value,
      zip_code: document.getElementById("zip_code").value.trim(),
      details: document.getElementById("details").value.trim() || null,
      sms_transactional_consent: document.getElementById("sms_transactional_consent").checked,
      sms_marketing_consent: document.getElementById("sms_marketing_consent").checked,
      source: "standalone",
    };

    try {
      const res = await fetch(`${API_BASE}/api/v1/leads`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await res.json();
      if (!res.ok) {
        const msg = Array.isArray(data.detail)
          ? data.detail.map((d) => d.msg).join(" ")
          : data.detail || "Please check your details and try again.";
        showAlert("error", msg);
        return;
      }

      const smsNote = data.sms_transactional_consent
        ? "SMS confirmation sent (sandbox/Twilio)."
        : "SMS skipped (opt-in box left unchecked — TCPA compliant).";

      showAlert(
        "success",
        `<strong>${data.confirmation_message}</strong><br/>` +
          `<span style="font-size:12px;">${smsNote} · Sheet Sync: ${data.sheets_sync_status}</span><br/>` +
          `<a href="${data.demo_inspector_url}" target="_blank" style="color:#065f46;font-weight:700;">View Instant Contractor Alert &amp; Google Sheet Row →</a>`
      );
      if (!data.duplicate) {
        form.reset();
      }
    } catch (err) {
      showAlert("error", "Could not reach the automation server. Make sure ./starter.sh is running.");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Get My Fast Roof Estimate";
    }
  });
})();
