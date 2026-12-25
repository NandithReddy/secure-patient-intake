import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BrowserRouter } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import LoginPage from "./LoginPage";

function renderLogin() {
  return render(
    <BrowserRouter>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </BrowserRouter>,
  );
}

describe("LoginPage", () => {
  // No stored token -> AuthProvider resolves without any network call.
  beforeEach(() => localStorage.clear());

  it("renders the fields and the sign-in button", () => {
    renderLogin();
    expect(screen.getByLabelText("Username")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("fills the demo clinician credentials from the shortcut", async () => {
    renderLogin();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /clinician/i }));
    expect(screen.getByLabelText("Username")).toHaveValue("clinician");
    expect(screen.getByLabelText("Password")).toHaveValue("clinician123");
  });
});
