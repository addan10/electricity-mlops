import { z } from "zod";

// Shared password rule: must match the backend's RegisterRequest and
// ResetPasswordRequest bounds (10..128, at least one letter + one digit).
const strongPassword = z
  .string()
  .min(10, "Password must be at least 10 characters.")
  .max(128, "Password must be at most 128 characters.")
  .regex(/[A-Za-z]/, "Password must contain at least one letter.")
  .regex(/\d/, "Password must contain at least one digit.");

export const loginSchema = z.object({
  email: z.string().email("Please enter a valid email."),
  password: z.string().min(1, "Password is required."),
});

export const registerSchema = z.object({
  email: z.string().email("Please enter a valid email."),
  password: strongPassword,
});

export const forgotSchema = z.object({
  email: z.string().email("Please enter a valid email."),
});

// Mirrors backend ResetPasswordRequest: token min_length=32.
export const resetSchema = z
  .object({
    token: z
      .string()
      .min(32, "The reset link is incomplete or has been tampered with.")
      .max(256),
    new_password: strongPassword,
    confirm_password: z.string(),
  })
  .refine((v) => v.new_password === v.confirm_password, {
    path: ["confirm_password"],
    message: "The two passwords do not match.",
  });

// Mirrors backend ChangePasswordRequest: current is any non-empty, new
// is strong, new != current is enforced server-side AND client-side.
export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Enter your current password."),
    new_password: strongPassword,
    confirm_password: z.string(),
  })
  .refine((v) => v.new_password === v.confirm_password, {
    path: ["confirm_password"],
    message: "The two passwords do not match.",
  })
  .refine((v) => v.new_password !== v.current_password, {
    path: ["new_password"],
    message: "The new password must differ from the current one.",
  });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
export type ForgotValues = z.infer<typeof forgotSchema>;
export type ResetValues = z.infer<typeof resetSchema>;
export type ChangePasswordValues = z.infer<typeof changePasswordSchema>;