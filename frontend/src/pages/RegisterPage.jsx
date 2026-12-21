import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";

export function RegisterPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const registerMutation = useMutation({
    mutationFn: (credentials) => api.register(credentials),
  });
  const error = registerMutation.error?.message ?? "";
  const success = registerMutation.data
    ? `${registerMutation.data.message}. Please sign in.`
    : "";
  const submitting = registerMutation.isPending;

  function submit(event) {
    event.preventDefault();
    registerMutation.mutate({ username, password });
  }

  return (
    <PageShell title="Register">
      <p>Create an account to access the entity directory.</p>
      {error && <p role="alert">{error}</p>}
      {success && <p role="status">{success}</p>}
      <form className="auth-form" onSubmit={submit}>
        <label htmlFor="register-username">Username</label>
        <input
          autoComplete="username"
          id="register-username"
          name="username"
          onChange={(event) => setUsername(event.target.value)}
          required
          value={username}
        />
        <label htmlFor="register-password">Password</label>
        <input
          autoComplete="new-password"
          id="register-password"
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          required
          type="password"
          value={password}
        />
        <button className="app-button" disabled={submitting} type="submit">
          {submitting ? "Creating account..." : "Register"}
        </button>
      </form>
      <p>
        Already registered? <Link to="/login">Login</Link>
      </p>
    </PageShell>
  );
}
