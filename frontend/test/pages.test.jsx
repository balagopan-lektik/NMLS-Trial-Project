import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import { api, ApiError } from "../src/api.js";
import { CompanyProfilePage } from "../src/pages/CompanyProfilePage.jsx";
import { DirectoryPage } from "../src/pages/DirectoryPage.jsx";
import { IndividualProfilePage } from "../src/pages/IndividualProfilePage.jsx";
import { LoginPage } from "../src/pages/LoginPage.jsx";
import { RegisterPage } from "../src/pages/RegisterPage.jsx";

afterEach(() => {
  cleanup();
});

function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
}

function renderWithQuery(ui, queryClient = createTestQueryClient()) {
  return render(
    <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>,
  );
}

function renderLoginFlow() {
  return renderWithQuery(
    <MemoryRouter initialEntries={["/login"]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<DirectoryPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("authentication screens", () => {
  it("submits login credentials and opens the directory", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "login").mockResolvedValue({
      id: 1,
      username: "test-user",
      role: "general",
    });
    vi.spyOn(api, "getCurrentUser").mockResolvedValue({
      id: 1,
      username: "test-user",
      role: "general",
    });
    vi.spyOn(api, "listEntities").mockResolvedValue({
      individuals: [],
      companies: [],
    });
    renderLoginFlow();

    await user.type(screen.getByLabelText("Username"), "test-user");
    await user.type(screen.getByLabelText("Password"), "test-password");
    await user.click(screen.getByRole("button", { name: "Login" }));

    await screen.findByText("You are logged in with general.");
    expect(api.login).toHaveBeenCalledWith({
      username: "test-user",
      password: "test-password",
    });
  });

  it("shows login failures to the user", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "login").mockRejectedValue(
      new ApiError(401, "Invalid username or password"),
    );
    renderLoginFlow();

    await user.type(screen.getByLabelText("Username"), "test-user");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Login" }));

    expect((await screen.findByRole("alert")).textContent).toBe(
      "Invalid username or password",
    );
  });

  it("registers an account and reports duplicate-account errors", async () => {
    const user = userEvent.setup();
    const register = vi.spyOn(api, "register").mockResolvedValue({
      message: "Registration successful",
    });
    const rendered = renderWithQuery(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("Username"), "new-user");
    await user.type(screen.getByLabelText("Password"), "new-password");
    await user.click(screen.getByRole("button", { name: "Register" }));
    expect((await screen.findByRole("status")).textContent).toBe(
      "Registration successful. Please sign in.",
    );
    expect(register).toHaveBeenCalledWith({
      username: "new-user",
      password: "new-password",
    });

    register.mockRejectedValue(
      new ApiError(409, "Username already exists."),
    );
    await user.click(screen.getByRole("button", { name: "Register" }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      "Username already exists.",
    );
    rendered.unmount();
  });
});

describe("role-aware entity directory", () => {
  it("shows only the role-permitted entity categories", async () => {
    const cases = [
      { role: "admin", individuals: true, companies: true },
      { role: "general", individuals: true, companies: true },
      { role: "individual", individuals: true, companies: false },
      { role: "company", individuals: false, companies: true },
    ];
    const entities = {
      individuals: [
        {
          id: 17,
          nmls_id: "IND-17",
          display_name: "Ada Lovelace",
        },
      ],
      companies: [
        {
          id: 23,
          nmls_id: "CO-23",
          legal_name: "Analytical Engines Ltd",
        },
      ],
    };

    for (const { role, individuals, companies } of cases) {
      vi.spyOn(api, "getCurrentUser").mockResolvedValue({
        id: 1,
        username: "directory-test",
        role,
      });
      vi.spyOn(api, "listEntities").mockResolvedValue(entities);
      const rendered = renderWithQuery(
        <MemoryRouter initialEntries={["/dashboard"]}>
          <DirectoryPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(
          screen.queryByRole("heading", { name: "Individuals" }) !== null,
        ).toBe(individuals);
        expect(
          screen.queryByRole("heading", { name: "Companies" }) !== null,
        ).toBe(companies);
      });
      if (individuals) {
        expect(screen.getByText(/Ada Lovelace/)).toBeTruthy();
      }
      if (companies) {
        expect(screen.getByText(/Analytical Engines Ltd/)).toBeTruthy();
      }

      rendered.unmount();
      vi.restoreAllMocks();
    }
  });

  it("returns unauthenticated users to login without fetching entities", async () => {
    const getCurrentUser = vi
      .spyOn(api, "getCurrentUser")
      .mockRejectedValue(new ApiError(401, "Authentication required"));
    const listEntities = vi.spyOn(api, "listEntities");
    renderWithQuery(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route path="/dashboard" element={<DirectoryPage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Login" })).toBeTruthy();
    });
    expect(getCurrentUser).toHaveBeenCalledTimes(1);
    expect(listEntities).not.toHaveBeenCalled();
  });

  it("clears cached query data on logout", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    vi.spyOn(api, "getCurrentUser").mockResolvedValue({
      id: 1,
      username: "test-user",
      role: "general",
    });
    vi.spyOn(api, "listEntities").mockResolvedValue({
      individuals: [],
      companies: [],
    });
    vi.spyOn(api, "logout").mockResolvedValue(undefined);

    renderWithQuery(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route path="/dashboard" element={<DirectoryPage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </MemoryRouter>,
      queryClient,
    );

    await screen.findByText("You are logged in with general.");
    expect(queryClient.getQueryData(["auth", "me"])).toBeTruthy();
    expect(queryClient.getQueryData(["entities"])).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Log out" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Login" })).toBeTruthy();
      expect(queryClient.getQueryData(["auth", "me"])).toBeUndefined();
      expect(queryClient.getQueryData(["entities"])).toBeUndefined();
    });
  });

  describe("role-filtered entity profiles", () => {
    it("omits missing individual fields and expands administrator details", async () => {
      const user = userEvent.setup();
      vi.spyOn(api, "getCurrentUser").mockResolvedValue({
        id: 1,
        username: "admin",
        role: "admin",
      });
      vi.spyOn(api, "getIndividual").mockResolvedValue({
        individual: {
          id: 7,
          nmls_id: "IND-7",
          display_name: "Ada B Lovelace",
          first_name: "Ada",
          middle_name: "B",
          last_name: "Lovelace",
          phone: null,
          fax: "",
          created_at: "2024-01-01T00:00:00Z",
        },
        regulatory_actions: [],
        related: {
          names: [{ id: 1, name: "Ada Byron", name_type: "OTHER" }],
          licenses: Array.from({ length: 6 }, (_, index) => ({
            id: index + 1,
            regulator_name: "Test regulator",
            license_number: `LICENSE-${index + 1}`,
            ...(index === 5
              ? {
                  issue_date: "2024-01-15",
                  authorized_to_conduct_business: true,
                  status_date: "2024-02-01",
                  renewed_through: "2026",
                  regulator_url: "https://regulator.example/ind",
                  complaint_url: "https://regulator.example/complaint",
                }
              : {}),
          })),
          office_locations: Array.from({ length: 4 }, (_, index) => ({
            id: index + 1,
            company_name: `OFFICE-${index + 1}`,
            company_nmls_id: `CO-OFF-${index + 1}`,
            street_address: `${index + 1} Main St`,
            city_state_zip: "Boston, MA 02101",
            phone: `555-100${index + 1}`,
          })),
          license_status_history: Array.from({ length: 4 }, (_, index) => ({
            id: index + 1,
            agency: `HISTORY-AGENCY-${index + 1}`,
            end_status_label: "Approved",
            start_date: `202${index}-01-01`,
            license_number: `HIST-LIC-${index + 1}`,
          })),
          employment_relationships: [
            {
              id: 10,
              authorization_status: "Authorized",
              company_legal_name: "Example Company",
            },
          ],
        },
      });
      renderWithQuery(
        <MemoryRouter initialEntries={["/individuals/7"]}>
          <IndividualProfilePage />
        </MemoryRouter>,
      );

      expect(await screen.findByRole("heading", { name: "Ada B Lovelace" })).toBeTruthy();
      expect(screen.getByText("IND-7")).toBeTruthy();
      expect(screen.queryByText("Phone:")).toBeNull();
      expect(screen.queryByText("Fax:")).toBeNull();
      expect(screen.queryByText("Employment History")).toBeTruthy();

      const additionalFields = screen.getByRole("button", {
        name: "Additional stored individual fields",
      });
      expect(additionalFields.getAttribute("aria-expanded")).toBe("false");
      await user.click(additionalFields);
      expect(additionalFields.getAttribute("aria-expanded")).toBe("true");
      expect(screen.getByText("created at")).toBeTruthy();

      const licenseDisclosure = screen.getByRole("button", {
        name: "View all licenses (3 more)",
      });
      expect(licenseDisclosure.getAttribute("aria-expanded")).toBe("false");
      await user.click(licenseDisclosure);
      expect(licenseDisclosure.getAttribute("aria-expanded")).toBe("true");
      expect(screen.queryByText("LICENSE-6")).toBeNull();
      const licenseDetailButtons = screen.getAllByRole("button", {
        name: "More details",
      });
      await user.click(licenseDetailButtons[licenseDetailButtons.length - 1]);
      expect(screen.getByText("LICENSE-6")).toBeTruthy();
      expect(screen.getByText("2024-01-15")).toBeTruthy();
      expect(screen.getByText("2026")).toBeTruthy();
      expect(screen.getByText("https://regulator.example/ind")).toBeTruthy();
      expect(
        screen.getByText("https://regulator.example/complaint"),
      ).toBeTruthy();

      const officeHeading = screen.getByRole("heading", {
        name: "Office Locations",
      });
      const officeSection = officeHeading.closest("section");
      expect(within(officeSection).getByText("OFFICE-1")).toBeTruthy();
      expect(within(officeSection).getByText("OFFICE-3")).toBeTruthy();
      expect(within(officeSection).queryByText("OFFICE-4")).toBeNull();
      await user.click(
        within(officeSection).getByRole("button", {
          name: "View all (1 more)",
        }),
      );
      expect(within(officeSection).getByText("OFFICE-4")).toBeTruthy();

      const historyHeading = screen.getByRole("heading", {
        name: "License Status History",
      });
      const historySection = historyHeading.closest("section");
      expect(within(historySection).getByText("HISTORY-AGENCY-1")).toBeTruthy();
      expect(within(historySection).getByText("HISTORY-AGENCY-3")).toBeTruthy();
      expect(within(historySection).queryByText("HISTORY-AGENCY-4")).toBeNull();
      await user.click(
        within(historySection).getByRole("button", {
          name: "View all (1 more)",
        }),
      );
      expect(within(historySection).getByText("HISTORY-AGENCY-4")).toBeTruthy();

      const employmentDisclosure = screen.getByRole("button", {
        name: "Employment History",
      });
      expect(employmentDisclosure.getAttribute("aria-expanded")).toBe("false");
      await user.click(employmentDisclosure);
      expect(employmentDisclosure.getAttribute("aria-expanded")).toBe("true");
      expect(screen.getByText("Example Company")).toBeTruthy();
    });

    it("keeps individual profiles basic for non-admins and omits unnamed Name", async () => {
      vi.spyOn(api, "getCurrentUser").mockResolvedValue({
        id: 2,
        username: "general",
        role: "general",
      });
      vi.spyOn(api, "getIndividual").mockResolvedValue({
        individual: {
          nmls_id: "IND-NAMELESS",
          display_name: null,
          first_name: null,
          middle_name: null,
          last_name: null,
          phone: null,
        },
        regulatory_actions: [],
        related: {
          licenses: [{ license_number: "ADMIN-LICENSE" }],
          office_locations: [{ company_name: "ADMIN-OFFICE" }],
          license_status_history: [{ agency: "ADMIN-HISTORY" }],
          employment_relationships: [{ company_legal_name: "Admin Company" }],
        },
      });
      renderWithQuery(
        <MemoryRouter initialEntries={["/individuals/8"]}>
          <IndividualProfilePage />
        </MemoryRouter>,
      );

      expect(
        await screen.findByRole("heading", { name: "Individual profile" }),
      ).toBeTruthy();
      expect(screen.queryByText("Name:")).toBeNull();
      expect(screen.queryByText("Must not be shown")).toBeNull();
      expect(screen.queryByText("State Licenses and Registrations")).toBeNull();
      expect(screen.queryByText("Office Locations")).toBeNull();
      expect(screen.queryByText("License Status History")).toBeNull();
      expect(screen.queryByText("Employment History")).toBeNull();
    });

    it("shows basic company fields to general users and expands admin branch summary", async () => {
      const user = userEvent.setup();
      vi.spyOn(api, "getCurrentUser").mockResolvedValue({
        id: 3,
        username: "general",
        role: "general",
      });
      vi.spyOn(api, "getCompany").mockResolvedValue({
        company: {
          nmls_id: "CO-9",
          legal_name: "Example Company",
          street_address: null,
          mailing_address: "PO Box 9",
          phone: "555-0009",
          trade_name: "Hidden trade name",
          active_branch_count: 7,
          branches_url: "/EntityDetails.aspx/Branches/CO-9",
        },
        related: {
          names: [{ name: "Hidden prior name", name_type: "PRIOR_LEGAL" }],
        },
      });
      const { unmount } = renderWithQuery(
        <MemoryRouter initialEntries={["/companies/9"]}>
          <CompanyProfilePage />
        </MemoryRouter>,
      );

      expect(
        await screen.findByRole("heading", { name: "Example Company" }),
      ).toBeTruthy();
      expect(screen.getByText("CO-9")).toBeTruthy();
      expect(screen.getByText("PO Box 9")).toBeTruthy();
      expect(screen.queryByText("Street Address:")).toBeNull();
      expect(screen.queryByText("Hidden trade name")).toBeNull();
      expect(screen.queryByText("Branch Summary")).toBeNull();
      unmount();

      vi.restoreAllMocks();
      vi.spyOn(api, "getCurrentUser").mockResolvedValue({
        id: 1,
        username: "admin",
        role: "admin",
      });
      vi.spyOn(api, "getCompany").mockResolvedValue({
        company: {
          nmls_id: "CO-9",
          legal_name: "Example Company",
          active_branch_count: 7,
          inactive_branch_count: 2,
          branches_url: "/EntityDetails.aspx/Branches/CO-9",
        },
        related: {
          names: [],
          licenses: Array.from({ length: 5 }, (_, index) => ({
            id: index + 1,
            regulator_name: `License-Reg-${index + 1}`,
            license_name: `Mortgage License ${index + 1}`,
            license_status: "Approved",
            license_number: `CO-LICENSE-${index + 1}`,
          })),
          regulatory_actions: Array.from({ length: 4 }, (_, index) => ({
            id: index + 1,
            company_id: 9,
            regulator_name: `Regulator-${index + 1}`,
            action_type: `Consent Order ${index + 1}`,
          })),
          employment_relationships: [],
          license_trade_names: Array.from({ length: 5 }, (_, index) => ({
            id: index + 1,
            trade_name: `TRADE-${index + 1}`,
          })),
          license_status_history: [],
        },
      });
      renderWithQuery(
        <MemoryRouter initialEntries={["/companies/9"]}>
          <CompanyProfilePage />
        </MemoryRouter>,
      );

      expect(await screen.findByText("Branch Summary")).toBeTruthy();
      const branchDisclosure = screen.getByRole("button", {
        name: "Branch Summary",
      });
      expect(branchDisclosure.getAttribute("aria-expanded")).toBe("false");
      await user.click(branchDisclosure);
      expect(branchDisclosure.getAttribute("aria-expanded")).toBe("true");
      expect(screen.getByText("7")).toBeTruthy();
      expect(
        screen.getByRole("link", {
          name: "Open branch information on NMLS Consumer Access",
        }).getAttribute("href"),
      ).toBe(
        "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/Branches/CO-9",
      );

      expect(screen.getByText("License-Reg-3")).toBeTruthy();
      expect(screen.queryByText("CO-LICENSE-3")).toBeNull();
      expect(screen.queryByText("CO-LICENSE-5")).toBeNull();
      const companyLicenseDisclosure = screen.getByRole("button", {
        name: "View all licenses (2 more)",
      });
      expect(companyLicenseDisclosure.getAttribute("aria-expanded")).toBe(
        "false",
      );
      await user.click(companyLicenseDisclosure);
      expect(companyLicenseDisclosure.getAttribute("aria-expanded")).toBe(
        "true",
      );
      expect(screen.getByText("License-Reg-5")).toBeTruthy();
      expect(screen.queryByText("CO-LICENSE-5")).toBeNull();

      const detailButtons = screen.getAllByRole("button", {
        name: "More details",
      });
      await user.click(detailButtons[4]);
      expect(screen.getByText("CO-LICENSE-5")).toBeTruthy();

      expect(screen.queryByText("Regulator-1")).toBeNull();
      const companyRegulatoryDisclosure = screen.getByRole("button", {
        name: "Regulatory Actions",
      });
      expect(companyRegulatoryDisclosure.getAttribute("aria-expanded")).toBe(
        "false",
      );
      await user.click(companyRegulatoryDisclosure);
      expect(companyRegulatoryDisclosure.getAttribute("aria-expanded")).toBe(
        "true",
      );
      expect(screen.getByText("Regulator-1")).toBeTruthy();
      expect(screen.queryByText("Regulator-4")).toBeNull();
      expect(screen.queryByText("Consent Order 1")).toBeNull();

      const regulatorySection = document.getElementById("RegulatoryActions");
      const regulatoryDetails = within(regulatorySection).getAllByRole(
        "button",
        { name: "More details" },
      );
      await user.click(regulatoryDetails[0]);
      expect(screen.getByText("Consent Order 1")).toBeTruthy();

      await user.click(
        screen.getByRole("button", { name: "View all (1 more)" }),
      );
      expect(screen.getByText("Regulator-4")).toBeTruthy();

      expect(screen.getByText("TRADE-3")).toBeTruthy();
      expect(screen.queryByText("TRADE-5")).toBeNull();
      await user.click(
        screen.getByRole("button", { name: "View all (2 more)" }),
      );
      expect(screen.getByText("TRADE-5")).toBeTruthy();
    });
  });
});
