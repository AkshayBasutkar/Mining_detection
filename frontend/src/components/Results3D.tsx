import { useEffect, useRef, useState } from "react";
import type { FeatureCollection } from "geojson";

// Set Cesium base URL before importing Cesium
if (typeof window !== "undefined") {
  (window as any).CESIUM_BASE_URL = "/cesium/";
}

// Lazy load Cesium to avoid blocking initial render
let Cesium: any = null;
let cesiumLoaded = false;

const loadCesium = async () => {
  if (cesiumLoaded) return Cesium;
  
  try {
    // Import CSS first
    await import("cesium/Build/Cesium/Widgets/widgets.css");
    
    // Import Cesium dynamically - use namespace import to handle CommonJS dependencies
    const cesiumModule = await import("cesium");
    
    // Cesium exports everything as named exports, not default
    // Access the module directly
    Cesium = cesiumModule;
    
    if (!Cesium) {
      throw new Error("Cesium module not properly loaded");
    }
    
    cesiumLoaded = true;
    return Cesium;
  } catch (error) {
    console.error("Failed to load Cesium:", error);
    console.error("Error details:", error);
    throw error;
  }
};

interface Results3DProps {
  leases?: FeatureCollection;
  detections?: FeatureCollection;
}

const statusColors: Record<string, string> = {
  legal: "#22c55e", // Green
  mixed: "#fb923c", // Orange
  illegal: "#ef4444", // Red
  unknown: "#2563eb", // Blue
};

export function Results3D({ leases, detections }: Results3DProps) {
  const cesiumContainer = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!cesiumContainer.current) return;

    let isMounted = true;

    const initCesium = async () => {
      try {
        setLoading(true);
        setError(null);
        
        const CesiumLib = await loadCesium();
        if (!isMounted || !cesiumContainer.current) return;

        // Initialize Cesium viewer with terrain
        const viewer = new CesiumLib.Viewer(cesiumContainer.current, {
          terrainProvider: CesiumLib.createWorldTerrain(),
          baseLayerPicker: false,
          vrButton: false,
          sceneModePicker: false,
          fullscreenButton: true,
          geocoder: false,
          homeButton: true,
          infoBox: true,
          selectionIndicator: true,
          timeline: false,
          animation: false,
          navigationHelpButton: false,
          navigationInstructionsInitiallyVisible: false,
        });

        // Enable terrain lighting and shadows
        viewer.scene.globe.enableLighting = true;
        viewer.scene.shadowMap.enabled = true;

        // Add OSM base layer
        viewer.imageryLayers.removeAll();
        viewer.imageryLayers.addImageryProvider(
          new CesiumLib.OpenStreetMapImageryProvider({
            url: "https://a.tile.openstreetmap.org/",
          })
        );

        // Calculate center from detections if available
        const getMapCenter = (): any => {
      if (detections?.features && detections.features.length > 0) {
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
            return CesiumLib.Cartesian3.fromDegrees(sumLon / count, sumLat / count, 50000);
          }
        }
      }
      // Default to India center
      return CesiumLib.Cartesian3.fromDegrees(78.9629, 20.5937, 50000);
    };

    // Set initial camera view
    viewer.camera.setView({
      destination: getMapCenter(),
    });

        // Add lease boundaries
        if (leases && leases.features) {
          leases.features.forEach((feature) => {
            if (feature.geometry.type === "Polygon") {
              const coordinates = feature.geometry.coordinates[0];
              const positions = coordinates.map((coord: number[]) =>
                CesiumLib.Cartesian3.fromDegrees(coord[0], coord[1])
              );

              viewer.entities.add({
                polygon: {
                  hierarchy: positions,
                  material: CesiumLib.Color.GREEN.withAlpha(0.3),
                  outline: true,
                  outlineColor: CesiumLib.Color.GREEN,
              height: 0,
              extrudedHeight: 0,
              clampToGround: true,
            },
            description: `
              <div style="font-size: 12px;">
                <strong>Lease Boundary</strong><br/>
                ${feature.properties?.lease_id ? `ID: ${feature.properties.lease_id}<br/>` : ""}
                ${feature.properties?.lease_name ? `Name: ${feature.properties.lease_name}` : ""}
              </div>
            `,
          });
        }
      });
    }

        // Add mining detection polygons with extrusion
        if (detections && detections.features) {
          detections.features.forEach((feature) => {
            if (feature.geometry.type === "Polygon") {
              const status = (feature.properties?.status as string)?.toLowerCase() ?? "unknown";
              const color = CesiumLib.Color.fromCssColorString(
                statusColors[status] ?? statusColors.unknown
              );
          const elevation = (feature.properties?.elevation_m as number) ?? 0;
          
          // Scale elevation for better visibility (2x scaling)
          const elevationScale = 2;
          const scaledElevation = elevation * elevationScale;

              const coordinates = feature.geometry.coordinates[0];
              const positions = coordinates.map((coord: number[]) =>
                CesiumLib.Cartesian3.fromDegrees(coord[0], coord[1])
              );

          // Create polygon that clamps to terrain and extrudes upward
          viewer.entities.add({
            polygon: {
              hierarchy: positions,
              material: color.withAlpha(0.6),
              outline: true,
              outlineColor: color,
              height: 0, // Base height (will clamp to terrain)
              extrudedHeight: scaledElevation, // Extrusion height above terrain
              clampToGround: true, // Clamp base to terrain
            },
            description: `
              <div style="font-size: 12px;">
                <strong>Status: ${status.toUpperCase()}</strong><br/>
                ${feature.properties?.mining_id ? `ID: ${feature.properties.mining_id}<br/>` : ""}
                ${feature.properties?.total_area_ha ? `Area: ${feature.properties.total_area_ha.toFixed(2)} ha<br/>` : ""}
                ${elevation > 0 ? `Elevation: ${elevation.toFixed(1)} m<br/>` : ""}
                ${feature.properties?.overlap_pct !== undefined ? `Overlap: ${feature.properties.overlap_pct.toFixed(1)}%<br/>` : ""}
                ${feature.properties?.confidence !== undefined ? `Confidence: ${(feature.properties.confidence * 100).toFixed(0)}%<br/>` : ""}
                ${coordinates[0] ? `Coordinates: ${coordinates[0][0].toFixed(6)}, ${coordinates[0][1].toFixed(6)}` : ""}
              </div>
            `,
          });
            } else if (feature.geometry.type === "MultiPolygon") {
              // Handle MultiPolygon
              const status = (feature.properties?.status as string)?.toLowerCase() ?? "unknown";
              const color = CesiumLib.Color.fromCssColorString(
                statusColors[status] ?? statusColors.unknown
              );
              const elevation = (feature.properties?.elevation_m as number) ?? 0;
              const elevationScale = 2;
              const scaledElevation = elevation * elevationScale;

              feature.geometry.coordinates.forEach((polygon: number[][][]) => {
                const coordinates = polygon[0];
                const positions = coordinates.map((coord: number[]) =>
                  CesiumLib.Cartesian3.fromDegrees(coord[0], coord[1])
                );

            viewer.entities.add({
              polygon: {
                hierarchy: positions,
                material: color.withAlpha(0.6),
                outline: true,
                outlineColor: color,
                height: 0,
                extrudedHeight: scaledElevation,
                clampToGround: true,
              },
              description: `
                <div style="font-size: 12px;">
                  <strong>Status: ${status.toUpperCase()}</strong><br/>
                  ${feature.properties?.mining_id ? `ID: ${feature.properties.mining_id}<br/>` : ""}
                  ${feature.properties?.total_area_ha ? `Area: ${feature.properties.total_area_ha.toFixed(2)} ha<br/>` : ""}
                  ${elevation > 0 ? `Elevation: ${elevation.toFixed(1)} m<br/>` : ""}
                </div>
              `,
            });
          });
        }
      });
    }

        viewerRef.current = viewer;
        setLoading(false);
      } catch (err) {
        console.error("Error initializing Cesium:", err);
        if (isMounted) {
          setError(err instanceof Error ? err.message : "Failed to load 3D viewer");
          setLoading(false);
        }
      }
    };

    initCesium();

    // Cleanup
    return () => {
      isMounted = false;
      if (viewerRef.current) {
        try {
          viewerRef.current.destroy();
        } catch (e) {
          console.error("Error destroying Cesium viewer:", e);
        }
        viewerRef.current = null;
      }
    };
  }, [detections, leases]);

  if (error) {
    return (
      <section className="results-3d">
        <div style={{ 
          padding: "2rem", 
          textAlign: "center", 
          color: "#ef4444",
          minHeight: "600px",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexDirection: "column",
          gap: "1rem"
        }}>
          <h3>3D Viewer Error</h3>
          <p>{error}</p>
          <p style={{ fontSize: "0.875rem", color: "#94a3b8" }}>
            Make sure Cesium assets are copied to public/cesium. Run: npm run copy-cesium
          </p>
        </div>
      </section>
    );
  }

  return (
    <section className="results-3d">
      {loading && (
        <div style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          color: "#e2e8f0",
          zIndex: 1000,
        }}>
          Loading 3D viewer...
        </div>
      )}
      <div
        ref={cesiumContainer}
        style={{ width: "100%", height: "100%", minHeight: "600px" }}
      />
    </section>
  );
}

