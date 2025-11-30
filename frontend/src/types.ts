export type UploadKind = "imagery" | "dem" | "sar" | "lease";

export interface UploadRecord {
  fileId: string;
  filename: string;
  kind: UploadKind;
}

export interface DetectionJobPayload {
  job_name?: string;
  start_date: string;
  end_date: string;
  aoi: { geojson: object };
  auto_download?: boolean;
  raster_file_id?: string;
  dem_file_id?: string;
  lease_file_id: string;
  optional_sar_file_id?: string;
  buffer_meters: number;
  max_cloud_cover?: number;
  dem_source?: "SRTM" | "AW3D30";
}

export interface JobStatus {
  job_id: string;
  status: "processing" | "completed" | "failed";
  progress: number;
  message?: string;
  results?: JobResults;
}

export interface JobResults {
  detection_results?: {
    polygons: GeoJSON.FeatureCollection;
  };
  comparison_results?: Array<Record<string, unknown>>;
  summary_statistics?: Record<string, number>;
  export_files?: Record<string, string>;
}

export interface WizardStep {
  id: string;
  title: string;
  description: string;
}


