import { hasValue } from "../../utils/formatters.js";

export function DataFields({ className, fields }) {
  const visibleFields = fields.filter((field) => hasValue(field.value));
  if (visibleFields.length === 0) {
    return null;
  }
  return (
    <dl className={className}>
      {visibleFields.map((field) => (
        <FragmentField field={field} key={field.label} />
      ))}
    </dl>
  );
}

function FragmentField({ field }) {
  return (
    <>
      <dt>{field.label}</dt>
      <dd>
        {field.href ? (
          <a href={field.href} rel={field.rel} target={field.target}>
            {field.value}
          </a>
        ) : (
          field.value
        )}
      </dd>
    </>
  );
}
