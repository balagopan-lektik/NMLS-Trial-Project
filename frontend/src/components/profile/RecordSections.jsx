import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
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
    <Card>
      <CardContent className="p-5">
        <Collapsible>
          <CollapsibleTrigger>{title}</CollapsibleTrigger>
          <CollapsibleContent className="mt-3">
            <DataFields fields={fields} />
          </CollapsibleContent>
        </Collapsible>
      </CardContent>
    </Card>
  );
}

export function RecordsSection({
  id,
  records,
  title,
  defaultVisible,
  summaryFields,
}) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <Card id={id}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <PaginatedRecordList
          defaultVisible={defaultVisible}
          records={visibleRecords}
          summaryFields={summaryFields}
        />
      </CardContent>
    </Card>
  );
}

export function RecordsDisclosure({
  id,
  records,
  title,
  defaultVisible,
  summaryFields,
}) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <Card id={id}>
      <CardContent className="p-5">
        <Collapsible>
          <CollapsibleTrigger>{title}</CollapsibleTrigger>
          <CollapsibleContent className="mt-3 space-y-3">
            <PaginatedRecordList
              defaultVisible={defaultVisible}
              records={visibleRecords}
              summaryFields={summaryFields}
            />
          </CollapsibleContent>
        </Collapsible>
      </CardContent>
    </Card>
  );
}

function PaginatedRecordList({ records, defaultVisible, summaryFields }) {
  const hasLimit =
    typeof defaultVisible === "number" &&
    defaultVisible > 0 &&
    records.length > defaultVisible;
  const initialRecords = hasLimit ? records.slice(0, defaultVisible) : records;
  const additionalRecords = hasLimit ? records.slice(defaultVisible) : [];

  return (
    <>
      <RecordList records={initialRecords} summaryFields={summaryFields} />
      {additionalRecords.length > 0 && (
        <Collapsible>
          <CollapsibleContent className="mb-3">
            <RecordList
              records={additionalRecords}
              summaryFields={summaryFields}
            />
          </CollapsibleContent>
          <CollapsibleTrigger>
            View all ({additionalRecords.length} more)
          </CollapsibleTrigger>
        </Collapsible>
      )}
    </>
  );
}

export function RecordList({ records, summaryFields }) {
  const summaryKeySet = summaryFields ? new Set(summaryFields) : null;

  return (
    <div className="grid gap-3">
      {records.map((record, index) => {
        const allFields = Object.entries(record)
          .filter(([, value]) => hasValue(value))
          .map(([name, value]) => ({
            key: name,
            label: humanize(name),
            value: formatValue(value),
          }));
        const primaryFields = summaryKeySet
          ? allFields.filter((field) => summaryKeySet.has(field.key))
          : allFields;
        const detailFields = summaryKeySet
          ? allFields.filter((field) => !summaryKeySet.has(field.key))
          : [];

        return (
          <article
            className="rounded-lg border border-border/80 bg-secondary p-4"
            key={record.id ?? index}
          >
            <DataFields fields={primaryFields} />
            {detailFields.length > 0 && (
              <Collapsible className="mt-2">
                <CollapsibleContent className="mb-2">
                  <DataFields fields={detailFields} />
                </CollapsibleContent>
                <CollapsibleTrigger aria-label="More details" />
              </Collapsible>
            )}
          </article>
        );
      })}
    </div>
  );
}
