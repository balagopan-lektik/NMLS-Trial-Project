import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { RecordList } from "./RecordSections.jsx";

const DEFAULT_VISIBLE_LICENSES = 3;
const LICENSE_SUMMARY_FIELDS = [
  "id",
  "regulator_name",
  "license_type",
  "license_name",
  "license_status",
];

export function LicenseSection({ licenses }) {
  const visibleLicenses = licenses.slice(0, DEFAULT_VISIBLE_LICENSES);
  const additionalLicenses = licenses.slice(DEFAULT_VISIBLE_LICENSES);
  if (visibleLicenses.length === 0) {
    return null;
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>State Licenses and Registrations</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <RecordList
          records={visibleLicenses}
          summaryFields={LICENSE_SUMMARY_FIELDS}
        />
        {additionalLicenses.length > 0 && (
          <Collapsible>
            <CollapsibleContent className="mb-3">
              <RecordList
                records={additionalLicenses}
                summaryFields={LICENSE_SUMMARY_FIELDS}
              />
            </CollapsibleContent>
            <CollapsibleTrigger>
              View all licenses ({additionalLicenses.length} more)
            </CollapsibleTrigger>
          </Collapsible>
        )}
      </CardContent>
    </Card>
  );
}
