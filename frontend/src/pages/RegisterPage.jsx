import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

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
      <p className="text-sm text-muted-foreground">
        Create an account to access the entity directory.
      </p>
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}
      <form className="my-6 grid max-w-lg gap-3" onSubmit={submit}>
        <div className="grid gap-1.5">
          <Label htmlFor="register-username">Username</Label>
          <Input
            autoComplete="username"
            id="register-username"
            name="username"
            onChange={(event) => setUsername(event.target.value)}
            required
            value={username}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="register-password">Password</Label>
          <Input
            autoComplete="new-password"
            id="register-password"
            name="password"
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />
        </div>
        <Button className="mt-1 w-fit" disabled={submitting} type="submit">
          {submitting ? "Creating account..." : "Register"}
        </Button>
      </form>
      <p className="text-sm text-muted-foreground">
        Already registered?{" "}
        <Link
          to="/login"
          className="font-semibold text-accent-foreground hover:underline"
        >
          Login
        </Link>
      </p>
    </PageShell>
  );
}
