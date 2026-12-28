import { useEffect, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { useNavigate } from "react-router-dom";

export default function Settings() {
  const { token, authHeaders, fetchMe } = useAuth();
  const navigate = useNavigate();
  const [ai, setAi] = useState(null);
  const [maxPages, setMaxPages] = useState("");
  const [maxListings, setMaxListings] = useState("");
  const [maxAge, setMaxAge] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchMe().then((user) => {
      if (!user || user.role !== "admin") navigate("/");
    });
  }, []);

  useEffect(() => {
    if (!token) return;
    fetch("/api/settings", { headers: authHeaders() })
      .then((r) => {
        if (!r.ok) throw new Error("Unable to load settings.");
        return r.json();
      })
      .then(({ settings, ai_configured }) => {
        setAi({ text: settings["llm.default_model"], vision: settings["llm.vision_model"], configured: ai_configured });
        setMaxPages(settings["scrape.max_pages"]);
        setMaxListings(settings["scrape.max_listings"]);
        setMaxAge(settings["scrape.max_age_hours"]);
      })
      .catch((err) => setStatus(err.message))
      .finally(() => setLoading(false));
  }, [token]);

  async function save() {
    setStatus("Saving…");
    const limits = {
      "scrape.max_pages": Number(maxPages),
      "scrape.max_listings": Number(maxListings),
      "scrape.max_age_hours": Number(maxAge),
    };
    try {
      for (const [key, value] of Object.entries(limits)) {
        const r = await fetch("/api/settings/kv", {
          method: "POST",
          headers: { "Content-Type": "application/json", ...authHeaders() },
          body: JSON.stringify({ key, value }),
        });
        if (!r.ok) throw new Error((await r.json()).detail || "Save failed.");
      }
      setStatus("Saved.");
    } catch (err) {
      setStatus(err.message);
    }
  }

  const inputCls = "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-500/25 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100";

  return (
    <div className="ww-page-hero min-h-[calc(100vh-4.25rem)]">
    <main className="mx-auto max-w-lg px-4 py-10 lg:px-6">
      <p className="mb-2 inline-flex items-center gap-2 rounded-full border border-violet-300/40 bg-violet-500/10 px-4 py-1 text-xs font-semibold uppercase tracking-widest text-violet-700 dark:border-violet-500/30 dark:text-violet-300">
        Configuration
      </p>
      <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Settings</h1>
      {loading ? (
        <div className="mt-8 h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800"></div>
      ) : (
        <div className="mt-8 space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-800">
          {ai && <div className="space-y-1 break-words text-sm">
            <h2 className="font-semibold">Cloudflare Workers AI</h2>
            <p>{ai.configured ? "Credentials configured" : "Add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to backend/.env and restart the API."}</p>
            <p>Search, chat and rental tools</p>
            <code>{ai.text}</code>
            <p>Vehicle photos</p>
            <code>{ai.vision}</code>
          </div>}
          <label className="block text-sm">
            <span className="font-medium text-slate-800 dark:text-zinc-200">Max scrape pages (per marketplace run)</span>
            <input type="number" min="1" max="50" value={maxPages} onChange={(e) => setMaxPages(e.target.value)} className={inputCls} />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-800 dark:text-zinc-200">Max listings per scrape (cap)</span>
            <input type="number" min="1" max="500" value={maxListings} onChange={(e) => setMaxListings(e.target.value)} className={inputCls} />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-800 dark:text-zinc-200">Max listing age window (hours)</span>
            <input type="number" min="1" max="8760" value={maxAge} onChange={(e) => setMaxAge(e.target.value)} className={inputCls} />
          </label>
          <button
            type="button" disabled={!ai} onClick={save}
            className="w-full rounded-xl bg-gradient-to-br from-violet-500 to-violet-700 py-3 text-sm font-semibold text-white shadow hover:from-violet-400 hover:to-violet-600 active:scale-[0.99]"
          >
            Save settings
          </button>
          {status && <p className="min-h-[1.25rem] text-center text-sm text-slate-600 dark:text-zinc-400">{status}</p>}
        </div>
      )}

    </main>
    </div>
  );
}
