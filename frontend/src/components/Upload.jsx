import { motion } from "framer-motion";
import { useState } from "react";

function Upload({
  themeMode = "coastal",
  selectedFile = null,
  documentId = "",
  canUpload = false,
  isUploading = false,
  onFileChange,
  onFileSelect,
  onUpload,
}) {
  const [isDragOver, setIsDragOver] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [localError, setLocalError] = useState("");

  const isBusy = isUploading || isSubmitting;
  const isCanyon = themeMode === "canyon";

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragOver(false);
    const file = event.dataTransfer?.files?.[0] || null;
    setLocalError("");
    if (onFileSelect) {
      onFileSelect(file);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (isBusy) {
      return;
    }

    if (!selectedFile) {
      setLocalError("Please choose a PDF file before uploading.");
      return;
    }

    if (typeof onUpload !== "function") {
      setLocalError("Upload handler is unavailable. Please refresh and try again.");
      return;
    }

    setLocalError("");
    setIsSubmitting(true);

    try {
      await Promise.race([
        Promise.resolve(onUpload(event)),
        new Promise((_, reject) => {
          setTimeout(() => {
            reject(new Error("Upload timed out. Check the backend connection and try again."));
          }, 65000);
        }),
      ]);
    } catch (error) {
      setLocalError(error?.message || "Upload failed. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
        <span className={`inline-block h-2.5 w-2.5 rounded-full ${isCanyon ? "bg-indigo-700" : "bg-brand-600"}`} />
        Upload Document
      </h2>
      <form onSubmit={handleSubmit} className="space-y-3">
        <motion.label
          htmlFor="pdf-file"
          onDragOver={(event) => {
            event.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={handleDrop}
          whileHover={{ scale: 1.01 }}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-4 py-8 text-center transition ${
            isDragOver
              ? isCanyon
                ? "border-indigo-600 bg-linear-to-br from-slate-50 to-indigo-50"
                : "border-brand-500 bg-linear-to-br from-blue-50 to-slate-50"
              : isCanyon
              ? "border-slate-300 bg-linear-to-br from-slate-50 to-indigo-50 hover:border-indigo-600 hover:from-slate-50 hover:to-indigo-100"
              : "border-slate-200 bg-linear-to-br from-slate-50 to-blue-50 hover:border-brand-500 hover:from-slate-50 hover:to-blue-100"
          }`}
        >
          <input id="pdf-file" type="file" accept="application/pdf" onChange={onFileChange} className="hidden" />
          <span className="text-sm font-medium text-slate-700">
            {isDragOver ? "Drop your PDF to attach" : "Drag and drop your PDF here"}
          </span>
          <span className="mt-1 text-xs text-slate-500">or click to browse files</span>
        </motion.label>

        <motion.button
          type="submit"
          disabled={!canUpload || isBusy}
          whileHover={{ scale: canUpload ? 1.02 : 1 }}
          whileTap={{ scale: canUpload ? 0.98 : 1 }}
          className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-semibold text-white shadow-lg ring-1 ring-black/5 transition disabled:cursor-not-allowed disabled:opacity-60 ${
            isCanyon
              ? "border-indigo-950/20 bg-linear-to-r from-slate-900 via-slate-700 to-indigo-700 hover:from-slate-800 hover:via-slate-600 hover:to-indigo-600"
              : "border-brand-950/20 bg-linear-to-r from-slate-900 via-brand-700 to-brand-600 hover:from-slate-800 hover:via-brand-600 hover:to-brand-500"
          }`}
        >
          {isBusy && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden="true" />
          )}
          {isBusy ? "Uploading..." : "Upload PDF"}
        </motion.button>
      </form>

      {localError && (
        <p className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {localError}
        </p>
      )}

      {selectedFile && (
        <p className="text-sm text-slate-600">
          Selected file: <span className="font-medium text-slate-800">{selectedFile.name}</span>
        </p>
      )}

      {documentId && (
        <p className="rounded-xl border border-emerald-200 bg-linear-to-r from-emerald-50 to-teal-50 px-3 py-2 text-xs text-emerald-700">
          Document ready: <span className="font-semibold">{documentId}</span>
        </p>
      )}
    </section>
  );
}

export default Upload;
