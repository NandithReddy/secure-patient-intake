import { login } from "../support/session";

// The de-identification studio is the core of the product: it redacts a note
// through a call to the *local* detector, and the trust boundary refuses to
// transmit anything that still contains PHI.
describe("De-identification studio", () => {
  beforeEach(() => login("clinician", "clinician123"));

  it("redacts the pre-filled sample note on load", () => {
    cy.contains("h1", "De-identification Studio");

    // Detection runs automatically against the sample note (debounced ~350ms).
    cy.contains("contains PHI");
    cy.get("pre.note-output", { timeout: 10000 })
      .should("contain", "[**")
      .and("contain", "[**DATE**]"); // dates are the most reliable rule category
  });

  it("transmits a redacted note but blocks the raw one at the boundary", () => {
    cy.get("pre.note-output", { timeout: 10000 }).should("contain", "[**");

    // Default: the redacted payload is clean, so the guard lets it through.
    cy.contains("button", "Transmit to claude-opus-4-8").click();
    cy.contains("Transmitted");

    // Flip the toggle to send the *raw* note — the guard must fail closed.
    cy.contains("label", "raw").find('input[type="checkbox"]').check();
    cy.contains("button", "Transmit to claude-opus-4-8").click();
    cy.contains("Blocked");
  });
});
