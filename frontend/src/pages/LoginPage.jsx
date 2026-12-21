import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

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
      <p className="text-sm text-muted-foreground">
        Sign in to browse the entity directory.
      </p>
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <form className="my-6 grid max-w-lg gap-3" onSubmit={submit}>
        <div className="grid gap-1.5">
          <Label htmlFor="login-username">Username</Label>
          <Input
            autoComplete="username"
            id="login-username"
            name="username"
            onChange={(event) => setUsername(event.target.value)}
            required
            value={username}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="login-password">Password</Label>
          <Input
            autoComplete="current-password"
            id="login-password"
            name="password"
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />
        </div>
        <Button className="mt-1 w-fit" disabled={submitting} type="submit">
          {submitting ? "Signing in..." : "Login"}
        </Button>
      </form>
      <p className="text-sm text-muted-foreground">
        Need an account?{" "}
        <Link
          to="/register"
          className="font-semibold text-accent-foreground hover:underline"
        >
          Register
        </Link>
      </p>
    </PageShell>
  );
}
