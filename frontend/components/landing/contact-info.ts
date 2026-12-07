// Replace this with the team's preferred contact address before the demo.
// Kept in one place so every CTA stays consistent.
export const CONTACT_EMAIL = "fyp-team@example.com";
export const CONTACT_SUBJECT = "Pilot inquiry - Electricity Demand Forecasting";
export const CONTACT_BODY =
  "Hi,\n\nI represent a private electricity operator and would like to " +
  "discuss running a pilot of your demand-forecasting platform.\n\n" +
  "Operator / organization:\nTypical peak load (MW):\nHourly data we can share:\n" +
  "\nThanks,\n";

export function mailtoHref(): string {
  const params = new URLSearchParams();
  params.set("subject", CONTACT_SUBJECT);
  params.set("body", CONTACT_BODY);
  return `mailto:${CONTACT_EMAIL}?${params.toString()}`;
}