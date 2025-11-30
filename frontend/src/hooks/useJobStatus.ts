import { useQuery } from "@tanstack/react-query";

import { fetchJob } from "../api/client";
import type { JobStatus } from "../types";

export function useJobStatus(jobId?: string) {
  return useQuery<JobStatus>({
    queryKey: ["job-status", jobId],
    queryFn: () => fetchJob(jobId!) as Promise<JobStatus>,
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const data = query.state.data as JobStatus | undefined;
      if (!data) return 5000;
      return data.status === "processing" ? 5000 : false;
    },
  });
}


