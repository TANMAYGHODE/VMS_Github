import React from "react";
import "./App.css";

function HomePage() {
  return (
    <div className="home-container">

      {/* HERO SECTION */}
      <div className="home-hero">
        <h1>📸 Streamux VMS</h1>
        <p className="home-subtitle">
          Real-Time AI Video Intelligence for Secure & Scalable Monitoring
        </p>
      </div>

      {/* INTRO CARD */}
      <div className="home-card">
        <h2>Welcome to SmartEntry</h2>
        <p>
          <strong>SmartEntry</strong> is an enterprise-grade AI video intelligence
          platform built to monitor live camera feeds, detect critical events in
          real time, and maintain a structured, searchable event history.
          The system is designed for security teams, smart infrastructure,
          campuses, industrial sites, and gated facilities.
        </p>
      </div>

      {/* HOW IT WORKS */}
      <div className="home-card">
        <h2>🚀 How the Platform Works</h2>

        <ol className="home-steps">
          <li>
            <span className="step-icon">🔐</span>
            <div>
              <strong>Secure Login & User Isolation</strong>
              <p>
                Each user logs in securely and operates within a fully isolated
                database. Streams, events, and reports are private and protected.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">📡</span>
            <div>
              <strong>Multi-Camera Live Streaming</strong>
              <p>
                View multiple RTSP cameras simultaneously using ultra-low-latency
                WebRTC streaming. Camera health is monitored in real time with
                online/offline status indicators.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">🧠</span>
            <div>
              <strong>AI-Based Event Detection</strong>
              <p>
                DeepStream-powered analytics automatically detect events such as
                ROI entry, line crossing, intrusion, loitering, and other
                security-critical activities.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">🔔</span>
            <div>
              <strong>Real-Time Alerts</strong>
              <p>
                Critical events trigger instant audible alerts on the live
                monitoring screen. Alarms can be muted or throttled to prevent
                alert fatigue.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">📸</span>
            <div>
              <strong>Event Snapshots & Metadata</strong>
              <p>
                For every detected event, the system captures an image along with
                structured metadata including time, camera ID, event type, and
                zone information.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">✏️</span>
            <div>
              <strong>Verification & Review</strong>
              <p>
                Operators can review events, verify or reject detections, edit
                event details, or remove false positives directly from the
                interface.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">📊</span>
            <div>
              <strong>Reports & Analytics</strong>
              <p>
                Access the Gallery to filter events by date, time, camera, or
                event type. Export reports in CSV or PDF format for audits and
                compliance.
              </p>
            </div>
          </li>

          <li>
            <span className="step-icon">🌗</span>
            <div>
              <strong>Light & Dark Mode</strong>
              <p>
                Switch between light and dark themes for optimal visibility in
                control rooms and low-light environments.
              </p>
            </div>
          </li>
        </ol>
      </div>

      {/* HELP SECTION */}
      <div className="home-card home-help">
        <h2>💡 Operational Notes</h2>
        <p>
          Ensure camera streams are reachable and stable. The system automatically
          monitors stream health and attempts reconnection when required.
        </p>
        <p>
          SmartEntry is optimized for continuous operation and can scale from
          edge deployments to centralized control rooms with multiple cameras.
        </p>
      </div>

    </div>
  );
}

export default HomePage;
