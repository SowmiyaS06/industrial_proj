import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef } from "react";

function Ask({
  themeMode = "coastal",
  question = "",
  canAsk = false,
  isAsking = false,
  onQuestionChange,
  onAsk,
  chatHistory = [],
}) {
  const chatContainerRef = useRef(null);
  const isCanyon = themeMode === "canyon";

  useEffect(() => {
    const el = chatContainerRef.current;
    if (!el) {
      return;
    }

    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chatHistory, isAsking]);

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
          <span className={`inline-block h-2.5 w-2.5 rounded-full ${isCanyon ? "bg-indigo-700" : "bg-brand-600"}`} />
          Ask the Document
        </h2>
      </div>

      <div
        ref={chatContainerRef}
        className={`max-h-80 space-y-3 overflow-y-auto rounded-2xl border p-4 ${
          isCanyon
            ? "border-slate-300 bg-linear-to-b from-slate-50 to-indigo-50"
            : "border-slate-200 bg-linear-to-b from-slate-50 to-blue-50"
        }`}
      >
        {chatHistory.length === 0 && (
          <p className="text-sm text-slate-500">Ask a question to start a conversation with your PDF.</p>
        )}

        <AnimatePresence initial={false}>
          {chatHistory.map((entry) => (
            <motion.div
              key={entry.id}
              className="space-y-2"
              layout
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.25 }}
            >
              <div
                className={`ml-auto max-w-[85%] rounded-2xl rounded-br-md px-4 py-3 text-sm text-white shadow-sm transition-all duration-300 ${
                  isCanyon ? "bg-linear-to-r from-slate-800 to-indigo-700" : "bg-linear-to-r from-slate-800 to-brand-700"
                }`}
              >
                {entry.question}
                {entry.time && <p className="mt-2 text-[10px] text-slate-200/90">{entry.time}</p>}
              </div>
              <div
                className={`max-w-[90%] rounded-2xl rounded-bl-md border bg-white px-4 py-3 text-sm leading-6 text-slate-700 shadow-sm transition-all duration-300 ${
                  isCanyon ? "border-slate-300" : "border-slate-200"
                }`}
              >
                {entry.answer}
              </div>
            </motion.div>
          ))}

          {isAsking && (
            <motion.div
              key="thinking"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="max-w-[60%] rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm"
            >
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.2s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.1s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400" />
                <span className="ml-1">Thinking...</span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <form onSubmit={onAsk} className="flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          value={question}
          onChange={(event) => onQuestionChange(event.target.value)}
          placeholder="Ask anything about your PDF..."
          className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-800 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
        />
        <motion.button
          type="submit"
          disabled={!canAsk}
          whileHover={{ scale: canAsk ? 1.02 : 1 }}
          whileTap={{ scale: canAsk ? 0.98 : 1 }}
          className={`inline-flex items-center justify-center gap-2 rounded-xl border px-4 py-3 text-sm font-semibold text-white shadow-lg ring-1 ring-black/5 transition disabled:cursor-not-allowed disabled:opacity-60 ${
            isCanyon
              ? "border-indigo-950/20 bg-linear-to-r from-slate-900 to-indigo-700 hover:from-slate-800 hover:to-indigo-600"
              : "border-brand-950/20 bg-linear-to-r from-slate-900 to-brand-700 hover:from-slate-800 hover:to-brand-600"
          }`}
        >
          {isAsking && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />}
          {isAsking ? "Asking..." : "Ask"}
        </motion.button>
      </form>
    </section>
  );
}

export default Ask;
