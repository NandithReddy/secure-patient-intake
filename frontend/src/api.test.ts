import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, token } from "./api";

describe("token storage", () => {
  beforeEach(() => localStorage.clear());

  it("round-trips a token and clears it", () => {
    expect(token.get()).toBeNull();
    token.set("abc");
    expect(token.get()).toBe("abc");
    token.clear();
    expect(token.get()).toBeNull();
  });
});

describe("ApiError", () => {
  it("is an Error that carries the status code", () => {
    const err = new ApiError(403, "nope");
    expect(err).toBeInstanceOf(Error);
    expect(err.status).toBe(403);
    expect(err.message).toBe("nope");
  });
});

describe("api request handling", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  function stubFetch(status: number, body: unknown) {
    const res = {
      status,
      ok: status >= 200 && status < 300,
      statusText: "",
      json: async () => body,
    };
    const spy = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(res as unknown as Response),
    );
    vi.stubGlobal("fetch", spy);
    return spy;
  }

  it("returns the parsed body on success", async () => {
    stubFetch(200, { status: "ok", detector: "rules", detector_is_local: true });
    await expect(api.health()).resolves.toMatchObject({ status: "ok" });
  });

  it("throws an ApiError carrying a string `detail`", async () => {
    stubFetch(401, { detail: "Invalid credentials" });
    await expect(api.login("u", "p")).rejects.toMatchObject({
      status: 401,
      message: "Invalid credentials",
    });
  });

  it("joins a FastAPI list-shaped validation `detail`", async () => {
    stubFetch(422, { detail: [{ msg: "too short" }, { msg: "bad ssn" }] });
    await expect(api.login("u", "p")).rejects.toMatchObject({
      message: "too short; bad ssn",
    });
  });

  it("attaches a bearer token when one is stored", async () => {
    const spy = stubFetch(200, []);
    token.set("tok123");
    await api.patients();
    const init = spy.mock.calls[0][1];
    const headers = (init?.headers ?? {}) as Record<string, string>;
    expect(headers.authorization).toBe("Bearer tok123");
  });
});
