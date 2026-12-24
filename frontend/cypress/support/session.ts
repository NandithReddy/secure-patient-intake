// Shared sign-in helper. The login form has no placeholders; the <label> text
// is the accessible name, so @testing-library/cypress resolves the fields.
export function login(username: string, password: string): void {
  cy.visit("/login");
  cy.findByLabelText("Username").clear().type(username);
  cy.findByLabelText("Password").clear().type(password, { log: false });
  cy.contains("button", "Sign in").click();
  // Every successful sign-in lands on the studio (the default route).
  cy.url().should("include", "/studio");
}
