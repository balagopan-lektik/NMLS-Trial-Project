import { RecordList } from "./RecordSections.jsx";

export function LicenseSection({ licenses }) {
  const visibleLicenses = licenses.slice(0, 5);
  const additionalLicenses = licenses.slice(5);
  if (visibleLicenses.length === 0) {
    return null;
  }
  return (
    <section className="profile-card">
      <h2>State Licenses and Registrations</h2>
      <RecordList records={visibleLicenses} />
      {additionalLicenses.length > 0 && (
        <details className="profile-disclosure license-expansion">
          <summary>
            View all licenses ({additionalLicenses.length} more)
          </summary>
          <RecordList records={additionalLicenses} />
        </details>
      )}
    </section>
  );
}
