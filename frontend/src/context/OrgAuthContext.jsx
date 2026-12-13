import React, { createContext, useContext, useState } from "react";
import { DEMO_ORGANISATIONS, validateDemoOrganisationCredentials } from "../data/demoOrganisations";

const ORG_SESSION_KEY = "vrishabha_demo_org_session";
const OrgAuthContext = createContext(null);

function loadStoredOrg() {
  try {
    const raw = localStorage.getItem(ORG_SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !parsed.orgId) return null;
    return DEMO_ORGANISATIONS.find((o) => o.id === parsed.orgId) || null;
  } catch {
    return null;
  }
}

export function OrgAuthProvider({ children }) {
  const [organisation, setOrganisation] = useState(() => loadStoredOrg());

  async function loginOrganisation({ organisationName, email, password }) {
    // Brief async delay for responsive loading feedback during demo credential verification
    await new Promise((resolve) => setTimeout(resolve, 350));
    const result = validateDemoOrganisationCredentials(organisationName, email, password);
    if (!result.ok) {
      const err = new Error(result.errorKey);
      err.errorKey = result.errorKey;
      throw err;
    }
    localStorage.setItem(
      ORG_SESSION_KEY,
      JSON.stringify({
        orgId: result.organisation.id,
        name: result.organisation.name,
        email: result.organisation.email,
        demoMode: true,
        signedInAt: new Date().toISOString(),
      })
    );
    setOrganisation(result.organisation);
    return result.organisation;
  }

  function logoutOrganisation() {
    localStorage.removeItem(ORG_SESSION_KEY);
    setOrganisation(null);
  }

  return (
    <OrgAuthContext.Provider
      value={{
        organisation,
        isOrgAuthenticated: Boolean(organisation),
        loginOrganisation,
        logoutOrganisation,
      }}
    >
      {children}
    </OrgAuthContext.Provider>
  );
}

export function useOrgAuth() {
  const ctx = useContext(OrgAuthContext);
  if (!ctx) {
    throw new Error("useOrgAuth must be used inside OrgAuthProvider");
  }
  return ctx;
}
