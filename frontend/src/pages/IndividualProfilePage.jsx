import { useParams } from "react-router-dom";
import { api } from "../api.js";
import { BasicInformation } from "../components/profile/BasicInformation.jsx";
import { LicenseSection } from "../components/profile/LicenseSection.jsx";
import { ProfileFrame } from "../components/profile/ProfileFrame.jsx";
import {
  RecordDisclosure,
  RecordsDisclosure,
  RecordsSection,
} from "../components/profile/RecordSections.jsx";
import { useProfileData } from "../hooks/useAuth.js";

export function IndividualProfilePage() {
  const { id } = useParams();
  const profileState = useProfileData(
    "individual",
    (entityId) => api.getIndividual(entityId),
    id,
  );
  const individual = profileState.profile?.individual;
  const related = profileState.profile?.related ?? {};
  const actions = profileState.profile?.regulatory_actions ?? [];
  const isAdmin = profileState.user?.role === "admin";

  return (
    <ProfileFrame
      error={profileState.error}
      loading={profileState.loading}
      onLogout={profileState.logout}
      title={individual?.display_name || "Individual profile"}
      type="Individual"
    >
      {individual && (
        <>
          <BasicInformation
            rows={[
              [
                "profile-basic-grid--one",
                [{ label: "Name", value: individual.display_name }],
              ],
              [
                "profile-basic-grid--three",
                [
                  { label: "NMLS ID", value: individual.nmls_id },
                  { label: "Phone", value: individual.phone },
                  { label: "Fax", value: individual.fax },
                ],
              ],
              [
                "profile-basic-grid--three",
                [
                  { label: "Other Names", value: individual.other_names },
                  {
                    label: "Prior Other Names",
                    value: individual.prior_other_names,
                  },
                  {
                    label: "Prior Legal Names",
                    value: individual.prior_legal_names,
                  },
                ],
              ],
              [
                "profile-basic-grid--one",
                [
                  {
                    label: "Regulatory Actions",
                    value:
                      actions.length > 0 ? "Yes" : "None posted in NMLS",
                    href: actions.length > 0 ? "#RegulatoryActions" : undefined,
                  },
                ],
              ],
            ]}
          />
          {isAdmin && (
            <RecordDisclosure
              excludedFields={new Set([
                "nmls_id",
                "first_name",
                "middle_name",
                "last_name",
                "display_name",
                "phone",
                "fax",
                "other_names",
                "prior_other_names",
                "prior_legal_names",
              ])}
              record={individual}
              title="Additional stored individual fields"
            />
          )}
          {isAdmin && (
            <RecordsSection
              records={related.names ?? []}
              title="Other Names"
            />
          )}
          {isAdmin && (
            <RecordsDisclosure
              records={related.employment_relationships ?? []}
              title="Employment History"
            />
          )}
          {isAdmin && (
            <LicenseSection licenses={related.licenses ?? []} />
          )}
          {isAdmin && (
            <RecordsSection
              defaultVisible={3}
              records={related.office_locations ?? []}
              title="Office Locations"
            />
          )}
          {isAdmin && (
            <RecordsSection
              defaultVisible={3}
              records={related.license_status_history ?? []}
              title="License Status History"
            />
          )}
          <RecordsSection
            id="RegulatoryActions"
            records={actions}
            title="Regulatory Actions"
          />
        </>
      )}
    </ProfileFrame>
  );
}
