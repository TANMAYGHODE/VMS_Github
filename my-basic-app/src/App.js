import React, { useContext, useState } from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Link,
  Navigate,
  useLocation,
} from "react-router-dom";
import "./App.css";

import HomePage from "./HomePage";
import StreamPage from "./StreamPage";
import GalleryPage from "./GalleryPage";
import LoginPage from "./LoginPage";
import { ThemeContext } from "./ThemeContext";
import logo from "./assets/streamux.png";


/* ======================================
   NAVBAR
====================================== */
function Navbar({ authenticated, onLogout }) {
  const location = useLocation();
  const { darkMode, setDarkMode } = useContext(ThemeContext);

  const isActive = (path) => location.pathname === path;

  return (
    <nav className="navbar">

      {/* LEFT – BRAND */}
      <div className="navbar-left">
        <div className="logo-icon">
          <img src={logo} alt="SmartEntry Logo" className="logo-image" />
        </div>

        <div className="logo-text">
          VMS
          <span className="logo-tagline">AI Video Intelligence</span>
        </div>
      </div>

      {/* CENTER – NAVIGATION */}
      <div className="navbar-center">
        <Link to="/stream" className={isActive("/stream") ? "active" : ""}>
          Live Stream
        </Link>

        <Link to="/gallery" className={isActive("/gallery") ? "active" : ""}>
          Reports
        </Link>

        <Link to="/" className={isActive("/") ? "active" : ""}>
          How It Works
        </Link>
      </div>

      {/* RIGHT – ACTIONS */}
      <div className="navbar-right">
        <button
          onClick={() => setDarkMode(!darkMode)}
          className="theme-toggle"
          title="Toggle theme"
        >
          {darkMode ? "☀️ Light" : "🌙 Dark"}
        </button>

        {authenticated ? (
          <button onClick={onLogout} className="logout-button">
            Logout
          </button>
        ) : (
          <Link to="/login" className={isActive("/login") ? "active" : ""}>
            Login
          </Link>
        )}
      </div>

    </nav>
  );
}

/* ======================================
   APP ROOT
====================================== */
function App() {
  const [authenticated, setAuthenticated] = useState(
    !!localStorage.getItem("token")
  );

  const PrivateRoute = ({ element }) =>
    authenticated ? element : <Navigate to="/login" replace />;

  const handleLogout = () => {
    localStorage.removeItem("token");
    setAuthenticated(false);
  };

  return (
    <Router>
      <Navbar authenticated={authenticated} onLogout={handleLogout} />

      <Routes>
        <Route
          path="/login"
          element={<LoginPage onLogin={() => setAuthenticated(true)} />}
        />

        <Route
          path="/stream"
          element={<PrivateRoute element={<StreamPage />} />}
        />

        <Route
          path="/gallery"
          element={<PrivateRoute element={<GalleryPage />} />}
        />

        <Route path="/" element={<HomePage />} />
      </Routes>
    </Router>
  );
}

export default App;
