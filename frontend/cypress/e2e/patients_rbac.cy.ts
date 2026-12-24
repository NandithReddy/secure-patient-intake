import { login } from "../support/session";

// Separation of duties, HIPAA "minimum necessary": a clinician may break glass
// to reveal an SSN (audited); an admin operates the system and never sees PHI.
describe("Patients — role-based access and audited SSN reveal", () => {
  it("lets a clinician break glass to reveal a full SSN", () => {
    login("clinician", "clinician123");
    cy.visit("/patients");

    cy.contains("h1", "Patients");
    cy.contains("td", "***-**-1441"); // SSN masked in the table

    cy.contains("tr", "Soren Whitfield")
      .contains("button", "Break glass")
      .click();

    cy.contains("h2", "Break glass");
    cy.get("textarea").type("Verifying identity for an insurance claim");
    cy.contains("button", "Reveal SSN").click();

    cy.get(".reveal").should("contain", "218-34-1441"); // full SSN, audited
  });

  it("forbids an admin from revealing PHI and exposes the audit trail", () => {
    login("admin", "admin123");
    cy.visit("/patients");

    cy.contains("admin — PHI reveal denied by policy");
    cy.contains("tr", "Soren Whitfield")
      .contains("button", "Break glass")
      .should("be.disabled");

    // The audit view is admin-only.
    cy.contains("a", "Audit").click();
    cy.url().should("include", "/audit");
  });
});
