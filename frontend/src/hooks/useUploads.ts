import { useCallback, useState } from "react";

import { getErrorMessage, uploadFile } from "../api/client";
import type { UploadKind, UploadRecord } from "../types";

export function useUploads() {
  const [uploads, setUploads] = useState<UploadRecord[]>([]);
  const [isUploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleUpload = useCallback(
    async (kind: UploadKind, file: File) => {
      setUploading(true);
      setError(null);
      try {
        const response = await uploadFile(
          kind === "lease" ? "lease" : (kind as "imagery" | "dem" | "sar"),
          file,
        );
        setUploads((prev) => [
          ...prev.filter((item) => item.kind !== kind),
          {
            fileId: response.file_id,
            filename: response.filename,
            kind,
          },
        ]);
      } catch (err) {
        // Extract detailed error message from FastAPI response
        const errorMessage = getErrorMessage(err);
        setError(errorMessage);
      } finally {
        setUploading(false);
      }
    },
    [],
  );

  return {
    uploads,
    isUploading,
    error,
    handleUpload,
  };
}


