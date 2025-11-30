import { GeoJSON, MapContainer, TileLayer, Popup } from "react-leaflet";
import type { FeatureCollection } from "geojson";
import "leaflet/dist/leaflet.css";

interface ResultsMapProps {
  leases?: FeatureCollection;
  detections?: FeatureCollection;
}

const statusColors: Record<string, string> = {
  legal: "#22c55e", // Green
  mixed: "#fb923c", // Orange
  illegal: "#ef4444", // Red
  unknown: "#2563eb", // Blue
};

export function ResultsMap({ leases, detections }: ResultsMapProps) {
  // Calculate center from detections if available
  const getMapCenter = (): [number, number] => {
    if (detections?.features && detections.features.length > 0) {
      // Calculate centroid from first feature
      const firstFeature = detections.features[0];
      if (firstFeature.geometry.type === "Polygon" && firstFeature.geometry.coordinates[0]) {
        const coords = firstFeature.geometry.coordinates[0];
        let sumLat = 0;
        let sumLon = 0;
        let count = 0;
        coords.forEach((coord: number[]) => {
          sumLon += coord[0];
          sumLat += coord[1];
          count++;
        });
        if (count > 0) {
          return [sumLat / count, sumLon / count];
        }
      }
    }
    // Default to India center
    return [20.5937, 78.9629];
  };

  const center = getMapCenter();
  const zoom = detections?.features && detections.features.length > 0 ? 10 : 5;

  return (
    <section className="results-map">
      <MapContainer
        center={center}
        zoom={zoom}
        scrollWheelZoom
        style={{ height: "100%", width: "100%" }}
      >
        <TileLayer
          attribution="© OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {leases && (
          <GeoJSON
            data={leases}
            style={{
              color: "#16a34a", // Green for legal leases
              weight: 1,
              fillOpacity: 0.15,
            }}
          />
        )}
        {detections && (
          <GeoJSON
            data={detections}
            style={(feature) => {
              const status =
                (feature?.properties?.status as string | undefined)?.toLowerCase() ??
                "unknown";
              return {
                color: statusColors[status] ?? statusColors.unknown,
                weight: 2,
                fillOpacity: 0.35,
                fillColor: statusColors[status] ?? statusColors.unknown,
              };
            }}
            onEachFeature={(feature, layer) => {
              if (feature.properties) {
                const props = feature.properties;
                const popupContent = `
                  <div style="font-size: 12px;">
                    <strong>Status: ${props.status?.toUpperCase() ?? "UNKNOWN"}</strong><br/>
                    ${props.mining_id ? `ID: ${props.mining_id}<br/>` : ""}
                    ${props.total_area_ha ? `Area: ${props.total_area_ha.toFixed(2)} ha<br/>` : ""}
                    ${props.overlap_pct !== undefined ? `Overlap: ${props.overlap_pct.toFixed(1)}%<br/>` : ""}
                    ${props.confidence !== undefined ? `Confidence: ${(props.confidence * 100).toFixed(0)}%` : ""}
                  </div>
                `;
                layer.bindPopup(popupContent);
              }
            }}
          />
        )}
      </MapContainer>
    </section>
  );
}


