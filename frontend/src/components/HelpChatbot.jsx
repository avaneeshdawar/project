import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { MessageCircle, Send, X, AlertTriangle, ArrowRight } from "lucide-react";
import { api } from "../api/client";

/**
 * Floating Help button & bottom-sheet/panel chatbot for public pages (Section 12A).
 * History stays in React memory only and clears when closed/refreshed.
 */
export default function HelpChatbot({ prefillCode = "", externalOpen = false, onExternalClose = null }) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([]);

  const isOpen = open || externalOpen;
  const close = () => {
    setOpen(false);
    onExternalClose?.();
  };

  async function send(text, explicitCode = "") {
    const clean = (text || "").trim();
    if (!clean || loading) return;
    setMessages((prev) => [...prev, { role: "user", text: clean }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.post("/api/chat", {
        message: clean.slice(0, 500),
        language: i18n.language === "hi" ? "hi" : "en",
        tracking_code: explicitCode || prefillCode || null,
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          text: res.reply,
          intent: res.intent,
          link: res.link,
          caseCode: res.case_code,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "bot", text: err.message, intent: "error" }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      {!isOpen && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 rounded-full bg-[#1859C9] px-4 py-3 text-sm font-semibold text-white shadow-lg hover:bg-[#1348A6] cursor-pointer"
          aria-label={t("nav.help")}
        >
          <MessageCircle className="h-5 w-5" />
          <span>{t("nav.help")}</span>
        </button>
      )}

      {isOpen && (
        <div
          role="dialog"
          aria-label={t("chat.title")}
          className="fixed inset-x-0 bottom-0 sm:inset-x-auto sm:bottom-5 sm:right-5 z-50 flex max-h-[82vh] sm:h-[500px] sm:w-[370px] flex-col rounded-t-2xl sm:rounded-2xl border border-slate-300 bg-white shadow-2xl overflow-hidden"
        >
          <div className="flex items-center justify-between bg-[#1B2632] px-4 py-3 text-white">
            <div>
              <p className="font-display text-sm font-bold">{t("chat.title")}</p>
              <p className="text-[11px] text-slate-300">{t("chat.subtitle")}</p>
            </div>
            <button type="button" onClick={close} className="rounded p-1 hover:bg-white/10 cursor-pointer" aria-label={t("common.close")}>
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-2.5 bg-[#EEF1F4]">
            <p className="text-[11px] text-slate-600 bg-white rounded-lg p-2 border border-slate-200">
              {t("chat.privacyNote")}
            </p>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => send(t("chat.q1"))}
                className="rounded-full border border-[#1859C9]/40 bg-white px-2.5 py-1 text-xs font-medium text-[#1859C9] hover:bg-blue-50 cursor-pointer"
              >
                {t("chat.q1")}
              </button>
              <button
                type="button"
                onClick={() => send(prefillCode ? `Where is report ${prefillCode}?` : t("chat.q2"), prefillCode)}
                className="rounded-full border border-[#1859C9]/40 bg-white px-2.5 py-1 text-xs font-medium text-[#1859C9] hover:bg-blue-50 cursor-pointer"
              >
                {t("chat.q2")}
              </button>
              <button
                type="button"
                onClick={() => send(t("chat.q3"))}
                className="rounded-full border border-[#1859C9]/40 bg-white px-2.5 py-1 text-xs font-medium text-[#1859C9] hover:bg-blue-50 cursor-pointer"
              >
                {t("chat.q3")}
              </button>
            </div>

            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`rounded-xl px-3 py-2 text-xs whitespace-pre-line leading-relaxed ${
                  m.role === "user"
                    ? "ml-8 bg-[#1859C9] text-white"
                    : m.intent === "emergency"
                    ? "mr-4 bg-[#D7373F] text-white font-semibold"
                    : "mr-4 bg-white border border-slate-200 text-[#1B2632]"
                }`}
              >
                {m.intent === "emergency" && <AlertTriangle className="inline h-3.5 w-3.5 mr-1 -mt-0.5" />}
                {m.text}
                {m.link && m.caseCode && (
                  <div className="mt-2">
                    <Link
                      to={m.link}
                      onClick={close}
                      className="inline-flex items-center gap-1 rounded bg-[#1859C9] px-2.5 py-1 text-[11px] font-semibold text-white"
                    >
                      {t("chat.viewReport")} <ArrowRight className="h-3 w-3" />
                    </Link>
                  </div>
                )}
              </div>
            ))}
            {loading && <div className="text-xs text-slate-500 px-2">{t("common.loading")}</div>}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              send(input);
            }}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-2.5"
          >
            <input
              type="text"
              maxLength={500}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={t("chat.placeholder")}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-[#1859C9] focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="inline-flex items-center justify-center rounded-lg bg-[#1859C9] p-2 text-white hover:bg-[#1348A6] disabled:opacity-50 cursor-pointer"
              aria-label={t("chat.send")}
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
