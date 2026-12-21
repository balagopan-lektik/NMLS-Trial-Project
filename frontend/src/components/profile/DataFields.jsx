import { cn } from "@/lib/utils";
import { hasValue } from "../../utils/formatters.js";

export function DataFields({ className, fields }) {
  const visibleFields = fields.filter((field) => hasValue(field.value));
  if (visibleFields.length === 0) {
    return null;
  }
  return (
    <dl
      className={cn(
        "grid grid-cols-1 gap-x-6 gap-y-2 sm:grid-cols-[minmax(10rem,auto)_1fr]",
        className,
      )}
    >
      {visibleFields.map((field) => (
        <FragmentField field={field} key={field.label} />
      ))}
    </dl>
  );
}

function FragmentField({ field }) {
  return (
    <>
      <dt className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
        {field.label}
      </dt>
      <dd className="m-0 text-sm text-foreground break-words">
        {field.href ? (
          <a
            href={field.href}
            rel={field.rel}
            target={field.target}
            className="font-semibold text-accent-foreground hover:underline"
          >
            {field.value}
          </a>
        ) : (
          field.value
        )}
      </dd>
    </>
  );
}
