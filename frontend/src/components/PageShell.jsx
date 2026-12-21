import { Link } from "react-router-dom";
import { Card, CardContent } from "@/components/ui/card";

export function PageShell({ title, children }) {
  return (
    <>
      <header className="bg-primary px-4 py-4">
        <div className="mx-auto max-w-5xl">
          <Link
            to="/login"
            className="text-xl font-bold text-primary-foreground no-underline hover:opacity-90"
          >
            Lektik
          </Link>
        </div>
      </header>
      <main className="mx-auto my-10 w-[min(100%-2rem,62rem)]">
        <Card className="shadow-md">
          <CardContent className="space-y-4 p-6">
            <h1 className="text-2xl font-bold tracking-tight text-primary">
              {title}
            </h1>
            {children}
          </CardContent>
        </Card>
      </main>
    </>
  );
}
