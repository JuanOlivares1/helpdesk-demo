import { afterEach, describe, expect, it, vi } from "vitest";
import { createSingleFlight, hasRefreshSession, readCookie } from "./session";

function clearCookies() {
  for (const entry of document.cookie.split("; ")) {
    const name = entry.split("=")[0];
    if (name) {
      document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`;
    }
  }
}

afterEach(clearCookies);

describe("readCookie", () => {
  it("returns a decoded cookie value", () => {
    document.cookie = `csrf_refresh_token=${encodeURIComponent("a b")}; path=/`;

    expect(readCookie("csrf_refresh_token")).toBe("a b");
  });

  it("returns null when the cookie is missing", () => {
    expect(readCookie("csrf_refresh_token")).toBeNull();
  });
});

describe("hasRefreshSession", () => {
  it("detects the CSRF cookie set alongside the refresh cookie", () => {
    expect(hasRefreshSession()).toBe(false);

    document.cookie = "csrf_refresh_token=token; path=/";

    expect(hasRefreshSession()).toBe(true);
  });
});

describe("createSingleFlight", () => {
  it("shares one request between concurrent callers", async () => {
    let resolve!: (value: string) => void;
    const load = vi.fn(
      () =>
        new Promise<string>((done) => {
          resolve = done;
        }),
    );
    const refresh = createSingleFlight(load);

    const first = refresh();
    const second = refresh();

    expect(load).toHaveBeenCalledTimes(1);
    resolve("access-token");
    await expect(Promise.all([first, second])).resolves.toEqual([
      "access-token",
      "access-token",
    ]);
  });

  it("starts a new request after the previous one settles", async () => {
    const load = vi
      .fn<() => Promise<string>>()
      .mockResolvedValueOnce("first")
      .mockResolvedValueOnce("second");
    const refresh = createSingleFlight(load);

    await expect(refresh()).resolves.toBe("first");
    await expect(refresh()).resolves.toBe("second");
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("allows a retry after a failure", async () => {
    const load = vi
      .fn<() => Promise<string>>()
      .mockRejectedValueOnce(new Error("expired"))
      .mockResolvedValueOnce("access-token");
    const refresh = createSingleFlight(load);

    await expect(refresh()).rejects.toThrow("expired");
    await expect(refresh()).resolves.toBe("access-token");
  });
});
