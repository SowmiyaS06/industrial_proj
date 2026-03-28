import { AnimatePresence, motion } from "framer-motion";

function Summary({ themeMode = "coastal", summary, canSummarize, isSummarizing, onSummarize }) {
  const isCanyon = themeMode === "canyon";

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
          <span className={`inline-block h-2.5 w-2.5 rounded-full ${isCanyon ? "bg-indigo-700" : "bg-brand-600"}`} />
          Summary
        </h2>
        <motion.button
          type="button"
          onClick={onSummarize}
          disabled={!canSummarize}
          whileHover={{ scale: canSummarize ? 1.02 : 1 }}
          whileTap={{ scale: canSummarize ? 0.98 : 1 }}
          className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2 text-sm font-semibold text-white shadow-lg ring-1 ring-black/5 transition disabled:cursor-not-allowed disabled:opacity-60 ${
            isCanyon
              ? "border-indigo-950/20 bg-linear-to-r from-slate-900 to-indigo-700 hover:from-slate-800 hover:to-indigo-600"
              : "border-brand-950/20 bg-linear-to-r from-slate-900 to-brand-700 hover:from-slate-800 hover:to-brand-600"
          }`}
        >
          {isSummarizing && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/35 border-t-white" aria-hidden="true" />
          )}
          {isSummarizing ? "Summarizing..." : "Summarize"}
        </motion.button>
      </div>

      <AnimatePresence mode="wait">
        {summary ? (
          <motion.article
            key="summary"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.25 }}
            className={`max-h-64 overflow-y-auto rounded-2xl border p-4 text-sm leading-7 text-slate-700 shadow-inner ${
              isCanyon
                ? "border-slate-300 bg-linear-to-br from-white to-slate-100"
                : "border-slate-200 bg-linear-to-br from-white to-blue-50"
            }`}
          >
            {summary}
          </motion.article>
        ) : (
          <motion.div
            key="empty"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
            className={`rounded-2xl border p-4 text-sm text-slate-600 ${
              isCanyon
                ? "border-slate-300 bg-linear-to-br from-slate-50 to-slate-100"
                : "border-slate-200 bg-linear-to-br from-slate-50 to-blue-50"
            }`}
          >
            No summary generated yet.
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}

export default Summary;
