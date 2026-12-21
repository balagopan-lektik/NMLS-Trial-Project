import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { hasValue } from "../../utils/formatters.js";

const GRID_LAYOUTS = {
  "profile-basic-grid--one": "grid-cols-1",
  "profile-basic-grid--three": "grid-cols-1 md:grid-cols-3",
  "profile-basic-grid--four": "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
  "profile-basic-grid--five": "grid-cols-1 sm:grid-cols-2 lg:grid-cols-5",
  "profile-basic-grid--company-contact": "grid-cols-1 md:grid-cols-3",
};

export function BasicInformation({ rows }) {
  const visibleRows = rows
    .map(([className, fields]) => [
      className,
      fields.filter((field) => hasValue(field.value)),
    ])
    .filter(([, fields]) => fields.length > 0);

  if (visibleRows.length === 0) {
    return null;
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>Basic Information</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3">
        {visibleRows.map(([className, fields], rowIndex) => (
          <div
            className={cn(
              "grid gap-3",
              GRID_LAYOUTS[className] ?? "grid-cols-1 md:grid-cols-3",
            )}
            key={`${className}-${rowIndex}`}
          >
            {fields.map((field) => (
              <dl
                className="min-w-0 rounded-lg border border-border/80 bg-secondary px-4 py-3"
                key={field.label}
              >
                <dt className="mb-1 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  {field.label}:
                </dt>
                <dd className="m-0 text-sm font-medium text-primary break-words">
                  {field.href ? (
                    <a
                      href={field.href}
                      className="font-semibold text-accent-foreground hover:underline"
                    >
                      {field.value}
                    </a>
                  ) : (
                    field.value
                  )}
                </dd>
              </dl>
            ))}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
