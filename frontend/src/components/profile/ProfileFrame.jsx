import { Link } from "react-router-dom";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function ProfileFrame({ error, loading, onLogout, title, type, children }) {
  return (
    <main className="mx-auto my-8 w-[min(100%-2rem,72rem)] space-y-4 text-foreground">
      <Link
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent-foreground hover:underline"
        to="/dashboard"
      >
        Back to entity directory
      </Link>
      <header className="rounded-xl bg-gradient-to-br from-primary to-accent-foreground p-6 text-primary-foreground shadow-md">
        <Badge
          variant="outline"
          className="mb-2 border-white/30 bg-white/10 text-[11px] font-bold uppercase tracking-widest text-primary-foreground"
        >
          {type}
        </Badge>
        <h1 className="text-2xl font-bold leading-tight break-words sm:text-4xl">
          {title}
        </h1>
      </header>
      {loading && (
        <p role="status" className="text-sm text-muted-foreground">
          Loading profile...
        </p>
      )}
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {children}
      <div className="pt-2">
        <Button onClick={onLogout} type="button">
          Log out
        </Button>
      </div>
    </main>
  );
}
