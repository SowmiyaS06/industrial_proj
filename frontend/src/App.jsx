import { useMemo, useState } from "react";
import { motion } from "framer-motion";
import Ask from "./components/Ask";
import Summary from "./components/Summary";
import Upload from "./components/Upload";
import { askQuestion, summarizePdf, uploadPdf } from "./services/api";

const getUiErrorMessage = (error, fallback) => {
  if (error?.message && typeof error.message === "string") {
    return error.message;
  }
  if (error?.response?.data?.detail && typeof error.response.data.detail === "string") {
    return error.response.data.detail;
  }
  return fallback;
};

function App() {
  const [themeMode, setThemeMode] = useState("coastal");
  const [selectedFile, setSelectedFile] = useState(null);
  const [documentId, setDocumentId] = useState("");
  const [summary, setSummary] = useState("");
  const [question, setQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [infoMessage, setInfoMessage] = useState("Upload a PDF to begin.");
  const [error, setError] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [isSummarizing, setIsSummarizing] = useState(false);
  const [isAsking, setIsAsking] = useState(false);

  const canUpload = useMemo(() => Boolean(selectedFile) && !isUploading, [selectedFile, isUploading]);
  const canSummarize = useMemo(() => Boolean(documentId) && !isSummarizing, [documentId, isSummarizing]);
  const canAsk = useMemo(
    () => Boolean(documentId) && question.trim().length >= 3 && !isAsking,
    [documentId, question, isAsking]
  );

  const activeTheme = useMemo(() => {
    if (themeMode === "canyon") {
      return {
        pageBg: "bg-linear-to-br from-slate-100 via-slate-50 to-indigo-50",
        orbOne: "bg-slate-400/20",
        orbTwo: "bg-indigo-300/20",
        badge: "text-slate-600",
        heading: "from-slate-900 via-slate-700 to-indigo-700",
        panel: "border-slate-300 bg-white/90",
        info: "border-slate-300 bg-slate-100 text-slate-700",
      };
    }

    return {
      pageBg: "bg-linear-to-br from-slate-50 via-slate-100 to-blue-50",
      orbOne: "bg-blue-300/20",
      orbTwo: "bg-cyan-300/15",
      badge: "text-slate-600",
      heading: "from-slate-900 via-slate-700 to-brand-700",
      panel: "border-slate-200 bg-white/90",
      info: "border-slate-200 bg-slate-50 text-slate-700",
    };
  }, [themeMode]);

  const onFileSelect = (file) => {
    setSelectedFile(file || null);
    setDocumentId("");
    setSummary("");
    setChatHistory([]);
    setInfoMessage(file ? "File selected. Click Upload PDF to continue." : "Upload a PDF to begin.");
    setError("");
    setQuestion("");
  };

  const onFileChange = (event) => {
    onFileSelect(event.target.files?.[0] || null);
  };

  const onUpload = async (event) => {
    event.preventDefault();
    if (!selectedFile) {
      setError("Please choose a PDF file.");
      return;
    }

    if (selectedFile.type && selectedFile.type !== "application/pdf") {
      setError("Only PDF files are supported.");
      return;
    }

    if (selectedFile.size > 25 * 1024 * 1024) {
      setError("Max file size is 25MB.");
      return;
    }

    setIsUploading(true);
    setError("");
    setSummary("");
    setChatHistory([]);
    setInfoMessage("Uploading and indexing your document...");

    try {
      const response = await Promise.race([
        uploadPdf(selectedFile),
        new Promise((_, reject) => {
          setTimeout(() => {
            reject(new Error("Upload timed out. Check backend status and try again."));
          }, 70000);
        }),
      ]);
      const nextId = response?.document_id || "";
      if (!nextId) {
        setError("Upload completed, but no document ID was returned. Please try again.");
        setInfoMessage("Upload failed.");
        return;
      }
      setDocumentId(nextId);
      setInfoMessage("Document ready. You can summarize or ask questions.");
    } catch (err) {
      setError(getUiErrorMessage(err, "Upload failed."));
      setInfoMessage("Upload failed.");
    } finally {
      setIsUploading(false);
    }
  };

  const onSummarize = async () => {
    if (!documentId) {
      setError("Upload a PDF first.");
      return;
    }

    setIsSummarizing(true);
    setError("");
    setInfoMessage("Generating summary...");
    try {
      const response = await summarizePdf(documentId);
      setSummary(response.summary || "");
      setInfoMessage("Summary generated.");
    } catch (err) {
      setError(err?.response?.data?.detail || "Summarization failed.");
      setInfoMessage("Summarization failed.");
    } finally {
      setIsSummarizing(false);
    }
  };

  const onAsk = async (event) => {
    event.preventDefault();
    if (!documentId) {
      setError("Upload a PDF first.");
      return;
    }
    if (question.trim().length < 3) {
      setError("Please enter a longer question.");
      return;
    }

    setIsAsking(true);
    setError("");
    setInfoMessage("Generating answer...");
    try {
      const normalizedQuestion = question.trim();
      const response = await askQuestion({ documentId, question: normalizedQuestion });
      const normalizedAnswer = response.answer || "No answer returned.";
      setChatHistory((prev) => [
        ...prev,
        {
          id: Date.now(),
          question: normalizedQuestion,
          answer: normalizedAnswer,
          time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
      setQuestion("");
      setInfoMessage("Answer ready.");
    } catch (err) {
      setError(err?.response?.data?.detail || "Question answering failed.");
      setInfoMessage("Question answering failed.");
    } finally {
      setIsAsking(false);
    }
  };

  return (
    <main className={`relative min-h-screen overflow-hidden px-4 py-10 text-slate-800 sm:px-6 ${activeTheme.pageBg}`}>
      <div className={`pointer-events-none absolute -left-20 -top-24 h-72 w-72 rounded-full blur-3xl ${activeTheme.orbOne}`} />
      <div className={`pointer-events-none absolute -right-24 bottom-0 h-80 w-80 rounded-full blur-3xl ${activeTheme.orbTwo}`} />

      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="relative mx-auto flex w-full max-w-5xl flex-col gap-6"
      >
        <header className="space-y-3 text-center sm:text-left">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className={`text-xs font-semibold uppercase tracking-[0.24em] ${activeTheme.badge}`}>AI Workflow</p>
            <div className="inline-flex self-center rounded-full border border-white/70 bg-white/70 p-1 text-xs font-semibold text-slate-700 shadow-sm backdrop-blur sm:self-auto">
              <button
                type="button"
                onClick={() => setThemeMode("coastal")}
                className={`rounded-full px-3 py-1.5 transition ${
                  themeMode === "coastal" ? "bg-slate-800 text-white" : "text-slate-600 hover:text-slate-800"
                }`}
              >
                Coastal
              </button>
              <button
                type="button"
                onClick={() => setThemeMode("canyon")}
                className={`rounded-full px-3 py-1.5 transition ${
                  themeMode === "canyon" ? "bg-indigo-700 text-white" : "text-slate-600 hover:text-slate-800"
                }`}
              >
                Canyon
              </button>
            </div>
          </div>
          <h1 className={`bg-linear-to-r ${activeTheme.heading} bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-4xl`}>
            AI PDF Summarizer
          </h1>
          <p className="max-w-3xl text-sm text-slate-700 sm:text-base">
            Upload your PDF, generate a concise summary, and ask contextual questions using a clean RAG workflow.
          </p>
        </header>

        <section className={`rounded-2xl border p-5 shadow-soft backdrop-blur-md transition-transform duration-300 hover:scale-[1.01] sm:p-8 ${activeTheme.panel}`}>
          <div className="grid gap-6">
            <div className={`rounded-xl border px-4 py-3 text-sm ${activeTheme.info}`}>{infoMessage}</div>

            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.05 }}>
              <Upload
                themeMode={themeMode}
                selectedFile={selectedFile}
                documentId={documentId}
                canUpload={canUpload}
                isUploading={isUploading}
                onFileChange={onFileChange}
                onFileSelect={onFileSelect}
                onUpload={onUpload}
              />
            </motion.div>

            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.12 }}>
              <Summary
                themeMode={themeMode}
                summary={summary}
                canSummarize={canSummarize}
                isSummarizing={isSummarizing}
                onSummarize={onSummarize}
              />
            </motion.div>

            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.2 }}>
              <Ask
                themeMode={themeMode}
                question={question}
                canAsk={canAsk}
                isAsking={isAsking}
                onQuestionChange={setQuestion}
                onAsk={onAsk}
                chatHistory={chatHistory}
              />
            </motion.div>

            {error && (
              <article className="rounded-xl border border-rose-200 bg-linear-to-r from-rose-50 to-red-50 px-4 py-3 text-sm text-rose-700 animate-in fade-in duration-200">
                <p className="font-medium">Something went wrong</p>
                <p className="mt-1">{error}</p>
              </article>
            )}
          </div>
        </section>
      </motion.div>
    </main>
  );
}

export default App;
