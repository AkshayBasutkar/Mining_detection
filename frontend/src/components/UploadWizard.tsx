import { FormEvent, useMemo, useState } from "react";

import { createDetectionJob, getErrorMessage } from "../api/client";
import { useUploads } from "../hooks/useUploads";
import type { DetectionJobPayload, WizardStep } from "../types";

interface UploadWizardProps {
  onJobCreated: (jobId: string) => void;
}

const steps: WizardStep[] = [
  {
    id: "params",
    title: "Analysis Parameters",
    description: "Select AOI & analysis window.",
  },
  {
    id: "imagery",
    title: "Satellite Imagery",
    description: "Upload Sentinel-style GeoTIFF stack (optional if auto-download enabled).",
  },
  {
    id: "dem",
    title: "Elevation (DEM)",
    description: "Upload SRTM/ALOS style DEM covering AOI (optional if auto-download enabled).",
  },
  {
    id: "lease",
    title: "Legal Lease Boundaries",
    description: "Upload Shapefile/KML/GeoJSON boundaries.",
  },
  {
    id: "optional",
    title: "Optional SAR",
    description: "Upload Sentinel-1 SAR for extra signals.",
  },
];

export function UploadWizard({ onJobCreated }: UploadWizardProps) {
  const { uploads, handleUpload, isUploading, error } = useUploads();
  const [activeStep, setActiveStep] = useState(0);
  const [formState, setFormState] = useState({
    jobName: "",
    startDate: "",
    endDate: "",
    aoi: "",
    bufferMeters: 10,
    autoDownload: true, // Default to automatic download
    maxCloudCover: 20.0,
    demSource: "SRTM" as "SRTM" | "AW3D30",
  });
  const [submissionError, setSubmissionError] = useState<string | null>(null);
  const [isSubmitting, setSubmitting] = useState(false);

  const uploadLookup = useMemo(
    () => Object.fromEntries(uploads.map((item) => [item.kind, item])),
    [uploads],
  );

  const handleFileChange = (kind: "imagery" | "dem" | "lease" | "sar") => {
    return (event: React.ChangeEvent<HTMLInputElement>) => {
      const file = event.target.files?.[0];
      if (file) {
        void handleUpload(kind, file);
      }
    };
  };

  const nextDisabled = useMemo(() => {
    switch (steps[activeStep].id) {
      case "params":
        return !formState.startDate || !formState.endDate || !formState.aoi;
      case "imagery":
        // Skip this step if auto_download is enabled, or require upload if disabled
        if (formState.autoDownload) {
          // Auto-download enabled, can skip
          return false;
        }
        return !uploadLookup.imagery;
      case "dem":
        // Skip this step if auto_download is enabled, or require upload if disabled
        if (formState.autoDownload) {
          // Auto-download enabled, can skip
          return false;
        }
        return !uploadLookup.dem;
      case "lease":
        return !uploadLookup.lease;
      default:
        return false;
    }
  }, [activeStep, formState, uploadLookup]);

  const goToNext = () => {
    if (activeStep < steps.length - 1) {
      let nextStep = activeStep + 1;
      
      // Skip imagery and DEM steps if auto-download is enabled
      if (formState.autoDownload) {
        while (
          nextStep < steps.length &&
          (steps[nextStep].id === "imagery" || steps[nextStep].id === "dem")
        ) {
          nextStep++;
        }
      }
      
      setActiveStep(nextStep);
    }
  };

  const goBack = () => {
    if (activeStep > 0) {
      setActiveStep((prev) => prev - 1);
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!uploadLookup.lease || !formState.aoi) {
      setSubmissionError("Please complete mandatory fields (AOI and lease boundaries).");
      return;
    }
    if (!formState.autoDownload && (!uploadLookup.imagery || !uploadLookup.dem)) {
      setSubmissionError("Please upload satellite imagery and DEM, or enable automatic download.");
      return;
    }
    setSubmitting(true);
    setSubmissionError(null);
    try {
      const payload: DetectionJobPayload = {
        job_name: formState.jobName || undefined,
        start_date: formState.startDate,
        end_date: formState.endDate,
        aoi: { geojson: JSON.parse(formState.aoi) },
        auto_download: formState.autoDownload,
        raster_file_id: uploadLookup.imagery?.fileId,
        dem_file_id: uploadLookup.dem?.fileId,
        lease_file_id: uploadLookup.lease.fileId,
        optional_sar_file_id: uploadLookup.sar?.fileId,
        buffer_meters: formState.bufferMeters,
        max_cloud_cover: formState.autoDownload ? formState.maxCloudCover : undefined,
        dem_source: formState.autoDownload ? formState.demSource : undefined,
      };
      const response = await createDetectionJob(payload as unknown as Record<
        string,
        unknown
      >);
      onJobCreated(response.job_id);
      setActiveStep(0);
    } catch (err) {
      setSubmissionError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const active = steps[activeStep];

  return (
    <section className="wizard">
      <header className="wizard__header">
        <h2>{active.title}</h2>
        <p>{active.description}</p>
        <div className="wizard__progress">
          {steps.map((step, idx) => (
            <button
              key={step.id}
              className={`wizard__step ${
                idx === activeStep ? "wizard__step--active" : ""
              }`}
              onClick={() => setActiveStep(idx)}
              type="button"
            >
              {idx + 1}
            </button>
          ))}
        </div>
      </header>

      <form onSubmit={handleSubmit} className="wizard__body">
        {active.id === "params" && (
          <div className="wizard__panel">
            <label>
              Job Name
              <input
                type="text"
                value={formState.jobName}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, jobName: e.target.value }))
                }
                placeholder="e.g., Goa-block-17"
              />
            </label>
            <label>
              Start Date
              <input
                type="date"
                value={formState.startDate}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, startDate: e.target.value }))
                }
              />
            </label>
            <label>
              End Date
              <input
                type="date"
                value={formState.endDate}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, endDate: e.target.value }))
                }
              />
            </label>
            <label>
              AOI GeoJSON
              <textarea
                value={formState.aoi}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, aoi: e.target.value }))
                }
                placeholder='{"type":"Polygon","coordinates":[...]}'
                rows={6}
              />
            </label>
            <label style={{ 
              display: "flex", 
              alignItems: "center", 
              padding: "0.75rem",
              background: formState.autoDownload ? "#1e3a8a" : "#1e293b",
              borderRadius: "0.5rem",
              border: formState.autoDownload ? "2px solid #3b82f6" : "2px solid transparent"
            }}>
              <input
                type="checkbox"
                checked={formState.autoDownload}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, autoDownload: e.target.checked }))
                }
                style={{ marginRight: "0.5rem", width: "1.2rem", height: "1.2rem" }}
              />
              <span style={{ marginLeft: "0.5rem", fontWeight: formState.autoDownload ? "600" : "400" }}>
                {formState.autoDownload ? "✓ " : ""}Automatically download satellite data from Google Earth Engine
              </span>
            </label>
            {formState.autoDownload && (
              <>
                <label>
                  Max Cloud Cover (%)
                  <input
                    type="number"
                    min={0}
                    max={100}
                    step={0.1}
                    value={formState.maxCloudCover}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        maxCloudCover: Number(e.target.value),
                      }))
                    }
                  />
                </label>
                <label>
                  DEM Source
                  <select
                    value={formState.demSource}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        demSource: e.target.value as "SRTM" | "AW3D30",
                      }))
                    }
                  >
                    <option value="SRTM">SRTM (30m)</option>
                    <option value="AW3D30">AW3D30 / ALOS (30m)</option>
                  </select>
                </label>
              </>
            )}
            <label>
              Buffer (meters)
              <input
                type="number"
                min={0}
                max={100}
                value={formState.bufferMeters}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    bufferMeters: Number(e.target.value),
                  }))
                }
              />
            </label>
          </div>
        )}

        {active.id !== "params" && (
          <div className="wizard__panel">
            {(active.id === "imagery" || active.id === "dem") &&
            formState.autoDownload ? (
              <div style={{ padding: "1rem", background: "#1e293b", borderRadius: "0.5rem" }}>
                <p style={{ margin: 0, color: "#94a3b8" }}>
                  {active.id === "imagery"
                    ? "Satellite imagery will be automatically downloaded from Google Earth Engine based on your AOI and date range."
                    : "DEM data will be automatically downloaded from Google Earth Engine based on your AOI."}
                </p>
                <p style={{ margin: "0.5rem 0 0 0", fontSize: "0.85rem", color: "#64748b" }}>
                  You can still upload a file manually if you prefer.
                </p>
              </div>
            ) : null}
            <label className="upload-block">
              <span>
                {formState.autoDownload && (active.id === "imagery" || active.id === "dem")
                  ? `Upload ${active.title} (Optional)`
                  : `Upload ${active.title}`}
              </span>
              <input
                type="file"
                accept={
                  active.id === "lease"
                    ? ".zip,.shp,.json,.geojson,.kml"
                    : ".tif,.tiff"
                }
                onChange={handleFileChange(
                  active.id === "imagery"
                    ? "imagery"
                    : active.id === "dem"
                      ? "dem"
                      : active.id === "lease"
                        ? "lease"
                        : "sar",
                )}
              />
            </label>
            <div className="upload-summary">
              {uploadLookup[active.id as keyof typeof uploadLookup] ? (
                <p>
                  Attached:{" "}
                  {uploadLookup[active.id as keyof typeof uploadLookup]?.filename}
                </p>
              ) : (
                <p>
                  {formState.autoDownload && (active.id === "imagery" || active.id === "dem")
                    ? "Will be downloaded automatically"
                    : "No file selected yet."}
                </p>
              )}
            </div>
            {(error || submissionError) && (
              <p className="wizard__error">{error ?? submissionError}</p>
            )}
          </div>
        )}

        <footer className="wizard__footer">
          <button
            type="button"
            onClick={goBack}
            disabled={activeStep === 0 || isUploading || isSubmitting}
          >
            Back
          </button>
          {activeStep < steps.length - 1 ? (
            <button
              type="button"
              onClick={goToNext}
              disabled={nextDisabled || isUploading}
            >
              Continue
            </button>
          ) : (
            <button type="submit" disabled={isSubmitting || nextDisabled}>
              {isSubmitting ? "Starting..." : "Start Analysis"}
            </button>
          )}
        </footer>
      </form>
    </section>
  );
}


