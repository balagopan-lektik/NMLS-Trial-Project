import { Card, CardContent } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { useParams } from "react-router-dom";
import { api } from "../api.js";
import { BasicInformation } from "../components/profile/BasicInformation.jsx";
import { DataFields } from "../components/profile/DataFields.jsx";
import { LicenseSection } from "../components/profile/LicenseSection.jsx";
import { ProfileFrame } from "../components/profile/ProfileFrame.jsx";
import {
  RecordDisclosure,
  RecordsDisclosure,
  RecordsSection,
} from "../components/profile/RecordSections.jsx";
import { useProfileData } from "../hooks/useAuth.js";
import {
  formatCount,
  formatDate,
  getBranchUrl,
  hasValue,
} from "../utils/formatters.js";

export function CompanyProfilePage() {
  const { id } = useParams();
  const profileState = useProfileData(
    "company",
    (entityId) => api.getCompany(entityId),
    id,
  );
  const company = profileState.profile?.company;
  const related = profileState.profile?.related ?? {};
  const isAdmin = profileState.user?.role === "admin";
  const companyNames = related.names ?? [];
  const licenses = related.licenses ?? [];
  const actions = related.regulatory_actions ?? [];
  const companyActionStatus =
    actions.length > 0 || company?.has_regulatory_actions === true
      ? "Yes"
      : company?.has_regulatory_actions === false
        ? "None posted in NMLS"
        : undefined;
  const namesByType = (nameType, primaryValue) => {
    const values = [
      primaryValue,
      ...companyNames
        .filter((record) => record.name_type === nameType)
        .map((record) => record.name),
    ]
      .filter(hasValue)
      .map((value) => String(value).trim());
    return [...new Set(values)].join("; ");
  };
  const branchUrl = isAdmin ? getBranchUrl(company?.branches_url) : null;

  return (
    <ProfileFrame
      error={profileState.error}
      loading={profileState.loading}
      onLogout={profileState.logout}
      title={company?.legal_name || "Company profile"}
      type="Company"
    >
      {company && (
        <>
          <BasicInformation
            rows={[
              [
                "profile-basic-grid--one",
                [{ label: "Name", value: company.legal_name }],
              ],
              [
                "profile-basic-grid--company-contact",
                [
                  { label: "NMLS ID", value: company.nmls_id },
                  { label: "Street Address", value: company.street_address },
                  { label: "Mailing Address", value: company.mailing_address },
                  { label: "Phone", value: company.phone },
                  { label: "Toll-Free Number", value: company.toll_free_number },
                  { label: "Fax", value: company.fax },
                  { label: "Website", value: company.website },
                  { label: "Email", value: company.email },
                ],
              ],
              ...(isAdmin
                ? [
                    [
                      "profile-basic-grid--four",
                      [
                        {
                          label: "Other Trade Names",
                          value: namesByType("OTHER_TRADE", company.trade_name),
                        },
                        {
                          label: "Prior Other Trade Names",
                          value: namesByType("PRIOR_OTHER_TRADE"),
                        },
                        {
                          label: "Prior Legal Names",
                          value: namesByType("PRIOR_LEGAL"),
                        },
                        {
                          label: "Sponsored MLOs",
                          value: formatCount(company.sponsored_mlos),
                        },
                      ],
                    ],
                    [
                      "profile-basic-grid--five",
                      [
                        {
                          label: "Fiscal Year End",
                          value: company.fiscal_year_end,
                        },
                        { label: "Formed In", value: company.formed_in },
                        {
                          label: "Date Formed",
                          value: formatDate(company.date_formed),
                        },
                        { label: "Stock Symbol", value: company.stock_symbol },
                        {
                          label: "Business Structure",
                          value: company.business_structure,
                        },
                      ],
                    ],
                    [
                      "profile-basic-grid--one",
                      [
                        {
                          label: "Regulatory Actions",
                          value: companyActionStatus,
                          href: actions.length
                            ? "#RegulatoryActions"
                            : undefined,
                        },
                      ],
                    ],
                  ]
                : []),
            ]}
          />
          {isAdmin && (
            <RecordDisclosure
              excludedFields={new Set([
                "nmls_id",
                "legal_name",
                "display_name",
                "street_address",
                "mailing_address",
                "phone",
                "toll_free_number",
                "fax",
                "website",
                "email",
                "trade_name",
                "sponsored_mlos",
                "fiscal_year_end",
                "formed_in",
                "date_formed",
                "stock_symbol",
                "business_structure",
                "has_regulatory_actions",
                "active_branch_count",
                "inactive_branch_count",
                "branches_url",
              ])}
              record={company}
              title="Additional stored company fields"
            />
          )}
          {isAdmin &&
            (hasValue(company.active_branch_count) ||
              hasValue(company.inactive_branch_count) ||
              branchUrl) && (
              <Card>
                <CardContent className="p-5">
                  <Collapsible>
                    <CollapsibleTrigger>Branch Summary</CollapsibleTrigger>
                    <CollapsibleContent className="mt-3">
                      <DataFields
                        fields={[
                          {
                            label: "Active Branch Count",
                            value: formatCount(company.active_branch_count),
                          },
                          {
                            label: "Inactive Branch Count",
                            value: formatCount(company.inactive_branch_count),
                          },
                          {
                            label: "Branches Page",
                            value: branchUrl
                              ? "Open branch information on NMLS Consumer Access"
                              : undefined,
                            href: branchUrl ?? undefined,
                            target: branchUrl ? "_blank" : undefined,
                            rel: branchUrl ? "noopener noreferrer" : undefined,
                          },
                        ]}
                      />
                    </CollapsibleContent>
                  </Collapsible>
                </CardContent>
              </Card>
            )}
          {isAdmin && <LicenseSection licenses={licenses} />}
          {isAdmin && (
            <RecordsDisclosure
              defaultVisible={3}
              id="RegulatoryActions"
              records={actions}
              summaryFields={["id", "company_id", "regulator_name"]}
              title="Regulatory Actions"
            />
          )}
          {isAdmin && (
            <RecordsSection
              defaultVisible={3}
              records={related.employment_relationships ?? []}
              title="Employment Relationships"
            />
          )}
          {isAdmin && (
            <RecordsSection
              defaultVisible={3}
              records={related.license_trade_names ?? []}
              title="License Trade Names"
            />
          )}
          {isAdmin && (
            <RecordsSection
              defaultVisible={3}
              records={related.license_status_history ?? []}
              title="License Status History"
            />
          )}
        </>
      )}
    </ProfileFrame>
  );
}
