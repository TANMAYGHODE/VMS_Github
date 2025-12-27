import React, { useState, useEffect, useCallback, useRef } from "react";
import "./App.css";
import WebRTCStream from "./WebRTCStream";
import alarmSound from "./assets/mixkit-classic-alarm-995.wav";

function StreamPage() {
  const [streams, setStreams] = useState([]);
  const [imageList, setImageList] = useState([]);
  const [selectedImage, setSelectedImage] = useState(null);
  const [mute, setMute] = useState(false);

  const token = localStorage.getItem("token");
  const API = "http://127.0.0.1:5000";

  /* ===============================
     🔔 ALARM REFS
  =============================== */
  const alarmRef = useRef(new Audio(alarmSound));
  const prevImageIdsRef = useRef(new Set());
  const lastAlarmTimeRef = useRef(0);

  const ALARM_COOLDOWN_MS = 5000; // 5 sec
  const CRITICAL_EVENTS = new Set([
    "Intrusion",
    "Unauthorized Entry",
    "Loitering",
    "Fire",
    "Weapon",
    "roi_entry",
    "line_crossing"
  ]);

  /* ===============================
     FETCH STREAMS
  =============================== */
  const fetchStreams = useCallback(async () => {
    const res = await fetch(`${API}/streams`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await res.json();
    setStreams(data.streams || []);
  }, [token]);

  /* ===============================
     FETCH IMAGES + 🔊 ALARM LOGIC
  =============================== */
  const fetchImages = useCallback(async () => {
    const res = await fetch(`${API}/images`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await res.json();
    const newImages = data.images || [];

    const prevIds = prevImageIdsRef.current;

    // detect new entries
    const newEntries = newImages.filter(
      (img) => !prevIds.has(img._id)
    );

    // critical events only
    const criticalNewEntries = newEntries.filter(
      (e) => e.event_type && CRITICAL_EVENTS.has(e.event_type)
    );

    const now = Date.now();

    // play alarm if needed
    if (
      prevIds.size > 0 &&
      !mute &&
      criticalNewEntries.length > 0 &&
      now - lastAlarmTimeRef.current > ALARM_COOLDOWN_MS
    ) {
      alarmRef.current.currentTime = 0;
      alarmRef.current.play().catch(() => {});
      lastAlarmTimeRef.current = now;
    }

    // update refs + state
    prevImageIdsRef.current = new Set(newImages.map((i) => i._id));
    setImageList(newImages);
  }, [token, mute]);

  /* ===============================
     POLLING
  =============================== */
  useEffect(() => {
    fetchStreams();
    fetchImages();

    const sInt = setInterval(fetchStreams, 8000);
    const iInt = setInterval(fetchImages, 5000);

    return () => {
      clearInterval(sInt);
      clearInterval(iInt);
    };
  }, [fetchStreams, fetchImages]);

  /* ===============================
     UPDATE / DELETE
  =============================== */
  const updateImage = async (image) => {
    const payload = {
      event_type: image.event_type,
      area_name: image.area_name,
      class_id: Number(image.class_id),
      stream_id: image.stream_id,
      date: image.date,
      time: image.time,
      is_verified: image.is_verified,
    };

    await fetch(`${API}/images/${image._id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    setSelectedImage(null);
    fetchImages();
  };

  const deleteImage = async (id) => {
    await fetch(`${API}/images/${id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    setSelectedImage(null);
    fetchImages();
  };

  /* ===============================
     UI
  =============================== */
  return (
    <div className="app">
      {/* STREAM GRID */}
      <div className="main-content">
        {streams.length === 0 ? (
          <div className="empty-state">No streams configured</div>
        ) : (
          <div className="stream-grid">
            {streams.map((s) => (
              <div key={s.stream_id} className="stream-box-clean">
                <div className="stream-status-top">
                  <span className={`status-dot ${s.status}`} />
                  {s.status.toUpperCase()}
                </div>
                <div className="stream-video-wrapper">
                  <WebRTCStream url={s.webrtc_url} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* SIDEBAR */}
      <div className="sidebar">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 10,
          }}
        >
          <h3 className="sidebar-title">Recent Events</h3>
          <button
            className="btn btn-secondary"
            onClick={() => setMute((m) => !m)}
          >
            {mute ? "🔇 Muted" : "🔊 Alarm On"}
          </button>
        </div>

        {imageList.length === 0 && (
          <div className="empty-state">No events yet</div>
        )}

        {[...imageList].reverse().map((img) => (
          <div
            key={img._id}
            className="image-item"
            onClick={() => setSelectedImage(img)}
          >
            {img.image_url && (
              <img
                src={`${API}${img.image_url}`}
                className="sidebar-image"
                alt=""
              />
            )}

            <div className="image-name">
              {img.event_type && (
                <div className="event-title">🚨 {img.event_type}</div>
              )}
              {img.area_name && (
                <div className="event-sub">📍 {img.area_name}</div>
              )}

              <div className="event-meta">
                🎥 Camera {img.stream_id}
              </div>

              <div className="event-time">
                📅 {img.date} ⏰ {img.time}
              </div>

              {"is_verified" in img && (
                <div
                  className={`event-badge ${
                    img.is_verified
                      ? "badge-verified"
                      : "badge-unverified"
                  }`}
                >
                  {img.is_verified ? "Verified" : "Not Verified"}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* MODAL */}
      {selectedImage && (
        <div className="modal" onClick={() => setSelectedImage(null)}>
          <div
            className="modal-content"
            onClick={(e) => e.stopPropagation()}
          >
            <h3>Edit Event</h3>

            {selectedImage.image_url && (
              <img src={`${API}${selectedImage.image_url}`} alt="" />
            )}

            <label>Event Type</label>
            <input
              value={selectedImage.event_type || ""}
              onChange={(e) =>
                setSelectedImage({
                  ...selectedImage,
                  event_type: e.target.value,
                })
              }
            />

            <label>Area Name</label>
            <input
              value={selectedImage.area_name || ""}
              onChange={(e) =>
                setSelectedImage({
                  ...selectedImage,
                  area_name: e.target.value,
                })
              }
            />

            <label>Verified</label>
            <select
              value={String(Boolean(selectedImage.is_verified))}
              onChange={(e) =>
                setSelectedImage({
                  ...selectedImage,
                  is_verified: e.target.value === "true",
                })
              }
            >
              <option value="true">Verified</option>
              <option value="false">Not Verified</option>
            </select>

            <div className="modal-actions">
              <button
                className="btn btn-primary"
                onClick={() => updateImage(selectedImage)}
              >
                Save
              </button>
              <button
                className="btn btn-danger"
                onClick={() => deleteImage(selectedImage._id)}
              >
                Delete
              </button>
              <button
                className="btn btn-secondary"
                onClick={() => setSelectedImage(null)}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StreamPage;
