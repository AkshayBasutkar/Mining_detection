import { downloadExport, downloadReport } from "../api/client";
import type { JobStatus } from "../types";

interface StatusPanelProps {
  job?: JobStatus;
  isLoading: boolean;
  onRefresh?: () => void;
}

const statusColors: Record<string, string> = {
  processing: "#fbbf24",
  completed: "#22c55e",
  failed: "#ef4444",
};

export function StatusPanel({ job, isLoading, onRefresh }: StatusPanelProps) {
  const handleDownload = async (type: "geojson" | "csv" | "report") => {
    if (!job?.job_id) return;
    try {
      if (type === "report") {
        await downloadReport(job.job_id);
      } else {
        await downloadExport(job.job_id, type);
      }
    } catch (err) {
      console.error("Download failed:", err);
      alert("Download failed. Please try again.");
    }
  };

  return (
    <section className="status-panel">
      <header>
        <h3>Analysis Status</h3>
        <button onClick={onRefresh} disabled={!job || isLoading}>
          Refresh
        </button>
      </header>
      {job ? (
        <>
          <div className="status-panel__badge">
            <span
              className="badge-dot"
              style={{ background: statusColors[job.status] }}
            />
            <strong>{job.status.toUpperCase()}</strong>
            <span>{job.progress}%</span>
          </div>
          <div className="status-panel__bar">
            <div
              className="status-panel__bar-inner"
              style={{ width: `${job.progress}%` }}
            />
          </div>
          <p>{job.message}</p>
          {job.status === "completed" && job.results && (
            <div className="status-panel__downloads">
              <h4>Export Results</h4>
              <div className="download-buttons">
                <button
                  onClick={() => handleDownload("geojson")}
                  className="download-btn"
                >
                  GeoJSON
                </button>
                <button
                  onClick={() => handleDownload("csv")}
                  className="download-btn"
                >
                  CSV
                </button>
                <button
                  onClick={() => handleDownload("report")}
                  className="download-btn"
                >
                  Report
                </button>
              </div>
            </div>
          )}
        </>
      ) : (
        <p>No job yet. Start an analysis to see progress.</p>
      )}
    </section>
  );
}


