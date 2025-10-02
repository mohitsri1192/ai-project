import React, { useState } from "react";
import axios from "axios";
import "./App.css";
import { Light as SyntaxHighlighter } from "react-syntax-highlighter";
import json from "react-syntax-highlighter/dist/esm/languages/hljs/json";
import { github } from "react-syntax-highlighter/dist/esm/styles/hljs";

SyntaxHighlighter.registerLanguage("json", json);

function App() {
  const [query, setQuery] = useState("");
  const [summary, setSummary] = useState("");
  const [details, setDetails] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const [error, setError] = useState("");

  const handleQuery = async () => {
    setLoading(true);
    setSummary("");
    setDetails(null);
    setError("");

    try {
      const res = await axios.post("http://localhost:8000/query", { query });
      const { summary, ...rest } = res.data;
      setSummary(summary);
      setDetails(rest);
    } catch (err) {
      setError(err.response?.data?.error || "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App" style={{ padding: "2rem", maxWidth: "800px", margin: "auto" }}>
      <h2>🧠 LLM Query Interface</h2>

      <textarea
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        rows="4"
        placeholder="Enter your query..."
        style={{ width: "100%", padding: "0.75rem", fontSize: "1rem", borderRadius: "8px" }}
      />

      <button
        onClick={handleQuery}
        style={{
          marginTop: "1rem",
          padding: "0.5rem 1.5rem",
          fontSize: "1rem",
          borderRadius: "5px",
          cursor: "pointer",
        }}
        disabled={loading}
      >
        {loading ? "Loading..." : "Run Query"}
      </button>

      {loading && (
        <div style={{ marginTop: "1rem" }}>
          <div className="spinner"></div>
        </div>
      )}

      {error && (
        <div style={{ color: "red", marginTop: "1rem" }}>
          ❌ Error executing query
          <pre>{error}</pre>
        </div>
      )}

      {summary && (
        <div style={{ marginTop: "2rem", backgroundColor: "#f9f9f9", padding: "1rem", borderRadius: "10px" }}>
          <h3>📋 Summary:</h3>
          {summary.split("\n").map((line, idx) => (
            <p key={idx}>{line}</p>
          ))}

          <button
            onClick={() => setShowDetails((prev) => !prev)}
            style={{
              marginTop: "1rem",
              padding: "0.4rem 1rem",
              fontSize: "0.9rem",
              borderRadius: "5px",
              cursor: "pointer",
            }}
          >
            {showDetails ? "Hide Full JSON" : "Show Full JSON"}
          </button>

          {showDetails && details && (
            <div style={{ marginTop: "1rem" }}>
              <SyntaxHighlighter language="json" style={github}>
                {JSON.stringify(details, null, 2)}
              </SyntaxHighlighter>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default App;