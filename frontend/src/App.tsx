import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useMemo, useState } from "react";

import { fetchLeases } from "./api/client";
import { ResultsMap } from "./components/ResultsMap";
import { StatusPanel } from "./components/StatusPanel";
import { SummaryCards } from "./components/SummaryCards";
import { UploadWizard } from "./components/UploadWizard";
import { useJobStatus } from "./hooks/useJobStatus";
import type { JobResults } from "./types";
import "./App.css";

// Lazy load 3D component to avoid blocking initial app load
const Results3D = lazy(() => import("./components/Results3D").then(module => ({ default: module.Results3D })));

function App() {
  const [jobId, setJobId] = useState<string>();
  const [viewMode, setViewMode] = useState<"2d" | "3d">("2d");
  const {
    data: job,
    isFetching,
    refetch: refetchJob,
  } = useJobStatus(jobId);

  const { data: leases } = useQuery({
    queryKey: ["leases"],
    queryFn: async () => {
      const data = await fetchLeases();
      return data as GeoJSON.FeatureCollection;
    },
  });

  const detections = useMemo(() => {
    // Use comparison_results if available (has status), otherwise fall back to detection_results
    const comparison = job?.results?.comparison_results;
    if (comparison) {
      // If it's already a FeatureCollection, use it directly
      if (comparison && typeof comparison === "object" && "type" in comparison && comparison.type === "FeatureCollection") {
        return comparison as GeoJSON.FeatureCollection;
      }
      // If it's an array of features, wrap it
      if (Array.isArray(comparison) && comparison.length > 0) {
        return {
          type: "FeatureCollection",
          features: comparison,
        } as GeoJSON.FeatureCollection;
      }
      // If it has features property
      if (comparison && typeof comparison === "object" && "features" in comparison && Array.isArray(comparison.features)) {
        return comparison as GeoJSON.FeatureCollection;
      }
    }
    return job?.results?.detection_results?.polygons as GeoJSON.FeatureCollection | undefined;
  }, [job]);

  const stats = useMemo(() => {
    return job?.results?.summary_statistics as JobResults["summary_statistics"];
  }, [job]);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>Illegal Mining Detection</h1>
          <p>Upload → Detect → Compare → Report</p>
        </div>
        <div className="header-right">
          <div className="view-toggle">
            <button
              className={viewMode === "2d" ? "active" : ""}
              onClick={() => setViewMode("2d")}
            >
              2D Map
            </button>
            <button
              className={viewMode === "3d" ? "active" : ""}
              onClick={() => setViewMode("3d")}
            >
              3D View
            </button>
          </div>
          <div className="job-meta">
            <p>Current Job: {jobId ?? "—"}</p>
          </div>
        </div>
      </header>

      <main className="app-grid">
        <UploadWizard onJobCreated={(id) => setJobId(id)} />
        <StatusPanel job={job} isLoading={isFetching} onRefresh={() => void refetchJob()} />
        <SummaryCards stats={stats ?? undefined} />
        {viewMode === "2d" ? (
          <ResultsMap leases={leases} detections={detections} />
        ) : (
          <Suspense fallback={<div style={{ gridColumn: "span 2", minHeight: "600px", display: "flex", alignItems: "center", justifyContent: "center" }}>Loading 3D viewer...</div>}>
            <Results3D leases={leases} detections={detections} />
          </Suspense>
        )}
      </main>
    </div>
  );
}

export default App;
