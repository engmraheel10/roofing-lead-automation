(function () {
  const form = document.getElementById("rla-quote-form");
  if (!form || !window.RLA_CONFIG) return;

  const alertBox = document.getElementById("rla-form-alert");
  const submitBtn = document.getElementById("rla-submit-btn");

  function showAlert(type, html) {
    alertBox.className = "rla-alert " + type;
    alertBox.innerHTML = html;
  }

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    alertBox.className = "rla-alert";
    submitBtn.disabled = true;
    submitBtn.textContent = "Sending Request...";

    const payload = {
      full_name: document.getElementById("rla_full_name").value.trim(),
      phone: document.getElementById("rla_phone").value.trim(),
      email: document.getElementById("rla_email").value.trim(),
      job_type: document.getElementById("rla_job_type").value,
      zip_code: document.getElementById("rla_zip_code").value.trim(),
      details: document.getElementById("rla_details").value.trim(),
      sms_transactional_consent: document.getElementById("rla_sms_transactional").checked,
      sms_marketing_consent: document.getElementById("rla_sms_marketing").checked,
    };

    try {
      const res = await fetch(window.RLA_CONFIG.submitUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showAlert("error", data.message || "Please check your details and try again.");
        return;
      }

      const linkHtml = data.demo_inspector_url
        ? `<br/><a href="${data.demo_inspector_url}" target="_blank" style="color:#065f46;font-weight:700;">View Instant Contractor Alert &amp; Google Sheet Row →</a>`
        : "";
      showAlert(
        "success",
        `<strong>${data.confirmation_message}</strong><br/>` +
          `<span style="font-size:12px;">WordPress Buffer + Sheet Sync: ${data.sheets_sync_status}</span>` +
          linkHtml
      );
      if (!data.duplicate) {
        form.reset();
      }
    } catch (err) {
      showAlert("error", "Could not submit your request. Please try again.");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Get My Fast Roof Estimate";
    }
  });
})();
