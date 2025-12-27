import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import "./App.css";

function LoginPage({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const API = "http://127.0.0.1:5000"; // ✅ LAN-safe

  const login = async () => {
    setError("");

    const formData = new URLSearchParams();
    formData.append("username", username);
    formData.append("password", password);

    try {
      const response = await fetch(`${API}/token`, {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formData,
      });

      const data = await response.json();

      if (response.ok && data.access_token) {
        localStorage.setItem("token", data.access_token);
        onLogin();
        navigate("/stream");
      } else {
        setError(data.detail || "Invalid username or password");
      }
    } catch (err) {
      setError("Unable to connect to server");
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") login();
  };

  return (
    <div className="login-container">
      <div className="login-box">

        {/* HEADER */}
        <div className="login-header">
          <h2>Welcome Back</h2>
          <p>Sign in to continue to SmartEntry</p>
        </div>

        {/* ERROR */}
        {error && <div className="login-error">{error}</div>}

        {/* FORM */}
        <label>Username</label>
        <input
          type="text"
          placeholder="Enter username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          onKeyDown={handleKeyDown}
        />

        <label>Password</label>
        <input
          type="password"
          placeholder="Enter password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={handleKeyDown}
        />

        <button className="btn btn-primary login-btn" onClick={login}>
          Login
        </button>

      </div>
    </div>
  );
}

export default LoginPage;
