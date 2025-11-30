import axios, { AxiosError } from "axios";

const baseURL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const api = axios.create({
  baseURL,
  timeout: 90_000,
});

// Extract error message from FastAPI HTTPException responses
export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail: string }>;
    // FastAPI returns errors in response.data.detail
    if (axiosError.response?.data?.detail) {
      return axiosError.response.data.detail;
    }
    // Fallback to status text or message
    if (axiosError.response?.statusText) {
      return `${axiosError.response.status}: ${axiosError.response.statusText}`;
    }
    if (axiosError.message) {
      return axiosError.message;
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unknown error occurred";
}

export async function uploadFile(
  kind: "imagery" | "dem" | "sar" | "lease",
  file: File,
) {
  const form = new FormData();
  form.append("file", file);
  const endpoint =
    kind === "lease"
      ? "/api/upload-lease"
      : `/api/upload-raster?raster_type=${kind}`;
  try {
    const { data } = await api.post(endpoint, form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data as { file_id: string; filename: string; message: string };
  } catch (error) {
    // Re-throw with extracted error message
    throw new Error(getErrorMessage(error));
  }
}

export async function createDetectionJob(payload: Record<string, unknown>) {
  const { data } = await api.post("/api/detect", payload);
  return data as { job_id: string; status: string };
}

export async function fetchJob(jobId: string) {
  const { data } = await api.get(`/api/results/${jobId}`);
  return data;
}

export async function fetchLeases() {
  const { data } = await api.get("/api/mining-boundaries");
  return data;
}

export async function downloadExport(jobId: string, fileType: "geojson" | "csv") {
  const response = await api.get(`/api/download/${jobId}/${fileType}`, {
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `mining-analysis-${jobId}.${fileType}`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function downloadReport(jobId: string) {
  const response = await api.get(`/api/report/${jobId}`, {
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `mining-report-${jobId}.pdf`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}


