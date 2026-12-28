import React, { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { AlertCircle } from "lucide-react";

const PUBLIC_STYLE = "https://tiles.openfreemap.org/styles/positron";
const DARK_STYLE = "https://tiles.openfreemap.org/styles/dark";
const DEFAULT_CENTER = [77.209, 28.6139]; // Delhi

function priorityColor(priority, status) {
  if (status === "Closed") return "#1E8A5A";
  switch (priority) {
    case "Critical":
      return "#D7373F";
    case "High":
      return "#E8710A";
    case "Medium":
      return "#FFC21A";
    default:
      return "#64748B";
  }
}

function makeCircleGeoJSON(lng, lat, radiusMeters = 200, steps = 48) {
  const coords = [];
  const dLat = radiusMeters / 111320;
  const dLng = radiusMeters / (111320 * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i <= steps; i++) {
    const angle = (i / steps) * 2 * Math.PI;
    coords.push([lng + Math.cos(angle) * dLng, lat + Math.sin(angle) * dLat]);
  }
  return {
    type: "Feature",
    geometry: { type: "Polygon", coordinates: [coords] },
    properties: {},
  };
}

/**
 * Reusable MapLibre GL JS component powered by OpenFreeMap (no API key).
 * Supports clustering, heatmap layer, priority pins, draggable picker, and 200m circle.
 */
export default function CityMap({
  issues = [],
  center = DEFAULT_CENTER,
  zoom = 11.2,
  dark = false,
  showHeatmap = false,
  showLegend = false,
  heightClass = "h-[460px]",
  onSelectIssue = null,
  pickMode = false,
  pickedLocation = null,
  onPickLocation = null,
  circleCenter = null,
  circleRadiusMeters = 200,
  flyTo = null,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);
  const pickerRef = useRef(null);
  const [mapError, setMapError] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    let map;
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: dark ? DARK_STYLE : PUBLIC_STYLE,
        center,
        zoom,
        attributionControl: true,
      });
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
      map.on("load", () => setReady(true));
      map.on("error", () => {
        // Only mark failed if style itself fails to load early
        if (!map.isStyleLoaded()) setMapError(true);
      });
      if (pickMode && onPickLocation) {
        map.on("click", (e) => {
          onPickLocation({ lat: Number(e.lngLat.lat.toFixed(5)), lng: Number(e.lngLat.lng.toFixed(5)) });
        });
      }
      mapRef.current = map;
    } catch {
      setMapError(true);
    }

    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      if (pickerRef.current) pickerRef.current.remove();
      if (map) map.remove();
      mapRef.current = null;
      setReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dark, pickMode]);

  // Fly to selected pin
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !flyTo || flyTo.lat == null || flyTo.lng == null) return;
    map.flyTo({ center: [flyTo.lng, flyTo.lat], zoom: flyTo.zoom || 15, essential: true });
  }, [flyTo]);

  // Draggable picker marker
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !pickMode) return;
    if (!pickedLocation || pickedLocation.lat == null || pickedLocation.lng == null) {
      if (pickerRef.current) {
        pickerRef.current.remove();
        pickerRef.current = null;
      }
      return;
    }
    if (!pickerRef.current) {
      const el = document.createElement("div");
      el.className = "h-6 w-6 rounded-full bg-[#1859C9] border-3 border-white shadow-lg cursor-grab";
      const marker = new maplibregl.Marker({ element: el, draggable: true })
        .setLngLat([pickedLocation.lng, pickedLocation.lat])
        .addTo(map);
      marker.on("dragend", () => {
        const ll = marker.getLngLat();
        onPickLocation?.({ lat: Number(ll.lat.toFixed(5)), lng: Number(ll.lng.toFixed(5)) });
      });
      pickerRef.current = marker;
    } else {
      pickerRef.current.setLngLat([pickedLocation.lng, pickedLocation.lat]);
    }
  }, [pickedLocation, pickMode, onPickLocation]);

  // Issue pins & GeoJSON heatmap/cluster layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;

    const valid = issues.filter((i) => i.lat != null && i.lng != null);
    const geo = {
      type: "FeatureCollection",
      features: valid.map((i) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [Number(i.lng), Number(i.lat)] },
        properties: {
          id: i.id,
          priority: i.priority,
          status: i.status,
          weight: i.report_count || 1,
          color: priorityColor(i.priority, i.status),
        },
      })),
    };

    if (!map.getSource("civic-issues")) {
      map.addSource("civic-issues", {
        type: "geojson",
        data: geo,
        cluster: true,
        clusterMaxZoom: 13,
        clusterRadius: 42,
      });
      map.addSource("civic-heat", {
        type: "geojson",
        data: geo,
      });
      map.addLayer({
        id: "civic-heatmap",
        type: "heatmap",
        source: "civic-heat",
        layout: { visibility: showHeatmap ? "visible" : "none" },
        paint: {
          "heatmap-weight": ["interpolate", ["linear"], ["get", "weight"], 1, 0.5, 5, 1],
          "heatmap-radius": 28,
          "heatmap-opacity": 0.75,
          "heatmap-color": [
            "interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(24,89,201,0)",
            0.3, "rgba(255,194,26,0.65)",
            0.65, "rgba(232,113,10,0.8)",
            1, "rgba(215,55,63,0.92)",
          ],
        },
      });
      map.addLayer({
        id: "civic-clusters",
        type: "circle",
        source: "civic-issues",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": "#1859C9",
          "circle-radius": ["step", ["get", "point_count"], 16, 10, 22, 25, 28],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff",
        },
      });
      map.addLayer({
        id: "civic-cluster-count",
        type: "symbol",
        source: "civic-issues",
        filter: ["has", "point_count"],
        layout: {
          "text-field": "{point_count_abbreviated}",
          "text-size": 12,
        },
        paint: { "text-color": "#ffffff" },
      });
      map.on("click", "civic-clusters", (e) => {
        const feat = map.queryRenderedFeatures(e.point, { layers: ["civic-clusters"] })[0];
        if (!feat) return;
        const cid = feat.properties.cluster_id;
        map.getSource("civic-issues").getClusterExpansionZoom(cid, (err, z) => {
          if (!err) map.easeTo({ center: feat.geometry.coordinates, zoom: z });
        });
      });
    } else {
      map.getSource("civic-issues").setData(geo);
      map.getSource("civic-heat").setData(geo);
      map.setLayoutProperty("civic-heatmap", "visibility", showHeatmap ? "visible" : "none");
    }

    // HTML markers for crisp priority dots with pulsing Critical & overdue ring
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];
    if (!showHeatmap) {
      valid.forEach((issue) => {
        const el = document.createElement("button");
        el.type = "button";
        el.title = `${issue.category} · ${issue.priority} · ${issue.status}`;
        el.setAttribute("aria-label", el.title);
        const bg = priorityColor(issue.priority, issue.status);
        const pulse = issue.priority === "Critical" && issue.status !== "Closed" ? "pin-critical-pulse" : "";
        const overdueRing = issue.is_overdue ? "ring-3 ring-[#FFC21A]" : "";
        el.className = `h-5 w-5 rounded-full border-2 border-white shadow-md cursor-pointer transition-transform hover:scale-125 ${pulse} ${overdueRing}`;
        el.style.backgroundColor = bg;
        if (onSelectIssue) {
          el.addEventListener("click", (ev) => {
            ev.stopPropagation();
            onSelectIssue(issue);
          });
        }
        const m = new maplibregl.Marker({ element: el })
          .setLngLat([Number(issue.lng), Number(issue.lat)])
          .addTo(map);
        markersRef.current.push(m);
      });
    }

    // 200 m radius circle overlay for officer duplicate inspection
    if (circleCenter && circleCenter.lat != null && circleCenter.lng != null) {
      const circleGeo = makeCircleGeoJSON(Number(circleCenter.lng), Number(circleCenter.lat), circleRadiusMeters);
      if (!map.getSource("civic-radius")) {
        map.addSource("civic-radius", { type: "geojson", data: circleGeo });
        map.addLayer({
          id: "civic-radius-fill",
          type: "fill",
          source: "civic-radius",
          paint: { "fill-color": "#1859C9", "fill-opacity": 0.14 },
        });
        map.addLayer({
          id: "civic-radius-line",
          type: "line",
          source: "civic-radius",
          paint: { "line-color": "#1859C9", "line-width": 2, "line-dasharray": [2, 2] },
        });
      } else {
        map.getSource("civic-radius").setData(circleGeo);
      }
    }
  }, [issues, ready, showHeatmap, circleCenter, circleRadiusMeters, onSelectIssue]);

  if (mapError) {
    return (
      <div className={`flex flex-col items-center justify-center rounded-xl border border-slate-300 bg-slate-100 p-6 text-center text-sm text-slate-700 ${heightClass}`}>
        <AlertCircle className="mb-2 h-6 w-6 text-[#E8710A]" />
        <p className="font-semibold">Map tiles could not load right now.</p>
        <p className="mt-1 text-xs text-slate-500">All lists, area dropdowns, and reporting controls still work normally.</p>
      </div>
    );
  }

  return (
    <div className={`relative w-full overflow-hidden rounded-xl border ${dark ? "border-[#344659]" : "border-slate-300"} ${heightClass}`}>
      <div ref={containerRef} className="h-full w-full" />
      {showLegend && (
        <div
          className={`pointer-events-none absolute bottom-3 left-3 z-10 flex flex-wrap gap-x-3 gap-y-1 rounded-lg px-3 py-1.5 text-[11px] font-medium shadow-md border ${
            dark
              ? "bg-[#1B2632]/90 border-[#344659] text-slate-100"
              : "bg-white/95 border-slate-200 text-[#1B2632]"
          }`}
        >
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full bg-[#D7373F]" /> Critical</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full bg-[#E8710A]" /> High</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full bg-[#FFC21A]" /> Medium</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full bg-[#64748B]" /> Low</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full bg-[#1E8A5A]" /> Fixed</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-full border-2 border-[#FFC21A] bg-transparent" /> Overdue</span>
        </div>
      )}
    </div>
  );
}
