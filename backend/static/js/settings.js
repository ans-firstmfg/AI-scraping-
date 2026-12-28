(function () {
  "use strict";

  function $(id) {
    return document.getElementById(id);
  }

  document.getElementById("btn-theme-toggle")?.addEventListener("click", function () {
    document.documentElement.classList.toggle("dark");
    try {
      localStorage.setItem("pakwheels_theme", document.documentElement.classList.contains("dark") ? "dark" : "light");
    } catch (e) {}
  });

  async function saveKv(key, value) {
    const r = await fetch("/api/settings/kv", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...WheelWiseAuth.authHeaders() },
      body: JSON.stringify({ key: key, value: value }),
    });
    if (!r.ok) {
      const t = await r.text();
      throw new Error(t || r.statusText);
    }
  }

  async function load() {
    const user = await WheelWiseAuth.requireAdmin();
    if (user?.role !== "admin") return;
    const r = await fetch("/api/settings", { headers: WheelWiseAuth.authHeaders() });
    if (!r.ok) throw new Error("Unable to load settings.");
    const data = await r.json();
    const s = data.settings || {};
    $("ai-status").textContent = data.ai_configured ? "Credentials configured" :
      "Add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to backend/.env and restart the API.";
    $("text-model").textContent = s["llm.default_model"];
    $("vision-model").textContent = s["llm.vision_model"];
    $("set-max-pages").value = String(s["scrape.max_pages"] ?? 3);
    $("set-max-listings").value = String(s["scrape.max_listings"] ?? 25);
    $("set-max-age").value = String(s["scrape.max_age_hours"] ?? 168);
  }

  $("settings-save").addEventListener("click", async function () {
    const status = $("save-status");
    status.textContent = "Saving…";
    try {
      await saveKv("scrape.max_pages", parseInt($("set-max-pages").value, 10));
      await saveKv("scrape.max_listings", parseInt($("set-max-listings").value, 10));
      await saveKv("scrape.max_age_hours", parseInt($("set-max-age").value, 10));
      status.textContent = "Saved.";
      status.classList.remove("text-red-600", "dark:text-red-400");
    } catch (e) {
      status.textContent = String(e.message || e);
      status.classList.add("text-red-600", "dark:text-red-400");
    }
  });

  load().catch(function (e) {
    $("save-status").textContent = "Could not load settings: " + String(e.message || e);
  });
})();
