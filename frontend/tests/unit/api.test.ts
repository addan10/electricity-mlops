import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, listRegions } from "@/lib/api";

function okJsonResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    statusText: "OK",
    json: () => Promise.resolve(body),
  } as unknown as Response;
}

function errJsonResponse(status: number, body: unknown, statusText = ""): Response {
  return {
    ok: false,
    status,
    statusText,
    json: () => Promise.resolve(body),
  } as unknown as Response;
}

describe("ApiError", () => {
  it("captures status, code, message, and details", () => {
    const err = new ApiError(401, "invalid_credentials", "Nope", {
      reason: "bad_password",
    });
    expect(err.name).toBe("ApiError");
    expect(err.status).toBe(401);
    expect(err.code).toBe("invalid_credentials");
    expect(err.message).toBe("Nope");
    expect(err.details).toEqual({ reason: "bad_password" });
  });
});

describe("listRegions (via mocked fetch)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns the parsed body on success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        okJsonResponse({
          success: true,
          count: 1,
          items: [
            {
              id: "columbus",
              name: "Columbus",
              timezone: "America/New_York",
              has_data: true,
              has_model: true,
              model_version: "granite@a1b2c3d4",
            },
          ],
        }),
      ),
    );

    const result = await listRegions();
    expect(result.count).toBe(1);
    expect(result.items[0].id).toBe("columbus");
  });

  it("throws ApiError with status + code on non-ok response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        errJsonResponse(500, { code: "internal_error", message: "Oops" }),
      ),
    );

    await expect(listRegions()).rejects.toBeInstanceOf(ApiError);
    try {
      await listRegions();
      throw new Error("should have thrown");
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      const err = e as ApiError;
      expect(err.status).toBe(500);
      expect(err.code).toBe("internal_error");
      expect(err.message).toBe("Oops");
    }
  });

  it('maps a network failure to code "network_error" with status 0', async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("down")),
    );

    try {
      await listRegions();
      throw new Error("should have thrown");
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      const err = e as ApiError;
      expect(err.status).toBe(0);
      expect(err.code).toBe("network_error");
    }
  });

  it("always sends credentials: include", async () => {
    const spy = vi.fn().mockResolvedValue(
      okJsonResponse({ success: true, count: 0, items: [] }),
    );
    vi.stubGlobal("fetch", spy);

    await listRegions();
    expect(spy).toHaveBeenCalledOnce();
    const init = spy.mock.calls[0][1] as RequestInit;
    expect(init.credentials).toBe("include");
  });
});