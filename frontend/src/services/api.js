import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 45000,
});

api.interceptors.request.use((config) => {
  config.headers = config.headers ?? {};
  const apiKey = import.meta.env.VITE_API_KEY;
  if (apiKey) {
    config.headers["x-api-key"] = apiKey;
  }
  return config;
});

const getErrorMessage = (error, fallback) => {
  if (axios.isAxiosError(error)) {
    if (error.code === "ECONNABORTED") {
      return "Request timed out. Please try again.";
    }

    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail[0]?.msg || fallback;
    }

    if (error.message) {
      return error.message;
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return fallback;
};

export const uploadPdf = async (file) => {
  if (!file) {
    throw new Error("Please choose a PDF file before uploading.");
  }

  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await api.post("/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });

    const documentId = response?.data?.document_id;
    if (!documentId || typeof documentId !== "string") {
      throw new Error("Upload succeeded but document_id is missing from the response.");
    }

    return response.data;
  } catch (error) {
    throw new Error(getErrorMessage(error, "Upload failed. Check your backend connection and try again."));
  }
};

export const summarizePdf = async (documentId) => {
  try {
    const response = await api.post("/summarize", { document_id: documentId });
    return response.data;
  } catch (error) {
    throw new Error(getErrorMessage(error, "Summarization failed."));
  }
};

export const askQuestion = async ({ documentId, question }) => {
  try {
    const response = await api.post("/ask", {
      document_id: documentId,
      question,
    });
    return response.data;
  } catch (error) {
    throw new Error(getErrorMessage(error, "Question answering failed."));
  }
};
