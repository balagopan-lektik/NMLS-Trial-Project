import { formatValue, hasValue, humanize } from "../../utils/formatters.js";
import { DataFields } from "./DataFields.jsx";

export function RecordDisclosure({ excludedFields, record, title }) {
  const fields = Object.entries(record)
    .filter(([name, value]) => !excludedFields.has(name) && hasValue(value))
    .map(([name, value]) => ({ label: humanize(name), value }));
  if (fields.length === 0) {
    return null;
  }
  return (
    <details className="profile-card profile-disclosure">
      <summary>{title}</summary>
      <DataFields className="profile-fields" fields={fields} />
    </details>
  );
}

export function RecordsSection({ id, records, title }) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <section className="profile-card" id={id}>
      <h2>{title}</h2>
      <RecordList records={visibleRecords} />
    </section>
  );
}

export function RecordsDisclosure({ records, title }) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <details className="profile-card profile-disclosure">
      <summary>{title}</summary>
      <RecordList records={visibleRecords} />
    </details>
  );
}

export function RecordList({ records }) {
  return (
    <div className="profile-record-list">
      {records.map((record, index) => (
        <article className="profile-record" key={record.id ?? index}>
          <DataFields
            className="profile-fields"
            fields={Object.entries(record)
              .filter(([, value]) => hasValue(value))
              .map(([name, value]) => ({
                label: humanize(name),
                value: formatValue(value),
              }))}
          />
        </article>
      ))}
    </div>
  );
}
