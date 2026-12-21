import { hasValue } from "../../utils/formatters.js";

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
    <section className="profile-card">
      <h2>Basic Information</h2>
      <div className="profile-basic-info">
        {visibleRows.map(([className, fields], rowIndex) => (
          <div
            className={`profile-basic-grid ${className}`}
            key={`${className}-${rowIndex}`}
          >
            {fields.map((field) => (
              <dl className="profile-basic-field" key={field.label}>
                <dt>{field.label}:</dt>
                <dd>
                  {field.href ? (
                    <a href={field.href}>{field.value}</a>
                  ) : (
                    field.value
                  )}
                </dd>
              </dl>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}
