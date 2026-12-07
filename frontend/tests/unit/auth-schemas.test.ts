import { describe, it, expect } from "vitest";

import {
  forgotSchema,
  loginSchema,
  registerSchema,
} from "@/lib/auth-schemas";

describe("loginSchema", () => {
  it("accepts a well-formed email + any non-empty password", () => {
    expect(
      loginSchema.safeParse({ email: "a@b.com", password: "x" }).success,
    ).toBe(true);
  });

  it("rejects a bad email", () => {
    expect(
      loginSchema.safeParse({ email: "not-an-email", password: "x" }).success,
    ).toBe(false);
  });

  it("rejects an empty password", () => {
    expect(
      loginSchema.safeParse({ email: "a@b.com", password: "" }).success,
    ).toBe(false);
  });
});

describe("registerSchema", () => {
  it("accepts a strong password", () => {
    expect(
      registerSchema.safeParse({
        email: "a@b.com",
        password: "abcdef1234",
      }).success,
    ).toBe(true);
  });

  it("rejects a password shorter than 10 characters", () => {
    expect(
      registerSchema.safeParse({
        email: "a@b.com",
        password: "abc1",
      }).success,
    ).toBe(false);
  });

  it("rejects a password with no digit", () => {
    expect(
      registerSchema.safeParse({
        email: "a@b.com",
        password: "abcdefghij",
      }).success,
    ).toBe(false);
  });

  it("rejects a password with no letter", () => {
    expect(
      registerSchema.safeParse({
        email: "a@b.com",
        password: "1234567890",
      }).success,
    ).toBe(false);
  });

  it("surfaces the exact rule in the error message", () => {
    const result = registerSchema.safeParse({
      email: "a@b.com",
      password: "1234567890",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      const msg = result.error.issues
        .map((i) => i.message)
        .join(" | ");
      expect(msg).toMatch(/letter/i);
    }
  });
});

describe("forgotSchema", () => {
  it("accepts a valid email", () => {
    expect(
      forgotSchema.safeParse({ email: "a@b.com" }).success,
    ).toBe(true);
  });

  it("rejects a bad email", () => {
    expect(
      forgotSchema.safeParse({ email: "nope" }).success,
    ).toBe(false);
  });
});