import React, { useEffect, useState, useCallback } from "react";
import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";

function GalleryPage() {
  const [images, setImages] = useState([]);
  const [filters, setFilters] = useState({
    event_type: "",
    area_name: "",
    class_id: "",
    stream_id: "",
    startDate: "",
    endDate: "",
    startTime: "",
    endTime: "",
    is_verified: "",
  });

  const token = localStorage.getItem("token");

  /* ===============================
     FETCH DATA
  =============================== */
  const fetchImages = useCallback(async () => {
    try {
      const res = await fetch("http://127.0.0.1:5000/images", {
        headers: { Authorization: `Bearer ${token}` },
      });

      const data = await res.json();

      const safeImages = (data.images || []).map((img) => ({
        ...img,
        stream_id: Number(img.stream_id ?? 0),
        class_id: Number(img.class_id ?? 0),
        is_verified: Boolean(img.is_verified),
        date: img.date || "",
        time: img.time || "",
      }));

      setImages(safeImages);
    } catch (err) {
      console.error("Failed to fetch images:", err);
    }
  }, [token]);

  useEffect(() => {
    fetchImages();
  }, [fetchImages]);

  /* ===============================
     FILTER LOGIC
  =============================== */
  const filteredImages = images
    .filter((img) => {
      const match = (key, value) =>
        !value ||
        String(img[key] || "")
          .toLowerCase()
          .includes(value.toLowerCase());

      return (
        match("event_type", filters.event_type) &&
        match("area_name", filters.area_name) &&
        match("class_id", filters.class_id) &&
        match("stream_id", filters.stream_id) &&
        (!filters.is_verified ||
          String(img.is_verified) === filters.is_verified) &&
        (!filters.startDate || img.date >= filters.startDate) &&
        (!filters.endDate || img.date <= filters.endDate) &&
        (!filters.startTime || img.time >= filters.startTime) &&
        (!filters.endTime || img.time <= filters.endTime)
      );
    })
    .sort((a, b) => {
      if (a.stream_id !== b.stream_id) return a.stream_id - b.stream_id;
      if (a.class_id !== b.class_id) return a.class_id - b.class_id;
      return 0;
    });

  /* ===============================
     EXPORTS
  =============================== */
  const downloadCSV = () => {
    const rows = [
      ["Event", "Area", "Class", "Stream", "Date", "Time", "Verified"],
      ...filteredImages.map((img) => [
        img.event_type || "",
        img.area_name || "",
        img.class_id,
        img.stream_id,
        img.date,
        img.time,
        img.is_verified ? "Yes" : "No",
      ]),
    ];

    const blob = new Blob([rows.map((r) => r.join(",")).join("\n")], {
      type: "text/csv",
    });

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "gallery_report.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadPDF = () => {
    const doc = new jsPDF("landscape");
    doc.setFontSize(16);
    doc.text("Gallery Report", 14, 20);

    autoTable(doc, {
      startY: 30,
      theme: "striped",
      head: [["Event", "Area", "Class", "Stream", "Date", "Time", "Verified"]],
      body: filteredImages.map((img) => [
        img.event_type || "",
        img.area_name || "",
        img.class_id,
        img.stream_id,
        img.date,
        img.time,
        img.is_verified ? "Yes" : "No",
      ]),
    });

    doc.save("gallery_report.pdf");
  };

  /* ===============================
     RENDER
  =============================== */
  return (
    <div className="gallery-container">
      {/* HEADER */}
      <div className="gallery-header">
        <h2>📁 Records</h2>
        <p>Filtered event snapshots and analytics logs</p>
      </div>

      {/* FILTERS */}
      <div className="filters">
        <div className="filter-grid">
          {[
            { label: "Event Type", key: "event_type", type: "text" },
            { label: "Area Name", key: "area_name", type: "text" },
            { label: "Class ID", key: "class_id", type: "number" },
            { label: "Stream ID", key: "stream_id", type: "number" },
            { label: "Start Date", key: "startDate", type: "date" },
            { label: "End Date", key: "endDate", type: "date" },
            { label: "Start Time", key: "startTime", type: "time" },
            { label: "End Time", key: "endTime", type: "time" },
          ].map(({ label, key, type }) => (
            <div className="form-group" key={key}>
              <label>{label}</label>
              <input
                type={type}
                value={filters[key]}
                onChange={(e) =>
                  setFilters({ ...filters, [key]: e.target.value })
                }
              />
            </div>
          ))}

          <div className="form-group">
            <label>Verified</label>
            <select
              value={filters.is_verified}
              onChange={(e) =>
                setFilters({ ...filters, is_verified: e.target.value })
              }
            >
              <option value="">All</option>
              <option value="true">Verified</option>
              <option value="false">Not Verified</option>
            </select>
          </div>
        </div>

        {/* ACTIONS */}
        <div className="filter-actions">
          <button className="btn btn-orange" onClick={fetchImages}>
            🔍 Search
          </button>
          <button className="btn btn-orange" onClick={downloadCSV}>
            📥 CSV
          </button>
          <button className="btn btn-orange" onClick={downloadPDF}>
            📄 PDF
          </button>
        </div>

      </div>

      {/* TABLE */}
      <div className="gallery-table-wrapper">
        <table className="gallery-table">
          <thead>
            <tr>
              <th>Image</th>
              <th>Event</th>
              <th>Area</th>
              <th>Class</th>
              <th>Stream</th>
              <th>Date</th>
              <th>Time</th>
              <th>Verified</th>
            </tr>
          </thead>

          <tbody>
            {filteredImages.map((img, i) => (
              <tr key={img._id || i}>
                <td>
                  {img.image_url && (
                    <img
                      src={`http://127.0.0.1:5000${img.image_url}`}
                      alt="snapshot"
                      className="gallery-img"
                    />
                  )}
                </td>
                <td>{img.event_type || "-"}</td>
                <td>{img.area_name || "-"}</td>
                <td>{img.class_id}</td>
                <td>{img.stream_id}</td>
                <td>{img.date || "-"}</td>
                <td>{img.time || "-"}</td>
                <td>{img.is_verified ? "✅" : "❌"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default GalleryPage;
