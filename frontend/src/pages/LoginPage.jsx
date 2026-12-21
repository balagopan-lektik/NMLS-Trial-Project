import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const loginMutation = useMutation({
    mutationFn: (credentials) => api.login(credentials),
    onSuccess: (user) => {
      queryClient.setQueryData(["auth", "me"], user);
      navigate("/dashboard", { replace: true });
    },
  });
  const error = loginMutation.error?.message ?? "";
  const submitting = loginMutation.isPending;

  function submit(event) {
    event.preventDefault();
    loginMutation.mutate({ username, password });
  }

  return (
    <PageShell title="Login">
      <p>Sign in to browse the entity directory.</p>
      {error && <p role="alert">{error}</p>}
      <form className="auth-form" onSubmit={submit}>
        <label htmlFor="login-username">Username</label>
        <input
          autoComplete="username"
          id="login-username"
          name="username"
          onChange={(event) => setUsername(event.target.value)}
          required
          value={username}
        />
        <label htmlFor="login-password">Password</label>
        <input
          autoComplete="current-password"
          id="login-password"
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          required
          type="password"
          value={password}
        />
        <button className="app-button" disabled={submitting} type="submit">
          {submitting ? "Signing in..." : "Login"}
        </button>
      </form>
      <p>
        Need an account? <Link to="/register">Register</Link>
      </p>
    </PageShell>
  );
}
